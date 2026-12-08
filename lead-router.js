/**
 * HomePowerRebate Lead Router (v2 — adds /waitlist endpoint)
 *
 * Routes:
 *   POST /submit    — Full lead from a city page; routes to one matched installer.
 *   POST /waitlist  — Out-of-area waitlist signup from /ca/bc or /;
 *                     captures city + email (+ optional postal),
 *                     sends a confirmation, logs to sheet.
 *
 * Deploy: wrangler deploy
 * Endpoint: https://leads.homepowerrebate.com
 *
 * Required environment variables (set with `wrangler secret put`):
 *   RESEND_API_KEY      - for sending emails (resend.com free tier: 100/day)
 *   GSHEET_WEBHOOK_URL  - Google Apps Script webhook for logging leads/waitlist.
 *                         Both routes POST here; the Apps Script reads the
 *                         `record_type` field ("lead" | "waitlist") to route to
 *                         the right tab.
 *   OPS_EMAIL           - your operations inbox (lead audit copies + waitlist alerts)
 *
 * Required wrangler.toml config:
 *   [vars]
 *   ENVIRONMENT = "production"
 */

// Generated from scripts/all-rebates-consolidated.csv — every homeowner
// city page and installer-directory city (installers/index.html's *_CITIES
// arrays) needs a matching row here, or homeowner emails for that city fall
// back to "not specified" instead of real rebate figures. When a new
// city/state/province goes live, add a CSV row, regenerate this JSON, and
// add a PROVINCE_CONTEXT entry below for any new region.
import CITY_REBATE_LOOKUP from './city-rebate-lookup.json';
import REGION_DATA from './data/regions.json';
import ALERT_PROGRAMS from './data/alert-programs.json';
import NEWSLETTER_WELCOME from './data/newsletter/welcome.json';
import { renderWelcome, renderDigest, renderWeeklySummary, parseIssuePage } from './lib/newsletter-email.js';
import FED_INCOME_LINES from './data/federal-income-lines.json';
import { verifyResendWebhook, isAlertConfirmation, readEvent } from './lib/resend-webhook.js';
import { quoteService, serviceInfo, cityAmountFor } from './lib/quote-service.js';

// Region lists come from data/regions.json (the site's one list of regions), so a new region works here without editing this file.
const REGION_LIST = REGION_DATA.regions;
const CA_PROVINCES = new Set(REGION_LIST.filter(r => r.country === 'ca').map(r => r.abbr));
const US_STATE_CODES = new Set(REGION_LIST.filter(r => r.country === 'us').map(r => r.abbr));
// Every installer email we list (written by scripts/build_installer_rankings.py).
// /estimate-lead only emails a homeowner-selected installer whose address is on
// this list, so the route can't be used to send mail to arbitrary addresses.
import ALLOWED_INSTALLER_EMAILS from './installers/allowed-installer-emails.json';
const ALLOWED_INSTALLER_SET = new Set(ALLOWED_INSTALLER_EMAILS.map(e => String(e).toLowerCase()));

// ===========================================================================
// INSTALLER ROUTING TABLE
// ---------------------------------------------------------------------------
// One preferred installer per city. Update emails here when partnerships
// change. The 'cc' field is optional — if your installer has multiple inboxes
// (e.g. owner + ops), add them as a comma-separated string.
// ===========================================================================

// ===========================================================================
// INSTALLER ROUTING TABLE
// ---------------------------------------------------------------------------
// Nested by service, then by city. Each service ('solar-battery', 'heat-pump')
// has its own installer per city — they're different trades and usually
// different companies. Update emails here when partnerships change. The
// 'cc' field is optional — if your installer has multiple inboxes (e.g.
// owner + ops), add them as a comma-separated string.
//
// If a city has no installer yet for a given service, leave the entry out
// entirely — handleLeadSubmit() will fall back to routing that lead to
// OPS_EMAIL only, so you never lose a lead even before you've signed a
// partner for that trade.
// ===========================================================================

const INSTALLER_ROUTING = {
  'solar-battery': {
    kelowna: {
      name: 'Kelowna Solar Partners',
      email: 'leads@kelowna-installer.example.com',
      cc: '',
      phone: '(250) 555-0100',
      region: 'Central Okanagan'
    },
    kamloops: {
      name: 'Thompson Energy Co.',
      email: 'leads@kamloops-installer.example.com',
      cc: '',
      phone: '(250) 555-0300',
      region: 'Thompson Region'
    },
    victoria: {
      name: 'Island Solar Group',
      email: 'leads@victoria-installer.example.com',
      cc: '',
      phone: '(250) 555-0200',
      region: 'Vancouver Island South'
    },
    nanaimo: {
      name: 'Mid-Island Power',
      email: 'leads@nanaimo-installer.example.com',
      cc: '',
      phone: '(250) 555-0400',
      region: 'Central Vancouver Island'
    },
    vancouver: {
      name: 'Metro Solar Pros',
      email: 'leads@vancouver-installer.example.com',
      cc: '',
      phone: '(604) 555-0100',
      region: 'Metro Vancouver'
    },
    surrey: {
      name: 'Surrey Solar Partners',
      email: 'leads@surrey-installer.example.com',
      cc: '',
      phone: '(604) 555-0500',
      region: 'Metro Vancouver South'
    },
    abbotsford: {
      name: 'Fraser Valley Solar Co.',
      email: 'leads@abbotsford-installer.example.com',
      cc: '',
      phone: '(604) 555-0600',
      region: 'Fraser Valley'
    },
    chilliwack: {
      name: 'Fraser Valley Solar Co.',
      email: 'leads@chilliwack-installer.example.com',
      cc: '',
      phone: '(604) 555-0700',
      region: 'Fraser Valley East'
    },
    vernon: {
      name: 'North Okanagan Solar',
      email: 'leads@vernon-installer.example.com',
      cc: '',
      phone: '(250) 555-0800',
      region: 'North Okanagan'
    },
    'prince-george': {
      name: 'Northern BC Solar',
      email: 'leads@pg-installer.example.com',
      cc: '',
      phone: '(250) 555-0900',
      region: 'Northern BC'
    },
    squamish: {
      name: 'Sea-to-Sky Solar',
      email: 'leads@squamish-installer.example.com',
      cc: '',
      phone: '(604) 555-1000',
      region: 'Sea-to-Sky'
    }
  },

  'heat-pump': {
    // TODO: replace placeholder emails once you've signed HVAC installer
    // partners per city. Until then, leads still route safely to OPS_EMAIL
    // via the fallback in handleLeadSubmit() — you just won't auto-notify
    // an installer for that city yet.
    kelowna: {
      name: 'TBD — Kelowna HVAC Partner',
      email: 'leads@kelowna-hvac.example.com',
      cc: '',
      phone: '(250) 555-0100',
      region: 'Central Okanagan'
    }
    // Add kamloops, victoria, nanaimo, vancouver, surrey, abbotsford,
    // chilliwack, vernon, prince-george, squamish here as you sign each one.
  }
};

// ===========================================================================
// CORS headers
// ===========================================================================

const CORS_HEADERS = {
  'Access-Control-Allow-Origin': 'https://homepowerrebate.com',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type',
  'Access-Control-Max-Age': '86400'
};

// Outcomes comparison feature: valid categories (matches the site's 8-category
// standard) and the minimum sample size before a city/province average is
// shown, so a handful of self-reports (or one bad-faith submission) can't
// skew a displayed stat. Below the threshold, callers fall back to the next
// wider tier (city -> province -> national).
const OUTCOME_CATEGORIES = [
  'heat-pump', 'solar', 'battery', 'insulation',
  'water-heater', 'windows', 'ev-charger', 'thermostat'
];
const MIN_SAMPLE = 5;

// Open submissions (no booking/lead required — anyone who did the work can
// share it, same as a salary-sharing site) means plausibility bounds are the
// main defense against joke/bot entries skewing an average. Ranges are
// deliberately wide (installed cost before rebates, CAD/USD both live here).
const PLAUSIBLE_COST_RANGE = {
  'heat-pump': [2000, 35000],
  'solar': [3000, 60000],
  'battery': [3000, 40000],
  'insulation': [500, 25000],
  'water-heater': [500, 15000],
  'windows': [1000, 40000],
  'ev-charger': [300, 8000],
  'thermostat': [50, 1500]
};
const MAX_SUBMISSIONS_PER_EMAIL_PER_DAY = 3;

// For local testing, uncomment:
// CORS_HEADERS['Access-Control-Allow-Origin'] = '*';

// Resend audience for the newsletter / list-building (not secret — the API key is).
const RESEND_AUDIENCE_ID = 'c8b63b68-01ad-4727-a62e-2484dbe25ae9';

// ===========================================================================
// MAIN HANDLER — path-based router
// ===========================================================================

export default {
  async fetch(request, env, ctx) {
    return handleFetch(request, env, ctx);
  },
  async scheduled(event, env, ctx) {
    ctx.waitUntil(runDripQueue(env));
    ctx.waitUntil(runLeadFollowupQueue(env));
    ctx.waitUntil(runMonthlyNewsletter(env));
    ctx.waitUntil(runWeeklySummary(env));
    ctx.waitUntil(cleanRateLimits(env));
  }
};

// POST routes that only bump an anonymous counter (one per page view or quiz answer), so they get a looser limit.
const PING_ROUTES = new Set(['/alert/seen', '/quiz/stat']);

// Exact per-visitor and per-recipient caps on form routes (table rate_limits, schema-ratelimit.sql).
// ipPerMinute/ipPerDay: one visitor. emailPerDay: form posts naming the same email address, from anyone,
// so nobody can make us send one person a pile of confirmation emails.
const STRICT_LIMITS = { ipPerMinute: 8, ipPerDay: 60, emailPerDay: 6 };

// Counts one hit for `key` and says whether it is still within `limit`. The key is stored only as a hash, so the
// table never holds an IP or email address, and rows are deleted after they expire (cleanRateLimits, daily cron).
// If the table is missing or the database errors, the request is allowed: a broken counter must never lose a lead.
async function strictLimitOk(env, key, limit, ttlSeconds) {
  try {
    const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(key));
    const k = [...new Uint8Array(digest)].slice(0, 16).map(b => b.toString(16).padStart(2, '0')).join('');
    const row = await env.OUTCOMES_DB.prepare(
      `INSERT INTO rate_limits (k, n, expires) VALUES (?, 1, ?)
       ON CONFLICT(k) DO UPDATE SET n = n + 1 RETURNING n`
    ).bind(k, Math.floor(Date.now() / 1000) + ttlSeconds).first();
    return (row?.n || 0) <= limit;
  } catch (e) {
    console.error('Strict rate limit failed (request allowed):', e?.message || e);
    return true;
  }
}

async function cleanRateLimits(env) {
  if (!env.OUTCOMES_DB) return;
  try {
    await env.OUTCOMES_DB.prepare('DELETE FROM rate_limits WHERE expires < ?').bind(Math.floor(Date.now() / 1000)).run();
  } catch (e) { console.error('rate_limits cleanup failed:', e?.message || e); }
}

async function handleFetch(request, env, ctx) {
    // CORS preflight (applies to every route)
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    const url = new URL(request.url);
    const path = url.pathname.replace(/\/$/, ''); // strip trailing slash

    // GET routes (read-only, no lead capture) — everything else stays POST-only.
    if (path === '/outcomes/compare') {
      return request.method === 'GET'
        ? handleOutcomeCompare(request, env)
        : jsonResponse({ error: 'Method not allowed' }, 405);
    }
    if (path === '/unsubscribe') {
      // GET is the link in the email; POST is the mail app's one-click unsubscribe button (List-Unsubscribe-Post).
      return request.method === 'GET' || request.method === 'POST'
        ? handleUnsubscribe(request, env)
        : jsonResponse({ error: 'Method not allowed' }, 405);
    }
    if (path === '/alert/count') {
      return request.method === 'GET'
        ? handleAlertCount(request, env)
        : jsonResponse({ error: 'Method not allowed' }, 405);
    }
    if (path === '/quiz/stats') {
      return request.method === 'GET'
        ? handleQuizStats(request, env)
        : jsonResponse({ error: 'Method not allowed' }, 405);
    }
    if (path === '/lead-followup') {
      return request.method === 'GET'
        ? handleLeadFollowupResponse(request, env)
        : jsonResponse({ error: 'Method not allowed' }, 405);
    }
    // Resend tells us a launch-alert confirmation bounced. Signed by Resend, so it skips the visitor rate limits below
    // (it comes from Resend's servers, not a visitor) and checks the signature itself.
    if (path === '/webhooks/resend') return handleResendWebhook(request, env);

    if (request.method !== 'POST') {
      return jsonResponse({ error: 'Method not allowed' }, 405);
    }

    // Per-visitor limits (added 2026-11-13 after the security review). The forms had only a honeypot, so a script
    // could make us email thousands of strangers or flood a listed installer with fake referrals.
    // FORM_LIMITER: routes that send email or write a lead. PING_LIMITER: the anonymous counters.
    // Bindings are in wrangler.toml ([[ratelimits]]); if one is missing the route still works (no limit).
    const limiter = PING_ROUTES.has(path) ? env.PING_LIMITER : env.FORM_LIMITER;
    if (limiter) {
      const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
      try {
        const { success } = await limiter.limit({ key: ip });
        if (!success) {
          return new Response(JSON.stringify({ error: 'Too many requests. Please wait a minute and try again.' }), {
            status: 429,
            headers: { 'Content-Type': 'application/json', 'Retry-After': '60', ...CORS_HEADERS }
          });
        }
      } catch (e) {
        console.error('Rate limiter failed (request allowed):', e?.message || e);
      }
    }

    // Strict limits for the routes that send email or save a lead. The binding above only counts roughly
    // (live test 2026-11-13: 19 requests passed before the first refusal), so these exact counters sit behind it.
    if (!PING_ROUTES.has(path) && env.OUTCOMES_DB) {
      const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
      const minute = Math.floor(Date.now() / 60000);
      const day = new Date().toISOString().slice(0, 10);
      let email = '';
      try {
        const body = await request.clone().json();
        if (body && typeof body.email === 'string') email = body.email.trim().toLowerCase().slice(0, 200);
      } catch (e) { /* the route handler answers a bad body itself */ }
      const checks = [
        [`ip:${ip}:m${minute}`, STRICT_LIMITS.ipPerMinute, 120],
        [`ip:${ip}:d${day}`, STRICT_LIMITS.ipPerDay, 90000]
      ];
      if (email) checks.push([`to:${email}:d${day}`, STRICT_LIMITS.emailPerDay, 90000]);
      for (const [key, limit, ttl] of checks) {
        if (!(await strictLimitOk(env, key, limit, ttl))) {
          return new Response(JSON.stringify({ error: 'Too many requests. Please try again later.' }), {
            status: 429,
            headers: { 'Content-Type': 'application/json', 'Retry-After': '60', ...CORS_HEADERS }
          });
        }
      }
    }

    // Cloudflare Turnstile (added 2026-11-30 after 191 bot signups hit /newsletter): the two list-signup routes need a token that
    // only a real browser session gets. Off until the TURNSTILE_SECRET secret is set, so deploying first is safe.
    if ((path === '/newsletter' || path === '/alert') && request.method === 'POST' && !(await turnstileOk(request, env))) {
      return new Response(JSON.stringify({ error: 'Please reload the page and try again.' }), {
        status: 403,
        headers: { 'Content-Type': 'application/json', ...CORS_HEADERS }
      });
    }

    if (path === '/submit') return handleLeadSubmit(request, env);
    if (path === '/waitlist') return handleWaitlistSubmit(request, env);
    if (path === '/newsletter') return handleNewsletter(request, env, ctx);
    if (path === '/alert') return handleAlertSignup(request, env);
    if (path === '/alert/seen') return handleAlertSeen(request, env);
    if (path === '/quiz/stat') return handleQuizStat(request, env);
    if (path === '/estimate-lead') return handleEstimateLead(request, env);
    if (path === '/admin/send') return handleAdminSend(request, env);
    if (path === '/outcomes/submit') return handleOutcomeSubmit(request, env);
    if (path === '/contact') return handleContactSubmit(request, env);
    if (path === '/installer-survey') return handleInstallerSurvey(request, env);

    return jsonResponse({ error: `Unknown route: ${path}` }, 404);
}

// True when Turnstile is off (no secret set) or the request body carries a token Cloudflare accepts.
// The shared site script adds the token as `cf_token`; the honeypot-style bots that post straight to the route have none.
async function turnstileOk(request, env) {
  if (!env.TURNSTILE_SECRET) return true;
  let token = '';
  try {
    const body = await request.clone().json();
    token = body && typeof body.cf_token === 'string' ? body.cf_token.slice(0, 2048) : '';
  } catch (e) { /* not JSON: no token */ }
  if (!token) return false;
  try {
    const form = new FormData();
    form.append('secret', env.TURNSTILE_SECRET);
    form.append('response', token);
    const ip = request.headers.get('CF-Connecting-IP');
    if (ip) form.append('remoteip', ip);
    const res = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', { method: 'POST', body: form });
    const out = await res.json();
    return out.success === true;
  } catch (e) {
    console.error('Turnstile check could not run; letting the signup through:', e?.message || e);
    return true; // Cloudflare itself down: do not lose real signups
  }
}

