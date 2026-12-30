import { ratingPreview } from './preview';
import type { ProductResult, ScoreResult } from './types';

export type Mode = 'legacy' | 'controlled' | 'unsupported';
type Marker = Pick<NonNullable<ScoreResult['rating']>, 'version' | 'policy'>;

export function mode(data: { rating?: Marker }): Mode {
  if (!Object.prototype.hasOwnProperty.call(data, 'rating')) return 'legacy';
  return data.rating?.version === '1.0.0' && data.rating.policy === 'pilot-1' ? 'controlled' : 'unsupported';
}

export function decodeRating(r: ProductResult): ProductResult {
  const { score, assessment } = r;
  if (mode(score) === 'legacy') return r;
  const marker = score.rating;
  const valid = mode(score) === 'controlled' && marker && marker.state === assessment?.state
    && marker.withheld === (marker.state !== 'eligible')
    && assessment?.mode === 'shadow' && assessment.policy_version === 'pilot-1'
    && assessment.composite_eligible === !marker.withheld;
  if (valid && !marker.withheld && ratingPreview(r).show) return r;
  const supported = valid && marker.withheld && score.score === null && score.verdict === 'unknown';
  return {
    ...r, rank: null, assessment: supported ? assessment : null,
    score: {
      ...score, rating: supported ? marker : { version: '', policy: '', state: 'unknown', withheld: true },
      score: null, verdict: 'unknown',
      processing: score.processing.map(flag => ({ ...flag, penalty: 0 })),
      reason: supported ? score.reason : 'Rating unavailable. Check the label.',
      breakdown: { nutrition: null, additive_penalty: 0, processing_penalty: 0, caps_applied: [] },
    },
  };
}

export function ratingLabel(score: Pick<ScoreResult, 'rating'>) {
  switch (score.rating?.state) {
    case 'partial_nutrition': return 'Partial nutrition';
    case 'provisional_nutrition': return 'Ingredients missing';
    default: return 'Rating unavailable';
  }
}

export function historyLabel(current: Mode, item: Pick<ScoreResult, 'rating' | 'score'>) {
  if (current === 'unsupported' || current !== mode(item)) return 'Open to recheck';
  if (current === 'legacy') return null;
  if (item.rating?.state === 'eligible' && item.rating.withheld === false && item.score !== null) return null;
  return ratingLabel(item);
}

export function comparable(anchor: ProductResult, candidate: ProductResult) {
  if (mode(anchor.score) === 'legacy') return mode(candidate.score) === 'legacy';
  return mode(anchor.score) === 'controlled' && mode(candidate.score) === 'controlled'
    && anchor.score.rating?.withheld === false && candidate.score.rating?.withheld === false
    && anchor.product.category === candidate.product.category && anchor.product.barcode !== candidate.product.barcode
    && anchor.score.score !== null && candidate.score.score !== null && candidate.score.score > anchor.score.score;
}
