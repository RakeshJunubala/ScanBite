import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { ProductResult } from '../api/types';
import { evidenceView } from '../api/evidence';
import { measuredHighs } from '../api/preview';
import { amount, measurements, serving } from '../presentation';
import { colors, type as typography } from '../theme';
import { Card, Tag, TextButton } from './ui';

export function Nutrition({ result }: { result: ProductResult }) {
  const [expanded, setExpanded] = useState(false);
  const [portion, setPortion] = useState(false);
  const { product, score } = result;
  const view = evidenceView(result);
  const high = measuredHighs(result, view);
  const grams = serving(product);
  const basis = product.is_drink ? '100 ml' : '100 g';
  const factor = portion && grams ? grams / 100 : 1;
  return <Card style={s.card}>
    <Text accessibilityRole="header" style={typography.title}>Nutrition</Text>
    <Text style={typography.detail}>Per {basis} · {view.nutrition}</Text>
    {high.map(n => <Text key={n.key} style={s.warning}>High in {n.label.toLowerCase()} · {n.value} {n.unit}</Text>)}
    <TextButton expanded={expanded} onPress={() => setExpanded(!expanded)}
      icon={expanded ? 'chevronDown' : 'chevronRight'} label={expanded ? 'Hide nutrition values' : 'See all nutrition values'} />
    {expanded && <>
      {grams && <View style={s.row}>
        {[basis, grams + ' g serving'].map((name, i) =>
          <Pressable key={name} accessibilityRole="button" accessibilityState={{ selected: portion === !!i }}
            onPress={() => setPortion(!!i)} style={[s.tab, portion === !!i && { backgroundColor: colors.brand }]}>
            <Text style={{ color: portion === !!i ? 'white' : colors.brand, fontWeight: '700' }}>Per {name}</Text>
          </Pressable>)}
      </View>}
      <Text style={typography.detail}>{portion ? 'Serving values are calculated from the per-100 g amounts.' :
        'Check whether the pack lists dry or prepared amounts. Preparation may change the values.'}</Text>
      {measurements.map(([key, label, unit]) => {
        const fact = score.nutrients.find(n => n.key === key);
        const core = ['energy_kcal', 'sugars_g', 'saturated_fat_g', 'sodium_mg'].includes(key);
        const raw = core && !view.available.has(key) ? null : product.nutriments[key];
        const level = !portion && raw != null && fact?.level;
        return <View key={key} style={[s.row, s.line]}>
          <Text style={typography.body}>{label}</Text>
          <Text style={s.value}>{amount(raw, unit, factor)}</Text>
          {level && <Tag label={level} background={colors.lineSoft} color={colors.ink} />}
        </View>;
      })}
    </>}
  </Card>;
}

const s = StyleSheet.create({
  card: { padding: 16, paddingBottom: 10, gap: 8 },
  warning: { color: colors.orangeText, fontWeight: '700', fontSize: 15 },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 },
  line: { borderTopWidth: 1, borderTopColor: colors.line, paddingVertical: 10, justifyContent: 'space-between' },
  tab: { minHeight: 48, justifyContent: 'center', padding: 10, borderRadius: 14, backgroundColor: colors.brandSoft },
  value: { color: colors.ink, fontWeight: '700', fontSize: 16 },
});
