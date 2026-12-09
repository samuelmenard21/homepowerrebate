import { quoteService } from '../lib/quote-service.js';
import { ALLOWED_INSTALLER_SET, INSTALLER_ROUTING, MAX_SUBMISSIONS_PER_EMAIL_PER_DAY, MIN_SAMPLE, OUTCOME_CATEGORIES, PLAUSIBLE_COST_RANGE } from './config.js';
import { trackLeadForFollowup } from './followup.js';
import { applyCityRebateFallback } from './homeowner-email.js';
import { addToResendAudience, sendEstimateInstallerEmail, sendOpsEstimateLead } from './installer-email.js';
import { startResultsDrip } from './newsletter.js';
import { capitalize, cleanString, escapeHtml, formatUpgrades, jsonResponse, logToSheet, resendEmail } from './util.js';

// ===========================================================================
// ROUTE 4 — /estimate-lead (a referral: adds name + phone to an estimate)
// ===========================================================================
// The second tier of the assessment widget. Once a subscriber adds their
// name + phone, they become an installer-ready referral: routed to the
// matched heat-pump installer (or ops if none/placeholder), logged to the
// Sheet as a 'lead', and kept on the Resend list.

export async function handleEstimateLead(request, env) {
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

export async function handleOutcomeSubmit(request, env) {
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

export async function handleOutcomeCompare(request, env) {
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

export async function computeComparison(env, category, city, province, netCostForPercentile) {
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

export async function tierStats(env, scope, category, whereClause, binds) {
  const row = await env.OUTCOMES_DB.prepare(
    `SELECT COUNT(*) AS n, AVG(net_cost) AS avg_net FROM outcomes WHERE category = ? AND ${whereClause}`
  ).bind(category, ...binds).first();
  return { scope, n: row?.n || 0, avgNet: row?.avg_net || 0 };
}

// Derive a privacy-safe area code from a full postal/zip code. Canadian FSA
// (first 3 chars, e.g. "V6B") or US ZIP3 (first 3 digits, e.g. "021") —
// never store the full code.
export function extractFsa(postal, province) {
  const raw = String(postal || '').toUpperCase().replace(/\s/g, '');
  if (String(province).toUpperCase() === 'MA') {
    return /^\d{5}$/.test(raw) ? raw.slice(0, 3) : null;
  }
  return /^[A-Z]\d[A-Z]\d[A-Z]\d$/.test(raw) ? raw.slice(0, 3) : null;
}

export async function sendOpsOutcomeAlert(record, env) {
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
