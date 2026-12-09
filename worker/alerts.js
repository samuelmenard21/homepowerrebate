import ALERT_PROGRAMS from '../data/alert-programs.json';
import FED_INCOME_LINES from '../data/federal-income-lines.json';
import { isAlertConfirmation, readEvent, verifyResendWebhook } from '../lib/resend-webhook.js';
import { CORS_HEADERS, RESEND_AUDIENCE_ID } from './config.js';
import { htmlResponse } from './homeowner-email.js';
import { cleanString, escapeHtml, jsonResponse, logToSheet, resendEmail } from './util.js';

// ===========================================================================
// ROUTE — /alert (program-launch alert lists, table `alerts`, schema-alerts.sql)
// ===========================================================================
// One alert, one purpose: "email me the day the federal heat pump rebate opens". No results drip and no newsletter
// audience, because that is not what the person asked for (CASL). A repeat signup changes nothing and sends nothing,
// so the form can't be used to flood someone's inbox.

// 'federal-hp' plus one list per program in data/alert-programs.json (heating bill help and the Nova Scotia HARP status pages).
export const ALERT_LISTS = new Set(['federal-hp', ...Object.keys(ALERT_PROGRAMS.programs)]);
export const US_STATES = new Set('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(' '));
export const CA_ALL_PROVINCES = new Set(['AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT']);
// Provinces with a /ca/<code>/heat-pump/ page; the confirmation email links there, others get the federal page.
export const HEAT_PUMP_PAGE_PROVINCES = new Set(['AB', 'BC', 'MB', 'NS', 'ON', 'QC']);

export async function handleAlertSignup(request, env) {
  let p;
  try { p = await request.json(); } catch (e) { return jsonResponse({ error: 'Invalid JSON' }, 400); }

  if (p.website) return jsonResponse({ success: true }, 200); // honeypot
  const email = cleanString(p.email).toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return jsonResponse({ error: 'Invalid email' }, 400);
  const list = cleanString(p.list || 'federal-hp');
  if (!ALERT_LISTS.has(list)) return jsonResponse({ error: 'Unknown list' }, 400);
  const province = cleanString(p.province).toUpperCase();
  const record = {
    id: crypto.randomUUID(),
    email,
    list,
    province: CA_ALL_PROVINCES.has(province) || (list !== 'federal-hp' && US_STATES.has(province)) ? province : '',
    city: cleanString(p.city).slice(0, 80),
    page: cleanString(p.page).slice(0, 200),
    created_at: new Date().toISOString()
  };
  if (!env.OUTCOMES_DB) return jsonResponse({ error: 'Not configured' }, 500);

  const res = await env.OUTCOMES_DB.prepare(
    `INSERT INTO alerts (id, email, list, province, city, page, unsubscribed, created_at)
     VALUES (?, ?, ?, ?, ?, ?, 0, ?) ON CONFLICT(email, list) DO NOTHING`
  ).bind(record.id, record.email, record.list, record.province, record.city, record.page, record.created_at).run();
  if (!res.meta?.changes) return jsonResponse({ success: true }, 200);

  const tasks = [logToSheet({ record_type: 'alert', timestamp: record.created_at, email, list, province: record.province, city: record.city, source: record.page, status: 'new' }, env)];
  if (env.RESEND_API_KEY) tasks.push(list === 'federal-hp' ? sendFederalAlertConfirmation(record, env) : sendProgramAlertConfirmation(record, ALERT_PROGRAMS.programs[list], env));
  const failures = (await Promise.allSettled(tasks)).filter(r => r.status === 'rejected');
  if (failures.length) {
    const why = failures.map(f => String(f.reason?.message || f.reason).slice(0, 300));
    console.error('Alert signup partial failure:', why);
    // The visitor is told "check your inbox", so a failed send would otherwise go unseen. Tell ops, who can write to them by hand.
    if (env.OPS_EMAIL && env.RESEND_API_KEY) {
      await resendEmail(env.RESEND_API_KEY, {
        from: 'HomePowerRebate <ops@homepowerrebate.com>',
        to: env.OPS_EMAIL,
        subject: `[Alert signup problem] ${list} ${record.province || ''}`.trim(),
        html: `<p>A launch-alert signup was saved, but part of the follow-up failed. The visitor saw "You're on the list".</p>
          <ul><li><strong>Email:</strong> ${escapeHtml(email)}</li><li><strong>List:</strong> ${escapeHtml(list)}</li>
          <li><strong>Province:</strong> ${escapeHtml(record.province || '(none)')}</li><li><strong>Page:</strong> ${escapeHtml(record.page)}</li>
          <li><strong>What failed:</strong> ${why.map(escapeHtml).join('; ')}</li></ul>`
      }).catch(e => console.error('Could not email ops about the alert signup problem:', e?.message || e));
    }
  }
  return jsonResponse({ success: true }, 200);
}

// POST /webhooks/resend — Resend reports email events. For a launch-alert confirmation (subject "You're on the list...") that
// bounced for good or was marked as spam, we stop emailing that address (alerts.unsubscribed = 1, so the launch-day list only holds
// addresses that can receive mail) and tell ops, because the visitor was told "check your inbox" and never got anything.
// Setup: Resend, Webhooks, add https://leads.homepowerrebate.com/webhooks/resend with events email.bounced and email.complained,
// copy its signing secret, then `npx wrangler secret put RESEND_WEBHOOK_SECRET`. Without the secret the route refuses everything.
export async function handleResendWebhook(request, env) {
  if (request.method !== 'POST') return jsonResponse({ error: 'Method not allowed' }, 405);
  if (!env.RESEND_WEBHOOK_SECRET) return jsonResponse({ error: 'Not configured' }, 503);
  const body = await request.text();
  const ok = await verifyResendWebhook({
    secret: env.RESEND_WEBHOOK_SECRET,
    id: request.headers.get('svix-id'),
    timestamp: request.headers.get('svix-timestamp'),
    signature: request.headers.get('svix-signature'),
    body
  });
  if (!ok) return jsonResponse({ error: 'Bad signature' }, 401);

  const ev = readEvent(body);
  if (!ev || !['email.bounced', 'email.complained'].includes(ev.type) || !isAlertConfirmation(ev.subject)) {
    return jsonResponse({ success: true, handled: false }, 200); // some other email or event: nothing to do
  }
  if (ev.type === 'email.bounced' && !ev.permanent) return jsonResponse({ success: true, handled: false }, 200); // a full inbox may clear

  const stopped = [];
  for (const address of ev.to) {
    if (env.OUTCOMES_DB) {
      const res = await env.OUTCOMES_DB.prepare('UPDATE alerts SET unsubscribed = 1 WHERE email = ? AND unsubscribed = 0').bind(address).run();
      if (res.meta?.changes) stopped.push(address);
    }
  }
  if (env.OPS_EMAIL && env.RESEND_API_KEY) {
    await resendEmail(env.RESEND_API_KEY, {
      from: 'HomePowerRebate <ops@homepowerrebate.com>',
      to: env.OPS_EMAIL,
      subject: `[Alert confirmation ${ev.type === 'email.bounced' ? 'bounced' : 'marked as spam'}] ${ev.to.join(', ')}`.slice(0, 200),
      html: `<p>A launch-alert confirmation ${ev.type === 'email.bounced' ? 'bounced for good' : 'was marked as spam'}. The visitor was told "check your inbox".</p>
        <ul><li><strong>Address:</strong> ${ev.to.map(escapeHtml).join(', ')}</li><li><strong>Subject:</strong> ${escapeHtml(ev.subject)}</li>
        <li><strong>Reason:</strong> ${escapeHtml(ev.reason || '(none given)')}</li>
        <li><strong>Taken off the alert list:</strong> ${stopped.length ? stopped.map(escapeHtml).join(', ') : 'no matching row (already off, or not a list signup)'}</li></ul>`
    }).catch(e => console.error('Could not email ops about a bounced alert confirmation:', e?.message || e));
  }
  return jsonResponse({ success: true, handled: true, stopped: stopped.length }, 200);
}

// GET /alert/count?list=federal-hp — how many people are on a list, for the "Join N Canadians" line on the box.
// Only the count leaves the database. Cached five minutes at the edge and in the browser.
// ROUTE — /quiz/stat and /quiz/stats (aggregate answer counts for the quizzes, table `quiz_stats`, schema-quiz.sql)
// One counter per quiz section id and question number: how many answered right and how many wrong. No IP, cookie, email or person is stored.
// The page shows "7 in 10 visitors get this one wrong" only once a question has 50 answers.
export async function handleQuizStat(request, env) {
  let p;
  try { p = JSON.parse(await request.text()); } catch (e) { return new Response(null, { status: 204, headers: CORS_HEADERS }); }
  const quiz = cleanString(p.quiz).slice(0, 80);
  const q = parseInt(p.q, 10);
  if (!/^quiz-[a-z0-9-]+$/.test(quiz) || !(q >= 1 && q <= 20) || !env.OUTCOMES_DB) return new Response(null, { status: 204, headers: CORS_HEADERS });
  const ok = p.ok ? 1 : 0;
  await env.OUTCOMES_DB.prepare(
    `INSERT INTO quiz_stats (quiz, q, right_n, wrong_n) VALUES (?, ?, ?, ?)
     ON CONFLICT(quiz, q) DO UPDATE SET right_n = right_n + excluded.right_n, wrong_n = wrong_n + excluded.wrong_n`
  ).bind(quiz, q, ok, 1 - ok).run();
  return new Response(null, { status: 204, headers: CORS_HEADERS });
}

export async function handleQuizStats(request, env) {
  const quiz = cleanString(new URL(request.url).searchParams.get('quiz') || '').slice(0, 80);
  if (!/^quiz-[a-z0-9-]+$/.test(quiz)) return jsonResponse({ error: 'Unknown quiz' }, 400);
  const cache = caches.default;
  const key = new Request(`https://leads.homepowerrebate.com/quiz/stats?quiz=${quiz}`);
  const hit = await cache.match(key);
  if (hit) return hit;
  if (!env.OUTCOMES_DB) return jsonResponse({ error: 'Not configured' }, 500);
  const rows = await env.OUTCOMES_DB.prepare('SELECT q, right_n, wrong_n FROM quiz_stats WHERE quiz = ?').bind(quiz).all();
  const out = {};
  for (const r of rows.results || []) out[r.q] = [r.right_n, r.wrong_n];
  const res = new Response(JSON.stringify(out), {
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=300', ...CORS_HEADERS }
  });
  await cache.put(key, res.clone());
  return res;
}

export async function handleAlertCount(request, env) {
  const url = new URL(request.url);
  const list = cleanString(url.searchParams.get('list') || 'federal-hp');
  if (!ALERT_LISTS.has(list)) return jsonResponse({ error: 'Unknown list' }, 400);
  const cache = caches.default;
  const key = new Request(`https://leads.homepowerrebate.com/alert/count?list=${list}`);
  const hit = await cache.match(key);
  if (hit) return hit;
  if (!env.OUTCOMES_DB) return jsonResponse({ error: 'Not configured' }, 500);
  const row = await env.OUTCOMES_DB.prepare('SELECT COUNT(*) AS n FROM alerts WHERE list = ? AND unsubscribed = 0').bind(list).first();
  const res = new Response(JSON.stringify({ list, count: row?.n || 0 }), {
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=300', ...CORS_HEADERS }
  });
  await cache.put(key, res.clone());
  return res;
}

// POST /alert/seen — the box was at least half on screen (sent once per page view by the shared JS with sendBeacon).
// Stored as one counter per day, list and page (table alert_views, schema-alerts.sql): no IP, no cookie, no person.
// Read by scripts/federal_alert_report.py, which puts views next to signups for each page and source.
export async function handleAlertSeen(request, env) {
  let p;
  try { p = JSON.parse(await request.text()); } catch (e) { return new Response(null, { status: 204, headers: CORS_HEADERS }); }
  const list = cleanString(p.list || 'federal-hp');
  const page = cleanString(p.page).slice(0, 200);
  // Only real site paths (with an optional ?src= style query), so junk strings cannot fill the table.
  if (!ALERT_LISTS.has(list) || !/^\/[A-Za-z0-9\/_.~%-]*(\?[A-Za-z0-9_.~%&=+-]*)?$/.test(page) || !env.OUTCOMES_DB) return new Response(null, { status: 204, headers: CORS_HEADERS });
  const day = new Date().toISOString().slice(0, 10);
  await env.OUTCOMES_DB.prepare(
    `INSERT INTO alert_views (day, list, page, views) VALUES (?, ?, ?, 1)
     ON CONFLICT(day, list, page) DO UPDATE SET views = views + 1`
  ).bind(day, list, page).run();
  return new Response(null, { status: 204, headers: CORS_HEADERS });
}

// What each province pays today, from the same verified facts as add_federal_links.py (bc-*, on-0/1, ns-*, ab-*).
export const FED_ALERT_PROVINCE_NOW = {
  BC: 'BC Hydro pays up to $4,000 for a whole-home heat pump that replaces electric heat, and CleanBC has bigger rebates for income-qualified homes.',
  ON: 'Home Renovation Savings pays $1,250 per ton (up to $7,500) for homes heated by electricity, oil, propane or wood, and $500 per ton (up to $2,000) for gas homes.',
  NS: 'Efficiency Nova Scotia pays heat pump rebates by the ton right now, and HomeWarming does free upgrades for lower incomes.',
  AB: "Alberta has no province-wide heat pump rebate we could verify, so this federal one may matter most for you."
};

// Fun but factual. Every figure follows data/verified-facts/federal.json (federal-0 to federal-3), "as announced":
// Canada.ca campaign page re-read 2026-11-19 (federal-0, -1, -2, -6, -7): income table, eligible fuels, Nov 1, 2026 retroactivity, March 2034 close. Ottawa says rules can still change.
export async function sendFederalAlertConfirmation(a, env) {
  const site = 'https://homepowerrebate.com';
  const hub = HEAT_PUMP_PAGE_PROVINCES.has(a.province) ? `${site}/ca/${a.province.toLowerCase()}/heat-pump/` : `${site}/programs/national-heat-pump-rebate/`;
  const unsub = `https://leads.homepowerrebate.com/unsubscribe?alert=${encodeURIComponent(a.id)}`;
  const p = 'font-size:16px;line-height:1.6;margin:0 0 14px;';
  const h2 = 'font-family:Georgia,serif;font-size:20px;font-weight:500;color:#08363f;margin:26px 0 10px;';
  const li = 'font-size:16px;line-height:1.55;margin:0 0 8px;';
  const link = 'color:#08363f;font-weight:600;';
  const step = (n, text) => `<tr><td valign="top" style="padding:0 12px 10px 0;width:30px;"><div style="width:28px;height:28px;line-height:28px;border-radius:14px;background:#08363f;color:#faf7f2;text-align:center;font-weight:700;font-size:14px;">${n}</div></td><td valign="top" style="${li}padding-top:3px;">${text}</td></tr>`;
  const stat = (big, small) => `<td valign="top" width="50%" style="padding:14px;background:#ffffff;border:1px solid #e3dacb;border-radius:12px;"><div style="font-family:Georgia,serif;font-size:28px;color:#2d6a4f;font-weight:600;">${big}</div><div style="font-size:14px;line-height:1.45;color:#1a3d42;margin-top:4px;">${small}</div></td>`;
  const now = FED_ALERT_PROVINCE_NOW[a.province];
  const fedLine = FED_INCOME_LINES[a.province] || null; // the same income line the site's alert box shows (data/federal-income-lines.json)
  const nowBlock = now ? `
    <h2 style="${h2}">Meanwhile, money you can claim today</h2>
    <p style="${p}">${now} Ottawa says the federal rebate can be combined with provincial programs, so today's money isn't something you have to give up.</p>` : '';
  const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light only"></head>
<body bgcolor="#f5efe5" style="margin:0;padding:0;background:#f5efe5;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;">No more refreshing government websites. Here's what we know so far, and three smart things to do while you wait.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#f5efe5" style="background:#f5efe5;"><tr><td align="center" style="padding:20px 12px;">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif;color:#0a2a2e;">
  <tr><td bgcolor="#08363f" style="background:#08363f;padding:26px 24px;border-radius:14px 14px 0 0;">
    <div style="font-family:Georgia,serif;font-size:18px;color:#faf7f2;">Home<span style="color:#e88a2e;font-weight:700;">Power</span>Rebate</div>
    <div style="margin:18px 0 0;font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#e88a2e;">You're on the list</div>
    <h1 style="margin:6px 0 0;font-family:Georgia,serif;font-size:27px;font-weight:500;line-height:1.25;color:#faf7f2;">Go ahead, stop refreshing. We'll watch the door for you.</h1>
  </td></tr>
  <tr><td bgcolor="#faf7f2" style="background:#faf7f2;padding:24px;border:1px solid #d9d0c1;border-top:none;border-radius:0 0 14px 14px;">
    <p style="${p}">The day Ottawa opens applications for the new federal heat pump rebate, you'll get an email from us. Ottawa says that should be early 2027. Until then, here's the short version of everything we know.</p>

    <h2 style="${h2}">The rebate in 30 seconds</h2>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="8" style="margin:0 -8px;"><tr>
      ${stat('$10,000', fedLine ? `Up to this much if your household\'s after-tax income is at or below $${fedLine.one.toLocaleString('en-CA')} (1 person) or $${fedLine.four.toLocaleString('en-CA')} (4 people) in ${fedLine.name}` : 'Up to this much if your after-tax household income is at or below your province\'s line')}
      ${stat('$2,000', 'For other eligible homeowners, above the line')}
    </tr></table>
    <p style="${p}margin-top:10px;">It's a $2 billion program over eight years, aimed at up to 820,000 homes. Fun fact: Ottawa says homes moving off oil, propane or electric baseboard-style heat save over $1,400 a year on average. That's close to $120 a month back in your pocket.</p>

    <h2 style="${h2}">How it should work (as announced)</h2>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
      ${step(1, 'Buy and install a heat pump from the eligible product list, through an HVAC contractor. It should heat the whole home. No energy audit needed.')}
      ${step(2, 'When the portal opens in early 2027, apply online. For the $10,000 tier the Canada Revenue Agency checks your income with your Social Insurance Number.')}
      ${step(3, 'Upload your receipts within 6 months. They must show the make, model and AHRI number.')}
      ${step(4, 'Ottawa\'s October announcement said approval in 24 hours and payment within five days by direct deposit. The campaign page does not repeat those timings.')}
    </table>

    <h2 style="${h2}">One date to know: November 1</h2>
    <p style="${p}">Ottawa says its retroactivity period starts on <strong>November 1, 2026</strong>. If you meet the rules and install an eligible heat pump from that date, you can apply once the portal opens in early 2027. The program closes in March 2034.</p>

    <h2 style="${h2}">Who qualifies</h2>
    <p style="${p}">You must live in Canada and own the home. A rental property you own counts. Gas, oil, propane, electric, wood, diesel and coal homes can all apply. The $10,000 tier is for households at or below your province's after-tax income line, so check the table on our guide. Ottawa says the rules can still change, and it has said nothing about installs before November 1. If anything changes, you'll hear it from us.</p>

    <h2 style="${h2}">Three smart things to do while you wait</h2>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
      ${step('&#10003;', '<strong>Find out how old your furnace or boiler is.</strong> The date is usually on the sticker inside the panel door. Getting up there? Start planning now, not in a January cold snap.')}
      ${step('&#10003;', '<strong>Know your heating fuel.</strong> Gas, oil, propane or electric changes which rebates you can get today.')}
      ${step('&#10003;', `<strong>Don't wait out a broken furnace.</strong> If your heat is working, you can take your time. If it's failing, read <a href="${site}/blog/should-you-wait-federal-heat-pump-rebate/" style="${link}">should you wait?</a> first.`)}
    </table>
    ${nowBlock}
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:14px;"><tr><td bgcolor="#d4751c" style="background:#d4751c;border-radius:8px;text-align:center;">
      <a href="${hub}" style="display:block;padding:14px 20px;color:#ffffff;text-decoration:none;font-weight:700;font-size:16px;">See the heat pump rebates open now &rarr;</a></td></tr></table>

    <p style="${p}margin-top:24px;">Talk soon,<br><strong>Sam</strong><br><span style="color:#5a6b6e;font-size:14px;">Founder, HomePowerRebate. Got a question? Just hit reply. A real person reads every email.</span></p>
    <p style="font-size:13px;line-height:1.5;color:#5a6b6e;margin:20px 0 0;border-top:1px solid #e3dacb;padding-top:14px;">You asked for this alert on homepowerrebate.com, so we'll only email you about this rebate. We're independent and not part of the Government of Canada, and Ottawa has <a href="https://www.canada.ca/en/environment-climate-change/campaigns/one-million-home-energy-retrofits.html" style="color:#5a6b6e;">its own sign-up</a> too. We also post rebate news on <a href="https://www.youtube.com/@HomePowerRebate" style="color:#5a6b6e;">YouTube</a> and <a href="https://www.linkedin.com/company/homepowerrebate/" style="color:#5a6b6e;">LinkedIn</a>. <a href="${unsub}" style="color:#5a6b6e;">Unsubscribe</a></p>
  </td></tr>
</table></td></tr></table></body></html>`;

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <hello@homepowerrebate.com>',
    to: a.email,
    subject: "You're on the list! Here's what we know about the heat pump rebate",
    html
  });
}


// One short confirmation for a program alert (heating bill help, HARP). Says what the person signed up for and nothing else; the unsubscribe link
// works for this row only. Announcements are sent by hand when a program opens, closes or changes (see CLAUDE.md, "Program alerts").
export async function sendProgramAlertConfirmation(a, prog, env) {
  const site = 'https://homepowerrebate.com';
  const name = prog.name;
  const page = site + prog.page;
  const unsub = `https://leads.homepowerrebate.com/unsubscribe?alert=${a.id}`;
  const html = `<!doctype html><html><body style="margin:0;background:#faf7f2;font-family:-apple-system,Segoe UI,Roboto,sans-serif;color:#0a2a2e;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px;"><table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:12px;">
  <tr><td style="padding:28px 28px 8px;"><h1 style="font-size:22px;line-height:1.25;margin:0 0 12px;color:#08363f;">You're on the list</h1>
    <p style="font-size:16px;line-height:1.6;margin:0 0 14px;">We'll email you once when <strong>${escapeHtml(name)}</strong> opens, closes or changes. That's the only thing we'll write to you about for this alert.</p>
    <p style="font-size:16px;line-height:1.6;margin:0 0 14px;">Until then, the current dates, amounts and how to apply are on <a href="${page}" style="color:#a4540a;">our ${escapeHtml(name)} page</a>. Every figure there links to the official page.</p>
    <p style="font-size:16px;line-height:1.6;margin:0 0 6px;">Talk soon,<br><strong>Sam</strong><br><span style="color:#5a6b6e;font-size:14px;">Founder, HomePowerRebate</span></p></td></tr>
  <tr><td style="padding:12px 28px 24px;"><p style="font-size:13px;line-height:1.5;color:#5a6b6e;margin:0;border-top:1px solid #e3dacb;padding-top:14px;">You asked for this alert on homepowerrebate.com. We're an independent site, not the government or the program. <a href="${unsub}" style="color:#5a6b6e;">Unsubscribe</a>.</p></td></tr>
</table></td></tr></table></body></html>`;
  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <hello@homepowerrebate.com>',
    to: a.email,
    subject: `You're on the list: ${name}`,
    html
  });
}

