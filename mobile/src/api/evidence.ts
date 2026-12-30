import type { Core, ProductEvidence, ProductResult, ScoreResult } from './types';

const core = { energy_kcal: 'energy', sugars_g: 'sugars', saturated_fat_g: 'saturated fat', sodium_mg: 'sodium' };
const scopes = { nutrition: 'nutrition', ingredients: 'ingredients', identity: 'product name',
  barcode: 'barcode', brand: 'brand', category: 'category', allergens: 'allergens', traces: 'traces',
  dietary: 'dietary claims', symbols: 'pack symbols', images: 'images' };
const sources = { off: 'Open Food Facts', manufacturer: 'Manufacturer', retailer: 'Retailer',
  submission: 'Submission', packaging: 'Packaging', other: 'Other source' };
const statuses = { verified: 'verified', pending_review: 'pending review', disputed: 'disputed',
  rejected: 'rejected', unreviewed: 'unreviewed' };

// JSON from older or unexpected servers is untrusted. Never render arbitrary enum values.
function label(map: Record<string, string>, key: unknown) {
  return typeof key === 'string' && Object.prototype.hasOwnProperty.call(map, key) ? map[key] : undefined;
}

function strings(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string' && !!v.trim()) : [];
}

export function supported(e?: ProductEvidence | null) {
  return e?.schema_version === '1.0.0' || e?.schema_version === '1.1.0' ? e : undefined;
}

export function additiveGaps(score: ScoreResult, evidence?: ProductEvidence | null) {
  const e = supported(evidence);
  const unknown = new Set([...strings(e?.unknown_additive_codes), ...score.additives.filter(a => !a.known).map(a => a.code)]);
  const origins = new Set([...unknown, ...strings(e?.unresolved_additive_origins),
    ...score.additives.filter(a => a.animal !== 'yes' && a.animal !== 'no').map(a => a.code)]);
  return { unknown: [...unknown], origins: [...origins] };
}

export function displayDate(value: unknown): string {
  if (typeof value !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value)
    || !Number.isFinite(Date.parse(value))) return 'Unknown';
  // Use the documented calendar date, independent of the phone's time zone.
  const date = new Date(value.slice(0, 10) + 'T00:00:00Z');
  if (date.toISOString().slice(0, 10) !== value.slice(0, 10)) return 'Unknown';
  return date.getUTCDate() + ' ' + 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[date.getUTCMonth()] + ' ' + date.getUTCFullYear();
}

