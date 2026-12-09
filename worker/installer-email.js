import { serviceInfo } from '../lib/quote-service.js';
import { RESEND_AUDIENCE_ID } from './config.js';
import { cityRebateLookup, citySlug, fullRebateBreakdownHtml, installersUrl, learnMoreBlock, provinceContext, stackingCalculatorUrl } from './homeowner-email.js';
import { capitalize, escapeHtml, formatPhone, formatUtility, notSpecifiedRow, resendEmail } from './util.js';

// ===========================================================================
// EMAIL: compact installer + ops notifications for estimate leads
// ===========================================================================

export async function sendEstimateInstallerEmail(lead, installer, env) {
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

export async function sendOpsEstimateLead(lead, env) {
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

export async function addToResendAudience(email, env) {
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

export async function sendInstallerEmail(lead, installer, env) {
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

export async function sendOpsEmail(lead, env) {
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

export async function sendWaitlistConfirmation(waitlist, env) {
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

export async function sendLeadConfirmation(lead, installer, env) {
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

export async function sendOpsWaitlistAlert(waitlist, env) {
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