// ===========================================================================
// ROUTE — /admin/send (operator only): one personal note from hello@.
// Needs the ADMIN_SEND_TOKEN secret as a Bearer token. Body: { to, subject, text }.
// ===========================================================================
async function handleAdminSend(request, env) {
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

async function handleLeadSubmit(request, env) {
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

async function handleWaitlistSubmit(request, env) {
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
async function handleContactSubmit(request, env) {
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
const SURVEY_REGIONS = [...REGION_LIST.map(r => r.code), 'other'];
const SURVEY_FIELDS = ['name', 'company_site', 'price_hp_ducted', 'price_hp_minisplit', 'price_solar_watt', 'price_battery',
  'price_attic', 'price_trend', 'tariff_impact', 'tariff_switch', 'lead_time', 'rebate_share', 'rebate_other', 'rebate_pain', 'blocker', 'wish', 'page_url'];
const SURVEY_LISTS = ['services', 'rebates', 'also_ask', 'tariff_items'];

async function handleInstallerSurvey(request, env) {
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

async function sendOpsContactAlert(contact, env) {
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

// ===========================================================================
// ROUTE 3 — /newsletter (list-building: email + estimate context)
// ===========================================================================
// Lightweight top-of-funnel capture from the homepage/city assessment widget.
// Adds the contact to the Resend audience AND logs to the Google Sheet
// (record_type: 'subscriber') with the estimate context so you can spot
// high-intent subscribers by city. No installer routing — these are
// subscribers, not yet referrals (no phone number).

async function handleNewsletter(request, env, ctx) {
  let p;
  try { p = await request.json(); } catch (e) { return jsonResponse({ error: 'Invalid JSON' }, 400); }

  if (p.website) return jsonResponse({ success: true }, 200); // honeypot
  if (!p.email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(p.email)) {
    return jsonResponse({ error: 'Invalid email' }, 400);
  }

  const record = {
    email: cleanString(p.email),
    city: cleanString(p.city || ''),
    province: cleanString(p.province || 'BC').toUpperCase(),
    heating: cleanString(p.heating || ''),
    income: cleanString(p.income || ''),
    estimate: cleanString(String(p.estimate || '')),
    source: cleanString(p.source || p.page || '')
  };

  // Everything slower than a database write runs after the reply (the Google Sheet call used to be awaited here and made the form hang for ~30 seconds).
  // Signups are no longer logged to the Sheet: the subscribers table is the record, and the Monday summary email reports them.
  const tasks = [];
  // Only add to the newsletter audience if they didn't opt out (CASL).
  if (p.newsletter !== false) tasks.push(addToResendAudience(record.email, env));
  // The calculator and plan forms send their estimate context: they get the results recap now, then the drip (see runDripQueue).
  // `upgrades` (the services the homeowner ticked) and `plan: true` (they asked for their plan) come from the unified /get-quotes form.
  // A plan request always sends the email, even to someone already on the list.
  if (p.plan === true || record.estimate || record.heating) {
    const upgrades = (Array.isArray(p.upgrades) ? p.upgrades : []).map(String).filter(u => PLAN_UPGRADES.has(u)).slice(0, 8);
    tasks.push(startResultsDrip({ ...record, newsletter: p.newsletter, upgrades, resend: p.plan === true }, env));
  } else if (p.newsletter !== false) {
    // A plain "monthly update" signup (site footer, blog): the welcome email with the 10 best guides for their region.
    const region = cleanString(p.province || '').toUpperCase();
    tasks.push(startNewsletterWelcome({ ...record, province: CA_PROVINCES.has(region) || US_STATE_CODES.has(region) ? region : '' }, env));
  }
  const work = Promise.allSettled(tasks).then((results) => {
    const failures = results.filter(r => r.status === 'rejected');
    if (failures.length) console.error('Newsletter signup partial failure:', failures.map(f => f.reason?.message || f.reason));
  });
  if (ctx && ctx.waitUntil) ctx.waitUntil(work); else await work;

  return jsonResponse({ success: true }, 200);
}

// ===========================================================================
// RESULTS DRIP — recap on signup, local comparison at +2d, lock-in at +5d
// ===========================================================================
// Table: subscribers (OUTCOMES_DB, see schema-subscribers.sql). New signups
// get the recap email synchronously and start the drip; repeat signups (e.g.
// re-running the calculator) just refresh their saved context and don't
// restart or resend anything.

const DRIP_DAY_MS = 24 * 60 * 60 * 1000;

const PLAN_UPGRADES = new Set(['heat-pump', 'solar', 'battery', 'insulation', 'water-heater', 'windows', 'ev', 'thermostat']);
const PLAN_CATEGORY_KEY = { 'heat-pump': 'heat_pump', solar: 'solar', battery: 'battery', insulation: 'insulation', 'water-heater': 'water_heater', windows: 'windows', ev: 'ev_charger', thermostat: 'thermostat' };

async function startResultsDrip(p, env) {
  if (!env.OUTCOMES_DB || !p.email) return;
  if (p.newsletter === false) return; // respect CASL opt-out on any entry point

  const province = String(p.province || 'BC').toUpperCase();
  const existing = await env.OUTCOMES_DB.prepare('SELECT id FROM subscribers WHERE email = ?').bind(p.email).first();

  if (existing) {
    await env.OUTCOMES_DB.prepare(
      `UPDATE subscribers SET city = ?, province = ?, heating = ?, income = ?, estimate = ?, source = ? WHERE id = ?`
    ).bind(p.city, province, p.heating, p.income, p.estimate, p.source, existing.id).run();
    if (p.resend) await sendResultsRecapEmail({ id: existing.id, email: p.email, city: p.city, province, heating: p.heating, estimate: p.estimate, upgrades: p.upgrades }, env);
    return;
  }

  const id = crypto.randomUUID();
  const now = new Date();
  const nextSendAt = new Date(now.getTime() + 2 * DRIP_DAY_MS).toISOString();

  await env.OUTCOMES_DB.prepare(
    `INSERT INTO subscribers (id, email, city, province, heating, income, estimate, source, step, next_send_at, unsubscribed, created_at)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 0, ?)`
  ).bind(id, p.email, p.city, province, p.heating, p.income, p.estimate, p.source, nextSendAt, now.toISOString()).run();

  await sendResultsRecapEmail({ id, email: p.email, city: p.city, province, heating: p.heating, estimate: p.estimate, upgrades: p.upgrades }, env);
}

// Called daily by the Worker's cron trigger (see wrangler.toml [triggers]).
// Sends whichever drip email is due, then either advances to the next step
// or marks the subscriber done (step = 3).
async function runDripQueue(env) {
  if (!env.OUTCOMES_DB || !env.RESEND_API_KEY) return;

  const nowIso = new Date().toISOString();
  const due = await env.OUTCOMES_DB.prepare(
    `SELECT * FROM subscribers WHERE unsubscribed = 0 AND step IN (1, 2) AND next_send_at IS NOT NULL AND next_send_at <= ? LIMIT 200`
  ).bind(nowIso).all();

  // Step 1's email only has content once real homeowner-submitted cost data
  // exists (see sendLocalComparisonEmail) — otherwise it's just an empty
  // "we're still building this, help us out" ask. We're not actively
  // collecting that data right now, so skip the send (but still advance the
  // subscriber) until outcomes has real rows.
  let hasOutcomeData = false;
  if (env.OUTCOMES_DB) {
    try {
      const row = await env.OUTCOMES_DB.prepare('SELECT COUNT(*) as total FROM outcomes').first();
      hasOutcomeData = (row?.total || 0) > 0;
    } catch (err) {
      console.error('Outcome-data check failed:', err.message || err);
    }
  }

  for (const sub of due.results || []) {
    try {
      // Claim the row FIRST with a WHERE guard on its still-due state, before
      // sending anything. If two overlapping cron runs race on the same row,
      // only the invocation whose UPDATE actually matched a row (changes===1)
      // proceeds to send — the loser sees 0 rows changed and skips it. This
      // trades "never double-send" for a theoretical missed send if the
      // email itself then fails, which is the safer direction for email.
      if (sub.step === 1) {
        const nextSendAt = new Date(Date.now() + 3 * DRIP_DAY_MS).toISOString();
        const claim = await env.OUTCOMES_DB.prepare(
          'UPDATE subscribers SET step = 2, next_send_at = ? WHERE id = ? AND step = 1'
        ).bind(nextSendAt, sub.id).run();
        if (!claim.meta?.changes) continue;
        if (hasOutcomeData) await sendLocalComparisonEmail(sub, env);
      } else if (sub.step === 2) {
        const claim = await env.OUTCOMES_DB.prepare(
          'UPDATE subscribers SET step = 3, next_send_at = NULL WHERE id = ? AND step = 2'
        ).bind(sub.id).run();
        if (!claim.meta?.changes) continue;
        await sendLockInEmail(sub, env);
      }
    } catch (err) {
      console.error(`Drip send failed for subscriber ${sub.id} (step ${sub.step}):`, err.message || err);
    }
  }
}

// ===========================================================================
// NEWSLETTER — welcome email, monthly update, Monday summary (2026-10-24)
// ===========================================================================
// Table: subscribers (schema-newsletter.sql adds welcome_sent_at and last_issue). Everyone on the list (unsubscribed = 0) gets the monthly update.
// Email bodies live in lib/newsletter-email.js; the 10 guides per region are data/newsletter/welcome.json (scripts/build_newsletter.py welcome).
// The monthly issue is NOT bundled here: scripts/build_newsletter.py issue YYYY-MM publishes it as a page, and the Worker reads that page.

const NEWSLETTER_FROM = 'Sam at HomePowerRebate <hello@homepowerrebate.com>';
const ISSUE_URL = 'https://homepowerrebate.com/embed/newsletter/latest/';
const WELCOME_RESEND_AFTER_MS = 24 * 60 * 60 * 1000;
const DIGEST_SEND_FROM_DAY = 2; // the issue goes out between these days of the month; the daily cron finishes a big list over several days
const DIGEST_SEND_UNTIL_DAY = 10;
const DIGEST_BATCH = 100; // Resend's batch endpoint takes up to 100 emails
const DIGEST_BATCHES_PER_RUN = 20;

function regionNameFor(abbr) {
  return REGION_LIST.find(r => r.abbr === abbr)?.name || '';
}

function newsletterUrls(sub) {
  const abbr = String(sub.province || '').toUpperCase();
  const known = CA_PROVINCES.has(abbr) || US_STATE_CODES.has(abbr);
  return {
    calc: known ? calculatorUrl({ province: abbr, city: sub.city }) : 'https://homepowerrebate.com/calculator/',
    installers: known && sub.city ? installersUrl({ province: abbr, city: sub.city }) : 'https://homepowerrebate.com/installers/',
    unsub: `https://leads.homepowerrebate.com/unsubscribe?id=${sub.id}`
  };
}

function listUnsubscribeHeaders(url) {
  return { 'List-Unsubscribe': `<${url}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' };
}

async function startNewsletterWelcome(p, env) {
  if (!env.OUTCOMES_DB || !p.email) return;
  const email = String(p.email).toLowerCase();
  const nowIso = new Date().toISOString();
  const existing = await env.OUTCOMES_DB.prepare('SELECT id, province, city, unsubscribed FROM subscribers WHERE lower(email) = ?').bind(email).first();
  let sub;
  if (existing) {
    // A fresh signup is a fresh opt-in, so it also brings back someone who had unsubscribed. Keep what we know about them unless the form told us more.
    const province = p.province || existing.province || '';
    const city = p.city || existing.city || '';
    await env.OUTCOMES_DB.prepare('UPDATE subscribers SET unsubscribed = 0, province = ?, city = ? WHERE id = ?').bind(province, city, existing.id).run();
    sub = { id: existing.id, email, province, city };
  } else {
    const id = crypto.randomUUID();
    // step = 3: this person asked for the monthly update only, not the results drip.
    await env.OUTCOMES_DB.prepare(
      `INSERT INTO subscribers (id, email, city, province, heating, income, estimate, source, step, next_send_at, unsubscribed, created_at)
       VALUES (?, ?, ?, ?, '', '', '', ?, 3, NULL, 0, ?)`
    ).bind(id, email, p.city, p.province, p.source, nowIso).run();
    sub = { id, email, province: p.province, city: p.city };
  }
  // Claim the send first so two quick clicks send one email; a repeat signup within a day sends nothing.
  const cutoff = new Date(Date.now() - WELCOME_RESEND_AFTER_MS).toISOString();
  const claim = await env.OUTCOMES_DB.prepare('UPDATE subscribers SET welcome_sent_at = ? WHERE id = ? AND (welcome_sent_at IS NULL OR welcome_sent_at < ?)').bind(nowIso, sub.id, cutoff).run();
  if (!claim.meta?.changes) return;
  const urls = newsletterUrls(sub);
  const { subject, html } = renderWelcome({ province: sub.province, regionName: regionNameFor(sub.province), welcome: NEWSLETTER_WELCOME, urls });
  try {
    await resendEmail(env.RESEND_API_KEY, { from: NEWSLETTER_FROM, to: email, subject, html, reply_to: 'hello@homepowerrebate.com', headers: listUnsubscribeHeaders(urls.unsub) });
  } catch (err) {
    // Let the next signup try again.
    await env.OUTCOMES_DB.prepare('UPDATE subscribers SET welcome_sent_at = NULL WHERE id = ?').bind(sub.id).run();
    throw err;
  }
}

async function fetchCurrentIssue() {
  const res = await fetch(ISSUE_URL, { headers: { 'User-Agent': 'HomePowerRebate-newsletter/1.0' } });
  if (!res.ok) return null;
  return parseIssuePage(await res.text());
}

// Daily cron. Sends the monthly update once: only when the published issue's id is this month, it is marked ready, and today is inside the send window.
// People who joined in the last 7 days just got the welcome email, so they are skipped for this issue (and marked so they are not sent it late).
async function runMonthlyNewsletter(env) {
  if (!env.OUTCOMES_DB || !env.RESEND_API_KEY) return;
  const now = new Date();
  const day = now.getUTCDate();
  if (day < DIGEST_SEND_FROM_DAY || day > DIGEST_SEND_UNTIL_DAY) return;
  const id = `${now.getUTCFullYear()}-${String(now.getUTCMonth() + 1).padStart(2, '0')}`;
  const issue = await fetchCurrentIssue();
  if (!issue || issue.id !== id || !issue.ready || !Array.isArray(issue.items)) return;

  const nowIso = now.toISOString();
  await env.OUTCOMES_DB.prepare('INSERT OR IGNORE INTO newsletter_runs (issue, sent, failed, started_at) VALUES (?, 0, 0, ?)').bind(id, nowIso).run();
  const recent = new Date(now.getTime() - 7 * DRIP_DAY_MS).toISOString();
  await env.OUTCOMES_DB.prepare('UPDATE subscribers SET last_issue = ? WHERE unsubscribed = 0 AND created_at >= ? AND (last_issue IS NULL OR last_issue != ?)').bind(id, recent, id).run();

  let sent = 0, failed = 0;
  for (let b = 0; b < DIGEST_BATCHES_PER_RUN; b++) {
    const due = await env.OUTCOMES_DB.prepare(
      'SELECT id, email, city, province FROM subscribers WHERE unsubscribed = 0 AND (last_issue IS NULL OR last_issue != ?) LIMIT ?'
    ).bind(id, DIGEST_BATCH).all();
    const rows = due.results || [];
    if (!rows.length) {
      await env.OUTCOMES_DB.prepare('UPDATE newsletter_runs SET sent = sent + ?, failed = failed + ?, finished_at = ? WHERE issue = ?').bind(sent, failed, nowIso, id).run();
      return;
    }
    // Mark the batch before sending so an overlapping run can't send it twice; a failed batch is put back and tried again tomorrow.
    const marks = rows.map(r => env.OUTCOMES_DB.prepare('UPDATE subscribers SET last_issue = ? WHERE id = ?').bind(id, r.id));
    await env.OUTCOMES_DB.batch(marks);
    const emails = rows.map(r => {
      const province = String(r.province || '').toUpperCase();
      const scope = CA_PROVINCES.has(province) ? 'ca' : US_STATE_CODES.has(province) ? 'us' : '';
      const urls = newsletterUrls({ id: r.id, province, city: r.city });
      const { subject, html } = renderDigest({ issue, province: scope ? province : '', scope, regionName: scope ? regionNameFor(province) : '', urls });
      return { from: NEWSLETTER_FROM, to: r.email, subject, html, reply_to: 'hello@homepowerrebate.com', headers: listUnsubscribeHeaders(urls.unsub) };
    });
    try {
      await resendBatch(env.RESEND_API_KEY, emails);
      sent += rows.length;
    } catch (err) {
      failed += rows.length;
      console.error('Monthly newsletter batch failed:', err.message || err);
      await env.OUTCOMES_DB.batch(rows.map(r => env.OUTCOMES_DB.prepare('UPDATE subscribers SET last_issue = NULL WHERE id = ?').bind(r.id)));
      break;
    }
  }
  await env.OUTCOMES_DB.prepare('UPDATE newsletter_runs SET sent = sent + ?, failed = failed + ? WHERE issue = ?').bind(sent, failed, id).run();
}

// Mondays (the daily cron calls this every day; it only acts on Monday). One email to OPS_EMAIL: new signups in the last 7 days and the state of the monthly email.
async function runWeeklySummary(env) {
  if (!env.OUTCOMES_DB || !env.RESEND_API_KEY || !env.OPS_EMAIL) return;
  const now = new Date();
  if (now.getUTCDay() !== 1) return;
  const since = new Date(now.getTime() - 7 * DRIP_DAY_MS).toISOString();
  const db = env.OUTCOMES_DB;
  const one = async (sql, ...args) => (await db.prepare(sql).bind(...args).first()) || {};
  const many = async (sql, ...args) => ((await db.prepare(sql).bind(...args).all()).results) || [];

  const newSubs = (await one('SELECT COUNT(*) AS n FROM subscribers WHERE created_at >= ?', since)).n || 0;
  const totalSubs = (await one('SELECT COUNT(*) AS n FROM subscribers WHERE unsubscribed = 0')).n || 0;
  const newFed = (await one("SELECT COUNT(*) AS n FROM alerts WHERE list = 'federal-hp' AND created_at >= ?", since)).n || 0;
  const totalFed = (await one("SELECT COUNT(*) AS n FROM alerts WHERE list = 'federal-hp' AND unsubscribed = 0")).n || 0;
  const newProg = (await one("SELECT COUNT(*) AS n FROM alerts WHERE list != 'federal-hp' AND created_at >= ?", since)).n || 0;
  const byProv = await many("SELECT COALESCE(NULLIF(province, ''), 'Not on a region page') AS k, COUNT(*) AS n FROM subscribers WHERE created_at >= ? GROUP BY k ORDER BY n DESC LIMIT 8", since);
  const byPage = await many("SELECT COALESCE(NULLIF(source, ''), '(unknown)') AS k, COUNT(*) AS n FROM subscribers WHERE created_at >= ? GROUP BY k ORDER BY n DESC LIMIT 6", since);

  const monthId = `${now.getUTCFullYear()}-${String(now.getUTCMonth() + 1).padStart(2, '0')}`;
  const run = await one('SELECT sent, failed, finished_at FROM newsletter_runs WHERE issue = ?', monthId);
  let digestLine;
  if (run.sent !== undefined) {
    digestLine = `${monthId} issue: sent to ${run.sent}${run.failed ? `, ${run.failed} failed (will retry)` : ''}${run.finished_at ? '. Done.' : '. Still sending.'}`;
  } else {
    let issue = null;
    try { issue = await fetchCurrentIssue(); } catch (e) { /* site unreachable: report below */ }
    if (issue && issue.id === monthId) digestLine = issue.ready ? `${monthId} issue is published and goes out on the next daily run (days ${DIGEST_SEND_FROM_DAY} to ${DIGEST_SEND_UNTIL_DAY} of the month).` : `${monthId} issue is published but has fewer than 3 items, so it will not be sent.`;
    else if (now.getUTCDate() <= DIGEST_SEND_UNTIL_DAY) digestLine = `No ${monthId} issue is published yet. Run scripts/build_newsletter.py issue ${monthId} and merge before day ${DIGEST_SEND_UNTIL_DAY}, or this month's email will be skipped.`;
    else digestLine = `No ${monthId} issue was sent. The next one is built from the monthly check.`;
  }
  const label = `${new Date(now.getTime() - 7 * DRIP_DAY_MS).toISOString().slice(5, 10)} to ${now.toISOString().slice(5, 10)}`;
  const { subject, html } = renderWeeklySummary({
    week_label: label, new_subscribers: newSubs, total_subscribers: totalSubs, new_federal: newFed, total_federal: totalFed, new_program: newProg,
    by_province: byProv.map(r => [r.k, r.n]), by_page: byPage.map(r => [r.k, r.n]), digest_line: digestLine
  });
  await resendEmail(env.RESEND_API_KEY, { from: 'HomePowerRebate <ops@homepowerrebate.com>', to: env.OPS_EMAIL, subject, html });
}

// ===========================================================================
// ROUTE — /alert (program-launch alert lists, table `alerts`, schema-alerts.sql)
// ===========================================================================
// One alert, one purpose: "email me the day the federal heat pump rebate opens". No results drip and no newsletter
// audience, because that is not what the person asked for (CASL). A repeat signup changes nothing and sends nothing,
// so the form can't be used to flood someone's inbox.

// 'federal-hp' plus one list per program in data/alert-programs.json (heating bill help and the Nova Scotia HARP status pages).
const ALERT_LISTS = new Set(['federal-hp', ...Object.keys(ALERT_PROGRAMS.programs)]);
const US_STATES = new Set('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(' '));
const CA_ALL_PROVINCES = new Set(['AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT']);
// Provinces with a /ca/<code>/heat-pump/ page; the confirmation email links there, others get the federal page.
const HEAT_PUMP_PAGE_PROVINCES = new Set(['AB', 'BC', 'MB', 'NS', 'ON', 'QC']);

async function handleAlertSignup(request, env) {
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
async function handleResendWebhook(request, env) {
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
async function handleQuizStat(request, env) {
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

async function handleQuizStats(request, env) {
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

async function handleAlertCount(request, env) {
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
async function handleAlertSeen(request, env) {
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
const FED_ALERT_PROVINCE_NOW = {
  BC: 'BC Hydro pays up to $4,000 for a whole-home heat pump that replaces electric heat, and CleanBC has bigger rebates for income-qualified homes.',
  ON: 'Home Renovation Savings pays $1,250 per ton (up to $7,500) for homes heated by electricity, oil, propane or wood, and $500 per ton (up to $2,000) for gas homes.',
  NS: 'Efficiency Nova Scotia pays heat pump rebates by the ton right now, and HomeWarming does free upgrades for lower incomes.',
  AB: "Alberta has no province-wide heat pump rebate we could verify, so this federal one may matter most for you."
};

// Fun but factual. Every figure follows data/verified-facts/federal.json (federal-0 to federal-3), "as announced":
// Canada.ca campaign page re-read 2026-11-19 (federal-0, -1, -2, -6, -7): income table, eligible fuels, Nov 1, 2026 retroactivity, March 2034 close. Ottawa says rules can still change.
async function sendFederalAlertConfirmation(a, env) {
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
async function sendProgramAlertConfirmation(a, prog, env) {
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

async function handleUnsubscribe(request, env) {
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

// ===========================================================================
// LEAD FOLLOW-UP — installer reminder at +24h, homeowner check-in at +2
// business days (sent once, never repeated)
// ===========================================================================
// Table: leads (OUTCOMES_DB, see schema-leads.sql). Only tracked when the
// lead actually routed to a real installer — an unassigned lead has nothing
// to follow up on.

function addBusinessDays(date, days) {
  const d = new Date(date.getTime());
  let added = 0;
  while (added < days) {
    d.setDate(d.getDate() + 1);
    const day = d.getDay(); // 0 = Sun, 6 = Sat
    if (day !== 0 && day !== 6) added++;
  }
  return d;
}

async function trackLeadForFollowup(lead, installer, env) {
  if (!env.OUTCOMES_DB) return;
  const now = new Date();
  const reminderAt = new Date(now.getTime() + 24 * 60 * 60 * 1000).toISOString();
  const followupAt = addBusinessDays(now, 2).toISOString();

  await env.OUTCOMES_DB.prepare(
    `INSERT INTO leads
      (id, email, firstname, phone, city, province, service, installer_name, installer_email, installer_phone,
       created_at, installer_reminder_send_at, followup_send_at)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
  ).bind(
    lead.lead_id, lead.email, lead.firstname, lead.phone || '', lead.city, lead.province || 'BC', lead.service || 'heat-pump',
    installer.name, installer.email, installer.phone || '',
    now.toISOString(), reminderAt, followupAt
  ).run();
}

// Called by the daily cron alongside runDripQueue. Sends whichever of the
// two one-time touches (installer reminder, homeowner follow-up) is due.
async function runLeadFollowupQueue(env) {
  if (!env.OUTCOMES_DB || !env.RESEND_API_KEY) return;
  const nowIso = new Date().toISOString();

  const dueReminders = await env.OUTCOMES_DB.prepare(
    `SELECT * FROM leads WHERE installer_reminder_sent_at IS NULL
       AND installer_reminder_send_at IS NOT NULL AND installer_reminder_send_at <= ? LIMIT 200`
  ).bind(nowIso).all();

  for (const row of dueReminders.results || []) {
    try {
      // Claim before sending (WHERE guard on still-unsent) so two overlapping
      // cron runs can't both send the same reminder — see runDripQueue.
      const claim = await env.OUTCOMES_DB.prepare(
        'UPDATE leads SET installer_reminder_sent_at = ? WHERE id = ? AND installer_reminder_sent_at IS NULL'
      ).bind(new Date().toISOString(), row.id).run();
      if (!claim.meta?.changes) continue;
      await sendInstallerReminderEmail(row, env);
    } catch (err) {
      console.error(`Installer reminder failed for lead ${row.id}:`, err.message || err);
    }
  }

  const dueFollowups = await env.OUTCOMES_DB.prepare(
    `SELECT * FROM leads WHERE followup_sent_at IS NULL
       AND followup_send_at IS NOT NULL AND followup_send_at <= ? LIMIT 200`
  ).bind(nowIso).all();

  for (const row of dueFollowups.results || []) {
    try {
      const claim = await env.OUTCOMES_DB.prepare(
        'UPDATE leads SET followup_sent_at = ? WHERE id = ? AND followup_sent_at IS NULL'
      ).bind(new Date().toISOString(), row.id).run();
      if (!claim.meta?.changes) continue;
      await sendHomeownerFollowupEmail(row, env);
    } catch (err) {
      console.error(`Homeowner follow-up failed for lead ${row.id}:`, err.message || err);
    }
  }
}

async function sendInstallerReminderEmail(lead, env) {
  if (!lead.installer_email || /example\.com$/i.test(lead.installer_email)) return;
  const fn = escapeHtml(lead.firstname), ct = escapeHtml(capitalize(lead.city));
  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <leads@homepowerrebate.com>',
    to: lead.installer_email,
    bcc: env.OPS_EMAIL || undefined,
    reply_to: lead.email,
    subject: `Reminder: ${fn} in ${ct} is still waiting to hear from you`,
    html: `
      <div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:560px;margin:0 auto;color:#0a2a2e;">
        <div style="background:#faf7f2;padding:24px;border-radius:14px;border:1px solid #d9d0c1;">
          <p style="font-size:15px;line-height:1.6;color:#1a3d42;margin:0 0 16px;">
            Quick nudge — <strong>${fn}</strong> in <strong>${ct}</strong> requested a quote from you via HomePowerRebate.com about 24 hours ago. If you haven't reached out yet, now's a good time.
          </p>
          <div style="text-align:center;margin:20px 0;">
            <a href="tel:${escapeHtml(lead.phone || '')}" style="display:inline-block;background:#d4751c;color:#fff;padding:12px 26px;border-radius:999px;text-decoration:none;font-weight:600;">Call ${escapeHtml(lead.phone || 'them')}</a>
          </div>
          <p style="font-size:13px;color:#6b7d80;margin:0;">Already contacted them? No action needed — this is a one-time reminder, not a repeating nag.</p>
        </div>
      </div>`
  });
}

async function sendHomeownerFollowupEmail(lead, env) {
  const fn = escapeHtml(lead.firstname || 'there'), inst = escapeHtml(lead.installer_name || 'the installer');
  const base = `https://leads.homepowerrebate.com/lead-followup?id=${lead.id}`;
  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <hello@homepowerrebate.com>',
    to: lead.email,
    subject: `${fn}, did ${lead.installer_name || 'the installer'} reach out?`,
    html: `
      <div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:560px;margin:0 auto;color:#0a2a2e;">
        <div style="background:#faf7f2;padding:28px;border-radius:14px;border:1px solid #d9d0c1;">
          <p style="font-size:15px;line-height:1.6;color:#1a3d42;margin:0 0 20px;">
            Hi ${fn} — a couple of days ago we sent your rebate details to <strong>${inst}</strong>. Just checking in: did they contact you?
          </p>
          <div style="display:flex;gap:12px;justify-content:center;margin:24px 0;">
            <a href="${base}&response=yes" style="flex:1;max-width:200px;text-align:center;display:inline-block;background:#2d6a4f;color:#fff;padding:12px 18px;border-radius:8px;text-decoration:none;font-weight:600;">Yes, they contacted me</a>
            <a href="${base}&response=no" style="flex:1;max-width:200px;text-align:center;display:inline-block;background:#0a2a2e;color:#fff;padding:12px 18px;border-radius:8px;text-decoration:none;font-weight:600;">No, I haven't heard anything</a>
          </div>
          <p style="font-size:13px;color:#6b7d80;text-align:center;margin:0;">This is the only check-in email we'll send about this lead.</p>
        </div>
      </div>`
  });
}

// GET /lead-followup?id=...&response=yes|no — public, no auth (link is the
// token). Idempotent: revisiting an already-answered link just re-shows the
// same result rather than erroring or double-recording.
async function handleLeadFollowupResponse(request, env) {
  const url = new URL(request.url);
  const id = url.searchParams.get('id');
  const response = url.searchParams.get('response');

  if (!id || !['yes', 'no'].includes(response) || !env.OUTCOMES_DB) {
    return htmlResponse('That link looks broken — sorry about that.', 400);
  }

  const lead = await env.OUTCOMES_DB.prepare('SELECT * FROM leads WHERE id = ?').bind(id).first();
  if (!lead) {
    return htmlResponse("We couldn't find that lead — this link may have expired.", 404);
  }

  const mapped = response === 'yes' ? 'heard_back' : 'no_response';
  if (!lead.response) {
    await env.OUTCOMES_DB.prepare('UPDATE leads SET response = ?, responded_at = ? WHERE id = ?')
      .bind(mapped, new Date().toISOString(), id).run();
  }

  if (response === 'yes') {
    return htmlResponse(`
      <h1 style="font-size:22px;margin:0 0 12px;">Great to hear!</h1>
      <p style="color:#1a3d42;">Glad ${escapeHtml(lead.installer_name || 'the installer')} got in touch. Good luck with your project.</p>
    `, 200);
  }

  // "No" — surface every installer we have for this city/service so the
  // homeowner has an immediate alternative, no waiting on us.
  const alternates = await loadInstallersForCityServer(lead.city, lead.province, env);
  const others = alternates.filter(a => a.name !== lead.installer_name);

  const cardsHtml = others.length
    ? others.map(inst => `
        <div style="background:#fff;border:1px solid #d9d0c1;border-radius:10px;padding:18px;margin-bottom:14px;">
          <div style="font-weight:700;color:#08363f;font-size:16px;margin-bottom:4px;">${escapeHtml(inst.name)}</div>
          ${inst.rating ? `<div style="font-size:13px;color:#6b7d80;margin-bottom:8px;">${inst.rating}★ (${inst.reviews || 0} Google reviews)${inst.gmaps_url ? ` &middot; <a href="${escapeHtml(inst.gmaps_url)}" style="color:#6b7d80;">See reviews</a>` : ''}</div>` : ''}
          ${inst.phone ? `<div style="font-size:14px;margin-bottom:4px;">📞 <a href="tel:${escapeHtml(inst.phone)}" style="color:#08363f;font-weight:600;">${escapeHtml(inst.phone)}</a></div>` : ''}
          ${inst.email ? `<div style="font-size:14px;">✉️ <a href="mailto:${escapeHtml(inst.email)}" style="color:#08363f;font-weight:600;">${escapeHtml(inst.email)}</a></div>` : ''}
        </div>`).join('')
    : `<p style="color:#6b7d80;">We don't have another installer listed for ${escapeHtml(capitalize(lead.city))} yet — reply to this page's confirmation email and we'll help you find one.</p>`;

  return htmlResponse(`
    <h1 style="font-size:22px;margin:0 0 8px;">Sorry to hear that.</h1>
    <p style="color:#1a3d42;margin:0 0 20px;">Here are other local installers in ${escapeHtml(capitalize(lead.city))} you can reach out to directly:</p>
    ${cardsHtml}
  `, 200);
}

// Worker-side mirror of the frontend's loadInstallersForCity — fetches the
// static installer JSON from the Pages site (heat-pump + solar merged).
async function loadInstallersForCityServer(city, province, env) {
  const REGION_PATH_PREFIX = { BC: '', ON: 'on', AB: 'ab', NS: 'ns', MA: 'ma', CA: 'ca', NY: 'ny', PA: 'pa', CO: 'co', VT: 'vt' };
  // Regions not listed use their own code as the folder (installers/json/<code>/), as every region added since VT does.
  const prefix = REGION_PATH_PREFIX[(province || 'BC').toUpperCase()] ?? String(province).toLowerCase();
  const base = prefix ? `https://homepowerrebate.com/installers/json/${prefix}` : `https://homepowerrebate.com/installers/json`;
  const slug = String(city || '').toLowerCase().replace(/\s+/g, '-');

  const safeFetch = async (url) => {
    try {
      const r = await fetch(url);
      return r.ok ? await r.json() : [];
    } catch (e) {
      return [];
    }
  };

  const [hp, solar] = await Promise.all([
    safeFetch(`${base}/${slug}.json`),
    safeFetch(`${base}/solar/${slug}.json`)
  ]);
  const byName = new Map();
  [...hp, ...solar].forEach(inst => { if (inst && inst.name) byName.set(inst.name, inst); });
  return [...byName.values()];
}

function htmlResponse(bodyHtml, status) {
  return new Response(
    `<!doctype html><html><head><title>HomePowerRebate</title><meta name="viewport" content="width=device-width, initial-scale=1"></head>
     <body style="font-family:-apple-system,sans-serif;max-width:520px;margin:60px auto;color:#08363f;padding:0 20px;">
       ${bodyHtml}
       <p style="margin-top:32px;font-size:12px;color:#6b7d80;text-align:center;"><a href="https://homepowerrebate.com" style="color:#6b7d80;">homepowerrebate.com</a></p>
     </body></html>`,
    { status, headers: { 'Content-Type': 'text/html; charset=utf-8', ...CORS_HEADERS } }
  );
}

function dripEmailFooter(sub) {
  const unsubUrl = `https://leads.homepowerrebate.com/unsubscribe?id=${sub.id}`;
  return `
    <p style="margin:24px 0 0;font-size:12px;color:#6b7d80;text-align:center;">
      HomePowerRebate &middot; Independent installer matching service<br>
      <a href="https://homepowerrebate.com" style="color:#6b7d80;">homepowerrebate.com</a> &middot; <a href="https://www.youtube.com/@HomePowerRebate" style="color:#6b7d80;">YouTube</a> &middot; <a href="https://www.linkedin.com/company/homepowerrebate/" style="color:#6b7d80;">LinkedIn</a> &middot; <a href="${unsubUrl}" style="color:#6b7d80;">Unsubscribe</a>
    </p>`;
}

// Province-specific "learn more" links + the program name used in copy.
// Every entry points at a real, published guide — never invent a link here.
const PROVINCE_CONTEXT = {
  BC: {
    programName: 'CleanBC',
    links: [
      { href: 'https://homepowerrebate.com/blog/heat-pump-rebate-guide-bc-2026/', label: 'Full BC Heat Pump Rebate Guide' },
      { href: 'https://homepowerrebate.com/blog/heat-pumps-explained-bc/', label: 'Heat Pumps Explained' },
      { href: 'https://homepowerrebate.com/blog/water-heater-buying-guide-bc/', label: 'BC Water Heater Buying Guide' },
      { href: 'https://homepowerrebate.com/blog/energy-saving-ideas-bc-home/', label: 'Energy Saving Ideas for Your BC Home' }
    ]
  },
  ON: {
    programName: 'Home Renovation Savings Program',
    links: [
      { href: 'https://homepowerrebate.com/blog/ontario-home-renovation-savings-program-explained/', label: 'How the Ontario Program Works' },
      { href: 'https://homepowerrebate.com/blog/ontario-home-energy-rebates-2026-listicle/', label: 'All 9 Ontario Rebate Categories' }
    ]
  },
  AB: {
    programName: 'Alberta',
    links: [
      { href: 'https://homepowerrebate.com/blog/alberta-16-applications-one-grant/', label: 'Alberta Rebate Programs Explained' },
      { href: 'https://homepowerrebate.com/blog/water-heater-buying-guide-ab/', label: 'Alberta Water Heater Buying Guide' },
      { href: 'https://homepowerrebate.com/blog/energy-saving-ideas-ab-home/', label: 'Energy Saving Ideas for Your Alberta Home' }
    ]
  },
  NS: {
    programName: 'Nova Scotia',
    links: [
      { href: 'https://homepowerrebate.com/blog/nova-scotia-heat-pump-rebate-disappeared/', label: 'Nova Scotia Heat Pump Rebate Guide' },
      { href: 'https://homepowerrebate.com/blog/water-heater-buying-guide-ns/', label: 'Nova Scotia Water Heater Buying Guide' },
      { href: 'https://homepowerrebate.com/blog/energy-saving-ideas-ns-home/', label: 'Energy Saving Ideas for Your Nova Scotia Home' }
    ]
  },
  NL: {
    programName: 'takeCHARGE Oil to Electric and home rebates',
    links: [
      { href: 'https://homepowerrebate.com/ca/nl/', label: 'Newfoundland and Labrador Home Energy Rebates' },
      { href: 'https://homepowerrebate.com/programs/newfoundland-oil-to-electric-rebate/', label: 'Oil to Electric Rebate: Up to $22,000' }
    ]
  },
  MA: {
    programName: 'Mass Save',
    links: [
      { href: 'https://homepowerrebate.com/blog/mass-save-home-energy-assessment-explained/', label: 'Mass Save Home Energy Assessment Guide' },
      { href: 'https://homepowerrebate.com/blog/water-heater-buying-guide-ma/', label: 'Massachusetts Water Heater Buying Guide' },
      { href: 'https://homepowerrebate.com/blog/energy-saving-ideas-ma-home/', label: 'Energy Saving Ideas for Your Massachusetts Home' }
    ]
  },
  CA: {
    programName: 'California',
    links: [
      { href: 'https://homepowerrebate.com/blog/energy-saving-ideas-ca-home/', label: 'Energy Saving Ideas for Your California Home' },
      { href: 'https://homepowerrebate.com/blog/water-heater-buying-guide-ca/', label: 'California Water Heater Buying Guide' }
    ]
  },
  NY: {
    programName: 'New York',
    links: [
      { href: 'https://homepowerrebate.com/blog/energy-saving-ideas-ny-home/', label: 'Energy Saving Ideas for Your New York Home' },
      { href: 'https://homepowerrebate.com/blog/new-york-empower-plus-guide.html', label: 'New York EmPower+ Guide' }
    ]
  },
  PA: {
    programName: 'Pennsylvania utility rebates (Act 129) & Penn Energy Savers',
    links: []
  },
  CO: {
    programName: 'Colorado utility rebates & state heat pump tax credit',
    links: []
  },
  VT: {
    programName: 'Efficiency Vermont',
    links: []
  },
  NJ: {
    programName: 'New Jersey utility rebates & NJ Clean Energy Program',
    links: [
      { href: 'https://homepowerrebate.com/us/nj/', label: 'New Jersey Home Energy Rebates' },
      { href: 'https://homepowerrebate.com/programs/nj-clean-energy-program/', label: 'NJ Clean Energy Program Explained' }
    ]
  },
  IL: {
    programName: 'Illinois utility rebates (ComEd, Nicor Gas, Ameren)',
    links: [
      { href: 'https://homepowerrebate.com/us/il/', label: 'Illinois Home Energy Rebates' },
      { href: 'https://homepowerrebate.com/programs/comed-rebates/', label: 'ComEd Rebates Explained' }
    ]
  },
  WA: {
    programName: 'Washington utility rebates (Puget Sound Energy, Seattle City Light and others)',
    links: [
      { href: 'https://homepowerrebate.com/us/wa/', label: 'Washington Home Energy Rebates' },
      { href: 'https://homepowerrebate.com/programs/puget-sound-energy-rebates/', label: 'Puget Sound Energy Rebates Explained' }
    ]
  },
  MN: {
    programName: 'Minnesota utility rebates (Xcel Energy, CenterPoint and others)',
    links: [
      { href: 'https://homepowerrebate.com/us/mn/', label: 'Minnesota Home Energy Rebates' },
      { href: 'https://homepowerrebate.com/programs/xcel-energy-minnesota-rebates/', label: 'Xcel Energy Minnesota Rebates Explained' }
    ]
  },
  MI: {
    programName: 'Michigan utility rebates (DTE Energy, Consumers Energy)',
    links: [
      { href: 'https://homepowerrebate.com/us/mi/', label: 'Michigan Home Energy Rebates' },
      { href: 'https://homepowerrebate.com/programs/dte-energy-rebates/', label: 'DTE Energy Rebates Explained' }
    ]
  }
};

// A region we have no entry for gets a neutral context linking to its own hub, never BC's.
function provinceContext(sub) {
  const code = String(sub.province || 'BC').toUpperCase();
  if (PROVINCE_CONTEXT[code]) return PROVINCE_CONTEXT[code];
  const path = CA_PROVINCES.has(code) ? `ca/${code.toLowerCase()}` : `us/${code.toLowerCase()}`;
  return { programName: 'Local utility and state', links: [{ href: `https://homepowerrebate.com/${path}/`, label: 'Home Energy Rebates in Your Area' }] };
}

// Looks up the city's published heat-pump rebate range so the recap email can
// show a real number even when the triggering form (e.g. the homepage
// quick-capture widget) never collected sub.estimate. Keyed on the same
// province/city pairing used across the site's city pages.
function normalizeCityKey(s) {
  return String(s || '').toLowerCase().replace(/[.,]/g, '').replace(/\s+/g, ' ').trim();
}

function cityRebateLookup(sub) {
  const key = `${normalizeCityKey(sub.province || 'BC')}|${normalizeCityKey(sub.city)}`;
  return CITY_REBATE_LOOKUP[key] || null;
}

// Shared by every route that builds a lead/subscriber record (full
// assessment, get-quotes tool, quick-capture widget): if nothing gave us a
// homeowner-specific calculated estimate, use the city's real published
// heat-pump rebate range instead of a placeholder. Sets
// record.estimate_is_city_range so email copy can be honest about which
// kind of number it's showing — a personalized calculation vs. a published
// range — since that matters both to the homeowner and to the installer
// deciding how to open the call.
function applyCityRebateFallback(record, province, city, service) {
  const raw = String(record.estimated_value || '').trim();
  if (raw && raw.toLowerCase() !== 'unknown') {
    record.estimated_value = raw;
    record.estimate_is_city_range = false;
    return;
  }
  // The amount is for the service the homeowner asked about (heat pump when no service is given).
  const cityData = cityRebateLookup({ province, city });
  record.estimated_value = cityAmountFor(cityData, service);
  record.estimate_is_city_range = record.estimated_value !== 'not specified';
}

// City-localized blog posts, added here as each batch of the BC (and later
// other-region) blog-localization pilot ships — see
// /Users/sammenard/.claude/plans/groovy-forging-peacock.md. Each entry is a
// {region, cities, titleFor, urlFor} covering every city in `cities` for one
// topic; only add an entry once that topic's posts are live for ALL the
// cities listed, since these links go straight into homeowner emails and a
// 404 there is worse than not linking at all.
const BC_18_CITIES = ['abbotsford', 'burnaby', 'chilliwack', 'coquitlam', 'fort st john', 'kamloops', 'kelowna', 'langley', 'maple ridge', 'nanaimo', 'penticton', 'prince george', 'richmond', 'squamish', 'surrey', 'vancouver', 'vernon', 'victoria'];

const LOCALIZED_BLOG_TOPICS = [
  {
    region: 'BC',
    cities: BC_18_CITIES,
    titleFor: cityName => `Heat Pump Rebates in ${cityName} (2026)`,
    urlFor: citySlug => `https://homepowerrebate.com/blog/heat-pump-rebate-guide-${citySlug}-2026/`
  },
  {
    region: 'BC',
    cities: BC_18_CITIES,
    titleFor: cityName => `Can You Get a Free Heat Pump in ${cityName}?`,
    urlFor: citySlug => `https://homepowerrebate.com/blog/free-heat-pump-bc-income-qualified-${citySlug}/`
  },
  {
    region: 'BC',
    cities: BC_18_CITIES,
    titleFor: cityName => `Window & Door Rebates in ${cityName} (2026)`,
    urlFor: citySlug => `https://homepowerrebate.com/blog/window-doors-replacement-rebates-bc-guide-${citySlug}/`
  },
  {
    region: 'BC',
    cities: BC_18_CITIES,
    titleFor: cityName => `Energy-Saving Ideas for Your ${cityName} Home`,
    urlFor: citySlug => `https://homepowerrebate.com/blog/energy-saving-ideas-bc-home-${citySlug}/`
  }
];

// Returns this homeowner's city-specific posts (if any topic covers their
// exact city yet), falling back to nothing rather than guessing a URL.
function localizedBlogLinksFor(sub) {
  const province = String(sub.province || 'BC').toUpperCase();
  const cityKey = normalizeCityKey(sub.city);
  if (!cityKey) return [];
  const cityName = capitalize(sub.city);
  const slug = citySlug(sub.city);
  return LOCALIZED_BLOG_TOPICS
    .filter(t => t.region === province && t.cities.includes(cityKey))
    .map(t => ({ href: t.urlFor(slug), label: t.titleFor(cityName) }));
}

function learnMoreBlock(sub) {
  const ctx = provinceContext(sub);
  const localLinks = localizedBlogLinksFor(sub);
  const links = [...localLinks, ...ctx.links, ...(CA_PROVINCES.has(String(sub.province || 'BC').toUpperCase()) ? [{ href: 'https://homepowerrebate.com/blog/canada-provinces-ranked-home-energy-rebates/', label: 'How Every Province Compares' }] : [])];
  return `
    <div style="margin:20px 0 0;padding-top:16px;border-top:1px solid #d9d0c1;">
      <p style="margin:0 0 8px;font-size:12px;color:#6b7d80;text-transform:uppercase;letter-spacing:0.04em;">Worth reading next</p>
      ${links.map(l => `<a href="${l.href}" style="display:block;font-size:14px;color:#08363f;text-decoration:underline;margin-bottom:4px;">${escapeHtml(l.label)} →</a>`).join('')}
    </div>`;
}

function getQuotesUrl(sub) {
  return `https://homepowerrebate.com/get-quotes/?city=${encodeURIComponent(sub.city || '')}&province=${encodeURIComponent(String(sub.province || 'BC').toUpperCase())}`;
}

// Matches the id="{region}-{city-slug}" anchors on /installers/ (see
// installers/index.html's directory-city sections) so the recap email can
// deep-link straight to this homeowner's city instead of the top of a
// 765+-installer page.
function citySlug(s) {
  return String(s || '').toLowerCase().replace(/[.]/g, '').trim().replace(/\s+/g, '-');
}

// Provinces use /ca/{province}/{city}; US states use /us/{state}/{city}.

function stackingCalculatorUrl(sub) {
  const province = String(sub.province || 'BC').toUpperCase();
  const country = CA_PROVINCES.has(province) ? 'ca' : 'us';
  const city = citySlug(sub.city);
  return city
    ? `https://homepowerrebate.com/stacking-calculator/${country}/${citySlug(province)}/${city}/`
    : 'https://homepowerrebate.com/stacking-calculator/';
}

function installersUrl(sub) {
  const region = citySlug(sub.province || 'BC');
  const city = citySlug(sub.city);
  // Ranked list page for the city and the first service they picked that has one (default heat pump).
  const svc = (sub.upgrades || []).find(u => ['heat-pump', 'solar', 'battery', 'insulation'].includes(u)) || 'heat-pump';
  return city ? `https://homepowerrebate.com/installers/${region}/${city}/${svc}/` : 'https://homepowerrebate.com/installers/';
}

function calculatorUrl(sub) {
  const region = citySlug(sub.province || 'BC');
  const city = citySlug(sub.city);
  const plan = (sub.upgrades || []).filter(u => u !== 'windows');
  const q = [city ? 'city=' + encodeURIComponent(city) : '', plan.length ? 'plan=' + plan.join(',') : ''].filter(Boolean).join('&');
  return `https://homepowerrebate.com/calculator/${region}/${q ? '?' + q : ''}`;
}

// Every published rebate category for this city (see the HPR 8-category
// standard), used to give the recap email a full breakdown instead of just
// the one program that happened to trigger the fallback.
const REBATE_CATEGORY_LABELS = {
  heat_pump: 'Heat pump',
  solar: 'Solar panels',
  battery: 'Battery storage',
  water_heater: 'Heat pump water heater',
  insulation: 'Insulation',
  windows: 'Windows & doors',
  ev_charger: 'EV charger',
  thermostat: 'Smart thermostat'
};

function fullRebateBreakdownHtml(cityData, picked) {
  if (!cityData || !cityData.categories) return '';
  const pickedKeys = (picked || []).map(u => PLAN_CATEGORY_KEY[u]).filter(Boolean);
  const row = ([key, label]) => {
    const value = cityData.categories[key];
    if (!value) return '';
    return `<tr><td bgcolor="#ffffff" style="padding:12px 16px;border-top:1px solid #ece4d6;background:#ffffff;">
        <div style="font-size:13px;font-weight:700;color:#08363f;letter-spacing:0.02em;">${escapeHtml(label)}</div>
        <div style="font-size:14px;line-height:1.5;color:#1a3d42;margin-top:2px;">${escapeHtml(value)}</div></td></tr>`;
  };
  const box = (rows) => `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#ffffff" style="background:#ffffff;border:1px solid #d9d0c1;border-radius:10px;border-collapse:separate;overflow:hidden;">${rows}</table>`;
  const h2 = (t) => `<h2 style="font-family:Georgia,serif;font-size:19px;font-weight:500;color:#08363f;margin:22px 0 10px;">${t}</h2>`;
  const entries = Object.entries(REBATE_CATEGORY_LABELS);
  const city = escapeHtml(capitalize(cityData.city));
  const mine = entries.filter(([k]) => pickedKeys.includes(k)).map(row).join('');
  const rest = entries.filter(([k]) => !pickedKeys.includes(k)).map(row).join('');
  if (!mine && !rest) return '';
  const note = `<p style="margin:10px 0 0;font-size:12px;line-height:1.5;color:#5a6b6e;">Amounts are the most a program pays and depend on your income and the upgrades you combine.</p>`;
  if (!mine) return h2(`What's available in ${city}`) + box(rest) + note;
  return h2(`What you picked, in ${city}`) + box(mine) + (rest ? h2('Also available') + box(rest) : '') + note;
}

async function sendResultsRecapEmail(sub, env) {
  if (!env.RESEND_API_KEY) return Promise.resolve();
  const ctx = provinceContext(sub);

  // The quick-capture widget only submits city + email, so sub.estimate is
  // often blank/'unknown'. Fall back to the city's real published heat-pump
  // rebate range rather than showing a placeholder.
  const estimateRecord = { estimated_value: sub.estimate };
  applyCityRebateFallback(estimateRecord, sub.province, sub.city);
  const estimate = estimateRecord.estimate_is_city_range ? estimateRecord.estimated_value : (sub.estimate || '');
  const estimateLabel = estimateRecord.estimate_is_city_range
    ? `Typical ${escapeHtml(ctx.programName)} rebate range in ${escapeHtml(capitalize(sub.city || 'your city'))}:`
    : `Estimated ${escapeHtml(ctx.programName)} rebates:`;

  const rawHeating = String(sub.heating || '').trim();
  const heatingRow = (rawHeating && rawHeating.toLowerCase() !== 'unknown' && rawHeating.toLowerCase() !== 'not specified')
    ? `<tr><td style="padding:8px 0;color:#1a3d42;">Current heating:</td><td style="padding:8px 0;font-weight:600;">${escapeHtml(capitalize(rawHeating))}</td></tr>`
    : '';

  // Show every published rebate category for this city, not just the one
  // program that happened to trigger the estimate above — the point of this
  // email is to be a genuinely useful reference, not a single number.
  const rebateBreakdown = fullRebateBreakdownHtml(cityRebateLookup(sub), sub.upgrades);

  const cityName = escapeHtml(capitalize(sub.city || 'your city'));
  const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light only">
<style>:root{color-scheme:light only;supported-color-schemes:light only}</style></head>
<body bgcolor="#f5efe5" style="margin:0;padding:0;background:#f5efe5;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#f5efe5" style="background:#f5efe5;"><tr><td align="center" style="padding:20px 12px;">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif;color:#0a2a2e;">
  <tr><td bgcolor="#08363f" style="background:#08363f;padding:26px 24px;border-radius:14px 14px 0 0;">
    <div style="font-family:Georgia,serif;font-size:18px;color:#faf7f2;">Home<span style="color:#e88a2e;font-weight:700;">Power</span>Rebate</div>
    <h1 style="margin:14px 0 0;font-family:Georgia,serif;font-size:26px;font-weight:500;line-height:1.25;color:#faf7f2;">Your ${cityName} rebates, and who to call.</h1>
  </td></tr>
  <tr><td bgcolor="#faf7f2" style="background:#faf7f2;padding:24px;border:1px solid #d9d0c1;border-top:none;border-radius:0 0 14px 14px;">
    ${rebateBreakdown}
    <h2 style="font-family:Georgia,serif;font-size:19px;font-weight:500;color:#08363f;margin:26px 0 10px;">Next steps</h2>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td bgcolor="#d4751c" style="background:#d4751c;border-radius:8px;text-align:center;">
      <a href="${calculatorUrl(sub)}" style="display:block;padding:14px 20px;color:#ffffff;text-decoration:none;font-weight:700;font-size:16px;">See what you could get back &rarr;</a></td></tr></table>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:10px;"><tr><td bgcolor="#ffffff" style="background:#ffffff;border:2px solid #08363f;border-radius:8px;text-align:center;">
      <a href="${installersUrl(sub)}" style="display:block;padding:12px 20px;color:#08363f;text-decoration:none;font-weight:700;font-size:16px;">See all top-rated installers in ${cityName} &rarr;</a></td></tr></table>
    <p style="font-size:13px;line-height:1.5;color:#5a6b6e;margin:10px 0 0;">Ranked by Google reviews. Nobody pays to be listed, and we never pass your details on.</p>
    ${learnMoreBlock(sub)}
    ${dripEmailFooter(sub)}
  </td></tr>
</table></td></tr></table></body></html>`;

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <hello@homepowerrebate.com>',
    to: sub.email,
    subject: `Your ${sub.city ? capitalize(sub.city) + ' ' : ''}home rebate breakdown`,
    html
  });
}

async function sendLocalComparisonEmail(sub, env) {
  if (!env.RESEND_API_KEY) return Promise.resolve();
  const province = String(sub.province || 'BC').toUpperCase();

  let comparisonHtml = `<p style="font-size:15px;line-height:1.6;margin:0 0 16px;">We're still building up verified cost data in your area — but homeowners who've had work done are starting to share what they actually paid. <a href="https://homepowerrebate.com/share-your-cost/">Add yours</a> and we'll send you the local average as soon as we have enough submissions.</p>`;

  if (env.OUTCOMES_DB) {
    try {
      const comparison = await computeComparison(env, 'heat-pump', String(sub.city || '').toLowerCase(), province, null);
      const shownTier = comparison.tiers.find(t => t.shown);
      if (shownTier) {
        const scopeLabel = shownTier.scope === 'city' ? capitalize(sub.city || '') : shownTier.scope === 'province' ? `${province}-wide` : 'Nationally';
        comparisonHtml = `
          <div style="background:white;border:1px solid #d9d0c1;border-radius:10px;padding:16px;margin-bottom:16px;">
            <p style="margin:0 0 6px;font-size:13px;color:#6b7d80;text-transform:uppercase;letter-spacing:0.04em;">${escapeHtml(scopeLabel)} average, based on ${shownTier.sample_size} verified homeowner${shownTier.sample_size === 1 ? '' : 's'}</p>
            <p style="margin:0;font-size:24px;font-weight:700;color:#2d6a4f;">$${shownTier.avg_net_cost.toLocaleString()} <span style="font-size:14px;font-weight:400;color:#1a3d42;">net cost after rebates</span></p>
          </div>
          <p style="font-size:15px;line-height:1.6;margin:0 0 16px;">Use this as a sanity check against any quote you get — if a number comes in wildly higher, ask why before you sign. Based on homeowner-submitted data on <a href="https://homepowerrebate.com/share-your-cost/">homepowerrebate.com/share-your-cost</a>, not official program figures.</p>`;
      }
    } catch (err) {
      console.error('Local comparison lookup failed:', err.message || err);
    }
  }

  const html = `
    <div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:560px;margin:0 auto;padding:20px;color:#0a2a2e;">
      <div style="background:#08363f;color:#faf7f2;padding:28px 24px;border-radius:14px 14px 0 0;">
        <div style="font-family:Georgia,serif;font-size:14px;color:#e88a2e;letter-spacing:0.06em;text-transform:uppercase;margin-bottom:10px;">Real numbers</div>
        <h1 style="margin:0;font-family:Georgia,serif;font-size:24px;font-weight:500;line-height:1.2;">What homeowners near you actually paid.</h1>
      </div>
      <div style="background:#faf7f2;padding:28px 24px;border-radius:0 0 14px 14px;border:1px solid #d9d0c1;border-top:none;">
        ${comparisonHtml}
        <p style="font-size:15px;line-height:1.6;margin:0;"><a href="${getQuotesUrl(sub)}" style="display:inline-block;padding:12px 20px;background:#d4751c;color:#fff;border-radius:8px;text-decoration:none;font-weight:600;">Get matched with an installer →</a></p>
        ${learnMoreBlock(sub)}
        ${dripEmailFooter(sub)}
      </div>
    </div>`;

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <hello@homepowerrebate.com>',
    to: sub.email,
    subject: `What ${sub.city ? capitalize(sub.city) + ' ' : province + ' '}homeowners actually paid`,
    html
  });
}

async function sendLockInEmail(sub, env) {
  if (!env.RESEND_API_KEY) return Promise.resolve();
  const ctx = provinceContext(sub);

  const html = `
    <div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:560px;margin:0 auto;padding:20px;color:#0a2a2e;">
      <div style="background:#08363f;color:#faf7f2;padding:28px 24px;border-radius:14px 14px 0 0;">
        <div style="font-family:Georgia,serif;font-size:14px;color:#e88a2e;letter-spacing:0.06em;text-transform:uppercase;margin-bottom:10px;">Worth knowing</div>
        <h1 style="margin:0;font-family:Georgia,serif;font-size:24px;font-weight:500;line-height:1.2;">Rebate amounts and rules change without notice.</h1>
      </div>
      <div style="background:#faf7f2;padding:28px 24px;border-radius:0 0 14px 14px;border:1px solid #d9d0c1;border-top:none;">
        <p style="font-size:15px;line-height:1.6;margin:0 0 16px;">${escapeHtml(ctx.programName)}, utility, and municipal programs update their numbers and eligibility rules more often than most homeowners expect. The estimate we sent you was accurate when you ran it — the way to lock in real numbers is to get an actual quote from a local installer while today's programs are still active.</p>
        <p style="font-size:15px;line-height:1.6;margin:0 0 16px;">No obligation, and it costs nothing to ask — you'll see exactly what applies to your home before you decide anything.</p>
        <p style="font-size:15px;line-height:1.6;margin:0;"><a href="${getQuotesUrl(sub)}" style="display:inline-block;padding:12px 20px;background:#d4751c;color:#fff;border-radius:8px;text-decoration:none;font-weight:600;">Get a real quote →</a></p>
        ${learnMoreBlock(sub)}
        ${dripEmailFooter(sub)}
      </div>
    </div>`;

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <hello@homepowerrebate.com>',
    to: sub.email,
    subject: `Before you wait any longer on ${sub.city ? capitalize(sub.city) : 'your'} rebates`,
    html
  });
}

// ===========================================================================
// ROUTE 4 — /estimate-lead (a referral: adds name + phone to an estimate)
// ===========================================================================
// The second tier of the assessment widget. Once a subscriber adds their
// name + phone, they become an installer-ready referral: routed to the
// matched heat-pump installer (or ops if none/placeholder), logged to the
// Sheet as a 'lead', and kept on the Resend list.

async function handleEstimateLead(request, env) {
  let p;
  try { p = await request.json(); } catch (e) { return jsonResponse({ error: 'Invalid JSON' }, 400); }

  if (p.website) return jsonResponse({ success: true }, 200); // honeypot

  const required = ['email', 'firstname', 'phone', 'city'];
  const missing = required.filter(f => !p[f]);
  if (missing.length) return jsonResponse({ error: `Missing fields: ${missing.join(', ')}` }, 400);
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(p.email)) return jsonResponse({ error: 'Invalid email' }, 400);

  const city = String(p.city || '').toLowerCase().trim();
  const service = quoteService(p.service); // heat-pump, solar, battery or insulation; anything else counts as heat-pump

  // Use homeowner-selected installer (from form) OR fall back to routing table
  const selectedName = String(p.installer_name || '').trim();
  const selectedEmail = String(p.installer_email || '').trim();
  const selectedPhone = String(p.installer_phone || '').trim();

  let installer = null;
  let isReal = false;

  // Prefer homeowner selection if provided
  if (selectedName && selectedEmail) {
    installer = {
      name: selectedName,
      email: selectedEmail,
      phone: selectedPhone,
      cc: ''
    };
    // Only email installers on our own list; anything else goes to ops only.
    isReal = !!selectedEmail && ALLOWED_INSTALLER_SET.has(selectedEmail.toLowerCase());
  } else {
    // Fall back to routing table (old behavior for direct submits)
    installer = (INSTALLER_ROUTING[service] || {})[city];
    isReal = installer && !/example\.com$/i.test(installer.email);
  }

  const lead = {
    record_type: 'lead',
    lead_id: crypto.randomUUID(),
    timestamp: new Date().toISOString(),
    city,
    province: cleanString(p.province || 'BC').toUpperCase(),
    service,
    installer_assigned: installer ? installer.name : 'UNASSIGNED — needs manual follow-up',
    installer_email: isReal ? installer.email : '',
    firstname: cleanString(p.firstname),
    lastname: cleanString(p.lastname || ''),
    email: cleanString(p.email),
    phone: cleanString(p.phone),
    postal: cleanString(p.postal || ''),
    current_heat: cleanString(p.heating || p.current_heating || 'not specified'),
    income_band: cleanString(p.income || p.income_tier || 'not specified'),
    income_tier: cleanString(p.income_tier || p.income || 'not specified'),
    utility: cleanString(p.utility || 'not specified'),
    water_heating: cleanString(p.water_heating || 'not specified'),
    year_built: cleanString(p.year_built || 'not specified'),
    upgrades: formatUpgrades(p.upgrades),
    notes: cleanString(p.notes || ''),
    estimated_value: cleanString(String(p.estimate || p.estimated_rebates || '')),
    total_cost: cleanString(p.total_cost || 'not specified'),
    net_cost: cleanString(p.net_cost || 'not specified'),
    ten_year_savings: cleanString(p.ten_year_savings || 'not specified'),
    page_url: cleanString(p.page_url || p.source || p.page || ''),
    referrer: cleanString(p.referrer || 'estimate-widget'),
    status: 'new'
  };

  // Same city-rebate fallback as the full-assessment lead route — the
  // get-quotes tool can also arrive without a calculated estimate.
  applyCityRebateFallback(lead, lead.province, city, service);

  const tasks = [
    sendOpsEstimateLead(lead, env),
    logToSheet(lead, env),
    startResultsDrip({
      email: lead.email, city: lead.city, province: lead.province,
      heating: lead.current_heat, income: lead.income_tier,
      estimate: lead.estimated_value, source: lead.page_url || 'get-quotes',
      newsletter: p.newsletter
    }, env)
  ];
  // Only add to the newsletter audience if they didn't opt out (CASL).
  if (p.newsletter !== false) tasks.push(addToResendAudience(lead.email, env));
  if (isReal) {
    tasks.unshift(sendEstimateInstallerEmail(lead, installer, env));
    tasks.push(trackLeadForFollowup(lead, installer, env));
  }

  const results = await Promise.allSettled(tasks);
  const failures = results.filter(r => r.status === 'rejected');
  if (failures.length) {
    console.error('Estimate-lead routing partial failure:', failures.map(f => f.reason?.message || f.reason));
  }

  return jsonResponse({
    success: true,
    lead_id: lead.lead_id,
    installer_name: installer ? installer.name : null,
    installer_phone: installer ? installer.phone : null
  }, 200);
}

// ===========================================================================
// ROUTE 5 — /outcomes/submit (verified-outcomes: "give to get" comparison)
// ===========================================================================
// A homeowner reports what they actually paid, post-install. In exchange,
// the response includes their own comparison stats immediately — that's
// the incentive to submit (no email round-trip required to see it).
// Full postal code and address are never stored — only the FSA (first 3
// characters), city, and province, which is enough to build a comparison
// without being personally identifying.

async function handleOutcomeSubmit(request, env) {
  let p;
  try { p = await request.json(); } catch (e) { return jsonResponse({ error: 'Invalid JSON' }, 400); }

  if (p.website) return jsonResponse({ success: true }, 200); // honeypot

  const required = ['email', 'category', 'city', 'province', 'install_month', 'total_cost'];
  const missing = required.filter(f => p[f] === undefined || p[f] === null || p[f] === '');
  if (missing.length) return jsonResponse({ error: `Missing fields: ${missing.join(', ')}` }, 400);

  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(p.email)) {
    return jsonResponse({ error: 'Invalid email' }, 400);
  }

  const category = String(p.category).toLowerCase().trim();
  if (!OUTCOME_CATEGORIES.includes(category)) {
    return jsonResponse({ error: `Unknown category: ${category}` }, 400);
  }

  // Postal code is optional (we ask for province and city); keep only the area part if one is sent.
  const postalFsa = p.postal ? (extractFsa(p.postal, p.province) || '') : '';

  if (!/^\d{4}-\d{2}$/.test(String(p.install_month))) {
    return jsonResponse({ error: 'install_month must be YYYY-MM' }, 400);
  }

  const totalCost = Number(p.total_cost);
  const rebatesReceived = Number(p.rebates_received || 0);
  if (!Number.isFinite(totalCost) || totalCost <= 0) {
    return jsonResponse({ error: 'total_cost must be a positive number' }, 400);
  }
  if (!Number.isFinite(rebatesReceived) || rebatesReceived < 0) {
    return jsonResponse({ error: 'rebates_received must be a non-negative number' }, 400);
  }

  // Plausibility bounds — this endpoint is open to anyone (no booking or
  // lead required), so this is the main defense against joke/bot entries.
  const [minCost, maxCost] = PLAUSIBLE_COST_RANGE[category];
  if (totalCost < minCost || totalCost > maxCost) {
    return jsonResponse({ error: `total_cost for ${category} should be between $${minCost} and $${maxCost}` }, 400);
  }
  if (rebatesReceived > totalCost) {
    return jsonResponse({ error: 'rebates_received cannot exceed total_cost' }, 400);
  }

  const netCost = Math.max(0, totalCost - rebatesReceived);
  const city = cleanString(p.city).toLowerCase();
  const province = cleanString(p.province).toUpperCase();
  const billBefore = p.monthly_bill_before != null ? Number(p.monthly_bill_before) : null;
  const billAfter = p.monthly_bill_after != null ? Number(p.monthly_bill_after) : null;

  const id = crypto.randomUUID();
  const createdAt = new Date().toISOString();

  if (!env.OUTCOMES_DB) {
    return jsonResponse({ error: 'Outcomes database not configured' }, 500);
  }

  // Rate limit: same email can't flood a category/city with fake submissions.
  const email = cleanString(p.email).toLowerCase();
  const since = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
  const recentCount = await env.OUTCOMES_DB.prepare(
    `SELECT COUNT(*) AS n FROM outcomes WHERE email = ? AND created_at >= ?`
  ).bind(email, since).first();
  if ((recentCount?.n || 0) >= MAX_SUBMISSIONS_PER_EMAIL_PER_DAY) {
    return jsonResponse({ error: 'Too many submissions from this email in the last 24 hours' }, 429);
  }

  try {
    const otherCategories = Array.isArray(p.other_categories)
      ? p.other_categories.map(c => String(c).toLowerCase().trim()).filter(c => OUTCOME_CATEGORIES.includes(c) && c !== category)
      : [];

    // Quote/testimonial is opt-in and only stored when the homeowner checked
    // the "you can quote me publicly" box — share_consent gates whether this
    // row is ever eligible to be pulled into on-site testimonial content.
    const quoteText = cleanString(p.quote_text || '').slice(0, 600);
    const shareConsent = p.share_consent === true ? 1 : 0;
    const displayName = shareConsent ? cleanString(p.display_name || '').slice(0, 80) : '';

    await env.OUTCOMES_DB.prepare(
      `INSERT INTO outcomes
        (id, created_at, category, postal_fsa, city, province, install_month,
         total_cost, rebates_received, net_cost, monthly_bill_before, monthly_bill_after,
         installer_name, other_categories, verified, email, status,
         quote_text, share_consent, display_name)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 'new', ?, ?, ?)`
    ).bind(
      id, createdAt, category, postalFsa, city, province, String(p.install_month),
      totalCost, rebatesReceived, netCost,
      Number.isFinite(billBefore) ? billBefore : null,
      Number.isFinite(billAfter) ? billAfter : null,
      cleanString(p.installer_name || ''),
      otherCategories.join(','),
      email,
      quoteText, shareConsent, displayName
    ).run();
  } catch (e) {
    console.error('Outcome insert failed:', e);
    return jsonResponse({ error: 'Failed to save outcome' }, 500);
  }

  // Give-to-get: return this homeowner's comparison immediately.
  const comparison = await computeComparison(env, category, city, province, netCost);

  // Fire-and-forget: log to sheet + notify ops so submissions are visible
  // alongside leads/waitlist without adding latency to the response.
  const record = {
    record_type: 'outcome',
    outcome_id: id,
    timestamp: createdAt,
    category, city, province,
    postal_fsa: postalFsa,
    install_month: String(p.install_month),
    total_cost: totalCost,
    rebates_received: rebatesReceived,
    net_cost: netCost,
    installer_name: cleanString(p.installer_name || ''),
    email,
    status: 'new'
  };
  Promise.allSettled([logToSheet(record, env), sendOpsOutcomeAlert(record, env)]);

  return jsonResponse({ success: true, outcome_id: id, comparison }, 200);
}

// ===========================================================================
// ROUTE 6 — /outcomes/compare (GET: read-only comparison lookup)
// ===========================================================================
// Lets a page (e.g. a blog post or city hub) show live comparison stats
// without requiring a fresh submission — used for the "see how others in
// BC compare" widgets. Same tiering/threshold logic as the submit response.

async function handleOutcomeCompare(request, env) {
  const url = new URL(request.url);
  const category = String(url.searchParams.get('category') || '').toLowerCase().trim();
  const city = String(url.searchParams.get('city') || '').toLowerCase().trim();
  const province = String(url.searchParams.get('province') || '').toUpperCase().trim();
  const valueParam = url.searchParams.get('value');
  const value = valueParam != null ? Number(valueParam) : null;

  if (!OUTCOME_CATEGORIES.includes(category)) {
    return jsonResponse({ error: `Unknown or missing category` }, 400);
  }
  if (!env.OUTCOMES_DB) {
    return jsonResponse({ error: 'Outcomes database not configured' }, 500);
  }

  const comparison = await computeComparison(env, category, city, province, Number.isFinite(value) ? value : null);
  return jsonResponse({ success: true, comparison }, 200);
}

// ===========================================================================
// OUTCOMES: shared aggregation logic (city -> province -> national tiers)
// ===========================================================================

async function computeComparison(env, category, city, province, netCostForPercentile) {
  const tiers = [];

  if (city) tiers.push(await tierStats(env, 'city', category, 'city = ?', [city]));
  if (province) tiers.push(await tierStats(env, 'province', category, 'province = ?', [province]));
  tiers.push(await tierStats(env, 'national', category, '1 = 1', []));

  // Percentile against the narrowest tier that meets MIN_SAMPLE, falling
  // back wider if the neighbourhood-level sample is too thin to be useful.
  let percentile = null;
  if (netCostForPercentile != null) {
    for (const tier of tiers) {
      if (tier.n < MIN_SAMPLE) continue;
      const scope = tier.scope;
      const where = scope === 'city' ? 'city = ?' : scope === 'province' ? 'province = ?' : '1 = 1';
      const binds = scope === 'city' ? [city] : scope === 'province' ? [province] : [];
      const row = await env.OUTCOMES_DB.prepare(
        `SELECT COUNT(*) AS below FROM outcomes WHERE category = ? AND ${where} AND net_cost <= ?`
      ).bind(category, ...binds, netCostForPercentile).first();
      percentile = {
        scope,
        // "you paid less than X% of homeowners" — cheaper is better, so this
        // is the share of the comparison group at or above your cost.
        cheaper_than_pct: Math.round((1 - (row.below / tier.n)) * 100)
      };
      break;
    }
  }

  return {
    category,
    tiers: tiers.map(t => ({
      scope: t.scope,
      sample_size: t.n,
      shown: t.n >= MIN_SAMPLE,
      avg_net_cost: t.n > 0 ? Math.round(t.avgNet) : null
    })),
    percentile
  };
}

async function tierStats(env, scope, category, whereClause, binds) {
  const row = await env.OUTCOMES_DB.prepare(
    `SELECT COUNT(*) AS n, AVG(net_cost) AS avg_net FROM outcomes WHERE category = ? AND ${whereClause}`
  ).bind(category, ...binds).first();
  return { scope, n: row?.n || 0, avgNet: row?.avg_net || 0 };
}

// Derive a privacy-safe area code from a full postal/zip code. Canadian FSA
// (first 3 chars, e.g. "V6B") or US ZIP3 (first 3 digits, e.g. "021") —
// never store the full code.
function extractFsa(postal, province) {
  const raw = String(postal || '').toUpperCase().replace(/\s/g, '');
  if (String(province).toUpperCase() === 'MA') {
    return /^\d{5}$/.test(raw) ? raw.slice(0, 3) : null;
  }
  return /^[A-Z]\d[A-Z]\d[A-Z]\d$/.test(raw) ? raw.slice(0, 3) : null;
}

async function sendOpsOutcomeAlert(record, env) {
  if (!env.OPS_EMAIL) return Promise.resolve();
  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <ops@homepowerrebate.com>',
    to: env.OPS_EMAIL,
    subject: `[Outcome] ${record.category} in ${capitalize(record.city)}, ${record.province} — net $${record.net_cost}`,
    html: `
      <p>New verified-outcomes submission.</p>
      <ul>
        <li><strong>Category:</strong> ${escapeHtml(record.category)}</li>
        <li><strong>Location:</strong> ${escapeHtml(capitalize(record.city))}, ${escapeHtml(record.province)}${record.postal_fsa ? ` (${escapeHtml(record.postal_fsa)})` : ''}</li>
        <li><strong>Install month:</strong> ${escapeHtml(record.install_month)}</li>
        <li><strong>Total cost:</strong> $${record.total_cost}</li>
        <li><strong>Rebates received:</strong> $${record.rebates_received}</li>
        <li><strong>Net cost:</strong> $${record.net_cost}</li>
        <li><strong>Installer:</strong> ${escapeHtml(record.installer_name || '(not provided)')}</li>
        <li><strong>Email:</strong> ${escapeHtml(record.email)}</li>
      </ul>`
  });
}

// ===========================================================================
// EMAIL: compact installer + ops notifications for estimate leads
// ===========================================================================

async function sendEstimateInstallerEmail(lead, installer, env) {
  const fn = escapeHtml(lead.firstname), ln = escapeHtml(lead.lastname), ph = escapeHtml(formatPhone(lead.phone)), phTel = escapeHtml(String(lead.phone || '').replace(/[^\d+]/g, '')),
        em = escapeHtml(lead.email), ct = escapeHtml(capitalize(lead.city)), ch = escapeHtml(lead.current_heat),
        ev = escapeHtml(lead.estimated_value), instName = escapeHtml(installer.name.split(' ')[0] || 'there');

  const notesBlock = lead.notes
    ? `<div style="background:#fef9e6;border-left:4px solid #d4751c;border-radius:0 8px 8px 0;padding:16px 18px;margin:20px 0;">
        <div style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:#a15d10;margin-bottom:6px;">In their own words</div>
        <div style="font-size:15px;color:#08363f;">${escapeHtml(lead.notes)}</div>
      </div>`
    : '';

  const svc = serviceInfo(lead.service);
  const svcLabel = svc.label;
  const bizName = String(installer.name || '').trim();
  const greeting = bizName && bizName.length <= 42 ? `Hi ${escapeHtml(bizName)} team` : 'Hi there';
  // What this homeowner can claim locally, from the same verified city summaries the recap email uses.
  const cityRecord = cityRebateLookup({ province: lead.province, city: lead.city });
  const cityAmount = cityRecord && cityRecord.categories && cityRecord.categories[svc.cat];
  const rebateBlock = cityAmount
    ? `<div style="background:#eef6f0;border:1px solid #cfe3d6;border-left:4px solid #2d6a4f;border-radius:0 10px 10px 0;padding:14px 18px;margin-bottom:20px;">
        <div style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:#2d6a4f;margin-bottom:4px;">What they can claim in ${ct}${cityRecord.utility ? ' · ' + escapeHtml(cityRecord.utility) : ''}</div>
        <div style="font-size:14px;line-height:1.5;color:#08363f;">${escapeHtml(cityAmount)}</div>
        <div style="font-size:12px;color:#5a6b6e;margin-top:6px;">Published program amounts, not a quote. Rules and income tiers apply. <a href="https://homepowerrebate.com/${/^(BC|ON|AB|NS)$/i.test(lead.province || '') ? 'ca' : 'us'}/${String(lead.province || '').toLowerCase()}/${citySlug(lead.city)}/" style="color:#08363f;">See the ${ct} page</a>.</div>
      </div>`
    : '';
  const outcomeLink = (label, word) => `<a href="mailto:hello@homepowerrebate.com?subject=${encodeURIComponent('Lead ' + lead.lead_id + ': ' + word)}&body=${encodeURIComponent('Optional note:')}" style="color:#08363f;font-weight:600;">${label}</a>`;
  const detailRow = (label, value) => {
    const v = String(value || '').trim();
    if (!v || v.toLowerCase() === 'not specified') return '';
    return `<tr><td style="padding:6px 0;color:#6b7d80;width:130px;vertical-align:top;">${label}</td><td style="padding:6px 0;font-weight:600;color:#08363f;">${escapeHtml(v)}</td></tr>`;
  };

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <leads@homepowerrebate.com>',
    to: installer.email,
    cc: installer.cc || undefined,
    bcc: env.OPS_EMAIL || undefined,
    reply_to: lead.email,
    subject: `New ${svcLabel} lead in ${ct}: ${fn}`,
    html: `
      <div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:580px;margin:0 auto;padding:0;color:#0a2a2e;">
        <div style="background:#08363f;padding:28px 28px 24px;border-radius:14px 14px 0 0;">
          <div style="font-size:13px;color:#e88a2e;letter-spacing:.06em;text-transform:uppercase;font-weight:700;margin-bottom:10px;text-decoration:none;">New lead from HomePowerRebate&#8203;.com</div>
          <div style="font-size:22px;color:#fff;font-weight:600;line-height:1.3;">${greeting} — a ${ct} homeowner wants your help.</div>
        </div>

        <div style="background:#faf7f2;padding:28px;border-radius:0 0 14px 14px;border:1px solid #d9d0c1;border-top:none;">
          <p style="font-size:15px;line-height:1.6;color:#1a3d42;margin:0 0 20px;">
            This is a referral from <strong style="color:#08363f;">HomePowerRebate&#8203;.com</strong>, a free rebate-matching site — not a lead you paid for or requested directly. ${/\/installers\//.test(lead.page_url || '') ? `${fn} found you on our top-rated ${escapeHtml(svcLabel)} installers ranking for ${ct}` : `${fn} used our rebate assessment tool, saw what they qualify for,`} and chose <strong>${escapeHtml(installer.name)}</strong> as one of the installers they'd like a quote from. Please reach out to them directly using the contact info below — everything they've told us is included so you don't have to ask twice.
          </p>

          <div style="background:#fff;border:1px solid #d9d0c1;border-radius:10px;padding:20px;margin-bottom:20px;">
            <table style="width:100%;border-collapse:collapse;font-size:14px;">
              <tr><td style="padding:6px 0;color:#6b7d80;width:130px;">Name</td><td style="padding:6px 0;font-weight:600;color:#08363f;">${fn} ${ln}</td></tr>
              <tr><td style="padding:6px 0;color:#6b7d80;">Phone</td><td style="padding:6px 0;font-weight:600;"><a href="tel:${phTel}" style="color:#08363f;">${ph}</a></td></tr>
              <tr><td style="padding:6px 0;color:#6b7d80;">Email</td><td style="padding:6px 0;font-weight:600;"><a href="mailto:${em}" style="color:#08363f;">${em}</a></td></tr>
              <tr><td style="padding:6px 0;color:#6b7d80;">City</td><td style="padding:6px 0;font-weight:600;color:#08363f;">${ct}, ${escapeHtml(lead.province || 'BC')}</td></tr>
              ${detailRow('Postal code', lead.postal)}
              ${lead.current_heat && lead.current_heat.toLowerCase() !== 'not specified' ? `<tr><td style="padding:6px 0;color:#6b7d80;">Current heating</td><td style="padding:6px 0;font-weight:600;color:#08363f;">${ch}</td></tr>` : ''}
              ${detailRow('Water heating', lead.water_heating)}
              ${detailRow('Utility', lead.utility)}
              ${detailRow('Year built', lead.year_built)}
              ${detailRow('Income tier', lead.income_tier)}
              <tr><td style="padding:6px 0;color:#6b7d80;">Interested in</td><td style="padding:6px 0;font-weight:600;color:#08363f;">${escapeHtml(lead.upgrades && lead.upgrades !== 'none specified' ? lead.upgrades : svc.title)}</td></tr>
              ${/^(not specified|unknown|)$/i.test(String(lead.estimated_value || '').trim()) ? '' : `<tr><td style="padding:6px 0;color:#6b7d80;">${lead.estimate_is_city_range ? `Typical rebate range for ${ct}` : 'Rebate estimate shown'}</td><td style="padding:6px 0;font-weight:700;color:#2d6a4f;">${lead.estimate_is_city_range ? ev : `up to ${ev}`}</td></tr>`}
              ${detailRow('Est. total project cost', lead.total_cost)}
              ${detailRow('Est. net cost after rebates', lead.net_cost)}
              ${detailRow('Est. 10-year savings', lead.ten_year_savings)}
            </table>
          </div>

          ${rebateBlock}
          ${notesBlock}

          <div style="background:#0a2a2e;color:#faf7f2;padding:20px;border-radius:10px;text-align:center;margin-top:8px;">
            <p style="margin:0 0 4px;font-size:13px;opacity:.75;">They're expecting to hear from you</p>
            <p style="margin:0 0 14px;font-size:16px;font-weight:600;">Please reach out within 1 business day.</p>
            <a href="tel:${phTel}" style="display:inline-block;background:#d4751c;color:#fff;padding:12px 26px;border-radius:999px;text-decoration:none;font-weight:600;">Call ${ph}</a>
            <p style="margin:14px 0 0;font-size:12px;opacity:.65;">Prefer email? Just hit reply — it goes straight to ${em}, not to us.</p>
          </div>

          <p style="font-size:13px;color:#1a3d42;text-align:center;margin:22px 0 0;">
            Help us keep the rankings honest. How did it go? ${outcomeLink('Booked a visit', 'booked')} · ${outcomeLink('Quoted', 'quoted')} · ${outcomeLink('Could not reach them', 'no answer')} · ${outcomeLink('Not a fit', 'not a fit')}
          </p>
          <p style="font-size:13px;color:#6b7d80;text-align:center;margin:14px 0 0;">
            Note: this homeowner may have also requested quotes from a couple of other local installers — that's by design, so they can compare.
          </p>

          <div style="border-top:1px solid #d9d0c1;margin-top:24px;padding-top:18px;text-align:center;">
            <p style="margin:0;font-size:13px;color:#6b7d80;">
              Questions about this lead or the partnership? I'm easy to reach.<br>
              <strong style="color:#08363f;">Sam Menard</strong> · HomePowerRebate&#8203;.com<br>
              Listed for free, ranked only by Google reviews. If you'd like, <a href="https://homepowerrebate.com/installers/badge/" style="color:#08363f;">add our top-rated badge</a> to your site.<br>
              <a href="mailto:samuelmenard@gmail.com" style="color:#08363f;">samuelmenard@gmail.com</a>
            </p>
          </div>
        </div>
      </div>`
  });
}

async function sendOpsEstimateLead(lead, env) {
  if (!env.OPS_EMAIL) return Promise.resolve();
  const fn = escapeHtml(lead.firstname), ln = escapeHtml(lead.lastname), ph = escapeHtml(formatPhone(lead.phone)),
        em = escapeHtml(lead.email), ct = escapeHtml(lead.city), ch = escapeHtml(lead.current_heat),
        ib = escapeHtml(lead.income_band), ev = escapeHtml(lead.estimated_value), src = escapeHtml(lead.page_url),
        assigned = escapeHtml(lead.installer_assigned);
  const warn = lead.installer_email ? '' :
    (/^UNASSIGNED/.test(lead.installer_assigned || '')
      ? `<p style="background:#fef3e6;border:1px solid #e8b87a;padding:10px 14px;border-radius:8px;"><strong>⚠️ No installer was chosen for ${ct}.</strong> Follow up manually or forward to a partner.</p>`
      : `<p style="background:#fef3e6;border:1px solid #e8b87a;padding:10px 14px;border-radius:8px;"><strong>⚠️ ${assigned} was chosen, but their email is not on the installer list, so nothing was sent to them.</strong> Forward this lead by hand.</p>`);
  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <ops@homepowerrebate.com>',
    to: env.OPS_EMAIL,
    subject: `[Referral] ${capitalize(lead.city)} — ${lead.firstname} → ${lead.installer_assigned} (${lead.estimated_value})`,
    html: `
      <div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif;max-width:580px;margin:0 auto;color:#0a2a2e;">
        <div style="background:#08363f;padding:22px 26px;border-radius:14px 14px 0 0;">
          <div style="font-size:12px;color:#e88a2e;letter-spacing:.06em;text-transform:uppercase;font-weight:700;">${lead.installer_email ? 'Lead sent to an installer' : 'Needs your follow-up'}</div>
          <div style="font-size:20px;color:#fff;font-weight:600;margin-top:6px;">${fn} ${ln} · ${capitalize(ct)}, ${escapeHtml(lead.province || '')}</div>
        </div>
        <div style="background:#faf7f2;padding:22px 26px;border:1px solid #d9d0c1;border-top:none;border-radius:0 0 14px 14px;">
          ${warn}
          <p style="margin:0 0 14px;font-size:14px;color:#1a3d42;">Routed to <strong>${assigned}</strong>${lead.installer_email ? ` (${escapeHtml(lead.installer_email)})` : ''}.</p>
          <table style="width:100%;border-collapse:collapse;font-size:14px;background:#fff;border:1px solid #d9d0c1;border-radius:10px;">
            <tr><td style="padding:8px 14px;color:#6b7d80;width:120px;">Phone</td><td style="padding:8px 14px;font-weight:600;"><a href="tel:${escapeHtml(String(lead.phone || '').replace(/[^\d+]/g, ''))}" style="color:#08363f;">${ph}</a></td></tr>
            <tr><td style="padding:8px 14px;color:#6b7d80;">Email</td><td style="padding:8px 14px;font-weight:600;"><a href="mailto:${em}" style="color:#08363f;">${em}</a></td></tr>
            <tr><td style="padding:8px 14px;color:#6b7d80;">Heating</td><td style="padding:8px 14px;">${ch}</td></tr>
            <tr><td style="padding:8px 14px;color:#6b7d80;">Income band</td><td style="padding:8px 14px;">${ib}</td></tr>
            <tr><td style="padding:8px 14px;color:#6b7d80;">Upgrades</td><td style="padding:8px 14px;">${escapeHtml(lead.upgrades || 'none specified')}</td></tr>
            ${/^(not specified|unknown|)$/i.test(String(lead.estimated_value || '').trim()) ? '' : `<tr><td style="padding:8px 14px;color:#6b7d80;">Estimate</td><td style="padding:8px 14px;font-weight:600;color:#2d6a4f;">${ev}</td></tr>`}
            <tr><td style="padding:8px 14px;color:#6b7d80;">Came from</td><td style="padding:8px 14px;"><a href="${src}" style="color:#08363f;">${src}</a></td></tr>
          </table>
          ${lead.notes ? `<div style="background:#fef9e6;border-left:4px solid #d4751c;border-radius:0 8px 8px 0;padding:12px 16px;margin-top:14px;font-size:14px;color:#08363f;"><strong style="font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#a15d10;">Their note</strong><br>${escapeHtml(lead.notes)}</div>` : ''}
          <p style="margin:18px 0 0;text-align:center;"><a href="tel:${escapeHtml(String(lead.phone || '').replace(/[^\d+]/g, ''))}" style="display:inline-block;background:#d4751c;color:#fff;padding:11px 24px;border-radius:999px;text-decoration:none;font-weight:600;font-size:14px;">Call ${ph}</a>
          &nbsp;<a href="mailto:${em}" style="display:inline-block;background:#fff;color:#08363f;padding:9px 22px;border:2px solid #08363f;border-radius:999px;text-decoration:none;font-weight:600;font-size:14px;">Email them</a></p>
        </div>
      </div>`
  });
}

// ===========================================================================
// RESEND: add a contact to the newsletter audience
// ===========================================================================

async function addToResendAudience(email, env) {
  if (!env.RESEND_API_KEY) return Promise.resolve();
  const res = await fetch(`https://api.resend.com/audiences/${RESEND_AUDIENCE_ID}/contacts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${env.RESEND_API_KEY}` },
    body: JSON.stringify({ email, unsubscribed: false })
  });
  // "already exists" is fine — don't throw.
  return res.ok ? res.json() : Promise.resolve();
}

// ===========================================================================
// EMAIL: send formatted lead to installer (unchanged)
// ===========================================================================

async function sendInstallerEmail(lead, installer, env) {
  const instName = escapeHtml((installer.name || '').split(' ')[0] || 'there');
  const subject = `${escapeHtml(lead.firstname)} in ${capitalize(lead.city)} wants a quote — sent via HomePowerRebate`;

  const html = `
    <div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:600px;margin:0 auto;padding:20px;color:#0a2a2e;">
      <div style="background:#08363f;color:white;padding:24px 20px 20px;border-radius:12px 12px 0 0;">
        <div style="font-size:13px;color:#e88a2e;letter-spacing:.06em;text-transform:uppercase;font-weight:700;margin-bottom:8px;">New lead from HomePowerRebate.com</div>
        <h1 style="margin:0;font-size:22px;font-weight:600;">Hi ${instName} — a ${capitalize(lead.city)} homeowner wants your help.</h1>
      </div>

      <div style="background:#faf7f2;padding:24px;border-radius:0 0 12px 12px;border:1px solid #d9d0c1;border-top:none;">
        <p style="font-size:15px;line-height:1.6;color:#1a3d42;margin:0 0 20px;">
          ${escapeHtml(lead.firstname)} used HomePowerRebate's free rebate assessment tool and chose <strong>${escapeHtml(installer.name || '')}</strong> as one of the installers they'd like a quote from. Here's what they're looking for:
        </p>
        <h2 style="margin:0 0 12px;font-size:18px;color:#08363f;">Customer details</h2>
        <table style="width:100%;border-collapse:collapse;">
          <tr><td style="padding:6px 0;color:#1a3d42;width:140px;">Name</td><td style="padding:6px 0;font-weight:600;">${lead.firstname} ${lead.lastname}</td></tr>
          <tr><td style="padding:6px 0;color:#1a3d42;">Email</td><td style="padding:6px 0;font-weight:600;"><a href="mailto:${lead.email}">${lead.email}</a></td></tr>
          <tr><td style="padding:6px 0;color:#1a3d42;">Phone</td><td style="padding:6px 0;font-weight:600;"><a href="tel:${lead.phone}">${lead.phone}</a></td></tr>
          ${lead.postal ? `<tr><td style="padding:6px 0;color:#1a3d42;">Postal code</td><td style="padding:6px 0;font-weight:600;">${lead.postal}</td></tr>` : ''}
          <tr><td style="padding:6px 0;color:#1a3d42;">City</td><td style="padding:6px 0;font-weight:600;">${capitalize(lead.city)}, ${escapeHtml(lead.province || 'BC')}</td></tr>
        </table>

        <h2 style="margin:24px 0 12px;font-size:18px;color:#08363f;">What they want</h2>
        <table style="width:100%;border-collapse:collapse;">
          <tr><td style="padding:6px 0;color:#1a3d42;width:140px;">Upgrades selected</td><td style="padding:6px 0;font-weight:600;">${escapeHtml(lead.upgrades || 'none specified')}</td></tr>
          ${notSpecifiedRow('Power company', formatUtility(lead.utility))}
          ${notSpecifiedRow('Current heating', lead.current_heat)}
          ${notSpecifiedRow('Current water heating', lead.water_heating)}
          ${notSpecifiedRow('Home built', lead.year_built)}
          ${notSpecifiedRow('Income tier', lead.income_tier)}
        </table>

        ${lead.notes ? `<div style="background:#fef9e6;border-left:4px solid #d4751c;padding:14px 16px;border-radius:6px;margin-top:16px;"><strong style="color:#08363f;">In their own words:</strong><br>${escapeHtml(lead.notes)}</div>` : ''}

        <h2 style="margin:24px 0 12px;font-size:18px;color:#08363f;">${lead.estimate_is_city_range ? `Published rebate range for ${escapeHtml(capitalize(lead.city))}` : 'Estimate shown to homeowner'}</h2>
        <div style="background:white;border:1px solid #d9d0c1;border-radius:10px;padding:16px;">
          <div style="font-size:14px;color:#1a3d42;">${lead.estimate_is_city_range ? `Typical ${escapeHtml(capitalize(lead.city))} rebate range (not this homeowner's calculated number):` : `${escapeHtml(provinceContext(lead).programName)} rebates on selection:`}</div>
          <div style="font-size:28px;color:#2d6a4f;font-weight:600;margin:4px 0;">${escapeHtml(lead.estimated_value)}</div>
          ${lead.estimate_is_city_range ? '' : `<div style="font-size:14px;color:#1a3d42;">System cost: <strong>${escapeHtml(lead.total_cost)}</strong> &middot; After rebates: <strong>${escapeHtml(lead.net_cost)}</strong> &middot; 10-year savings: <strong>${escapeHtml(lead.ten_year_savings)}</strong></div>`}
        </div>

        <div style="background:#0a2a2e;color:#faf7f2;padding:20px;border-radius:10px;margin-top:24px;text-align:center;">
          <p style="margin:0 0 8px;font-size:14px;opacity:0.7;">Action required</p>
          <p style="margin:0;font-size:16px;font-weight:600;">Call this homeowner within 1 business day.</p>
          <a href="tel:${lead.phone}" style="display:inline-block;margin-top:14px;background:#d4751c;color:white;padding:12px 24px;border-radius:999px;text-decoration:none;font-weight:600;">Call ${lead.phone}</a>
          <p style="margin:14px 0 0;font-size:12px;opacity:.65;">Prefer email? Just hit reply — it goes straight to ${lead.email}, not to us.</p>
        </div>

        <p style="font-size:13px;color:#6b7d80;text-align:center;margin:22px 0 0;">
          Note: this homeowner may have also requested quotes from a couple of other local installers — that's by design, so they can compare.
        </p>

        <p style="margin:16px 0 0;font-size:12px;color:#1a3d42;">
          Submitted: ${new Date(lead.timestamp).toLocaleString('en-CA', { timeZone: 'America/Vancouver' })}
        </p>

        <div style="border-top:1px solid #d9d0c1;margin-top:24px;padding-top:18px;text-align:center;">
          <p style="margin:0;font-size:13px;color:#6b7d80;">
            Questions about this lead or the partnership? I'm easy to reach.<br>
            <strong style="color:#08363f;">Sam Menard</strong> &middot; HomePowerRebate.com<br>
            <a href="mailto:samuelmenard@gmail.com" style="color:#08363f;">samuelmenard@gmail.com</a>
          </p>
        </div>
      </div>
    </div>
  `;

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate Leads <leads@homepowerrebate.com>',
    to: installer.email,
    cc: installer.cc || undefined,
    bcc: env.OPS_EMAIL || undefined,
    reply_to: lead.email,
    subject,
    html
  });
}

// ===========================================================================
// EMAIL: send ops audit copy for lead (unchanged)
// ===========================================================================

async function sendOpsEmail(lead, env) {
  if (!env.OPS_EMAIL) return Promise.resolve();

  const unassignedWarning = lead.installer_email
    ? ''
    : `<p style="background:#fef3e6;border:1px solid #e8b87a;padding:10px 14px;border-radius:8px;"><strong>⚠️ No installer configured yet for ${lead.city} / ${lead.service}.</strong> This lead was NOT sent to an installer automatically — follow up manually.</p>`;

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <ops@homepowerrebate.com>',
    to: env.OPS_EMAIL,
    subject: `[Lead] ${lead.city} (${lead.service}) - ${lead.firstname} ${lead.lastname} (${lead.estimated_value})`,
    html: `
      ${unassignedWarning}
      <p>New lead routed to <strong>${lead.installer_assigned}</strong>.</p>
      <ul>
        <li><strong>Lead ID:</strong> ${lead.lead_id}</li>
        <li><strong>City:</strong> ${lead.city}</li>
        <li><strong>Service:</strong> ${lead.service}</li>
        <li><strong>Name:</strong> ${lead.firstname} ${lead.lastname}</li>
        <li><strong>Email:</strong> ${lead.email}</li>
        <li><strong>Phone:</strong> ${lead.phone}</li>
        ${lead.postal ? `<li><strong>Postal:</strong> ${lead.postal}</li>` : ''}
        <li><strong>Utility:</strong> ${lead.utility}</li>
        <li><strong>Upgrades wanted:</strong> ${lead.upgrades || 'none specified'}</li>
        <li><strong>Current heat:</strong> ${lead.current_heat}</li>
        <li><strong>Water heating:</strong> ${lead.water_heating}</li>
        <li><strong>Home built:</strong> ${lead.year_built}</li>
        <li><strong>Income tier:</strong> ${lead.income_tier}</li>
        <li><strong>Rebates estimate:</strong> ${lead.estimated_value} &middot; System cost: ${lead.total_cost} &middot; After rebates: ${lead.net_cost}</li>
        ${lead.notes ? `<li><strong>Notes from homeowner:</strong> ${escapeHtml(lead.notes)}</li>` : ''}
        <li><strong>Source:</strong> ${lead.page_url}</li>
      </ul>
    `
  });
}

// ===========================================================================
// EMAIL: confirmation to homeowner for waitlist signup (NEW)
// ===========================================================================
// Warm, brief, no other CTAs. Reaffirms the promise: we won't contact you
// until there's an actual approved installer for your area.

async function sendWaitlistConfirmation(waitlist, env) {
  const html = `
    <div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:560px;margin:0 auto;padding:20px;color:#0a2a2e;">
      <div style="background:#08363f;color:#faf7f2;padding:28px 24px;border-radius:14px 14px 0 0;">
        <div style="font-family:Georgia,serif;font-size:14px;color:#e88a2e;letter-spacing:0.06em;text-transform:uppercase;margin-bottom:10px;">You&rsquo;re on the list</div>
        <h1 style="margin:0;font-family:Georgia,serif;font-size:26px;font-weight:500;line-height:1.2;">We&rsquo;ll email you when we&rsquo;re live in your area.</h1>
      </div>

      <div style="background:#faf7f2;padding:28px 24px;border-radius:0 0 14px 14px;border:1px solid #d9d0c1;border-top:none;">
        <p style="font-size:16px;line-height:1.6;margin:0 0 16px;">
          Thanks for joining the HomePowerRebate waitlist. We&rsquo;ve got you down for <strong>${waitlist.city_name}</strong>${waitlist.postal ? ` (${waitlist.postal})` : ''}.
        </p>
        <p style="font-size:16px;line-height:1.6;margin:0 0 16px;">
          Here&rsquo;s our promise: <strong>we won&rsquo;t contact you again until we have an approved local installer ready to serve your area.</strong> No sales calls. No newsletters. No spam.
        </p>
        <p style="font-size:16px;line-height:1.6;margin:0 0 16px;">
          When we expand to your city, you&rsquo;ll get one email with the link to your local page, a short note about who your matched installer is, and that&rsquo;s it.
        </p>
        <p style="font-size:16px;line-height:1.6;margin:0 0 20px;">
          In the meantime, if you have questions, just hit reply &mdash; this email comes from a real inbox we read.
        </p>

        <div style="background:white;border:1px solid #d9d0c1;border-radius:10px;padding:16px;margin-top:20px;">
          <p style="margin:0;font-size:14px;color:#1a3d42;">
            <strong style="color:#08363f;">Already in one of our 11 cities?</strong><br>
            We currently serve Abbotsford, Chilliwack, Kamloops, Kelowna, Nanaimo, Prince George, Squamish, Surrey, Vancouver, Vernon, and Victoria. If your home is in one of those, you can skip the wait &mdash; <a href="https://homepowerrebate.com/ca/bc" style="color:#08363f;border-bottom:1px solid #d4751c;text-decoration:none;font-weight:600;">pick your city here</a>.
          </p>
        </div>

        <p style="margin:24px 0 0;font-size:12px;color:#6b7d80;text-align:center;">
          HomePowerRebate &middot; Independent installer matching service<br>
          Not affiliated with BC Hydro &middot; <a href="https://homepowerrebate.com" style="color:#6b7d80;">homepowerrebate.com</a>
        </p>
      </div>
    </div>
  `;

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <hello@homepowerrebate.com>',
    to: waitlist.email,
    subject: `You're on the HomePowerRebate waitlist`,
    html
  });
}

