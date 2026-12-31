import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { getSuggestions } from '../api/client';
import { empty, fields, localOptions, preferences, type Preference, type Suggestions } from '../api/recommendations';
import type { ProductResult } from '../api/types';
import { useProfile } from '../profile/ProfileContext';
import { amount, measurements } from '../presentation';
import { colors } from '../theme';
import { PackImage } from './PackImage';
import { ScorePill } from './Score';
import { Card, SectionTitle, TextButton } from './ui';

type Choice = ReturnType<typeof localOptions>[number];

const number = (n: number) => Math.abs(n) > 0 && Math.abs(n) < 0.01 ? '<0.01' : String(+n.toFixed(2));

type Context = { source: ProductResult; onOpen: (code: string) => void };

function ChoiceCard({ item, basis, source, onOpen }: Context & { item: Choice; basis: string }) {
  const [open, setOpen] = useState(false);
  const { product, score, evidence } = item.candidate;
  const gain = item.changes.find(d => d.effect === 'better');
  const losses = item.changes.filter(d => d.effect === 'tradeoff');
  return <Card style={s.card}>
    <View style={s.row}>
      <PackImage uri={product.image_url} style={s.image} caption="Pack" />
      <View style={s.flex}>
        <Text style={s.title}>{product.name}</Text>
        <Text style={s.small}>{[product.brand, product.quantity].filter(Boolean).join(' · ')}</Text>
      </View>
    </View>
    <View style={s.wrap}>
      <ScorePill score={score.score} verdict={score.verdict} />
      {item.points !== null && <Text style={s.title}>+{item.points} rating points</Text>}
    </View>
    <Text style={s.body}>{item.subtype} · per {basis}</Text>
    {gain && <Text style={s.gain}>{fields[gain.key][0]} · {number(Math.abs(gain.delta))} {fields[gain.key][1]} {gain.delta > 0 ? 'more' : 'less'}</Text>}
    {!!losses.length && <Text style={s.note}>Trade-offs · {losses.map(d =>
      (d.delta > 0 ? 'more ' : 'less ') + fields[d.key][0].toLowerCase()).join(', ')}</Text>}
    {item.other_packs > 0 && <Text style={s.small}>{item.other_packs} similar pack(s) grouped by matching declarations.</Text>}
    {item.uncertain && <Text style={s.note}>Compatibility unconfirmed. Check the pack before choosing.</Text>}
    <View style={s.wrap}>
      <Text style={s.small}>{evidence?.freshness === 'scheduled' ? 'Review scheduled' : 'Freshness unconfirmed'} · Check the pack</Text>
    </View>
    <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }}
      accessibilityLabel={(open ? 'Hide details for ' : item.points === null ? 'View facts for ' : 'Compare nutrients with ') + product.name}
      onPress={() => setOpen(!open)} style={s.toggle}>
      <Text style={s.link}>{open ? 'Hide details  −' : item.points === null ? 'View product facts  +' : 'Compare nutrients  +'}</Text>
    </Pressable>
    {open && <View style={s.details}>
      {item.points === null ? <Text style={s.body}>Ingredients · {product.ingredients_text}</Text> : <>
        <Text style={s.title}>Per {basis} · scanned → alternative</Text>
        <Text style={s.body}>{source.product.name} ({source.score.score}/100) → {product.name} ({score.score}/100)</Text>
        {item.changes.map(d => <View key={d.key} style={s.measure}>
          <Text style={s.title}>{fields[d.key][0]}</Text>
          <Text style={s.body}>{amount(d.from, fields[d.key][1])} → {amount(d.to, fields[d.key][1])}</Text>
          <Text style={d.effect === 'tradeoff' ? s.loss : d.effect === 'better' ? s.gain : s.small}>
            {d.effect === 'same' ? 'Equal' : (d.effect === 'better' ? 'Improvement' : 'Trade-off') +
              ' · ' + amount(Math.abs(d.delta), fields[d.key][1]) + (d.delta > 0 ? ' more' : ' less') +
              (d.percent ? ' (' + number(Math.abs(d.percent)) + '%)' : '')}
          </Text>
        </View>)}
        {!!item.missing.length && <Text style={s.small}>Missing values · {item.missing.map(k => fields[k][0]).join(', ')}</Text>}
        {measurements.filter(([key]) => !(key in fields)).map(([key, label, unit]) =>
          <Text key={key} style={s.small}>{label} · {amount(source.product.nutriments[key], unit)} → {amount(product.nutriments[key], unit)}</Text>)}
        <Text style={s.small}>Different preparation or serving sizes cannot be compared here.</Text>
      </>}
      {item.alerts.map(a => <View key={a.id}>
        <Text style={s.title}>{a.title}</Text><Text style={s.body}>{a.detail}</Text>
      </View>)}
    </View>}
    <TextButton label="Open product" icon="chevronRight" onPress={() => onOpen(product.barcode)} />
  </Card>;
}

