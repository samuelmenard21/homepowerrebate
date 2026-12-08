// Services a homeowner can request an installer quote for (profile and ranking pages send one of these).
// Anything else is treated as heat-pump, the Worker's old behaviour. `cat` is the key in city-rebate-lookup.json `categories`.
export const QUOTE_SERVICES = {
  'heat-pump': { label: 'heat pump', title: 'Heat pump', cat: 'heat_pump' },
  solar: { label: 'solar', title: 'Solar', cat: 'solar' },
  battery: { label: 'home battery', title: 'Home battery', cat: 'battery' },
  insulation: { label: 'insulation', title: 'Insulation', cat: 'insulation' }
};

export function quoteService(value) {
  const s = String(value || '').toLowerCase().trim();
  return Object.prototype.hasOwnProperty.call(QUOTE_SERVICES, s) ? s : 'heat-pump';
}

export function serviceInfo(value) {
  return QUOTE_SERVICES[quoteService(value)];
}

// The published amount for this service in one city record (a city-rebate-lookup.json row), or 'not specified'.
// Heat pump keeps using heat_pump_rebate, as before.
export function cityAmountFor(cityData, service) {
  if (!cityData) return 'not specified';
  const info = serviceInfo(service);
  const value = info.cat === 'heat_pump' ? cityData.heat_pump_rebate : (cityData.categories || {})[info.cat];
  return value ? String(value) : 'not specified';
}