export function evidenceView({ product: p, score, evidence, assessment }: ProductResult) {
  const e = supported(evidence);
  const h = e?.schema_version === '1.1.0' ? e.history : undefined;
  const gaps: string[] = [];
  const available = new Set<string>();
  for (const key of Object.keys(core) as Core[]) {
    const value = p.nutriments[key];
    const state = e?.core?.[key];
    const issue = label({ invalid: 'invalid', contradictory: 'contradictory', withheld: 'withheld' }, state);
    if (issue) gaps.push(core[key] + ' (' + issue + ')');
    else if (typeof value !== 'number' || !Number.isFinite(value) || value < 0 || state === 'missing'
      || strings(e?.missing_core).includes(key) || score.missing.includes(key)
      || (state !== undefined && state !== 'available' && state !== 'zero') || (state === 'zero' && value !== 0)) {
      gaps.push(core[key]);
    } else available.add(key);
  }
  const ingredients = !!p.ingredients_text?.trim() && e?.ingredient_text !== 'missing';
  const rows = Array.isArray(h?.observations) ? h.observations.slice(0, 64) : [];
  const groups = new Map<string, Set<string>>();
  const seen = new Set<string>();
  const verified = new Set<string>();
  for (const row of rows) {
    const source = label(sources, row?.source);
    const scope = label(scopes, row?.scope);
    if (!source || !scope) continue;
    seen.add(source);
    const date = displayDate(row.label_reviewed_at);
    let status = label(statuses, row.verification) ?? 'review unknown';
    if (status === 'verified') {
      if (date === 'Unknown') status = 'review unknown';
      else verified.add(scope);
    }
    const key = source + ' · ' + status + (date === 'Unknown' ? '' : ' · reviewed ' + date);
    if (!groups.has(key)) groups.set(key, new Set());
    groups.get(key)!.add(scope);
  }
  const conflicts = [...strings(h?.conflicts), ...strings(h?.conflicting_nutrients)];
  const fields = conflicts.map(k => label(scopes, k) ?? label(core, k)).filter(Boolean).join(', ');
  const conflict = h?.conflict_status === 'unresolved' || conflicts.length > 0;
  const records = { community: 'Open Food Facts community', sample: 'Fictional demo',
    provisional: 'Provisional record', verified: 'Record marked verified' };
  const fallback = label(records, e?.provenance) ?? label(records, p.status);
  const source = p.status === 'sample' ? records.sample : [...seen].join(', ') || fallback || 'Unknown source';
  const verification = verified.size ? 'Verified observations only · ' + [...verified].join(', ')
    : 'Independent verification unknown';
  const { unknown, origins } = additiveGaps(score, e);
  const claim = p.labels.includes('vegetarian') || e?.vegetarian_claim === 'claimed';
  const allergens = [...new Set([...p.allergens, ...strings(e?.reported_allergens)])];
  const traces = [...new Set([...p.traces, ...strings(e?.reported_traces)])];
  const details = [
    'Ingredient list completeness unknown.',
    claim ? 'Vegetarian claim reported by source. Check the pack.' : 'Vegetarian status unknown. Check the pack.',
    allergens.length ? 'Reported allergens · ' + allergens.join(', ') : 'Allergen information unknown. Check the pack.',
    traces.length ? 'May contain ' + traces.join(', ') : '',
    unknown.length ? 'Unrecognised additive codes · ' + unknown.join(', ') : '',
    origins.length ? 'Additive origin unknown · ' + origins.join(', ') : '',
    ...Array.from(groups, ([key, items]) => key + ' — ' + [...items].join(', ')),
    typeof h?.omitted_observations === 'number' && h.omitted_observations > 0 ? 'Only recent observations shown.' : '',
    'Original retrieval · ' + displayDate(h?.original_retrieved_at),
    'Latest retrieval · ' + displayDate(h?.latest_retrieved_at),
    'Packaging review · ' + displayDate(h?.label_reviewed_at),
    'Next data review · ' + displayDate(h?.next_review_at),
    label({ scheduled: 'Data review scheduled', due: 'Data review due', review_required: 'Data needs review' },
      h?.freshness ?? e?.freshness) ?? 'Data freshness unknown.',
    'Data reviews do not indicate product expiry.',
    'Completeness does not establish safety or validate the draft rating.',
  ].filter(Boolean);
  const state = assessment?.mode === 'shadow' && assessment.policy_version === 'pilot-1'
    && assessment.composite_eligible === (assessment.state === 'eligible')
    ? label({ eligible: 'Eligible', partial_nutrition: 'Partial nutrition', provisional_nutrition: 'Provisional nutrition',
      unknown: 'Unknown' }, assessment.state) : undefined;
  // Legacy explanations can describe an absent nutrient as low or promise photo submission.
  let explanation = score.reason;
  if (score.score === null) explanation = 'Too little usable nutrition information to rate this product.';
  else if (score.incomplete || gaps.length || !ingredients) {
    const high = score.nutrients
      .filter(n => n.kind === 'negative' && n.level === 'high' && available.has(n.key)
        && n.value === p.nutriments[n.key as Core])
      .map(n => core[n.key as Core]);
    const names = high.length > 1 ? high.slice(0, -1).join(', ') + ' and ' + high[high.length - 1] : high[0];
    const warning = names ? 'High in ' + names + '. ' : '';
    explanation = warning + (score.incomplete || gaps.length
      ? 'Based on partial nutrition information.'
      : 'Ingredient text is missing. Check the pack for the full list.');
  }
  return {
    explanation, gaps, ingredientsAvailable: ingredients, available, controlled: !!score.rating,
    nutrition: gaps.length ? 'Missing or unusable · ' + gaps.join(', ') : 'All 4 core nutrients available',
    ingredients: ingredients ? 'Ingredient text available' : 'Ingredient text missing',
    source, verification, details,
    warning: conflict ? 'Sources disagree' + (fields ? ' on ' + fields : '') + '. Check the pack.'
      : label({ due: 'Data review due', review_required: 'Data needs review' }, h?.freshness) ?? '',
    review: state ? 'Development review · pilot-1 · ' + state + ' (shadow only, score unchanged)' : '',
  };
}