// ===========================================================================
// EMAIL: confirmation to homeowner after lead submission (NEW)
// ===========================================================================
// Warm confirmation that we got their info and an installer will contact them soon.

async function sendLeadConfirmation(lead, installer, env) {
  if (!env.RESEND_API_KEY) return Promise.resolve();

  const installerLine = installer
    ? `<p style="font-size:16px;line-height:1.6;margin:0 0 16px;">We've matched you with <strong>${installer.name}</strong>, and they'll reach out within 1 business day at <strong>${lead.phone}</strong> or <strong>${lead.email}</strong>.</p>`
    : '';

  const nextSteps = installer
    ? `<li>Installer reviews your assessment (today)</li>
       <li>Calls or emails you with personalized quotes (within 1 business day)</li>
       <li>You compare and decide (no pressure — we don't get paid if you don't)</li>`
    : `<li>Browse verified ${escapeHtml(capitalize(lead.city))} installers below</li>
       <li>Reach out directly for quotes — no waiting on a match</li>
       <li>Compare and decide (no pressure — we don't get paid if you don't)</li>`;

  const html = `
    <div style="font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:560px;margin:0 auto;padding:20px;color:#0a2a2e;">
      <div style="background:#08363f;color:#faf7f2;padding:28px 24px;border-radius:14px 14px 0 0;">
        <div style="font-family:Georgia,serif;font-size:14px;color:#e88a2e;letter-spacing:0.06em;text-transform:uppercase;margin-bottom:10px;">We got it</div>
        <h1 style="margin:0;font-family:Georgia,serif;font-size:26px;font-weight:500;line-height:1.2;">Your retrofit assessment is submitted.</h1>
      </div>

      <div style="background:#faf7f2;padding:28px 24px;border-radius:0 0 14px 14px;border:1px solid #d9d0c1;border-top:none;">
        <p style="font-size:16px;line-height:1.6;margin:0 0 16px;">
          Thanks for taking the HomePowerRebate assessment. We've logged your information for <strong>${capitalize(lead.city)}</strong>.
        </p>

        ${installerLine}

        <h2 style="font-size:18px;color:#08363f;margin:24px 0 12px;"><strong>Your assessment summary</strong></h2>
        <div style="background:white;border:1px solid #d9d0c1;border-radius:10px;padding:16px;margin-bottom:16px;">
          <table style="width:100%;border-collapse:collapse;font-size:14px;">
            <tr><td style="padding:8px 0;color:#1a3d42;font-weight:600;width:45%;">${lead.estimate_is_city_range ? `Typical rebate range in ${escapeHtml(capitalize(lead.city))}` : `${escapeHtml(provinceContext(lead).programName)} rebates on selection`}:</td><td style="padding:8px 0;color:#2d6a4f;font-weight:700;font-size:18px;">${escapeHtml(lead.estimated_value)}</td></tr>
            ${lead.estimate_is_city_range ? '' : `<tr><td style="padding:8px 0;color:#1a3d42;">System cost / after rebates:</td><td style="padding:8px 0;font-weight:600;">${escapeHtml(lead.total_cost)} / ${escapeHtml(lead.net_cost)}</td></tr>`}
            <tr><td style="padding:8px 0;color:#1a3d42;">Upgrades selected:</td><td style="padding:8px 0;font-weight:600;">${escapeHtml(lead.upgrades || 'none specified')}</td></tr>
            ${lead.current_heat && lead.current_heat.toLowerCase() !== 'not specified' ? `<tr><td style="padding:8px 0;color:#1a3d42;">Current heating:</td><td style="padding:8px 0;font-weight:600;">${escapeHtml(capitalize(String(lead.current_heat)))}</td></tr>` : ''}
            ${lead.utility && lead.utility.toLowerCase() !== 'not specified' ? `<tr><td style="padding:8px 0;color:#1a3d42;">Utility:</td><td style="padding:8px 0;font-weight:600;">${escapeHtml(formatUtility(lead.utility))}</td></tr>` : ''}
          </table>
        </div>

        ${fullRebateBreakdownHtml(cityRebateLookup(lead))}

        <div style="background:white;border-left:4px solid #2d6a4f;padding:16px;margin:24px 0;border-radius:6px;">
          <p style="margin:0;font-size:15px;color:#08363f;"><strong>What happens next:</strong></p>
          <ol style="margin:8px 0 0;padding-left:20px;font-size:15px;color:#1a3d42;">
            ${nextSteps}
          </ol>
        </div>

        <p style="font-size:15px;line-height:1.6;margin:0 0 10px;"><a href="${installersUrl(lead)}" style="display:inline-block;padding:12px 20px;background:#08363f;color:#fff;border-radius:8px;text-decoration:none;font-weight:600;">Browse ${escapeHtml(capitalize(lead.city))} installers yourself →</a></p>
        <p style="font-size:15px;line-height:1.6;margin:0 0 12px;"><a href="${stackingCalculatorUrl(lead)}" style="color:#08363f;text-decoration:underline;">Or see how these rebates stack with other upgrades →</a></p>

        ${learnMoreBlock(lead)}

        <div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:10px;padding:16px;margin-top:20px;">
          <p style="margin:0 0 8px;font-size:14px;color:#166534;">
            <strong>Questions${installer ? ' before they call' : ''}?</strong> Just reply to this email. We read everything.
          </p>
          ${installer
            ? `<p style="margin:0;font-size:14px;color:#166534;"><strong>Watch your email and phone</strong> for contact from <strong>${installer.name}</strong>. Add leads@homepowerrebate.com to your contacts so we don't land in spam.</p>`
            : ''}
        </div>

        <p style="margin:24px 0 0;font-size:12px;color:#6b7d80;text-align:center;">
          HomePowerRebate &middot; Independent installer matching service<br>
          <a href="https://homepowerrebate.com" style="color:#6b7d80;">homepowerrebate.com</a>
        </p>
      </div>
    </div>
  `;

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate Leads <leads@homepowerrebate.com>',
    to: lead.email,
    subject: installer
      ? `Your HomePowerRebate assessment is submitted — ${capitalize(lead.city)} installer standing by`
      : `Your HomePowerRebate assessment is submitted — ${capitalize(lead.city)} rebates inside`,
    html
  });
}

// ===========================================================================
// EMAIL: ops alert for waitlist signup (NEW)
// ===========================================================================
// Lighter than the lead alert. Lets you spot demand patterns by city.

async function sendOpsWaitlistAlert(waitlist, env) {
  if (!env.OPS_EMAIL) return Promise.resolve();

  return resendEmail(env.RESEND_API_KEY, {
    from: 'HomePowerRebate <ops@homepowerrebate.com>',
    to: env.OPS_EMAIL,
    subject: `[Waitlist] ${waitlist.city_name}${waitlist.postal ? ' / ' + waitlist.postal : ''}`,
    html: `
      <p>New waitlist signup.</p>
      <ul>
        <li><strong>Waitlist ID:</strong> ${waitlist.waitlist_id}</li>
        <li><strong>City entered:</strong> ${waitlist.city_name}</li>
        <li><strong>Postal:</strong> ${waitlist.postal || '(not provided)'}</li>
        <li><strong>Email:</strong> ${waitlist.email}</li>
        <li><strong>List:</strong> ${waitlist.list}</li>
        <li><strong>Source page:</strong> ${waitlist.page_url}</li>
        <li><strong>Referrer:</strong> ${waitlist.referrer}</li>
        <li><strong>Submitted:</strong> ${new Date(waitlist.timestamp).toLocaleString('en-CA', { timeZone: 'America/Vancouver' })}</li>
      </ul>
      <p style="font-size:12px;color:#666;">Watch for clusters by city &mdash; these are demand signals for partnership expansion.</p>
    `
  });
}

// ===========================================================================
// SHEET: log to Google Sheet via Apps Script webhook (unchanged signature)
// ===========================================================================
// Both leads and waitlist entries POST to the same webhook. The payload's
// `record_type` field tells the Apps Script which tab to write to.

async function logToSheet(record, env) {
  if (!env.GSHEET_WEBHOOK_URL) return Promise.resolve();

  // Google Sheets runs any cell that starts with = + - or @ as a formula, and these values come from public forms.
  // A leading apostrophe makes Sheets keep the cell as plain text (the apostrophe itself is not shown).
  const safe = {};
  for (const [k, v] of Object.entries(record)) {
    safe[k] = typeof v === 'string' && /^[=+\-@\t\r]/.test(v) ? `'${v}` : v;
  }
  // Optional shared secret: set GSHEET_WEBHOOK_SECRET here and SHARED_SECRET in the Apps Script to the same value,
  // and the script refuses rows from anyone else who learns the webhook URL.
  if (env.GSHEET_WEBHOOK_SECRET) safe.webhook_secret = env.GSHEET_WEBHOOK_SECRET;

  return fetch(env.GSHEET_WEBHOOK_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(safe)
  });
}