export async function handleUnsubscribe(request, env) {
  const params = new URL(request.url).searchParams;
  const alertId = params.get('alert');
  if (alertId) {
    let listId = 'federal-hp';
    if (env.OUTCOMES_DB) {
      const row = await env.OUTCOMES_DB.prepare('SELECT list FROM alerts WHERE id = ?').bind(alertId).first();
      if (row?.list) listId = row.list;
      await env.OUTCOMES_DB.prepare('UPDATE alerts SET unsubscribed = 1 WHERE id = ?').bind(alertId).run();
    }
    const prog = ALERT_PROGRAMS.programs[listId];
    if (prog) {
      return htmlResponse(`<h1 style="font-size:22px;">You're unsubscribed</h1>
       <p>We won't email you about ${escapeHtml(prog.name)}. You can still check <a href="https://homepowerrebate.com${prog.page}">the current details</a> any time.</p>`, 200);
    }
    return htmlResponse(`<h1 style="font-size:22px;">You're unsubscribed</h1>
       <p>We won't email you about the federal heat pump rebate. You can still check <a href="https://homepowerrebate.com/programs/national-heat-pump-rebate/">what's confirmed so far</a> any time.</p>`, 200);
  }
  const id = params.get('id');
  if (id && env.OUTCOMES_DB) {
    const row = await env.OUTCOMES_DB.prepare('SELECT email FROM subscribers WHERE id = ?').bind(id).first();
    await env.OUTCOMES_DB.prepare('UPDATE subscribers SET unsubscribed = 1, next_send_at = NULL WHERE id = ?').bind(id).run();
    if (row?.email && env.RESEND_API_KEY) {
      // Keep the Resend audience in step so nothing sent from there reaches them either.
      await fetch(`https://api.resend.com/audiences/${RESEND_AUDIENCE_ID}/contacts/${encodeURIComponent(row.email)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${env.RESEND_API_KEY}` },
        body: JSON.stringify({ unsubscribed: true })
      }).catch(() => {});
    }
  }
  return new Response(
    `<!doctype html><html><head><title>Unsubscribed</title><meta name="viewport" content="width=device-width, initial-scale=1"></head>
     <body style="font-family:-apple-system,sans-serif;max-width:480px;margin:80px auto;text-align:center;color:#08363f;padding:0 20px;">
       <h1 style="font-size:22px;">You're unsubscribed</h1>
       <p>You won't get any more emails from us. If that was a mistake, just sign up again on <a href="https://homepowerrebate.com">homepowerrebate.com</a>.</p>
     </body></html>`,
    { status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8', ...CORS_HEADERS } }
  );
}
