// Mirrors backend/app/models.py. Values are per 100 g (food) or 100 ml (drinks).

export type DataStatus = 'verified' | 'community' | 'provisional' | 'sample';
export type Verdict = 'great' | 'good' | 'limit' | 'avoid' | 'unknown';
export type Level = 'low' | 'medium' | 'high';
export type Risk = 'none' | 'low' | 'moderate' | 'high' | 'unknown';

export interface Nutriments {
  energy_kcal?: number | null;
  fat_g?: number | null;
  saturated_fat_g?: number | null;
  trans_fat_g?: number | null;
  sugars_g?: number | null;
  added_sugars_g?: number | null;
  sodium_mg?: number | null;
  fibre_g?: number | null;
  protein_g?: number | null;
  fruit_veg_nuts_pct?: number | null;
}

export interface Product {
  barcode: string;
  name: string;
  brand?: string | null;
  quantity?: string | null;
  category?: string | null;
  is_drink: boolean;
  nutriments: Nutriments;
  serving_size_g?: number | null;
  ingredients_text?: string | null;
  additives: string[];
  allergens: string[];
  traces: string[];
  labels: string[];
  image_url?: string | null;
  status: DataStatus;
}

export interface NutrientFact {
  key: string;
  label: string;
  value: number;
  unit: string;
  kind: 'negative' | 'positive' | 'neutral';
  level?: Level | null;
  percent_daily?: number | null;
  per_serving?: number | null;
}

export interface AdditiveFact {
  code: string;
  name: string;
  function: string;
  risk: Risk;
  note?: string | null;
  known: boolean;
  animal: 'yes' | 'maybe' | 'no';
}

export interface ProcessingFlag {
  key: string;
  label: string;
  penalty: number;
}

export interface ScoreResult {
  rating?: { version: string; policy: string; state: string; withheld: boolean };
  score: number | null;
  verdict: Verdict;
  reason: string;
  nutrients: NutrientFact[];
  additives: AdditiveFact[];
  processing: ProcessingFlag[];
  breakdown: {
    nutrition?: number | null;
    additive_penalty: number;
    processing_penalty: number;
    caps_applied: string[];
  };
  incomplete: boolean;
  missing: string[];
  method_version: string;
}

/**
 * Where a product sits among the others the server holds in its category.
 * Absent when the category is too small to say anything, or has no category.
 */
export interface CategoryRank {
  category: string;
  better_than_percent: number;
  total: number;
}

export interface ProductResult {
  declaration_review?: unknown;
  product: Product;
  score: ScoreResult;
  rank?: CategoryRank | null;
  evidence?: ProductEvidence | null;
  assessment?: ShadowAssessment | null;
}

export type Core = 'energy_kcal' | 'sugars_g' | 'saturated_fat_g' | 'sodium_mg';
export type Scope = 'identity' | 'barcode' | 'brand' | 'category' | 'nutrition' | 'ingredients' |
  'allergens' | 'traces' | 'dietary' | 'symbols' | 'images';
export interface Observation {
  scope: Scope;
  source: 'off' | 'manufacturer' | 'retailer' | 'packaging' | 'submission' | 'other';
  retrieved_at?: string | null;
  verification: 'unreviewed' | 'pending_review' | 'verified' | 'disputed' | 'rejected';
  label_reviewed_at?: string | null;
}
export interface EvidenceHistory {
  observations?: Observation[];
  omitted_observations?: number;
  conflicts?: Scope[];
  conflict_status?: 'unknown' | 'unresolved' | 'none_detected';
  conflicting_nutrients?: string[];
  original_retrieved_at?: string | null;
  latest_retrieved_at?: string | null;
  label_reviewed_at?: string | null;
  next_review_at?: string | null;
  freshness?: 'unknown' | 'scheduled' | 'due' | 'review_required';
}
export interface ProductEvidence {
  schema_version: '1.0.0' | '1.1.0';
  core?: Partial<Record<Core, 'available' | 'zero' | 'missing' | 'invalid' | 'contradictory' | 'withheld'>>;
  missing_core?: Core[];
  ingredient_text?: 'available' | 'missing';
  exhaustive_ingredients?: 'unknown';
  unknown_additive_codes?: string[];
  unresolved_additive_origins?: string[];
  vegetarian_claim?: 'claimed' | 'unknown';
  allergen_evidence?: 'reported' | 'unknown';
  reported_allergens?: string[] | null;
  reported_traces?: string[] | null;
  human_verification?: 'record_marked_verified' | 'unknown';
  provenance?: DataStatus;
  freshness?: EvidenceHistory['freshness'];
  history?: EvidenceHistory | null;
}
export interface ShadowAssessment {
  mode: 'shadow';
  policy_version: 'pilot-1';
  state: 'eligible' | 'partial_nutrition' | 'provisional_nutrition' | 'unknown';
  composite_eligible: boolean;
}
