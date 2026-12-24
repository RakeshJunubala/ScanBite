import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';

import { demoProduct } from '../demo/demo';
import { displayDate, evidenceView } from './evidence';
import type { ProductResult, ProductEvidence } from './types';

const base = demoProduct('2000000000015')!;
const docs = (name: string) => JSON.parse(readFileSync(join(__dirname, '../../../docs', name), 'utf8'));

test('explanations cannot infer low sugar or ingredient absence from missing data', () => {
  const score = { ...base.score, reason: 'Low in sugar, saturated fat and salt.' };
  const result = { ...base, score };
  assert.equal(evidenceView(result).explanation, score.reason);
  assert.match(evidenceView({ ...result, evidence: { schema_version: '1.1.0',
    core: { sugars_g: 'withheld' } } }).explanation, /partial nutrition/);
  assert.match(evidenceView({ ...result, score: { ...score, missing: ['sugars_g'] } }).explanation, /partial nutrition/);
  assert.match(evidenceView({ ...result, product: { ...base.product, ingredients_text: null } }).explanation,
    /Ingredient text is missing/);
  assert.match(evidenceView({ ...result, score: { ...score, score: null } }).explanation, /Too little/);
  assert.equal(score.reason, 'Low in sugar, saturated fat and salt.');
});

test('a missing nutrient cannot be called low and measured high values remain visible', () => {
  const result = { ...base, product: { ...base.product, nutriments: {
    energy_kcal: 210, sugars_g: 30, saturated_fat_g: null, sodium_mg: 20,
  } }, score: { ...base.score, reason: 'Low in sugar, saturated fat and salt.', nutrients: [
    { key: 'sugars_g', label: 'Sugar', kind: 'negative' as const, level: 'high' as const, value: 30, unit: 'g' },
  ] } };
  const view = evidenceView(result);
  assert.equal(view.explanation, 'High in sugars. Based on partial nutrition information.');
  assert.match(view.nutrition, /saturated fat/);
});

test('legacy response preserves score and handles measured zero and whitespace', () => {
  const result = { product: { ...base.product, ingredients_text: ' ', nutriments: {
    energy_kcal: 0, sugars_g: 0, saturated_fat_g: 0, sodium_mg: 0,
  } }, score: base.score };
  const before = JSON.stringify(result);
  const view = evidenceView(result);
  assert.match(view.nutrition, /All 4/);
  assert.match(view.ingredients, /missing/);
  assert.match(view.source, /Fictional/);
  assert.equal(view.review, '');
  assert.equal(JSON.stringify(result), before);
  assert.match(evidenceView({ ...result, product: { ...result.product, nutriments: {} } }).nutrition,
    /energy, sugars, saturated fat, sodium/);
});

test('real schema 1.0 examples display individual gaps and only valid shadow decisions', () => {
  const examples = docs('phase-2b1-examples.json');
  for (const [state, byUrl] of Object.entries(examples)) {
    const response = Object.values(byUrl as object)[0] as ProductResult;
    const view = evidenceView(response);
    assert.match(view.review, /shadow only/);
    assert.match(view.verification, /unknown/);
    if (state === 'partial_nutrition') assert.match(view.nutrition, /sodium/);
    if (state === 'provisional_nutrition') assert.match(view.ingredients, /missing/);
    if (state === 'unknown') assert.equal(response.score.score, null);
    if (state === 'eligible') assert.match(view.details.join(' '), /1400/);
  }
});

test('schema 1.1 distinguishes source observation, packaging review and review schedule', () => {
  const capture = docs('phase-2b2-examples.json')['/v1/products/8906131680598'];
  const view = evidenceView({ ...base, product: { ...base.product, status: 'provisional' }, ...capture });
  assert.equal(view.source, 'Manufacturer');
  assert.match(view.verification, /unknown/);
  assert.ok(view.details.includes('Packaging review · Unknown'));
  assert.ok(view.details.includes('Latest retrieval · 21 Oct 2026'));
  assert.ok(view.details.includes('Next data review · 19 Apr 2027'));
  assert.match(view.details.join(' '), /Manufacturer · unreviewed/);
});

test('only dated scoped observation is labelled verified and conflicts remain visible', () => {
  const view = evidenceView({ ...base, evidence: { schema_version: '1.1.0', history: {
    observations: [
      { source: 'off', scope: 'nutrition', verification: 'verified', label_reviewed_at: '2026-05-01T00:00:00Z' },
      { source: 'manufacturer', scope: 'ingredients', verification: 'verified' },
    ], conflicts: ['nutrition'], conflict_status: 'unresolved', conflicting_nutrients: ['sugars_g'],
  } } });
  assert.match(view.warning, /Sources disagree on nutrition, sugars/);
  assert.equal(view.verification, 'Verified observations only · nutrition');
  assert.match(view.details.join(' '), /Manufacturer · review unknown/);
});

test('malformed optional data and unsupported versions never create verification or active eligibility', () => {
  for (const evidence of [null, 5, [], { schema_version: '2', history: { observations: [{}] } },
    { schema_version: '1.1.0', reported_allergens: [null, {}], unknown_additive_codes: 'bad',
      core: { sugars_g: 'invalid' }, history: { observations: [null, { scope: 'constructor', source: 'off' }],
        next_review_at: {}, conflicts: {}, label_reviewed_at: 1 } }]) {
    const view = evidenceView({ ...base, evidence: evidence as ProductEvidence,
      assessment: { mode: 'shadow', policy_version: 'pilot-1', state: 'eligible', composite_eligible: false } });
    assert.match(view.verification, /unknown/);
    assert.equal(view.review, '');
    assert.ok(view.details.includes('Packaging review · Unknown'));
  }
  assert.equal(evidenceView({ ...base, assessment: { mode: 'active', policy_version: 'pilot-1',
    state: 'eligible', composite_eligible: true } as any }).review, '');
});

test('invalid, conflicting and withheld values are never counted as available', () => {
  const view = evidenceView({ ...base, evidence: { schema_version: '1.0.0',
    core: { sugars_g: 'invalid', energy_kcal: 'contradictory', sodium_mg: 'withheld' } } });
  assert.match(view.nutrition, /contradictory.*invalid.*withheld/);
});

test('source calendar date is stable across phone time zones and invalid dates stay unknown', () => {
  assert.equal(displayDate('2026-10-21T00:01:00.123456+05:30'), '21 Oct 2026');
  for (const value of [null, '', 0, {}, '2026-02-30T00:00:00Z', '2026-12-12', 'junk']) {
    assert.equal(displayDate(value), 'Unknown');
  }
});
