import assert from 'node:assert/strict';
import { test } from 'node:test';
import { imageFailed, imageStateForUri } from './imageState';

test('an image source change resets failure; the same source retains its failure', () => {
  const a = imageStateForUri(undefined, 'a.jpg');
  const failed = imageFailed(a, a.generation);
  assert.equal(failed.failed, true);
  assert.equal(imageStateForUri(failed, 'a.jpg'), failed);
  const b = imageStateForUri(failed, 'b.jpg');
  assert.equal(b.failed, false);
  assert.equal(imageFailed(b, a.generation), b);
});

test('A to B to A retries A and ignores late errors from its previous generation', () => {
  const a = imageStateForUri(undefined, 'a.jpg');
  const b = imageStateForUri(imageFailed(a, a.generation), 'b.jpg');
  const retry = imageStateForUri(b, 'a.jpg');
  assert.equal(retry.failed, false);
  assert.equal(imageFailed(retry, a.generation), retry);
  const blank = imageStateForUri(retry, null);
  assert.equal(blank.uri, null);
  assert.equal(imageStateForUri(blank, undefined), blank);
  assert.equal(imageStateForUri(blank, 'a.jpg').failed, false);
});