// ===========================================================================
// HELPERS (unchanged)
// ===========================================================================

async function resendEmail(apiKey, params) {
  if (!apiKey) throw new Error('RESEND_API_KEY not configured');

  const body = {
    from: params.from,
    to: params.to,
    subject: params.subject,
    html: params.html
  };
  if (params.cc) body.cc = params.cc;
  if (params.bcc) body.bcc = params.bcc;
  if (params.reply_to) body.reply_to = params.reply_to;
  if (params.headers) body.headers = params.headers;

  const response = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${apiKey}`
    },
    body: JSON.stringify(body)
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(`Resend failed: ${response.status} ${text}`);
  }
  return response.json();
}

// Up to 100 emails in one request (the monthly update). Throws if Resend refuses the batch.
async function resendBatch(apiKey, emails) {
  if (!apiKey) throw new Error('RESEND_API_KEY not configured');
  const response = await fetch('https://api.resend.com/emails/batch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${apiKey}` },
    body: JSON.stringify(emails)
  });
  if (!response.ok) throw new Error(`Resend batch failed: ${response.status} ${await response.text()}`);
  return response.json();
}

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json', ...CORS_HEADERS }
  });
}

function cleanString(s) {
  return String(s || '').trim().replace(/[\r\n\t]/g, ' ').slice(0, 500);
}

