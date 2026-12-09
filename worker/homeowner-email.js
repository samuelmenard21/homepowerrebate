import CITY_REBATE_LOOKUP from '../city-rebate-lookup.json';
import { cityAmountFor } from '../lib/quote-service.js';
import { CA_PROVINCES, CORS_HEADERS } from './config.js';
import { computeComparison } from './estimate-outcomes.js';
import { PLAN_CATEGORY_KEY } from './newsletter.js';
import { capitalize, escapeHtml, resendEmail } from './util.js';

export function htmlResponse(bodyHtml, status) {
  return new Response(
    `<!doctype html><html><head><title>HomePowerRebate</title><meta name="viewport" content="width=device-width, initial-scale=1"></head>
     <body style="font-family:-apple-system,sans-serif;max-width:520px;margin:60px auto;color:#08363f;padding:0 20px;">
       ${bodyHtml}
       <p style="margin-top:32px;font-size:12px;color:#6b7d80;text-align:center;"><a href="https://homepowerrebate.com" style="color:#6b7d80;">homepowerrebate.com</a></p>
     </body></html>`,
    { status, headers: { 'Content-Type': 'text/html; charset=utf-8', ...CORS_HEADERS } }
  );
}

export function dripEmailFooter(sub) {
  const unsubUrl = `https://leads.homepowerrebate.com/unsubscribe?id=${sub.id}`;
  return `
    <p style="margin:24px 0 0;font-size:12px;color:#6b7d80;text-align:center;">
      HomePowerRebate &middot; Independent installer matching service<br>
      <a href="https://homepowerrebate.com" style="color:#6b7d80;">homepowerrebate.com</a> &middot; <a href="https://www.youtube.com/@HomePowerRebate" style="color:#6b7d80;">YouTube</a> &middot; <a href="https://www.linkedin.com/company/homepowerrebate/" style="color:#6b7d80;">LinkedIn</a> &middot; <a href="${unsubUrl}" style="color:#6b7d80;">Unsubscribe</a>
    </p>`;
}

