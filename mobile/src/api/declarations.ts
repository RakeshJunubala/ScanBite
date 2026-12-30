import type { ProductResult } from './types';

export const diets = { vegetarian: 'Vegetarian', vegan: 'Vegan', eggetarian: 'Eggetarian', jain: 'Jain' };
export const allergens = {
  peanut: 'Peanut', treenut: 'Tree nuts', wheat: 'Wheat', milk_protein: 'Milk protein source',
  soy: 'Soy', egg: 'Egg', sesame: 'Sesame', gluten: 'Gluten cereals', lactose: 'Lactose',
};
export const labels = {
  compatible: 'Compatible with listed ingredients only', incompatible: 'Incompatible',
  unknown: 'Unknown · check the pack', contains: 'Presence reported',
  may_contain: 'Possible contact', none_declared: 'None declared · absence unconfirmed',
};
const contexts = {
  direct: 'Ingredient', compound: 'Part of a blend', contains: 'Declared', may_contain: 'May contain',
  cross_contact: 'Facility contact', negated: 'Negative claim', dietary_claim: 'Dietary claim',
  processing_claim: 'Processing statement', unresolved: 'Unclear wording', additive_tag: 'Reported additive',
};
const origins = {
  plant: 'Plant source indicated', animal: 'Animal source indicated',
  unknown: 'Origin unknown', multiple_possible: 'Several origins possible',
};
type Item = {
  raw: string; normalized: string; context: keyof typeof contexts; parent: number | null;
  origin: keyof typeof origins; unresolved: boolean; additive_id?: string | null;
  quantity?: { raw: string; basis: 'product' | 'unknown' } | null;
};
type Signal = { raw: string; kind: keyof typeof contexts; scope: string; identity: string; observation: number | null };
type Source = {
  source: string; scope: string; disputed: boolean; matches_record: boolean;
  verification: string; review_source: string | null;
};
type Common = { status: keyof typeof labels; conflicts: number[]; limitations: string[]; reason: string };
type Diet = Common & { claims: number[]; support: number[]; unresolved: number[]; origin_uncertainty: number[] };
type Allergen = Common & { direct: number[]; declared: number[]; traces: number[]; facility: number[]; negatives: number[] };
export type Review = {
  policy_version: string;
  ingredients: { observations: Item[]; original_text: string | null };
  signals: Signal[]; provenance: Source[]; diets: Record<keyof typeof diets, Diet>;
  allergens: Record<keyof typeof allergens, Allergen>;
};

const obj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
const string = (v: unknown): v is string => typeof v === 'string';
const key = (v: unknown, map: object) => string(v) && Object.prototype.hasOwnProperty.call(map, v);
const index = (n: unknown, size: number): n is number => typeof n === 'number' && Number.isInteger(n) && n >= 0 && n < size;
const list = (v: unknown, check: (i: unknown) => boolean) => Array.isArray(v) && v.every(check);

