import assert from 'node:assert/strict';
import { test } from 'node:test';
import { amount, compact, destinations, lookupTarget, measurements, serving, transition } from './presentation';
import { colors, verdictStyle } from './theme';

test('name search and exact barcode lookup keep leading zero and backend validation', () => {
  assert.equal(lookupTarget(' x '), null);
  assert.equal(lookupTarget('20 20'), 'Search');
  assert.equal(lookupTarget('cookie'), 'Search');
  for (const digits of [8, 12, 13]) assert.equal(lookupTarget('0'.repeat(digits)), 'Result');
  assert.equal(lookupTarget('123456789'), 'Search');
});

test('dock stays on current route and avoids sibling stack loops', () => {
  assert.equal(new Set(destinations).size, 5);
  for (const route of destinations) assert.equal(transition(route, route), 'stay');
  assert.equal(transition('Home', 'History'), 'push');
  assert.equal(transition('Search', 'History'), 'replace');
  assert.equal(transition('History', 'Search'), 'replace');
  assert.equal(transition('History', 'Home'), 'root');
  assert.equal(transition('History', 'Scan'), 'push');
});

test('zero, missing, tiny and uncertain measurements remain distinguishable', () => {
  for (const value of [null, undefined, NaN, -2, Infinity]) assert.equal(amount(value, 'g'), 'Unavailable');
  assert.equal(amount(0, 'mg'), '0 mg');
  assert.equal(amount(0.001, 'g'), '<0.01 g');
  assert.equal(amount(15, 'g', 0.25), '3.75 g');
  assert.equal(serving({ is_drink: true, serving_size_g: 30 }), null);
  assert.equal(serving({ is_drink: false, serving_size_g: 30 }), 30);
  assert.equal(serving({ is_drink: false }), null);
  assert.equal(new Set(measurements.map(([key]) => key)).size, 9);
});

function luminance(hex: string) {
  return [0.2126, 0.7152, 0.0722].reduce((sum, weight, i) => {
    const value = parseInt(hex.slice(1 + 2 * i, 3 + 2 * i), 16) / 255;
    return sum + weight * (value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
  }, 0);
}

test('rating labels remain distinct and key text pairs meet 4.5 contrast', () => {
  assert.equal(new Set(Object.values(verdictStyle).map(t => t.label)).size, 5);
  const pairs = Object.values(verdictStyle).map(t => [t.text, t.bg]);
  pairs.push([colors.caption, colors.ground], [colors.brand, colors.surface], [colors.brand, colors.brandSoft],
    [colors.amberText, colors.amberBg], [colors.ink, colors.surface], [colors.dark, colors.darkText]);
  for (const [dark, light] of pairs) assert.ok((luminance(light) + 0.05) / (luminance(dark) + 0.05) >= 4.5);
  assert.ok(compact(400, 1.45) && compact(320, 1) && !compact(600, 1));
});

test('review flags cannot expose intelligence outside development', async () => {
  Object.assign(globalThis, { __DEV__: false });
  process.env.EXPO_PUBLIC_API_URL = 'http://api.test';
  process.env.EXPO_PUBLIC_RECOMMENDATIONS = '1.0.0';
  process.env.EXPO_PUBLIC_DECLARATION_REVIEW = 'true';
  const config = await import('./config');
  assert.equal(config.recommendations, false);
  assert.equal(config.REVIEW, false);
  assert.equal(Object.values(config.preview).some(Boolean), false);
});
