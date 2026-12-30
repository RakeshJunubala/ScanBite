import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { allergens, describeItem, diets, labels, localOrder, readReview, sourceLabel, type Review } from '../api/declarations';
import type { ProductResult } from '../api/types';
import { colors } from '../theme';
import { classifications, POLICY, preview } from '../config';
import { Card } from './ui';

function Toggle({ title, open, press, detail }: { title: string; open: boolean; press: () => void; detail?: string }) {
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} onPress={press} style={s.toggle}>
      <View style={s.flex}>
        <Text style={s.title}>{title}</Text>
        {detail ? <Text style={s.body}>{detail}</Text> : null}
      </View>
      <Text accessible={false} style={s.action}>{open ? '−' : '+'}</Text>
    </Pressable>
  );
}

function Evidence({ r, ids, title }: { r: Review; ids: number[]; title: string }) {
  const [expanded, setExpanded] = useState(false);
  if (!ids.length) return null;
  const text = [...new Set(ids.map(i => {
    const signal = r.signals[i];
    return signal.kind === 'additive_tag' ? signal.raw.replace(/^en:e(\d)/i, 'E $1') : signal.raw;
  }))];
  return <View>
    <Text style={s.small}>{title}</Text>
    <Text style={s.body}>{(expanded ? text : text.slice(0, 3)).join(' · ')}</Text>
    {text.length > 3 && <Toggle title={expanded ? 'Show fewer' : 'Show all ' + text.length}
      open={expanded} press={() => setExpanded(!expanded)} />}
  </View>;
}

function Sources({ r, scope }: { r: Review; scope: string }) {
  const names = [...new Set(r.provenance.filter(e => e.scope === scope).map(sourceLabel))];
  return names.length ? <Text style={s.small}>{scope === 'dietary' ? 'Label claims' : scope === 'ingredients' ? 'Ingredients' : scope === 'traces' ? 'Traces' : 'Allergen tags'} · {names.join(' / ')}</Text> : null;
}

function Ingredients({ r }: { r: Review }) {
  const [show, setShow] = useState(false);
  const [limit, setLimit] = useState(5);
  const rows = r.ingredients.observations;
  if (!r.ingredients.original_text?.trim()) return <Text style={s.body}>Ingredient list unavailable. Check the package.</Text>;
  return <>
    <Sources r={r} scope="ingredients" />
    <Toggle title="Original wording" open={show} press={() => setShow(!show)} />
    {show && <Text selectable style={s.body}>{r.ingredients.original_text}</Text>}
    {!rows.length && <Text style={s.body}>No individual ingredients could be identified.</Text>}
    {rows.slice(0, limit).map((o, i) => (
      <View key={i} style={[s.entry, o.parent !== null && s.child]}>
        <Text style={s.title}>{o.unresolved ? o.raw : o.normalized}</Text>
        <Text style={s.body}>{describeItem(o, rows, r.signals.find(s => s.observation === i)?.kind)}</Text>
      </View>
    ))}
    {limit < rows.length && <Pressable accessibilityRole="button" style={s.toggle} onPress={() => setLimit(limit + 8)}>
      <Text style={s.title}>Show more · {rows.length - limit} remaining</Text>
    </Pressable>}
  </>;
}

