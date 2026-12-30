// Set these in mobile/.env (see .env.example). Expo inlines EXPO_PUBLIC_* at build time.

export const APP_NAME = process.env.EXPO_PUBLIC_APP_NAME || 'ScanBite';

/** Base URL of the backend, e.g. http://192.168.1.20:8000 when testing on your phone. */
export const API_URL = (process.env.EXPO_PUBLIC_API_URL || '').replace(/\/$/, '');

/** Demo mode serves the 8 bundled sample products and needs no backend. */
export const DEMO_MODE = process.env.EXPO_PUBLIC_DEMO_MODE === 'true' || API_URL === '';

export function reviewEnabled(dev: boolean, flag: string | undefined, demo: boolean) {
  return dev && flag === 'true' && !demo;
}
export const POLICY = 'declarations-0.1.2';

export function controls(dev: boolean, demo: boolean, flags: {
  rating?: string; diet?: string; allergen?: string; warning?: string;
} = {}) {
  const allowed = dev === true && demo === false;
  return {
    rating: allowed && flags.rating === 'pilot-1',
    diet: allowed && flags.diet === POLICY,
    allergen: allowed && flags.allergen === POLICY,
    warning: allowed && flags.warning === 'metadata-1',
  };
}

const dev = typeof __DEV__ !== 'undefined' && __DEV__;
export const preview = controls(dev, DEMO_MODE, {
  rating: process.env.EXPO_PUBLIC_RATING_REVIEW,
  diet: process.env.EXPO_PUBLIC_DIET_REVIEW,
  allergen: process.env.EXPO_PUBLIC_ALLERGEN_REVIEW,
  warning: process.env.EXPO_PUBLIC_WARNING_REVIEW,
});
export const recommendations = dev === true && !DEMO_MODE
  && process.env.EXPO_PUBLIC_RECOMMENDATIONS === '1.0.0';
export const classifications = preview.diet || preview.allergen;
export const REVIEW = classifications || reviewEnabled(dev, process.env.EXPO_PUBLIC_DECLARATION_REVIEW, DEMO_MODE);

/** Where "Report a mistake" emails go. Leave empty to hide the button. */
export const SUPPORT_EMAIL = process.env.EXPO_PUBLIC_SUPPORT_EMAIL || '';

export const DEMO_BARCODE = '2000000000015'; // fictional "Multigrain Digestive Biscuits"
