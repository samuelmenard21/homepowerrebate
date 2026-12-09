import { INSTALLER_ROUTING, REGION_LIST, US_STATE_CODES } from './config.js';
import { trackLeadForFollowup } from './followup.js';
import { applyCityRebateFallback } from './homeowner-email.js';
import { sendInstallerEmail, sendLeadConfirmation, sendOpsEmail, sendOpsWaitlistAlert, sendWaitlistConfirmation } from './installer-email.js';
import { startResultsDrip } from './newsletter.js';
import { cleanString, escapeHtml, formatUpgrades, jsonResponse, logToSheet, resendEmail } from './util.js';

// ===========================================================================
// ROUTE — /admin/send (operator only): one personal note from hello@.
// Needs the ADMIN_SEND_TOKEN secret as a Bearer token. Body: { to, subject, text }.
// ===========================================================================
export async function handleAdminSend(request, env) {
  if (request.method !== 'POST') return jsonResponse({ error: 'POST only' }, 405);
  const auth = request.headers.get('Authorization') || '';
  if (!env.ADMIN_SEND_TOKEN || auth !== `Bearer ${env.ADMIN_SEND_TOKEN}`) {
    return jsonResponse({ error: 'Unauthorized' }, 401);
  }
  let p;
  try { p = await request.json(); } catch (e) { return jsonResponse({ error: 'Invalid JSON' }, 400); }
  const to = String(p.to || '').trim();
  const subject = String(p.subject || '').trim();
  const text = String(p.text || '').trim();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(to) || !subject || !text) {
    return jsonResponse({ error: 'Need to, subject and text' }, 400);
  }
  // Optional threading: pass the Message-ID of the email being answered
  // (e.g. "<abc@mail.gmail.com>") as in_reply_to, and optionally the full
  // references chain. Both must be a single bare Message-ID.
  const msgId = /^<[^<>\s]+>$/;
  const inReplyTo = String(p.in_reply_to || '').trim();
  const references = String(p.references || '').trim();
  if ((inReplyTo && !msgId.test(inReplyTo)) || (references && !references.split(/\s+/).every(r => msgId.test(r)))) {
    return jsonResponse({ error: 'in_reply_to and references must be Message-IDs like <id@host>' }, 400);
  }
  const headers = inReplyTo
    ? { 'In-Reply-To': inReplyTo, 'References': references || inReplyTo }
    : undefined;

  const paras = text.split(/\n\s*\n/).map(par => `<p style="margin:0 0 14px;">${escapeHtml(par).replace(/\n/g, '<br>')}</p>`).join('');
  const html = `<div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;font-size:15px;line-height:1.6;color:#0a2a2e;">${paras}</div>`;
  await resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <hello@homepowerrebate.com>',
    to,
    subject,
    html,
    reply_to: 'hello@homepowerrebate.com',
    headers
  });
  return jsonResponse({ success: true }, 200);
}

// ===========================================================================
// ROUTE 1 — /submit (full lead from a city page)
// ===========================================================================
// Unchanged from v1. One trusted installer per city; the lead is fanned out
// to their inbox, the ops inbox, and the master Google Sheet.

