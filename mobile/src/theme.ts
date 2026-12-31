import type { Verdict } from './api/types';

export const colors = {
  ground: '#F5F7F6',
  surface: '#FFFFFF',
  ink: '#172B23',
  ink2: '#3E4944',
  ink3: '#4A5550',
  caption: '#5E6862',
  line: '#DBE5DF',
  lineSoft: '#EDF2EF',
  field: '#81948A',
  logo: '#1D5C43',
  brand: '#146C43',
  brandDark: '#123D2C',
  brandSoft: '#E8F5EE',
  brandMid: '#2C7556',
  brandOnDark: '#D3E6DB',
  placeholder: '#E7EEEA',
  placeholderText: '#50665C',
  amberBg: '#FBF0D2',
  amberText: '#7A5000',
  orange: '#B4460C',
  orangeText: '#9A3A0A',
  orangeBg: '#FBE7D6',
  orangeBar: '#D0661F',
  red: '#A11A2F',
  redText: '#8E1628',
  redBg: '#F8DDE1',
  greenText: '#1D5C43',
  greenBg: '#DCEFE3',
  great: '#1D6B45',
  limeText: '#3F6A0A',
  limeBg: '#EEF5DC',
  limeBar: '#7FA532',
  dark: '#0E1411',
  dark2: '#1C2520',
  darkText: '#E9EFEA',
  darkMuted: '#A9B5AE',
  scanAccent: '#7FD1A6',
};

export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24 };
export const type = {
  heading: { fontSize: 28, fontWeight: '800', letterSpacing: -0.7, color: colors.ink },
  title: { fontSize: 18, fontWeight: '700', color: colors.ink },
  body: { fontSize: 16, lineHeight: 23, color: colors.ink2 },
  detail: { fontSize: 14, lineHeight: 20, color: colors.ink3 },
} as const;
export const page = { width: '100%', maxWidth: 680, alignSelf: 'center', padding: spacing.lg, gap: spacing.lg } as const;

export const radius = { sm: 8, md: 14, lg: 20, xl: 24, pill: 999 };

export const verdictStyle: Record<Verdict, { label: string; text: string; bg: string; ring: string }> = {
  great: { label: 'Great', text: colors.greenText, bg: colors.greenBg, ring: colors.great },
  good: { label: 'Good', text: colors.limeText, bg: colors.limeBg, ring: colors.limeBar },
  limit: { label: 'Limit', text: colors.amberText, bg: colors.amberBg, ring: '#AF6900' },
  avoid: { label: 'Avoid', text: colors.redText, bg: colors.redBg, ring: colors.red },
  unknown: { label: 'Not scored', text: colors.ink3, bg: colors.lineSoft, ring: colors.caption },
};

// System fonts for now; swap in the canvas fonts (Bricolage Grotesque,
// Instrument Sans) with expo-font once the first build works on your phone.
export const fonts = {
  display: undefined as string | undefined,
  body: undefined as string | undefined,
};
