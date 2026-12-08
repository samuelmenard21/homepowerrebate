// Run: node tests/quote-service.test.mjs
import assert from 'node:assert/strict';
const { quoteService, serviceInfo, cityAmountFor, QUOTE_SERVICES } = await import('../lib/quote-service.js');

// Every service the site's quote forms send is kept, not turned into heat-pump.
for (const s of ['heat-pump', 'solar', 'battery', 'insulation']) assert.equal(quoteService(s), s, s);
assert.equal(quoteService('Insulation '), 'insulation', 'case and spaces');
// Unknown, empty and inherited-property values fall back to heat-pump.
for (const s of ['energy-advisor', 'water-heater', '', undefined, null, 'constructor', '__proto__', 'toString']) {
  assert.equal(quoteService(s), 'heat-pump', String(s));
}
assert.equal(serviceInfo('battery').label, 'home battery');
assert.equal(serviceInfo('nonsense').title, 'Heat pump');

const city = {
  heat_pump_rebate: 'HP range',
  categories: { heat_pump: 'HP cat', solar: '$1,000-$5,000', battery: '$1,500-$5,000', insulation: 'Up to $5,500' }
};
assert.equal(cityAmountFor(city, 'heat-pump'), 'HP range', 'heat pump keeps heat_pump_rebate');
assert.equal(cityAmountFor(city, 'solar'), '$1,000-$5,000');
assert.equal(cityAmountFor(city, 'battery'), '$1,500-$5,000');
assert.equal(cityAmountFor(city, 'insulation'), 'Up to $5,500');
assert.equal(cityAmountFor({ categories: {} }, 'battery'), 'not specified', 'missing category');
assert.equal(cityAmountFor(null, 'solar'), 'not specified', 'no city');
assert.equal(Object.keys(QUOTE_SERVICES).length, 4);
console.log('quote-service: ok');