export async function handleLeadSubmit(request, env) {
  let payload;
  try {
    payload = await request.json();
  } catch (e) {
    return jsonResponse({ error: 'Invalid JSON' }, 400);
  }

  // ---- Validation ----
  const required = ['firstname', 'lastname', 'email', 'phone', 'city'];
  const missing = required.filter(f => !payload[f]);
  if (missing.length) {
    return jsonResponse({ error: `Missing fields: ${missing.join(', ')}` }, 400);
  }

  // Honeypot check
  if (payload.website) {
    return jsonResponse({ success: true }, 200);
  }

  // Email format
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email)) {
    return jsonResponse({ error: 'Invalid email' }, 400);
  }

  // Postal code format — Canadian FSA pattern for CA provinces, US ZIP for
  // US states now served by the site.
  const isUsState = US_STATE_CODES.has(cleanString(payload.province || '').toUpperCase());
  // We ask only for province/state and city now; a postal code from an older cached page is checked only if sent.
  const postalValid = !payload.postal || (isUsState
    ? /^\d{5}(-\d{4})?$/.test(payload.postal)
    : /^[A-Za-z][0-9][A-Za-z][ -]?[0-9][A-Za-z][0-9]$/.test(payload.postal));
  if (!postalValid) {
    return jsonResponse({ error: 'Invalid postal code' }, 400);
  }

  // ---- Look up installer (service-aware) ----
  // payload.service is set by each page's hidden form field: 'solar-battery'
  // (default, for backward compatibility with existing city pages that don't
  // send it yet) or 'heat-pump'. If no installer is configured yet for this
  // city+service combo, we don't reject the lead — we still capture it and
  // notify ops, so nothing is lost while you're signing installer partners.
  const city = String(payload.city || '').toLowerCase().trim();
  const service = String(payload.service || 'solar-battery').toLowerCase().trim();

  const serviceTable = INSTALLER_ROUTING[service];
  if (!serviceTable) {
    return jsonResponse({ error: `Unknown service: ${service}` }, 400);
  }

  const installer = serviceTable[city];
  // A routing-table entry with a placeholder .example.com email isn't a real,
  // signed partner — treat it the same as "no installer configured" so a
  // lead never gets fanned out to an address that can't receive mail. Only
  // send to an installer once its email is a real domain.
  const hasInstaller = !!installer && !/example\.com$/i.test(installer.email || '');

  const leadId = crypto.randomUUID();
  const timestamp = new Date().toISOString();

  // ---- Build lead record ----
  const lead = {
    record_type: 'lead',
    lead_id: leadId,
    timestamp,
    city,
    province: cleanString(payload.province || 'BC').toUpperCase(),
    service,
    installer_assigned: hasInstaller ? installer.name : 'UNASSIGNED — needs manual follow-up',
    installer_email: hasInstaller ? installer.email : '',
    firstname: cleanString(payload.firstname),
    lastname: cleanString(payload.lastname),
    email: cleanString(payload.email),
    phone: cleanString(payload.phone),
    postal: cleanString(payload.postal || ''),
    // The retrofit-assessment checklist sends flat fields, not a calc_result
    // object — that mismatch previously meant every field below silently
    // fell back to 'unknown' no matter what the homeowner selected.
    utility: cleanString(payload.utility || 'not specified'),
    current_heat: cleanString(payload.current_heating || 'not specified'),
    water_heating: cleanString(payload.water_heating || 'not specified'),
    year_built: cleanString(payload.year_built || 'not specified'),
    income_tier: cleanString(payload.income_tier || 'not specified'),
    // The single most important field: what the homeowner actually wants.
    // Previously captured by the frontend and then silently dropped.
    upgrades: formatUpgrades(payload.upgrades),
    notes: cleanString(payload.notes || ''),
    estimated_value: cleanString(payload.estimated_rebates || ''),
    total_cost: cleanString(payload.total_cost || 'not specified'),
    net_cost: cleanString(payload.net_cost || 'not specified'),
    ten_year_savings: cleanString(payload.ten_year_savings || 'not specified'),
    page_url: cleanString(payload.page_url || payload.page || ''),
    referrer: cleanString(payload.referrer || 'direct'),
    status: 'new'
  };

  // If the triggering form never collected a calculated rebate estimate
  // (or a stale client sent the literal string 'unknown'), fall back to the
  // city's real published heat-pump rebate range instead of showing a
  // placeholder to the homeowner, the installer, or ops.
  applyCityRebateFallback(lead, payload.province || 'BC', city);

  // ---- Fan out to email, sheet, and ops inbox in parallel ----
  // If there's no installer configured yet, skip sendInstallerEmail entirely
  // (there's no inbox to send to) — ops still gets notified so a human picks
  // it up, and the lead is still logged to the sheet.
  const tasks = [
    sendLeadConfirmation(lead, hasInstaller ? installer : null, env),
    sendOpsEmail(lead, env),
    logToSheet(lead, env),
    startResultsDrip({
      email: lead.email, city: lead.city, province: lead.province,
      heating: lead.current_heat, income: lead.income_tier,
      estimate: lead.estimated_value, source: 'retrofit-assessment'
    }, env)
  ];
  if (hasInstaller) {
    tasks.unshift(sendInstallerEmail(lead, installer, env));
    tasks.push(trackLeadForFollowup(lead, installer, env));
  }

  const results = await Promise.allSettled(tasks);
  const taskNames = hasInstaller
    ? ['installer', 'confirmation', 'ops', 'sheet', 'drip', 'followup-tracking']
    : ['confirmation', 'ops', 'sheet', 'drip'];

  const failures = results
    .map((r, i) => ({ r, name: taskNames[i] }))
    .filter(x => x.r.status === 'rejected');

  if (failures.length) {
    console.error('Lead routing partial failure:', failures.map(f => `${f.name}: ${f.r.reason}`));
  }

  return jsonResponse({
    success: true,
    lead_id: leadId,
    installer_name: hasInstaller ? installer.name : null,
    installer_phone: hasInstaller ? installer.phone : null
  }, 200);
}

// ===========================================================================
// ROUTE 2 — /waitlist (out-of-area signup from /ca/bc and homepage)
// ===========================================================================
// Lighter capture: email + city_name (free text) + optional postal.
// No installer routing (by definition — we don't have one yet for this area).
// Sends a confirmation email so the homeowner has something tangible,
// notifies ops, and logs to the same Google Sheet (different tab via record_type).

