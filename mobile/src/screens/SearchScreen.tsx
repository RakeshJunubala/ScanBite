import { useEffect, useState } from 'react';
import { Keyboard, ScrollView, TextInput, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { search } from '../api/client';
import { ratingLabel } from '../api/rating';
import type { ProductResult } from '../api/types';
import { PackImage } from '../components/PackImage';
import { ScorePill } from '../components/Score';
import { DEMO_MODE, preview } from '../config';
import { Dock } from '../navigation/Dock';
import { lookupTarget } from '../presentation';
import { IconButton, Notice, TextButton } from '../components/ui';
import type { ScreenProps } from '../navigation/types';
import { colors, page, type as typography } from '../theme';

export default function SearchScreen({ navigation, route }: ScreenProps<'Search'>) {
  const [input, setInput] = useState(route.params.query);
  const [query, setQuery] = useState(input);
  const [retry, setRetry] = useState(0);
  const [results, setResults] = useState<ProductResult[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!query) return;
    let active = true;
    search(query).then(r => { if (active) setResults(r); }, () => { if (active) setError(true); });
    return () => { active = false; };
  }, [query, retry]);

  function submit() {
    const q = input.trim();
    const target = lookupTarget(q);
    if (!target) return;
    Keyboard.dismiss();
    if (target === 'Result') return navigation.navigate('Result', { barcode: q });
    setResults(null);
    setError(false);
    setQuery(q);
    setRetry(n => n + 1);
  }

  return <SafeAreaView style={{ flex: 1 }}>
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={page}>
      <Text accessibilityRole="header" style={typography.heading}>{DEMO_MODE ? 'Search demo products' : 'Search products'}</Text>
      <View style={s.field}>
        <TextInput value={input} onChangeText={text => { setInput(text); setQuery(''); }}
          autoFocus onSubmitEditing={submit} returnKeyType="search" autoCorrect={false}
          placeholder="Name, brand or barcode" placeholderTextColor={colors.caption}
          accessibilityLabel="Name, brand or barcode" style={[typography.body, { flex: 1, minHeight: 52 }]} />
        {!!input && <IconButton icon="close" label="Clear search" onPress={() => { setQuery(''); setInput(''); }} />}
        <IconButton icon="search" label="Submit search" onPress={submit} background={colors.brand} color="white" />
      </View>
      {!query ? <Text style={typography.detail}>Enter at least two characters or an 8, 12 or 13 digit barcode.</Text>
        : error ? <Notice title="Search unavailable" detail="Check your connection and try again." retry={submit} />
        : !results ? <Notice busy title="Searching…" />
        : !results.length ? <>
          <Notice title="No matches" detail="Try another spelling or scan the pack to check its barcode." />
          <TextButton label="Scan a product" icon="scan" onPress={() => navigation.navigate('Scanner')} />
        </> : <>
          <Text accessibilityLiveRegion="polite" style={typography.detail}>Showing {results.length} for “{query}”</Text>
          {results.map(({ product, score }) => (
            <Pressable key={product.barcode} style={s.row} accessibilityRole="button"
              onPress={() => navigation.navigate('Result', { barcode: product.barcode })}>
              <PackImage uri={product.image_url} caption="Pack" style={s.thumb} />
              <View style={{ flex: 1, gap: 6 }}>
                <Text style={typography.title}>{product.name}</Text>
                <Text style={typography.detail}>{[product.brand, product.quantity].filter(Boolean).join(' · ') || product.barcode}</Text>
                {score.rating?.withheld ? <Text style={typography.detail}>{ratingLabel(score)}</Text>
                  : (!preview.rating || score.rating) && <ScorePill score={score.score} verdict={score.verdict} />}
              </View>
            </Pressable>
          ))}
        </>}
    </ScrollView>
    <Dock current="Search" />
  </SafeAreaView>;
}

const s = StyleSheet.create({
  field: { flexDirection: 'row', alignItems: 'center', backgroundColor: 'white', borderWidth: 1, borderColor: colors.field, borderRadius: 18, padding: 6, paddingLeft: 14 },
  row: { backgroundColor: 'white', borderWidth: 1, borderColor: colors.line, padding: 14, borderRadius: 18, flexDirection: 'row', gap: 14, alignItems: 'center' },
  thumb: { width: 60, height: 76, borderRadius: 12, backgroundColor: colors.placeholder },
});