// Province-specific "learn more" links + the program name used in copy.
// Every entry points at a real, published guide — never invent a link here.
export const PROVINCE_CONTEXT = {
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
export function provinceContext(sub) {
  const code = String(sub.province || 'BC').toUpperCase();
  if (PROVINCE_CONTEXT[code]) return PROVINCE_CONTEXT[code];
  const path = CA_PROVINCES.has(code) ? `ca/${code.toLowerCase()}` : `us/${code.toLowerCase()}`;
  return { programName: 'Local utility and state', links: [{ href: `https://homepowerrebate.com/${path}/`, label: 'Home Energy Rebates in Your Area' }] };
}

// Looks up the city's published heat-pump rebate range so the recap email can
// show a real number even when the triggering form (e.g. the homepage
// quick-capture widget) never collected sub.estimate. Keyed on the same
// province/city pairing used across the site's city pages.
export function normalizeCityKey(s) {
  return String(s || '').toLowerCase().replace(/[.,]/g, '').replace(/\s+/g, ' ').trim();
}

export function cityRebateLookup(sub) {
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
export function applyCityRebateFallback(record, province, city, service) {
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
export const BC_18_CITIES = ['abbotsford', 'burnaby', 'chilliwack', 'coquitlam', 'fort st john', 'kamloops', 'kelowna', 'langley', 'maple ridge', 'nanaimo', 'penticton', 'prince george', 'richmond', 'squamish', 'surrey', 'vancouver', 'vernon', 'victoria'];

export const LOCALIZED_BLOG_TOPICS = [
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
export function localizedBlogLinksFor(sub) {
  const province = String(sub.province || 'BC').toUpperCase();
  const cityKey = normalizeCityKey(sub.city);
  if (!cityKey) return [];
  const cityName = capitalize(sub.city);
  const slug = citySlug(sub.city);
  return LOCALIZED_BLOG_TOPICS
    .filter(t => t.region === province && t.cities.includes(cityKey))
    .map(t => ({ href: t.urlFor(slug), label: t.titleFor(cityName) }));
}

export function learnMoreBlock(sub) {
  const ctx = provinceContext(sub);
  const localLinks = localizedBlogLinksFor(sub);
  const links = [...localLinks, ...ctx.links, ...(CA_PROVINCES.has(String(sub.province || 'BC').toUpperCase()) ? [{ href: 'https://homepowerrebate.com/blog/canada-provinces-ranked-home-energy-rebates/', label: 'How Every Province Compares' }] : [])];
  return `
    <div style="margin:20px 0 0;padding-top:16px;border-top:1px solid #d9d0c1;">
      <p style="margin:0 0 8px;font-size:12px;color:#6b7d80;text-transform:uppercase;letter-spacing:0.04em;">Worth reading next</p>
      ${links.map(l => `<a href="${l.href}" style="display:block;font-size:14px;color:#08363f;text-decoration:underline;margin-bottom:4px;">${escapeHtml(l.label)} →</a>`).join('')}
    </div>`;
}

export function getQuotesUrl(sub) {
  return `https://homepowerrebate.com/get-quotes/?city=${encodeURIComponent(sub.city || '')}&province=${encodeURIComponent(String(sub.province || 'BC').toUpperCase())}`;
}

// Matches the id="{region}-{city-slug}" anchors on /installers/ (see
// installers/index.html's directory-city sections) so the recap email can
// deep-link straight to this homeowner's city instead of the top of a
// 765+-installer page.
export function citySlug(s) {
  return String(s || '').toLowerCase().replace(/[.]/g, '').trim().replace(/\s+/g, '-');
}

// Provinces use /ca/{province}/{city}; US states use /us/{state}/{city}.

export function stackingCalculatorUrl(sub) {
  const province = String(sub.province || 'BC').toUpperCase();
  const country = CA_PROVINCES.has(province) ? 'ca' : 'us';
  const city = citySlug(sub.city);
  return city
    ? `https://homepowerrebate.com/stacking-calculator/${country}/${citySlug(province)}/${city}/`
    : 'https://homepowerrebate.com/stacking-calculator/';
}

export function installersUrl(sub) {
  const region = citySlug(sub.province || 'BC');
  const city = citySlug(sub.city);
  // Ranked list page for the city and the first service they picked that has one (default heat pump).
  const svc = (sub.upgrades || []).find(u => ['heat-pump', 'solar', 'battery', 'insulation'].includes(u)) || 'heat-pump';
  return city ? `https://homepowerrebate.com/installers/${region}/${city}/${svc}/` : 'https://homepowerrebate.com/installers/';
}

export function calculatorUrl(sub) {
  const region = citySlug(sub.province || 'BC');
  const city = citySlug(sub.city);
  const plan = (sub.upgrades || []).filter(u => u !== 'windows');
  const q = [city ? 'city=' + encodeURIComponent(city) : '', plan.length ? 'plan=' + plan.join(',') : ''].filter(Boolean).join('&');
  return `https://homepowerrebate.com/calculator/${region}/${q ? '?' + q : ''}`;
}

// Every published rebate category for this city (see the HPR 8-category
// standard), used to give the recap email a full breakdown instead of just
// the one program that happened to trigger the fallback.
export const REBATE_CATEGORY_LABELS = {
  heat_pump: 'Heat pump',
  solar: 'Solar panels',
  battery: 'Battery storage',
  water_heater: 'Heat pump water heater',
  insulation: 'Insulation',
  windows: 'Windows & doors',
  ev_charger: 'EV charger',
  thermostat: 'Smart thermostat'
};

export function fullRebateBreakdownHtml(cityData, picked) {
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

export async function sendResultsRecapEmail(sub, env) {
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

export async function sendLocalComparisonEmail(sub, env) {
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

export async function sendLockInEmail(sub, env) {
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
