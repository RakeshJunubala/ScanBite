import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { describeItem, labels, localOrder, readReview, sourceLabel } from './declarations';
import { profileAlerts } from '../profile/alerts';
import { measuredHighs, metadataDifferences, metadataPreview, ratingPreview } from './preview';
import { comparable, decodeRating, historyLabel, mode } from './rating';
import { createResultLoader } from '../screens/resultLoader';
import type { ProductResult } from './types';

const actual = JSON.parse(readFileSync('../docs/phase-2c3-examples.json', 'utf8'));
const cookies = actual['8906131685029'];
const milk = actual['8901262150088'];
const missing = actual['8901063338593'];

test('withheld ratings preserve rounded measurements without inventing missing highs', () => {
  const nutrients = ['sugars_g', 'trans_fat_g'].map(key => ({ key, kind: 'negative', level: 'high', value: 22.3 }));
  const score = { ...cookies.score, nutrients };
  const product = { ...cookies.product, nutriments: { sugars_g: 22.25, trans_fat_g: 22.31 } };
  assert.equal(measuredHighs({ ...cookies, product, score }).length, 2);
  product.nutriments = { trans_fat_g: 1 };
  assert.equal(measuredHighs({ ...cookies, product, score }).length, 0);
});

const marker = { version: '1.0.0', policy: 'pilot-1', state: 'eligible', withheld: false };
const active = { ...cookies, score: { ...cookies.score, rating: marker } };

test('legacy, malformed and future presentations stay separate across mode changes', () => {
  assert.equal(decodeRating(cookies), cookies);
  assert.equal(decodeRating(active), active);
  for (const rating of [null, {}, { ...marker, version: '2' }, { ...marker, policy: 'pilot-2' },
    { ...marker, withheld: true }, { ...marker, state: 'unknown' }]) {
    const result = decodeRating({ ...cookies, score: { ...cookies.score, rating } });
    assert.equal(result.score.score, null);
    assert.equal(result.score.verdict, 'unknown');
    assert.equal(result.rank, null);
    assert.equal(result.score.breakdown.nutrition, null);
    assert.equal(ratingPreview(result).show, false);
  }
  assert.equal(mode({ rating: marker }), 'controlled');
  assert.equal(historyLabel('controlled', cookies.score), 'Open to recheck');
  assert.equal(historyLabel('unsupported', active.score), 'Open to recheck');
  assert.equal(historyLabel('legacy', active.score), 'Open to recheck');
  assert.equal(historyLabel('controlled', active.score), null);
  assert.equal(historyLabel('legacy', cookies.score), null);
});

test('redacted nutrition still explains missing ingredients and retains alert flags', () => {
  const state = 'provisional_nutrition';
  const product = { ...cookies.product, ingredients_text: null };
  const assessment = { ...cookies.assessment, state, composite_eligible: false };
  const score = { ...cookies.score, score: null, verdict: 'unknown', rating: { ...marker, state, withheld: true },
    processing: [{ key: 'hydrogenated_fat', label: 'Hydrogenated fat', penalty: 0 }] };
  const result = decodeRating({ ...cookies, score, product, assessment });
  assert.match(ratingPreview(result).text, /Ingredient information is incomplete/);
  assert.equal(historyLabel('controlled', result.score), 'Ingredients missing');
  assert.deepEqual(result.score.processing, score.processing);
  assert.equal(comparable(active, result), false);
});

test('controlled alternatives reject mixed populations, self and lower ratings', () => {
  const better = { ...active, score: { ...active.score, score: 60 }, product: { ...active.product, barcode: 'other' } };
  assert.equal(comparable(active, better), true);
  assert.equal(comparable(active, cookies), false);
  assert.equal(comparable(active, active), false);
  assert.equal(comparable(better, active), false);
  assert.equal(comparable(active, { ...better, product: { ...better.product, category: 'other' } }), false);
});

