import type { Nutriments, Product } from './api/types';

export function lookupTarget(raw: string) {
  const query = raw.trim();
  if (/^\d+$/.test(query) && [8, 12, 13].includes(query.length)) return 'Result';
  return query.length >= 2 ? 'Search' : null;
}

export const destinations = ['Home', 'Search', 'Scan', 'History', 'Profile'] as const;
export type Destination = typeof destinations[number];
export function transition(current: Destination, next: Destination) {
  if (next === current) return 'stay';
  if (next === 'Home') return 'root';
  return current === 'Home' || next === 'Scan' || next === 'Profile' ? 'push' : 'replace';
}

export function compact(width: number, scale: number) {
  return width < 360 || scale > 1.2;
}

export const measurements: [keyof Nutriments, string, string][] = [
  ['energy_kcal', 'Energy', 'kcal'], ['fat_g', 'Total fat', 'g'], ['saturated_fat_g', 'Saturated fat', 'g'],
  ['trans_fat_g', 'Trans fat', 'g'], ['sugars_g', 'Sugar', 'g'], ['added_sugars_g', 'Added sugar', 'g'],
  ['sodium_mg', 'Sodium', 'mg'], ['fibre_g', 'Fibre', 'g'], ['protein_g', 'Protein', 'g'],
];

export function amount(value: number | null | undefined, unit: string, factor = 1) {
  if (value == null || !Number.isFinite(value) || value < 0) return 'Unavailable';
  const n = value * factor;
  return (n > 0 && n < 0.01 ? '<0.01' : String(+n.toFixed(2))) + ' ' + unit;
}

export function serving(p: Pick<Product, 'is_drink' | 'serving_size_g'>) {
  const grams = p.serving_size_g;
  return !p.is_drink && grams && Number.isFinite(grams) && grams > 0 ? grams : null;
}
