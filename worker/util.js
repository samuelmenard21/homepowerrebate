import { CORS_HEADERS } from './config.js';

// ===========================================================================
// SHEET: log to Google Sheet via Apps Script webhook (unchanged signature)
// ===========================================================================
// Both leads and waitlist entries POST to the same webhook. The payload's
// `record_type` field tells the Apps Script which tab to write to.

export async function logToSheet(record, env) {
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

export async function resendEmail(apiKey, params) {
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
export async function resendBatch(apiKey, emails) {
  if (!apiKey) throw new Error('RESEND_API_KEY not configured');
  const response = await fetch('https://api.resend.com/emails/batch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${apiKey}` },
    body: JSON.stringify(emails)
  });
  if (!response.ok) throw new Error(`Resend batch failed: ${response.status} ${await response.text()}`);
  return response.json();
}

export function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json', ...CORS_HEADERS }
  });
}

export function cleanString(s) {
  return String(s || '').trim().replace(/[\r\n\t]/g, ' ').slice(0, 500);
}

// Retrofit-assessment checkbox IDs -> plain-language labels for anything
// shown to a homeowner, installer, or in ops email. No acronyms — spell
// everything out (e.g. "Heat Recovery Ventilator", not "HRV").
export const UPGRADE_LABELS = {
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

export function formatUpgrades(raw) {
  const items = Array.isArray(raw)
    ? raw
    : String(raw || '').split(',').map(s => s.trim()).filter(Boolean);
  return items.map(id => UPGRADE_LABELS[id.toLowerCase()] || cleanString(id)).join(', ');
}

// Escape user-supplied values before putting them in notification email HTML.
export function escapeHtml(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
  });
}

// (312) 555-0100 for 10-digit North American numbers; anything else is shown as typed.
export function formatPhone(raw) {
  const d = String(raw || '').replace(/\D/g, '');
  const n = d.length === 11 && d[0] === '1' ? d.slice(1) : d;
  return n.length === 10 ? `(${n.slice(0, 3)}) ${n.slice(3, 6)}-${n.slice(6)}` : String(raw || '');
}

export function capitalize(s) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

// Skips a details-table row entirely instead of printing "Not specified" —
// less noise for the installer than a row that carries no information.
export function notSpecifiedRow(label, value) {
  if (!value || String(value).toLowerCase() === 'not specified') return '';
  return `<tr><td style="padding:6px 0;color:#1a3d42;width:140px;">${escapeHtml(label)}</td><td style="padding:6px 0;font-weight:600;">${escapeHtml(String(value))}</td></tr>`;
}

export function formatUtility(u) {
  return ({
    bchydro: 'BC Hydro',
    fortisbc: 'FortisBC',
    newwest: 'New Westminster Electric',
    other: 'Unsure / Other'
  })[u] || u;
}

export function formatHomeType(h) {
  return ({
    detached: 'Detached house',
    duplex: 'Duplex / townhouse / row home',
    strata: 'Condo / apartment',
    mobile: 'Mobile home'
  })[h] || h;
}

export function formatBill(b) {
  return ({
    '100': 'Under $100',
    '150': '$100 to $200',
    '250': '$200 to $300',
    '400': 'Over $300'
  })[String(b)] || `$${b}`;
}
