import { useFocusEffect } from '@react-navigation/native';
import { useCallback, useState } from 'react';
import { Alert as RNAlert, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { historyMode } from '../api/client';
import { historyLabel, type Mode } from '../api/rating';
import { Icon } from '../components/Icon';
import { Logo } from '../components/Logo';
import { ScorePill } from '../components/Score';
import { Card, Notice, Tag, TextButton } from '../components/ui';
import { APP_NAME, DEMO_BARCODE, DEMO_MODE, preview } from '../config';
import { demoProduct } from '../demo/demo';
import { clearHistory, loadHistory, timeAgo, type HistoryItem } from '../history/storage';
import type { ScreenProps } from '../navigation/types';
import { colors, page, radius, type as typography } from '../theme';
import { Dock } from '../navigation/Dock';
import { ScanArt } from '../components/ScanArt';
import { compact } from '../presentation';

export default function HomeScreen({ navigation, route }: ScreenProps<'Home'> | ScreenProps<'History'>) {
  const full = route.name === 'History';
  const { width, fontScale } = useWindowDimensions();
  const small = compact(width, fontScale);
  const [status, setStatus] = useState<'busy' | 'error' | 'done'>('busy');
  const [retry, setRetry] = useState(0);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [current, setCurrent] = useState<Mode>('unsupported');
  useFocusEffect(
    useCallback(() => {
      // Existing history predates mode tags. Hide old fictional scans in real mode and vice versa.
      let active = true;
      setCurrent('unsupported');
      setStatus('busy');
      loadHistory().then(items => {
        if (!active) return;
        setStatus('done');
        setHistory(items.filter(item => Boolean(demoProduct(item.barcode)) === DEMO_MODE));
      }).catch(() => { if (active) setStatus('error'); });
      void historyMode().then(value => { if (active) setCurrent(value); }).catch(() => undefined);
      return () => { active = false; };
    }, [retry]),
  );

  const confirmClearHistory = () => {
    RNAlert.alert('Clear your scan history?', 'This removes every scan from this phone. Your health choices stay.', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Clear',
        style: 'destructive',
        onPress: async () => {
          await clearHistory();
          setHistory([]);
        },
      },
    ]);
  };

  return (
    <SafeAreaView style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={page}>
        <View style={styles.row}>
          <Logo size={36} background={colors.logo} />
          <Text style={[typography.heading, { fontSize: 24, flex: 1 }]}>{APP_NAME}</Text>
          {DEMO_MODE && <Tag label="Demo" color={colors.amberText} background={colors.amberBg} />}
        </View>
        {full ? <>
          <Text accessibilityRole="header" style={typography.heading}>Scan history</Text>
          <Text style={typography.detail}>Your last 30 opened products stay on this phone. Open a product to check its latest details.</Text>
          {!!history.length && <TextButton label="Clear all history" onPress={confirmClearHistory} color={colors.redText} />}
        </> : <>
          <Pressable accessibilityRole="button" accessibilityLabel="Scan a product" onPress={() => navigation.navigate('Scanner')}
            style={({ pressed }) => [styles.hero, pressed && { backgroundColor: colors.brandDark }]}>
            <View style={{ flex: 1, gap: 10 }}>
              <Text style={[typography.heading, { color: 'white' }]}>Scan a product</Text>
              <Text style={{ fontSize: 15, color: 'white' }}>Check nutrition, ingredients and alerts.</Text>
              <View style={styles.camera}>
                <Icon name="scan" color={colors.brand} size={20} />
                <Text style={styles.action}>Open scanner</Text>
              </View>
            </View>
            {!small && <ScanArt />}
          </Pressable>
          <Pressable accessibilityRole="button" onPress={() => navigation.navigate('Search', { query: '' })} style={styles.field}>
            <Icon name="search" color={colors.brand} />
            <Text style={[typography.body, { flex: 1 }]}>Search by name or barcode</Text>
          </Pressable>
          {DEMO_MODE && <TextButton label="Try a fictional product" onPress={() => navigation.navigate('Result', { barcode: DEMO_BARCODE })} />}
          <View style={styles.row}>
            <Text accessibilityRole="header" style={[typography.title, { flex: 1 }]}>Recent scans</Text>
            <TextButton label="View history" onPress={() => navigation.navigate('History')} />
          </View>
        </>}
        {status === 'busy' ? <Notice busy title="Loading history…" /> : status === 'error'
          ? <Notice title="Couldn’t read history" retry={() => setRetry(retry + 1)} />
          : !history.length ? <Notice title="No scans yet" detail="Products you open will appear here. Your history stays on this phone." />
          : <Card>
            {history.slice(0, full ? 30 : 3).map((item, i) => {
              const label = historyLabel(current, item);
              return <Pressable key={item.barcode} accessibilityRole="button"
                onPress={() => navigation.navigate('Result', { barcode: item.barcode })}
                style={[styles.row, { padding: 14 }, i > 0 && styles.divider]}>
                {!small && <Icon name="history" color={colors.brand} />}
                <View style={{ flex: 1, gap: 5 }}>
                  <Text style={styles.name}>{item.name}</Text>
                  <Text style={typography.detail}>{[item.brand, item.quantity, timeAgo(item.scannedAt)].filter(Boolean).join(' · ')}</Text>
                  {label ? <Text style={typography.detail}>{label}</Text>
                    : (!preview.rating || current === 'controlled') && <ScorePill score={item.score} verdict={item.verdict} />}
                </View>
                <Icon name="chevronRight" color={colors.caption} />
              </Pressable>;
            })}
          </Card>}
        {!full && <TextButton icon="shield" label="Manage private alerts" onPress={() => navigation.navigate('Onboarding', { editing: true })} />}
      </ScrollView>
      <Dock current={route.name} />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  hero: { backgroundColor: colors.brand, padding: 20, borderRadius: radius.xl, flexDirection: 'row', alignItems: 'center', gap: 6 },
  camera: { alignSelf: 'flex-start', backgroundColor: 'white', borderRadius: radius.pill, padding: 12, flexDirection: 'row', alignItems: 'center', gap: 6 },
  action: { fontSize: 15, fontWeight: '700', color: colors.brand, flexShrink: 1 },
  field: { backgroundColor: 'white', borderWidth: 1, borderColor: colors.field, borderRadius: radius.md, padding: 15, flexDirection: 'row', alignItems: 'center', gap: 10 },
  name: { fontWeight: '700', fontSize: 16, color: colors.ink },
  divider: { borderTopColor: colors.line, borderTopWidth: 1 },
});
