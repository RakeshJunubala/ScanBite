import { profileAlerts } from '../profile/alerts';
import type { Profile } from '../profile/types';
import { decodeRating, mode } from './rating';
import type { ProductResult } from './types';

export const fields = {
  sugars_g: ['Sugar', 'g'], saturated_fat_g: ['Saturated fat', 'g'], sodium_mg: ['Sodium', 'mg'],
  fibre_g: ['Fibre', 'g'], protein_g: ['Protein', 'g'], energy_kcal: ['Energy', 'kcal'],
};
type Key = keyof typeof fields;
export const preferences = {
  overall: 'Overall rating', sugars_g: 'Lower sugar', sodium_mg: 'Lower sodium',
  fibre_g: 'Higher fibre', protein_g: 'Higher protein',
};
export type Preference = keyof typeof preferences;
type Change = { key: Key; from: number; to: number; delta: number; percent: number | null;
  effect: 'better' | 'tradeoff' | 'same' };
export type Option = {
  candidate: ProductResult; relation: 'direct' | 'adjacent'; subtype: string; points: number | null;
  changes: Change[]; missing: Key[]; other_packs: number; repeat_line: boolean;
};
export const empty = {
  source_unrated: 'No full rating for this product. Similar products are shown without a better-rating claim.',
  insufficient_evidence: 'Insufficient evidence to compare this product with other options.',
  no_gain: 'No comparable option met both the rating and nutrient criteria.',
  no_match: 'No comparable products identified in this catalogue.',
  size_limit: 'Comparison details are too large to load.',
  matches: '',
};
export type Suggestions = {
  version: string; policy: string; ranking: string; barcode: string; source_score: number | null;
  minimum: number; basis: string | null; subtype: string | null; purpose: string | null;
  state: keyof typeof empty; limited: boolean; items: Option[];
};

const owns = (obj: object, key: string) => Object.prototype.hasOwnProperty.call(obj, key);
const larger = (key: Key) => key === 'fibre_g' || key === 'protein_g';

function validChanges(item: Option, source: ProductResult) {
  const seen = new Set<Key>();
  const before = source.product.nutriments;
  const after = item.candidate.product.nutriments;
  for (const row of item.changes) {
    const { key, from, to, delta, percent, effect } = row;
    if (!owns(fields, key) || seen.has(key) || ![from, to, delta].every(Number.isFinite)
      || from !== before[key] || to !== after[key] || Math.abs(to - from - delta) > 0.000001
      || (from === 0 ? percent !== null : (percent === null || !Number.isFinite(percent)
        || Math.abs(percent - delta * 100 / from) > 0.005001))
      || effect !== (delta === 0 ? 'same' : (delta > 0) === larger(key) ? 'better' : 'tradeoff')) return false;
    seen.add(key);
  }
  return item.changes.some(d => d.effect === 'better')
    && (Object.keys(fields) as Key[]).every(k => before[k] == null || after[k] == null
      ? item.missing.includes(k) && !seen.has(k) : seen.has(k) && !item.missing.includes(k));
}

// Fail the whole comparison on mixed contracts or a missing disadvantage.
export function readSuggestions(source: ProductResult, value: unknown): Suggestions | null {
  try {
    const r = value as Suggestions;
    if (mode(source.score) !== 'controlled' || source.product.status === 'sample'
      || r.version !== '1.0.0' || r.policy !== 'comparability-1' || r.ranking !== 'ranking-1'
      || r.barcode !== source.product.barcode || !owns(empty, r.state) || typeof r.limited !== 'boolean'
      || r.source_score !== source.score.score || (r.source_score === null) !== (r.state === 'source_unrated')
      || ![1, 5, 10].includes(r.minimum) || !Array.isArray(r.items) || r.items.length > 12
      || (r.state === 'matches' && !r.items.length)
      || (r.items.length > 0 && (!['matches', 'source_unrated'].includes(r.state)
        || !['100 g', '100 ml', '100 g dry'].includes(r.basis ?? '') || (r.basis === '100 ml') !== source.product.is_drink
        || typeof r.purpose !== 'string' || typeof r.subtype !== 'string'))) return null;
    const seen = new Set([r.barcode]);
    for (const item of r.items) {
      const { product: p, score } = decodeRating(item.candidate);
      if (mode(score) !== 'controlled' || score.score === null || !['community', 'verified', 'provisional'].includes(p.status)
        || score.method_version !== '0.2.1-draft' || source.score.method_version !== score.method_version
        || typeof p.barcode !== 'string' || !p.barcode || typeof p.ingredients_text !== 'string'
        || [p.brand, p.quantity, p.image_url].some(v => v != null && typeof v !== 'string')
        || seen.has(p.barcode) || p.is_drink !== source.product.is_drink || typeof p.name !== 'string'
        || ![p.labels, p.allergens, p.traces, p.additives].every(a => Array.isArray(a) && a.every(s => typeof s === 'string'))
        || !['direct', 'adjacent'].includes(item.relation) || typeof item.subtype !== 'string'
        || (item.relation === 'direct' && (item.subtype !== r.subtype || p.category !== source.product.category))
        || !Number.isInteger(item.other_packs) || item.other_packs < 0 || !Array.isArray(item.changes)
        || !Array.isArray(item.missing) || item.missing.some(k => !owns(fields, k))) return null;
      seen.add(p.barcode);
      if (r.source_score === null) {
        if (item.points !== null || item.changes.length || item.relation !== 'direct') return null;
      } else if (item.points !== score.score - r.source_score || item.points < r.minimum
        || !validChanges(item, source)) return null;
    }
    return r;
  } catch { return null; }
}

export function localOptions(items: Option[], profile: Profile, preference: Preference) {
  const evaluated = items.map(item => {
    const { product, score, evidence } = item.candidate;
    const alerts = profileAlerts(profile, product, score, evidence);
    const relevant = alerts.filter(a => [...profile.allergies, ...profile.diets].some(id => id === a.id));
    return { ...item, alerts, uncertain: relevant.length > 0, excluded: relevant.some(a => a.status === 'warn') };
  });
  const visible = evaluated.filter(x => !x.excluded);
  if (preference !== 'overall') {
    visible.sort((a, b) => {
      if (a.relation !== b.relation) return a.relation === 'direct' ? -1 : 1;
      const x = a.candidate.product.nutriments[preference], y = b.candidate.product.nutriments[preference];
      if (x == null || y == null) return Number(x == null) - Number(y == null);
      return larger(preference) ? y - x : x - y;
    });
  }
  return visible;
}