function Group({ items, title, basis, ...context }: Context & { items: Choice[]; title: string; basis: string }) {
  const [all, setAll] = useState(false);
  if (!items.length) return null;
  return <View style={s.stack}>
    <Text accessibilityRole="header" style={s.title}>{title} · {items.length}</Text>
    {items.slice(0, all ? items.length : 1).map(item =>
      <ChoiceCard {...context} key={item.candidate.product.barcode} item={item} basis={basis} />)}
    {items.length > 1 && <TextButton expanded={all} label={all ? 'Show fewer' : 'Show ' + (items.length - 1) + ' more'}
      onPress={() => setAll(!all)} />}
  </View>;
}

export function Recommendations({ source, onOpen }: Context) {
  const { profile } = useProfile();
  const [order, setOrder] = useState<Preference>('overall');
  const [retry, setRetry] = useState(0);
  const [data, setData] = useState<Suggestions | 'loading' | 'error' | null>('loading');
  useEffect(() => {
    let active = true;
    setData('loading');
    getSuggestions(source).then(r => { if (active) setData(r); }, () => { if (active) setData('error'); });
    return () => { active = false; };
  }, [source, retry]);

  if (data === 'error') return <View>
    <Text style={s.body}>Could not load comparisons. Check your connection.</Text>
    <TextButton label="Retry comparisons" onPress={() => setRetry(retry + 1)} />
  </View>;
  if (!data || data === 'loading') return <Text style={s.body}>{data === 'loading'
    ? 'Checking comparable products…' : 'This server does not provide a supported comparison.'}</Text>;
  const items = localOptions(data.items, profile, order);
  const discovery = data.state === 'source_unrated';
  return <View style={s.stack}>
    <SectionTitle title="Product comparisons" />
    {!!empty[data.state] && <Text style={s.body}>{discovery && !data.items.length
      ? 'No full rating for this product. No comparable items to show.' : empty[data.state]}</Text>}
    {!!items.length && <>
      <Text style={s.body}>{data.purpose} · {data.basis}. {discovery ? 'Browse only.' :
        'At least ' + data.minimum + ' more rating points and a measured nutrient improvement.'}</Text>
      <Text style={s.small}>Draft ratings. Independent verification is unconfirmed. Check labels and ingredient origins.
        {data.basis === '100 g dry' ? ' Dry basis inferred from product information.' : ''}</Text>
      {!discovery && items.length > 1 && <>
        <Text style={s.title}>Sort each group</Text>
        <ScrollView horizontal contentContainerStyle={s.options}>
          {(Object.keys(preferences) as Preference[]).map(key => (
            <Pressable key={key} accessibilityRole="button" accessibilityState={{ selected: key === order }}
              onPress={() => setOrder(key)} style={[s.choice, order === key && s.selected]}>
              <Text style={[s.link, order === key && s.white]}>{preferences[key]}</Text>
            </Pressable>
          ))}
        </ScrollView>
      </>}
    </>}
    {data.items.length > items.length && <Text style={s.note}>{items.length
      ? 'Some options were hidden by your local alerts.' : 'Local alerts excluded all returned options. Other comparable products may exist.'}</Text>}
    <Group source={source} onOpen={onOpen} key={'direct' + order} items={items.filter(i => i.relation === 'direct')}
      title={discovery ? 'Browse only' : 'Direct matches'} basis={data.basis ?? ''} />
    <Group source={source} onOpen={onOpen} key={'adjacent' + order} items={items.filter(i => i.relation === 'adjacent')}
      title="Adjacent options · different type or category" basis={data.basis ?? ''} />
    <Text style={s.small}>{data.limited ? 'Limited selection. ' : ''}Catalogue coverage is incomplete. Comparisons cannot establish safety or the healthiest choice.</Text>
  </View>;
}

const s = StyleSheet.create({
  measure: { gap: 4, paddingBottom: 10, borderBottomColor: colors.line, borderBottomWidth: 1 },
  loss: { fontSize: 15, fontWeight: '700', color: colors.amberText },
  card: { padding: 15, gap: 7 },
  stack: { gap: 12 },
  flex: { flex: 1, gap: 3 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 },
  image: { width: 56, height: 66, borderRadius: 10 },
  title: { fontSize: 15, fontWeight: '700', color: colors.ink },
  body: { fontSize: 15, color: colors.ink2 },
  small: { fontSize: 14, color: colors.ink3 },
  gain: { fontSize: 15, fontWeight: '700', color: colors.brandDark },
  note: { fontSize: 14, padding: 9, backgroundColor: colors.amberBg, color: colors.amberText, borderRadius: 10 },
  toggle: { backgroundColor: colors.brandSoft, padding: 12, borderRadius: 12, minHeight: 48, justifyContent: 'center' },
  link: { color: colors.brandDark, fontSize: 15, fontWeight: '700' },
  options: { gap: 7 },
  choice: { justifyContent: 'center', minHeight: 48, paddingHorizontal: 12, borderRadius: 14, backgroundColor: colors.brandSoft },
  selected: { backgroundColor: colors.brand },
  white: { color: colors.surface },
  details: { gap: 10, borderTopWidth: 1, borderTopColor: colors.line, paddingTop: 10 },
});