export function readReview(result: ProductResult): Review | null {
  const r = result.declaration_review;
  if (!obj(r) || r.barcode !== result.product.barcode || r.mode !== 'shadow' || r.schema_version !== '1.0.0'
    || !string(r.policy_version) || !['declarations-0.1.0','declarations-0.1.1','declarations-0.1.2'].includes(r.policy_version)
    || typeof r.missing_allergens !== 'boolean'
    || r.missing_ingredients !== !result.product.ingredients_text?.trim()) return null;
  const p = r.ingredients;
  if (!obj(p) || p.schema_version !== '1.0.0' || p.vocabulary_version !== '0.2.0'
    || p.original_text !== (result.product.ingredients_text ?? null) || !Array.isArray(p.observations)) return null;
  const chars = Array.from(result.product.ingredients_text ?? '');
  const rows = p.observations;
  if (rows.length > 512 || !rows.every((o, i) => {
    if (!obj(o) || o.order !== i || !(o.parent === null || index(o.parent, i))
      || !index(o.start, chars.length) || !index(o.end, chars.length + 1) || o.start >= o.end
      || chars.slice(o.start, o.end).join('') !== o.raw || !string(o.normalized)
      || !key(o.origin, origins) || !key(o.context, contexts) || typeof o.unresolved !== 'boolean'
      || !(o.additive_id == null || string(o.additive_id))) return false;
    const q = o.quantity;
    return q == null || (obj(q) && string(q.raw) && string(o.raw) && o.raw.includes(q.raw)
      && (q.basis === 'unknown' || (q.basis === 'product' && o.parent === null)));
  })) return null;
  const signals = r.signals;
  if (!Array.isArray(signals) || signals.length > 512 || !signals.every(s => obj(s) && string(s.raw)
    && string(s.identity) && key(s.kind, contexts) && string(s.scope)
    && (s.scope === 'ingredients' ? index(s.observation, rows.length) && rows[s.observation].raw === s.raw : s.observation === null))
    || !Array.isArray(r.provenance) || r.provenance.length > 64
    || !list(r.provenance, s => obj(s) && string(s.scope) && string(s.source) && string(s.verification)
      && typeof s.disputed === 'boolean' && typeof s.matches_record === 'boolean'
      && (s.review_source === null || string(s.review_source)))) return null;
  const usableList = !r.missing_ingredients && signals.some(s => s.scope === 'ingredients'
    && ['direct','compound','processing_claim'].includes(s.kind));
  const disputed = r.provenance.some(s => s.disputed || !s.matches_record);
  for (const [names, group, dietary] of [[diets, r.diets, true], [allergens, r.allergens, false]] as const) {
    if (!obj(group)) return null;
    for (const name of Object.keys(names)) {
      const a = group[name];
      if (!obj(a) || !string(a.reason) || !list(a.limitations, string)
        || !string(a.status) || !(dietary ? ['compatible','incompatible','unknown']
          : ['contains','may_contain','none_declared','unknown']).includes(a.status)) return null;
      const fields = dietary ? ['claims','support','unresolved','origin_uncertainty'] : ['direct','declared','traces','facility','negatives'];
      if (![...fields,'conflicts'].every(f => list(a[f], n => index(n, signals.length)))) return null;
      const count = (f: string) => (a[f] as number[]).length;
      if (dietary) {
        if (a.status !== 'unknown' && !count('support')) return null;
        if (a.status === 'compatible' && (!usableList || disputed || count('conflicts') || count('limitations')
          || count('unresolved') || count('origin_uncertainty'))) return null;
      } else {
        const kinds: Record<string, string[]> = {direct:['direct','compound','processing_claim'], declared:['contains'],
          traces:['may_contain'], facility:['cross_contact'], negatives:['negated']};
        if (!fields.every(f => (a[f] as number[]).every(i => kinds[f].includes(signals[i].kind)))) return null;
        if ((a.status === 'contains') !== Boolean(count('direct') + count('declared'))) return null;
        if (a.status !== 'contains' && ((a.status === 'may_contain') !== Boolean(count('traces') + count('facility')))) return null;
        if (a.status === 'none_declared' && (!usableList || disputed || r.missing_allergens
          || !signals.some(s => s.kind === 'contains') || rows.some(o => o.unresolved)
          || count('negatives') || count('limitations') || count('conflicts'))) return null;
      }
    }
  }
  return r as unknown as Review;
}

export function describeItem(o: Item, rows: Item[], kind = o.context) {
  const parent = o.parent === null ? null : rows[o.parent];
  return [(!parent || kind !== 'compound') && contexts[kind], parent && 'In ' + parent.normalized,
    o.quantity && o.quantity.raw + (o.quantity.basis === 'product' ? ' of product' : ' · basis unknown'),
    o.additive_id && 'Additive ' + o.additive_id, origins[o.origin],
    o.unresolved && 'Could not fully identify this wording.'].filter(Boolean).join(' · ');
}

export function sourceLabel(s: Source) {
  const name = s.source === 'manufacturer' ? 'Manufacturer' : s.source === 'packaging' ? 'Packaging'
    : ['community','off'].includes(s.source) ? 'Community' : s.source === 'retailer' ? 'Retailer' : 'Source unknown';
  if (s.disputed || !s.matches_record) return name + ' · evidence differs or is disputed';
  return name + (s.verification === 'verified' && s.review_source === 'packaging'
    ? ' · checked against packaging' : ' · independent verification unknown');
}

// Selection is used only for local ordering. Never send, log or save it.
export function localOrder<T extends string>(names: T[], selected: readonly string[]) {
  return [...names].sort((a,b) => Number(selected.includes(b)) - Number(selected.includes(a)));
}
