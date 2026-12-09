import { handleAlertCount, handleAlertSeen, handleAlertSignup, handleQuizStat, handleQuizStats, handleResendWebhook, handleUnsubscribe } from './alerts.js';
import { CORS_HEADERS } from './config.js';
import { handleEstimateLead, handleOutcomeCompare, handleOutcomeSubmit } from './estimate-outcomes.js';
import { handleLeadFollowupResponse } from './followup.js';
import { handleAdminSend, handleContactSubmit, handleInstallerSurvey, handleLeadSubmit, handleWaitlistSubmit } from './forms.js';
import { handleNewsletter } from './newsletter.js';
import { jsonResponse } from './util.js';

// ===========================================================================
// MAIN HANDLER — path-based router
// ===========================================================================


// POST routes that only bump an anonymous counter (one per page view or quiz answer), so they get a looser limit.
export const PING_ROUTES = new Set(['/alert/seen', '/quiz/stat']);

// Exact per-visitor and per-recipient caps on form routes (table rate_limits, schema-ratelimit.sql).
// ipPerMinute/ipPerDay: one visitor. emailPerDay: form posts naming the same email address, from anyone,
// so nobody can make us send one person a pile of confirmation emails.
export const STRICT_LIMITS = { ipPerMinute: 8, ipPerDay: 60, emailPerDay: 6 };

// Counts one hit for `key` and says whether it is still within `limit`. The key is stored only as a hash, so the
// table never holds an IP or email address, and rows are deleted after they expire (cleanRateLimits, daily cron).
// If the table is missing or the database errors, the request is allowed: a broken counter must never lose a lead.
export async function strictLimitOk(env, key, limit, ttlSeconds) {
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

export async function cleanRateLimits(env) {
  if (!env.OUTCOMES_DB) return;
  try {
    await env.OUTCOMES_DB.prepare('DELETE FROM rate_limits WHERE expires < ?').bind(Math.floor(Date.now() / 1000)).run();
  } catch (e) { console.error('rate_limits cleanup failed:', e?.message || e); }
}

export async function handleFetch(request, env, ctx) {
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
export async function turnstileOk(request, env) {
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