function Findings({ r, dietary, selected }: { r: Review; dietary: boolean; selected: string[] }) {
  const [expanded, setExpanded] = useState('');
  const names = dietary ? diets : allergens;
  return <>
    {dietary && <Text style={s.body}>These results use limited ingredient rules. Jain and eggetarian practices vary.</Text>}
    <Sources r={r} scope="ingredients" />
    <Sources r={r} scope={dietary ? 'dietary' : 'allergens'} />
    {!dietary && <Sources r={r} scope="traces" />}
    {localOrder(Object.keys(names), selected).map(id => {
      const d = dietary ? r.diets[id as keyof typeof diets] : null;
      const a = r.allergens[id as keyof typeof allergens];
      const item = d ?? a;
      const open = id === expanded;
      const title = id === 'lactose' ? 'Lactose · intolerance' : id === 'gluten' ? 'Gluten · dietary' : (names as Record<string,string>)[id];
      return <View key={id} style={s.entry}>
        <Toggle title={title} open={open} press={() => setExpanded(open ? '' : id)}
          detail={labels[item.status] + (item.conflicts.length ? ' · Conflicting evidence' : '')} />
        {open && <View style={s.box}>
          <Text style={s.body}>{item.reason}</Text>
          {d ? <>
            <Evidence r={r} ids={d.claims.filter(i => r.signals[i].scope === 'dietary')} title="Reported label claim" />
            <Evidence r={r} ids={d.claims.filter(i => r.signals[i].scope !== 'dietary')} title="Claim in ingredient text" />
            <Text style={s.small}>ScanBite ingredient assessment · {labels[d.status]}</Text>
            <Evidence r={r} ids={d.support} title="Ingredient or declaration evidence" />
            <Evidence r={r} ids={d.origin_uncertainty} title="Origin unclear" />
            <Evidence r={r} ids={d.unresolved} title="Unresolved wording" />
          </> : <>
            <Evidence r={r} ids={a.direct} title="Listed ingredient" />
            <Evidence r={r} ids={a.declared} title="Reported contains declaration" />
            <Evidence r={r} ids={a.traces} title="May contain" />
            <Evidence r={r} ids={a.facility} title="Possible facility contact" />
            <Evidence r={r} ids={a.negatives} title="Negative claim" />
          </>}
          <Evidence r={r} ids={item.conflicts} title="Conflicting evidence" />
          {item.limitations.map(note => <Text key={note} style={s.small}>{note}</Text>)}
        </View>}
      </View>;
    })}
  </>;
}

export function DeclarationCard({ result, selected }: { result: ProductResult; selected: string[] }) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState('Ingredients');
  const decoded = readReview(result);
  const r = classifications && decoded?.policy_version !== POLICY ? null : decoded;
  const tabs = ['Ingredients'];
  if (preview.diet) tabs.push('Diets');
  if (preview.allergen) tabs.push('Allergens');
  return <Card style={s.card}>
    <Text style={s.badge}>DEVELOPMENT REVIEW</Text>
    <Toggle title="Ingredient insights" open={open} press={() => setOpen(!open)}
      detail={r ? tabs.join(' · ') : 'Details unavailable'} />
    {open && (!r ? <Text style={s.body}>No supported assessment was received. Check the original label.</Text> :
      <View style={s.box}>
        <Text style={s.note}>Experimental. Keep following your existing alerts and check the pack. Missing information cannot rule out an allergen.</Text>
        <View style={s.tabs}>
          {tabs.map(t => <Pressable key={t} accessibilityRole="tab"
            accessibilityState={{selected: t === tab}} onPress={() => setTab(t)} style={[s.tab, t === tab && s.active]}>
            <Text style={[s.title, t === tab && s.white]}>{t}</Text>
          </Pressable>)}
        </View>
        {tab === 'Ingredients' ? <Ingredients r={r} /> : <Findings key={tab} r={r} dietary={tab === 'Diets'} selected={selected} />}
      </View>)}
  </Card>;
}

const s = StyleSheet.create({
  card: { padding: 16, gap: 6 },
  badge: { fontSize: 12, fontWeight: '800', color: colors.brand, letterSpacing: 1 },
  toggle: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 48, paddingVertical: 6, gap: 8 },
  flex: { flex: 1, gap: 4 },
  box: { gap: 10 },
  action: { fontSize: 24, color: colors.brand },
  title: { fontSize: 15, fontWeight: '700', color: colors.brandDark, flexShrink: 1 },
  body: { fontSize: 15, color: colors.ink2 },
  small: { fontSize: 13, color: colors.ink3, fontWeight: '600' },
  note: { padding: 12, backgroundColor: colors.amberBg, color: colors.amberText, borderRadius: 12, fontSize: 14 },
  tabs: { flexDirection: 'row', flexWrap: 'wrap', gap: 5 },
  tab: { minHeight: 48, paddingHorizontal: 9, justifyContent: 'center', backgroundColor: colors.brandSoft, borderRadius: 12, maxWidth: '100%' },
  active: { backgroundColor: colors.brand },
  white: { color: colors.surface },
  entry: { borderTopWidth: 1, borderTopColor: colors.line, paddingTop: 6, gap: 4 },
  child: { marginLeft: 14, borderLeftWidth: 2, borderLeftColor: colors.field, paddingLeft: 10 },
});
