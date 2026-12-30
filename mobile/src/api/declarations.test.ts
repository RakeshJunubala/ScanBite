import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { describeItem, labels, localOrder, readReview, sourceLabel } from './declarations';
import { profileAlerts } from '../profile/alerts';
import { createResultLoader } from '../screens/resultLoader';
import type { ProductResult } from './types';

const actual = JSON.parse(readFileSync('../docs/phase-2c3-examples.json', 'utf8'));
const cookies = actual['8906131685029'];
const milk = actual['8901262150088'];
const missing = actual['8901063338593'];

test('accepts the actual opt-in envelopes, including missing declarations', () => {
  for (const item of Object.values(actual)) assert.ok(readReview(item as ProductResult));
  const previous = structuredClone(cookies);
  previous.declaration_review.policy_version = 'declarations-0.1.0';
  assert.ok(readReview(previous));
  const r = readReview(missing)!;
  assert.equal(r.ingredients.observations.length, 0);
  assert.ok(Object.values(r.allergens).every(a => a.status === 'unknown'));
  assert.equal(readReview({...cookies, declaration_review: undefined}), null);
});

test('damaged declarations expose only the recovered lactose span and keep uncertainty', () => {
  for (const barcode of ['8901063014145', '8901491003124']) {
    const result = actual[barcode];
    assert.equal(result.declaration_review.policy_version, 'declarations-0.1.1');
    const r = readReview(result)!;
    const lactose = r.allergens.lactose;
    assert.equal(lactose.status, 'contains');
    assert.ok(lactose.limitations.length);
    assert.match(r.signals[lactose.direct[0]].raw, /^(edible )?lactose$/i);
    assert.ok(r.ingredients.observations.some(o => o.unresolved && /lactose/i.test(o.raw)));
  }
});

test('rejects unsupported versions, unsafe combinations and malformed fields', () => {
  for (const edit of [
    (r: any) => r.policy_version = 'future',
    (r: any) => r.schema_version = '2',
    (r: any) => r.mode = 'live',
    (r: any) => r.ingredients.vocabulary_version = 'future',
    (r: any) => r.ingredients.schema_version = 'future',
    (r: any) => r.ingredients.original_text = 'different',
    (r: any) => r.ingredients.observations[1].parent = 1,
    (r: any) => r.ingredients.observations[1].quantity.basis = 'product',
    (r: any) => r.ingredients.observations[1].raw = {},
    (r: any) => r.diets.vegan.claims = [-1],
    (r: any) => r.diets.vegetarian.status = 'compatible',
    (r: any) => r.allergens.treenut.status = 'contains',
    (r: any) => r.allergens.peanut.status = 'none_declared',
    (r: any) => r.allergens.egg = null,
    (r: any) => r.provenance = [null],
    (r: any) => r.signals[0] = {},
  ]) {
    const result = structuredClone(cookies);
    edit(result.declaration_review);
    assert.equal(readReview(result), null);
  }
  assert.equal(readReview({...milk, declaration_review: cookies.declaration_review}), null);
});

test('preserves compound and quantity context, unknown origins and unresolved text', () => {
  const rows = readReview(cookies)!.ingredients.observations;
  assert.match(describeItem(rows[1], rows), /In cookies.*43%.*basis unknown/);
  assert.match(describeItem(rows[1], rows, 'cross_contact'), /Facility contact.*In cookies/);
  assert.match(describeItem(rows[1], rows, 'may_contain'), /May contain.*In cookies/);
  assert.match(describeItem({...rows[1], origin:'multiple_possible', additive_id:'471'}, rows), /471.*Several origins/);
  assert.match(describeItem(rows.find(o => o.unresolved)!, rows), /Could not fully identify/);
});

test('preserves reported positives and distinguishes facility from traces', () => {
  const r = readReview(actual['8904071700024'])!;
  assert.equal(r.allergens.peanut.status,'may_contain');
  assert.ok(r.allergens.peanut.facility.length);
  assert.ok(r.allergens.milk_protein.declared.length && r.allergens.milk_protein.facility.length);
  assert.equal(r.allergens.milk_protein.direct.length,0);
  assert.ok(readReview(cookies)!.allergens.treenut.traces.length);
  assert.equal(readReview(milk)!.allergens.lactose.status,'unknown');
  assert.equal(readReview(milk)!.allergens.peanut.status,'none_declared');
  assert.match(labels.none_declared,/absence unconfirmed/);
});

test('claim source and verification remain separate, contradictory evidence survives', () => {
  const r = readReview(actual['8904335604150'])!;
  assert.ok(r.diets.vegan.conflicts.length && r.diets.vegan.claims.length);
  assert.equal(r.diets.vegan.status, 'incompatible');
  const s = {...r.provenance[0], source:'manufacturer', verification:'verified', review_source:null};
  assert.match(sourceLabel(s), /Manufacturer.*unknown/);
  assert.match(sourceLabel({...s, source:'off'}), /Community.*unknown/);
  assert.match(sourceLabel({...s,review_source:'packaging'}), /checked against packaging/);
  assert.match(sourceLabel({...s,disputed:true}), /disputed/);
});

test('an unknown review cannot suppress an existing precaution', () => {
  const profile = {conditions:[], allergies:['peanut' as const], diets:['vegetarian' as const]};
  const before = JSON.stringify(cookies);
  const alerts = profileAlerts(profile,cookies.product,cookies.score,cookies.evidence);
  assert.equal(readReview(cookies)!.allergens.peanut.status,'unknown');
  assert.equal(alerts.find(a => a.id === 'peanut')?.status,'caution');
  assert.deepEqual(localOrder(['soy','peanut'],alerts.map(a => a.id)),['peanut','soy']);
  assert.equal(JSON.stringify(cookies),before);
});

test('a stale response cannot update a review or history', async () => {
  let finish!: (value: ProductResult) => void;
  const pending = new Promise<ProductResult>(resolve => {finish=resolve;});
  const seen: string[] = [];
  const loader = createResultLoader({
    getProduct: async code => code === 'old' ? pending : milk,
    getAlternatives: async () => [], addToHistory: async r => {seen.push(r.product.barcode);},
    loading() {}, ready(r) {seen.push(r.product.barcode);}, alternatives() {}, error: assert.fail,
  });
  const task=loader.load('old');
  await loader.load('new');
  finish(cookies);
  await task;
  assert.deepEqual(seen,[milk.product.barcode,milk.product.barcode]);
});

test('review is dev opt-in only and the URL sends no selections', async () => {
  process.env.EXPO_PUBLIC_API_URL='http://review.test';
  process.env.EXPO_PUBLIC_DECLARATION_REVIEW='true';
  (globalThis as any).__DEV__=true;
  const { reviewEnabled }=await import('../config');
  assert.equal(reviewEnabled(false,'true',false),false);
  assert.equal(reviewEnabled(true,undefined,false),false);
  assert.equal(reviewEnabled(true,'true',true),false);
  assert.equal(reviewEnabled(true,'true',false),true);
  const { getProduct }=await import('./client');
  globalThis.fetch=async (url,init) => {
    assert.equal(url,'http://review.test/v1/products/8906131685029?review=true');
    assert.equal(init?.body,undefined);
    assert.deepEqual(init?.headers,{Accept:'application/json'});
    return Response.json(cookies);
  };
  assert.ok(readReview(await getProduct('8906131685029')));
});