// Retrofit-assessment checkbox IDs -> plain-language labels for anything
// shown to a homeowner, installer, or in ops email. No acronyms — spell
// everything out (e.g. "Heat Recovery Ventilator", not "HRV").
const UPGRADE_LABELS = {
  electrical: 'Electrical Panel Upgrade',
  insulation: 'Insulation and Air Sealing',
  solar: 'Solar Panels',
  battery: 'Home Battery',
  heatpump: 'Heat Pump (Space Heating)',
  hphw: 'Heat Pump Water Heater',
  thermostat: 'Smart Thermostat',
  hrv: 'Heat Recovery Ventilator',
  evcharger: 'Electric Vehicle Charger'
};

function formatUpgrades(raw) {
  const items = Array.isArray(raw)
    ? raw
    : String(raw || '').split(',').map(s => s.trim()).filter(Boolean);
  return items.map(id => UPGRADE_LABELS[id.toLowerCase()] || cleanString(id)).join(', ');
}

// Escape user-supplied values before putting them in notification email HTML.
function escapeHtml(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
  });
}

// (312) 555-0100 for 10-digit North American numbers; anything else is shown as typed.
function formatPhone(raw) {
  const d = String(raw || '').replace(/\D/g, '');
  const n = d.length === 11 && d[0] === '1' ? d.slice(1) : d;
  return n.length === 10 ? `(${n.slice(0, 3)}) ${n.slice(3, 6)}-${n.slice(6)}` : String(raw || '');
}

function capitalize(s) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

// Skips a details-table row entirely instead of printing "Not specified" —
// less noise for the installer than a row that carries no information.
function notSpecifiedRow(label, value) {
  if (!value || String(value).toLowerCase() === 'not specified') return '';
  return `<tr><td style="padding:6px 0;color:#1a3d42;width:140px;">${escapeHtml(label)}</td><td style="padding:6px 0;font-weight:600;">${escapeHtml(String(value))}</td></tr>`;
}

function formatUtility(u) {
  return ({
    bchydro: 'BC Hydro',
    fortisbc: 'FortisBC',
    newwest: 'New Westminster Electric',
    other: 'Unsure / Other'
  })[u] || u;
}

function formatHomeType(h) {
  return ({
    detached: 'Detached house',
    duplex: 'Duplex / townhouse / row home',
    strata: 'Condo / apartment',
    mobile: 'Mobile home'
  })[h] || h;
}

function formatBill(b) {
  return ({
    '100': 'Under $100',
    '150': '$100 to $200',
    '250': '$200 to $300',
    '400': 'Over $300'
  })[String(b)] || `$${b}`;
}
