import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ProductResult } from '../api/types';
import { createResultLoader } from './resultLoader';

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
const result = (code: string) => ({ product: { barcode: code } } as ProductResult);
const tick = () => new Promise((resolve) => setImmediate(resolve));

function fixture(historyFails = false) {
  const products = new Map<string, ReturnType<typeof deferred<ProductResult>>>();
  const alternatives = new Map<string, ReturnType<typeof deferred<ProductResult[]>>>();
  const ready: string[] = [], history: string[] = [], errors: unknown[] = [];
  const choices: string[][] = [];
  let loading = 0;
  const loader = createResultLoader({
    getProduct: (code) => {
      const request = deferred<ProductResult>(); products.set(code, request); return request.promise;
    },
    getAlternatives: (code) => {
      const request = deferred<ProductResult[]>(); alternatives.set(code, request); return request.promise;
    },
    addToHistory: async (r) => {
      if (historyFails) throw new Error('history unavailable');
      history.push(r.product.barcode);
    },
    loading: () => { loading++; }, ready: (r) => { ready.push(r.product.barcode); },
    alternatives: (r) => { choices.push(r.map((x) => x.product.barcode)); },
    error: (e) => { errors.push(e); },
  });
  return { loader, products, alternatives, ready, history, errors, choices, loading: () => loading };
}

test('a newer barcode clears alternatives and supersedes older product responses', async () => {
  const f = fixture();
  const a = f.loader.load('A'); const b = f.loader.load('B');
  assert.deepEqual(f.choices, [[], []]);
  f.products.get('B')!.resolve(result('B')); await b;
  f.products.get('A')!.resolve(result('A')); await a;
  assert.deepEqual(f.ready, ['B']); assert.deepEqual(f.history, ['B']);
  assert.equal(f.alternatives.has('A'), false);
  f.alternatives.get('B')!.resolve([result('B-alt')]); await tick();
  assert.deepEqual(f.choices.at(-1), ['B-alt']);
});

test('old alternatives cannot replace a newer result or its alternatives', async () => {
  const f = fixture();
  const a = f.loader.load('A'); f.products.get('A')!.resolve(result('A')); await a;
  f.alternatives.get('A')!.resolve([result('A-alt')]); await tick();
  const b = f.loader.load('B'); assert.deepEqual(f.choices.at(-1), []);
  f.products.get('B')!.resolve(result('B')); await b;
  const obsolete = f.alternatives.get('B')!;
  // A second request for the same barcode must invalidate the preceding request too.
  const retry = f.loader.load('B'); f.products.get('B')!.resolve(result('B')); await retry;
  f.alternatives.get('B')!.resolve([result('latest')]); await tick();
  assert.deepEqual(f.choices.at(-1), ['latest']);
  obsolete.resolve([result('obsolete')]); await tick();
  assert.deepEqual(f.choices.at(-1), ['latest']);
});

test('an older rejected alternative request cannot clear newer choices', async () => {
  const f = fixture();
  const a = f.loader.load('A'); f.products.get('A')!.resolve(result('A')); await a;
  const b = f.loader.load('B'); f.products.get('B')!.resolve(result('B')); await b;
  f.alternatives.get('B')!.resolve([result('B-alt')]); await tick();
  f.alternatives.get('A')!.reject(new Error('obsolete')); await tick();
  assert.deepEqual(f.choices.at(-1), ['B-alt']);
  assert.deepEqual(f.errors, []);
});

test('late success and failure after cancellation do not update state or history', async () => {
  const f = fixture();
  const a = f.loader.load('A'); f.loader.cancel();
  f.products.get('A')!.resolve(result('A')); await a;
  assert.deepEqual(f.ready, []); assert.deepEqual(f.history, []);
  const b = f.loader.load('B'); f.loader.cancel();
  f.products.get('B')!.reject(new Error('late failure')); await b;
  assert.deepEqual(f.errors, []);
});

test('current errors are reported; alternative failures preserve the product', async () => {
  const f = fixture();
  const a = f.loader.load('A'); f.products.get('A')!.reject(new Error('current')); await a;
  assert.equal(f.errors.length, 1);
  const b = f.loader.load('B'); f.products.get('B')!.resolve(result('B')); await b;
  f.alternatives.get('B')!.reject(new Error('alternatives')); await tick();
  assert.deepEqual(f.ready, ['B']); assert.equal(f.errors.length, 1);
  assert.deepEqual(f.choices.at(-1), []);
});

test('an obsolete product failure cannot replace a newer successful product', async () => {
  const f = fixture();
  const a = f.loader.load('A'); const b = f.loader.load('B');
  f.products.get('B')!.resolve(result('B')); await b;
  f.products.get('A')!.reject(new Error('old failure')); await a;
  assert.deepEqual(f.ready, ['B']); assert.deepEqual(f.errors, []);
});

test('cancellation blocks pending alternative callbacks', async () => {
  const f = fixture();
  const a = f.loader.load('A'); f.products.get('A')!.resolve(result('A')); await a;
  f.loader.cancel();
  const before = [...f.choices];
  f.alternatives.get('A')!.resolve([result('late')]); await tick();
  assert.deepEqual(f.choices, before);
});

test('history storage failure does not break results or alternatives', async () => {
  const f = fixture(true);
  const a = f.loader.load('A'); f.products.get('A')!.resolve(result('A')); await a;
  f.alternatives.get('A')!.resolve([result('alt')]); await tick();
  assert.deepEqual(f.ready, ['A']); assert.deepEqual(f.errors, []);
  assert.deepEqual(f.choices.at(-1), ['alt']);
});