export async function handleWaitlistSubmit(request, env) {
  let payload;
  try {
    payload = await request.json();
  } catch (e) {
    return jsonResponse({ error: 'Invalid JSON' }, 400);
  }

  // Honeypot
  if (payload.website) {
    return jsonResponse({ success: true }, 200);
  }

  // ---- Required: email + city_name. Postal is optional. ----
  const requiredW = ['email', 'city_name'];
  const missingW = requiredW.filter(f => !payload[f]);
  if (missingW.length) {
    return jsonResponse({ error: `Missing fields: ${missingW.join(', ')}` }, 400);
  }

  // Email format
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email)) {
    return jsonResponse({ error: 'Invalid email' }, 400);
  }

  // Optional postal — validate only if provided
  if (payload.postal && !/^[A-Za-z][0-9][A-Za-z][ -]?[0-9][A-Za-z][0-9]$/.test(payload.postal)) {
    return jsonResponse({ error: 'Invalid postal code' }, 400);
  }

  // Soft length cap on city_name (max 80 chars, matches the form's maxlength)
  const cityName = cleanString(payload.city_name);
  if (cityName.length < 2) {
    return jsonResponse({ error: 'Please enter a valid city name' }, 400);
  }

  const waitlistId = crypto.randomUUID();
  const timestamp = new Date().toISOString();

  // ---- Build waitlist record ----
  const waitlist = {
    record_type: 'waitlist',
    waitlist_id: waitlistId,
    timestamp,
    list: cleanString(payload.list || 'general'),  // 'bc-waitlist' | 'homepage-waitlist' | 'general'
    city_name: cityName,
    postal: cleanString(payload.postal || ''),
    email: cleanString(payload.email),
    page_url: cleanString(payload.page_url || ''),
    referrer: cleanString(payload.referrer || 'direct'),
    status: 'new'
  };

  // ---- Fan out: confirmation to homeowner, ops alert, sheet log ----
  const results = await Promise.allSettled([
    sendWaitlistConfirmation(waitlist, env),
    sendOpsWaitlistAlert(waitlist, env),
    logToSheet(waitlist, env)
  ]);

  const failures = results
    .map((r, i) => ({ r, name: ['confirmation', 'ops', 'sheet'][i] }))
    .filter(x => x.r.status === 'rejected');

  if (failures.length) {
    console.error('Waitlist routing partial failure:', failures.map(f => `${f.name}: ${f.r.reason}`));
  }

  return jsonResponse({
    success: true,
    waitlist_id: waitlistId
  }, 200);
}

// ===========================================================================
// ROUTE — /contact (site-wide "Send us a message" form, no public inbox)
// ===========================================================================
// Replaces a plain mailto: link (which Cloudflare's Email Address
// Obfuscation was rewriting into a non-crawlable /cdn-cgi/l/email-protection
// href, and which had no real monitored inbox behind it). Sends straight to
// OPS_EMAIL via Resend; no email address is ever printed on the page.
export async function handleContactSubmit(request, env) {
  let payload;
  try {
    payload = await request.json();
  } catch (e) {
    return jsonResponse({ error: 'Invalid JSON' }, 400);
  }

  // Honeypot
  if (payload.website) {
    return jsonResponse({ success: true }, 200);
  }

  if (!payload.email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email)) {
    return jsonResponse({ error: 'Invalid email' }, 400);
  }
  const message = cleanString(payload.message || '');
  if (message.length < 5) {
    return jsonResponse({ error: 'Please enter a message' }, 400);
  }

  const contact = {
    record_type: 'contact',
    timestamp: new Date().toISOString(),
    name: cleanString(payload.name || ''),
    email: cleanString(payload.email),
    message,
    page_url: cleanString(payload.page_url || ''),
    status: 'new'
  };

  const results = await Promise.allSettled([
    sendOpsContactAlert(contact, env),
    logToSheet(contact, env)
  ]);
  const failures = results
    .map((r, i) => ({ r, name: ['ops', 'sheet'][i] }))
    .filter(x => x.r.status === 'rejected');
  if (failures.length) {
    console.error('Contact form routing partial failure:', failures.map(f => `${f.name}: ${f.r.reason}`));
  }
  if (results[0].status === 'rejected') {
    // The ops alert is the whole point of this route — if it failed, the
    // sender needs to know their message didn't actually get through.
    return jsonResponse({ error: 'Could not send your message. Please try again shortly.' }, 502);
  }

  return jsonResponse({ success: true }, 200);
}

