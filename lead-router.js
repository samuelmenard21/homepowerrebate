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

// The Worker is split by job into worker/*.js (config, router, forms, newsletter, alerts,
// followup, homeowner-email, estimate-outcomes, installer-email, util). This file only
// wires the fetch and scheduled handlers.
import { runLeadFollowupQueue } from './worker/followup.js';
import { runDripQueue, runMonthlyNewsletter, runWeeklySummary } from './worker/newsletter.js';
import { cleanRateLimits, handleFetch } from './worker/router.js';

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
