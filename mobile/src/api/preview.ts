import { profileAlerts } from '../profile/alerts';
import type { Profile } from '../profile/types';
import { evidenceView, supported } from './evidence';
import type { Core, ProductResult } from './types';

const core: Core[] = ['energy_kcal', 'sugars_g', 'saturated_fat_g', 'sodium_mg'];

export function measuredHighs(result: ProductResult, view = evidenceView(result)) {
  return result.score.nutrients.filter(n => {
    if (n.kind !== 'negative' || n.level !== 'high') return false;
    if (n.key !== 'trans_fat_g' && !view.available.has(n.key)) return false;
    const raw = result.product.nutriments[n.key as keyof typeof result.product.nutriments];
    // The backend classifies raw measurements and rounds display facts to one decimal.
    return typeof raw === 'number' && raw > 0 && typeof n.value === 'number'
      && Math.abs(n.value - raw) <= 0.050000001;
  });
}

export function ratingPreview(result: ProductResult, view = evidenceView(result)) {
  const { score, assessment: a } = result;
  const evidence = supported(result.evidence);
  const unknown = { show: false, text: 'Insufficient or invalid information for a rating.' };
  if (!evidence || a?.mode !== 'shadow' || a.policy_version !== 'pilot-1'
    || a.composite_eligible !== (a.state === 'eligible')) return unknown;
  if (a.state === 'partial_nutrition' && view.gaps.length) {
    return { show: false, text: 'Partial nutrition information. Missing or unusable · ' + view.gaps.join(', ') };
  }
  if (view.gaps.length || score.incomplete) return unknown;
  if (a.state === 'provisional_nutrition' && !view.ingredientsAvailable) {
    return { show: false, text: 'Nutrition information available. Ingredient information is incomplete.' };
  }
  if (!Number.isInteger(score.score) || score.score === null || score.score < 0 || score.score > 100) return unknown;
  if (a.state !== 'eligible' || !view.ingredientsAvailable || evidence.ingredient_text !== 'available'
    || !core.every(k => ['available', 'zero'].includes(evidence.core?.[k] ?? ''))
    || !['great', 'good', 'limit', 'avoid'].includes(score.verdict)) return unknown;
  return { show: true, text: 'A full rating does not establish independent verification of the label.' };
}

// Compare two local runs. No change to stored facts, score or the live alert list.
export function metadataPreview(profile: Profile, { product, score, evidence }: ProductResult) {
  const original = product.ingredients_text ?? '';
  const text = original.replace(/\bLokmanya Tilak Marg\b/gi, 'street address');
  const contact = /\bPh\.\s*:\s*\+91-120-\d{7}\b/gi;
  const rest = text.replace(contact, 'phone');
  const phoneOnly = rest !== text && !product.additives.length && !/120|carmine|cochineal/i.test(rest);
  const corrected = phoneOnly ? { ...score, additives: score.additives.filter(a => a.code !== '120') } : score;
  const simulated = profileAlerts(profile, { ...product, ingredients_text: rest }, corrected, evidence);
  // Older responses may lack the numeric additive fact. Require an explicit
  // list entry. Indigo carmine and precautionary statements do not qualify.
  if (/\b(no|not|without|free|traces?|may|facility|factory|possible)\b/i.test(rest)
    || !/(?:^|,)\s*(?:ingredients\s*:\s*)?(?:carmine|cochineal|ins\s*120|e120)\s*(?=,|\.?$)/i.test(rest)) {
    return simulated;
  }
  return simulated.map(a => profile.diets.some(id => id === a.id) && a.status !== 'warn'
    ? { ...a, status: 'warn' as const, title: 'Carmine listed', detail: 'Check the original ingredient declaration.' }
    : a);
}

export function metadataDifferences(result: ProductResult) {
  // Fixed comparison categories, independent of the user's private selections.
  const probe: Profile = { conditions: [], allergies: ['sesame'], diets: ['vegan', 'vegetarian', 'jain', 'eggetarian'] };
  const before = profileAlerts(probe, result.product, result.score, result.evidence);
  const after = metadataPreview(probe, result);
  return before.filter(a => a.status === 'warn' && after.some(b => b.id === a.id && b.status !== a.status));
}