// ===========================================================================
// ROUTE — /installer-survey (2026 installer survey, /installers/survey/)
// ===========================================================================
// Stores answers in OUTCOMES_DB.installer_survey (schema-installer-survey.sql),
// logs to the Sheet (record_type 'installer_survey') and alerts ops.
export const SURVEY_REGIONS = [...REGION_LIST.map(r => r.code), 'other'];
export const SURVEY_FIELDS = ['name', 'company_site', 'price_hp_ducted', 'price_hp_minisplit', 'price_solar_watt', 'price_battery',
  'price_attic', 'price_trend', 'tariff_impact', 'tariff_switch', 'lead_time', 'rebate_share', 'rebate_other', 'rebate_pain', 'blocker', 'wish', 'page_url'];
export const SURVEY_LISTS = ['services', 'rebates', 'also_ask', 'tariff_items'];

export async function handleInstallerSurvey(request, env) {
  let p;
  try { p = await request.json(); } catch (e) { return jsonResponse({ error: 'Invalid JSON' }, 400); }
  if (p.website) return jsonResponse({ success: true }, 200); // honeypot

  const company = cleanString(p.company || '').slice(0, 200);
  const email = cleanString(p.email || '').slice(0, 200);
  const region = String(p.region || '').toLowerCase();
  if (!company) return jsonResponse({ error: 'Please enter your company name' }, 400);
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return jsonResponse({ error: 'Invalid email' }, 400);
  if (!SURVEY_REGIONS.includes(region)) return jsonResponse({ error: 'Please choose where you work' }, 400);

  const answers = {};
  for (const k of SURVEY_FIELDS) if (p[k]) answers[k] = cleanString(String(p[k])).slice(0, 600);
  for (const k of SURVEY_LISTS) if (Array.isArray(p[k])) answers[k] = p[k].slice(0, 15).map(v => cleanString(String(v)).slice(0, 120));

  const record = {
    record_type: 'installer_survey',
    timestamp: new Date().toISOString(),
    company, email, region,
    city: cleanString(p.city || '').slice(0, 120),
    services: (answers.services || []).join(', '),
    quote_ok: p.quote_ok === 'yes' ? 1 : 0,
    mark_ok: p.mark_ok === 'yes' ? 1 : 0,
    answers
  };

  let stored = false;
  if (env.OUTCOMES_DB) {
    try {
      await env.OUTCOMES_DB.prepare(
        'INSERT INTO installer_survey (created_at, company, email, region, city, services, quote_ok, mark_ok, answers) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'
      ).bind(record.timestamp, company, email, region, record.city, record.services, record.quote_ok, record.mark_ok,
             JSON.stringify(answers)).run();
      stored = true;
    } catch (e) {
      console.error('installer_survey insert failed:', e);
    }
  }

  const results = await Promise.allSettled([
    logToSheet({ ...record, answers: JSON.stringify(answers) }, env),
    env.OPS_EMAIL ? resendEmail(env.RESEND_API_KEY, {
      from: 'HomePowerRebate <ops@homepowerrebate.com>',
      to: env.OPS_EMAIL,
      reply_to: email,
      subject: `[Survey] ${escapeHtml(company)} (${region.toUpperCase()})`,
      html: `<p>New installer survey answer.</p><ul><li><strong>Company:</strong> ${escapeHtml(company)}</li>
        <li><strong>Email:</strong> ${escapeHtml(email)}</li><li><strong>Region / city:</strong> ${escapeHtml(region)} / ${escapeHtml(record.city)}</li>
        <li><strong>Quote OK:</strong> ${record.quote_ok ? 'yes' : 'no'} · <strong>Contributor mark:</strong> ${record.mark_ok ? 'yes' : 'no'}</li></ul>
        <pre style="white-space:pre-wrap">${escapeHtml(JSON.stringify(answers, null, 1))}</pre>`
    }) : Promise.resolve()
  ]);
  if (!stored && results.every(r => r.status === 'rejected')) {
    return jsonResponse({ error: 'Could not save your answers. Please try again shortly.' }, 502);
  }
  return jsonResponse({ success: true }, 200);
}

export async function sendOpsContactAlert(contact, env) {
  if (!env.OPS_EMAIL) return Promise.resolve();
  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <ops@homepowerrebate.com>',
    to: env.OPS_EMAIL,
    reply_to: contact.email,
    subject: `[Contact] Message from ${escapeHtml(contact.name || contact.email)}`,
    html: `
      <p>New message from the /contact/ page.</p>
      <ul>
        <li><strong>Name:</strong> ${escapeHtml(contact.name || '(not provided)')}</li>
        <li><strong>Email:</strong> ${escapeHtml(contact.email)}</li>
        <li><strong>Page:</strong> ${escapeHtml(contact.page_url || '(unknown)')}</li>
      </ul>
      <p><strong>Message:</strong></p>
      <p>${escapeHtml(contact.message).replace(/\n/g, '<br>')}</p>`
  });
}
