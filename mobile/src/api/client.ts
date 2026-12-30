import { API_URL, classifications, DEMO_MODE, POLICY, recommendations, REVIEW } from '../config';
import { readSuggestions } from './recommendations';
import { demoAlternatives, demoProduct, demoSearch } from '../demo/demo';
import type { ProductResult, ScoreResult } from './types';
import { decodeRating, mode, type Mode } from './rating';

/** Nobody has this product: not us, and not Open Food Facts. */
export class NotFoundError extends Error {}
/** We couldn't reach our own server. */
export class OfflineError extends Error {}
/** The server rejected the barcode as malformed (400). Not a network problem. */
export class InvalidBarcodeError extends Error {}
/**
 * Our server is up but couldn't reach Open Food Facts (503), so whether this
 * product exists is unknown. Deliberately not NotFoundError: telling someone we
 * don't have a product when we never managed to look is a different claim.
 */
export class SourceUnavailableError extends Error {}

const TIMEOUT_MS = 8000;

async function getJson<T>(path: string): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      headers: { Accept: 'application/json' },
      cache: 'no-store',
      signal: controller.signal,
    });
  } catch (err) {
    throw new OfflineError(err instanceof Error ? err.message : String(err));
  } finally {
    clearTimeout(timer);
  }
  if (response.status === 406 && path.includes('/recommendations?')) throw new UnsupportedComparison();
  if (response.status === 404) throw new NotFoundError(path);
  if (response.status === 400) throw new InvalidBarcodeError(path);
  if (response.status === 503) throw new SourceUnavailableError(path);
  if (!response.ok) throw new OfflineError(`Server error ${response.status}`);
  return (await response.json()) as T;
}

export async function historyMode(): Promise<Mode> {
  if (DEMO_MODE) return 'legacy';
  const health = await getJson<{ status: string; rating?: ScoreResult['rating'] }>('/health');
  return health.status === 'ok' ? mode(health) : 'unsupported';
}

export async function getProduct(barcode: string): Promise<ProductResult> {
  if (DEMO_MODE) {
    const hit = demoProduct(barcode);
    if (hit) return hit;
    throw new NotFoundError(barcode);
  }
  const query = classifications ? '?review=true&policy=' + POLICY : REVIEW ? '?review=true' : '';
  const result = await getJson<ProductResult>(`/v1/products/${encodeURIComponent(barcode)}${query}`);
  if (result.product.status === 'sample') throw new NotFoundError(barcode);
  return decodeRating(result);
}

class UnsupportedComparison extends Error {}

export async function getSuggestions(source: ProductResult) {
  if (!recommendations || mode(source.score) !== 'controlled') return null;
  const url = '/v1/products/' + encodeURIComponent(source.product.barcode) + '/recommendations?version=1.0.0';
  try {
    return readSuggestions(source, await getJson<unknown>(url));
  } catch (error) {
    if (error instanceof NotFoundError || error instanceof UnsupportedComparison) return null;
    throw error;
  }
}

export async function getAlternatives(barcode: string): Promise<ProductResult[]> {
  if (recommendations) return [];
  if (DEMO_MODE) return demoAlternatives(barcode);
  const results = await getJson<ProductResult[]>(`/v1/products/${encodeURIComponent(barcode)}/alternatives`);
  return results.filter(r => r.product.status !== 'sample').map(decodeRating);
}

export async function search(query: string): Promise<ProductResult[]> {
  if (DEMO_MODE) return demoSearch(query);
  const results = await getJson<ProductResult[]>(`/v1/search?q=${encodeURIComponent(query)}`);
  return results.filter(r => r.product.status !== 'sample').map(decodeRating);
}
