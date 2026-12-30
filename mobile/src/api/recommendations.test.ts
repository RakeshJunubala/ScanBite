import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { EMPTY_PROFILE } from '../profile/types';
import { empty, localOptions, readSuggestions, type Suggestions } from './recommendations';
import type { ProductResult } from './types';

const cases: Record<string, { source: ProductResult; response: Suggestions }> =
  JSON.parse(readFileSync('../docs/phase-2d-examples.json', 'utf8'));
const { source, response } = cases['8908006217083'];

test('controlled examples include discovery and no gain without leaking withheld points', () => {
  for (const row of Object.values(cases)) {
    assert.equal(readSuggestions(row.source, row.response), row.response);
    if (row.response.state === 'source_unrated') assert.equal(row.response.source_score, null);
  }
  assert.equal(new Set(Object.values(empty)).size, 6);
  assert.equal(readSuggestions(source, { ...response, items: [] }), null);
});

test('reject unsupported, wrong source, duplicate, withheld, missing trade-off and wrong basis', () => {
  for (const change of [{ version: '2' }, { barcode: 'wrong' }, { basis: '100 ml' },
    { items: [...response.items, response.items[0]] }]) {
    assert.equal(readSuggestions(source, { ...response, ...change }), null);
  }
  const copy = structuredClone(response);
  copy.items[0].candidate.score.score = null;
  assert.equal(readSuggestions(source, copy), null);
  const incomplete = structuredClone(response);
  incomplete.items[0].changes = incomplete.items[0].changes.filter(d => d.effect !== 'tradeoff');
  assert.equal(readSuggestions(source, incomplete), null);
});

test('fictional local alerts exclude warnings and retain uncertainty without mutating the response', () => {
  const item = structuredClone(response.items[0]);
  const profile = { ...EMPTY_PROFILE, allergies: ['peanut' as const] };
  item.candidate.product.allergens = [];
  assert.equal(localOptions([item], profile, 'overall')[0].uncertain, true);
  item.candidate.product.allergens = ['peanuts'];
  assert.deepEqual(localOptions([item], profile, 'overall'), []);
  assert.equal(localOptions([item], EMPTY_PROFILE, 'overall').length, 1);
  assert.equal('alerts' in item, false);
});

test('preference order puts missing last in each relation and preserves ties', () => {
  for (const key of ['sugars_g', 'sodium_mg', 'protein_g', 'fibre_g'] as const) {
    const items = [null, 0, 4, 0].map(value => {
      const item = structuredClone(response.items[0]);
      item.candidate.product.nutriments[key] = value;
      return item;
    });
    const sorted = localOptions(items, EMPTY_PROFILE, key);
    assert.deepEqual(sorted.map(i => i.candidate.product.nutriments[key]),
      key === 'protein_g' || key === 'fibre_g' ? [4, 0, 0, null] : [0, 0, 4, null]);
    assert.equal(sorted.filter(i => i.candidate.product.nutriments[key] === 0)[0].candidate, items[1].candidate);
  }
});

test('only barcode and version leave the device, legacy skips requests, unsupported fails closed', async () => {
  Object.assign(globalThis, { __DEV__: true });
  process.env.EXPO_PUBLIC_RECOMMENDATIONS = '1.0.0';
  process.env.EXPO_PUBLIC_API_URL = 'http://api.test';
  process.env.EXPO_PUBLIC_DEMO_MODE = 'false';
  const { getSuggestions, OfflineError } = await import('./client');
  const calls: string[] = [];
  globalThis.fetch = async (url, init) => {
    assert.equal(init?.body, undefined);
    assert.deepEqual(init?.headers, { Accept: 'application/json' });
    calls.push(String(url));
    return new Response(JSON.stringify(response));
  };
  const legacy = structuredClone(source);
  delete legacy.score.rating;
  assert.equal(await getSuggestions(legacy), null);
  assert.deepEqual(await getSuggestions(source), response);
  assert.deepEqual(calls, ['http://api.test/v1/products/8908006217083/recommendations?version=1.0.0']);
  globalThis.fetch = async () => new Response(null, { status: 406 });
  assert.equal(await getSuggestions(source), null);
  globalThis.fetch = async () => { throw new Error('offline'); };
  await assert.rejects(getSuggestions(source), OfflineError);
});