test('rating requires a supported consistent assessment and usable evidence', () => {
  assert.equal(ratingPreview(cookies).show, true);
  for (const assessment of [null, {}, { ...cookies.assessment, policy_version: 'pilot-2' },
    { ...cookies.assessment, composite_eligible: false }]) {
    assert.equal(ratingPreview({ ...cookies, assessment }).show, false);
  }
  assert.equal(ratingPreview({ ...cookies, evidence: null }).show, false);
  assert.equal(ratingPreview({ ...cookies, score: { ...cookies.score, score: null } }).show, false);
  const withheld = (state: string) => ({ ...cookies.assessment, state, composite_eligible: false });
  const product = { ...cookies.product, ingredients_text: null };
  const provisional = ratingPreview({ ...cookies, product, assessment: withheld('provisional_nutrition') });
  assert.equal(provisional.show, false);
  assert.match(provisional.text, /Ingredient information is incomplete/);
  const partial = ratingPreview({ ...cookies, assessment: withheld('partial_nutrition'),
    score: { ...cookies.score, missing: ['sugars_g'] } });
  assert.equal(partial.show, false);
  assert.match(partial.text, /sugars/);
  assert.equal(ratingPreview({ ...cookies, assessment: withheld('unknown') }).show, false);
});

test('metadata simulation preserves real ingredient hits and never mutates input', () => {
  const phone = 'Ph.:+91-120-1234567';
  const address = 'Lokmanya Tilak Marg';
  function probe(text: string, tags: string[] = []) {
    const product = { ...cookies.product, ingredients_text: text, additives: tags, allergens: [], traces: [] };
    const score = { ...cookies.score, additives: [{ code: '120', name: 'Carmine', animal: 'yes', known: true }] };
    const result = { product, score };
    const original = JSON.stringify(result);
    const ids = metadataDifferences(result as ProductResult).map(a => a.id);
    assert.equal(JSON.stringify(result), original);
    return ids;
  }
  assert.deepEqual(probe(address), ['sesame']);
  for (const word of ['sesame', 'til']) assert.deepEqual(probe(word + ', ' + address), []);
  assert.equal(probe(phone).length, 4);
  for (const word of ['carmine', 'INS 120', 'E120', 'cochineal']) assert.deepEqual(probe(word + ', ' + phone), []);
  assert.deepEqual(probe(phone, ['en:e120']), []);
});

test('direct declaration fixtures survive even without structured tags', () => {
  function alerts(ingredients_text: string) {
    const product = { ...cookies.product, ingredients_text, additives: [], allergens: [], traces: [], labels: [] };
    const score = { ...cookies.score, additives: [] };
    return metadataPreview({ conditions: [], allergies: ['sesame'], diets: ['vegetarian'] }, { product, score })
      .filter(a => a.status === 'warn').map(a => a.id);
  }
  for (const name of ['til', 'sesame']) assert.deepEqual(alerts(name), ['sesame']);
  for (const name of ['carmine', 'INS 120', 'E120']) assert.deepEqual(alerts('Salt, ' + name), ['vegetarian']);
  for (const name of ['indigo carmine', 'no carmine', 'may contain carmine']) assert.deepEqual(alerts(name), []);
});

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
  const { reviewEnabled, controls } = await import('../config');
  const off = { rating: false, diet: false, allergen: false, warning: false };
  const flags = { rating: 'pilot-1', diet: 'declarations-0.1.2', allergen: 'declarations-0.1.2', warning: 'metadata-1' };
  assert.deepEqual(controls(true, false), off);
  assert.deepEqual(controls(false, false, flags), off);
  assert.deepEqual(controls(true, true, flags), off);
  for (const [key, version] of Object.entries(flags)) {
    assert.deepEqual(controls(true, false, { [key]: version }), { ...off, [key]: true });
    assert.deepEqual(controls(true, false, { [key]: version + ' ' }), off);
  }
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
