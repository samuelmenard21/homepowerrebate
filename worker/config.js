import REGION_DATA from '../data/regions.json';
import ALLOWED_INSTALLER_EMAILS from '../installers/allowed-installer-emails.json';

// Generated from scripts/all-rebates-consolidated.csv — every homeowner
// city page and installer-directory city (installers/index.html's *_CITIES
// arrays) needs a matching row here, or homeowner emails for that city fall
// back to "not specified" instead of real rebate figures. When a new
// city/state/province goes live, add a CSV row, regenerate this JSON, and
// add a PROVINCE_CONTEXT entry below for any new region.

// Region lists come from data/regions.json (the site's one list of regions), so a new region works here without editing this file.
export const REGION_LIST = REGION_DATA.regions;
export const CA_PROVINCES = new Set(REGION_LIST.filter(r => r.country === 'ca').map(r => r.abbr));
export const US_STATE_CODES = new Set(REGION_LIST.filter(r => r.country === 'us').map(r => r.abbr));
// Every installer email we list (written by scripts/build_installer_rankings.py).
// /estimate-lead only emails a homeowner-selected installer whose address is on
// this list, so the route can't be used to send mail to arbitrary addresses.
export const ALLOWED_INSTALLER_SET = new Set(ALLOWED_INSTALLER_EMAILS.map(e => String(e).toLowerCase()));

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

export const INSTALLER_ROUTING = {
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

export const CORS_HEADERS = {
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
export const OUTCOME_CATEGORIES = [
  'heat-pump', 'solar', 'battery', 'insulation',
  'water-heater', 'windows', 'ev-charger', 'thermostat'
];
export const MIN_SAMPLE = 5;

// Open submissions (no booking/lead required — anyone who did the work can
// share it, same as a salary-sharing site) means plausibility bounds are the
// main defense against joke/bot entries skewing an average. Ranges are
// deliberately wide (installed cost before rebates, CAD/USD both live here).
export const PLAUSIBLE_COST_RANGE = {
  'heat-pump': [2000, 35000],
  'solar': [3000, 60000],
  'battery': [3000, 40000],
  'insulation': [500, 25000],
  'water-heater': [500, 15000],
  'windows': [1000, 40000],
  'ev-charger': [300, 8000],
  'thermostat': [50, 1500]
};
export const MAX_SUBMISSIONS_PER_EMAIL_PER_DAY = 3;

// For local testing, uncomment:
// CORS_HEADERS['Access-Control-Allow-Origin'] = '*';

// Resend audience for the newsletter / list-building (not secret — the API key is).
export const RESEND_AUDIENCE_ID = 'c8b63b68-01ad-4727-a62e-2484dbe25ae9';
