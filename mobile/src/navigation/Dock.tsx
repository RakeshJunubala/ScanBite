import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { Icon } from '../components/Icon';
import { destinations, transition, type Destination } from '../presentation';
import { colors } from '../theme';
import type { RootStackParamList } from './types';

const icons = { Home: 'home', Search: 'search', Scan: 'scan', History: 'history', Profile: 'profile' } as const;

export function Dock({ current }: { current: Destination }) {
  const nav = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  function open(next: Destination) {
    const action = transition(current, next);
    if (action === 'stay') return;
    if (next === 'Home') return nav.popToTop();
    if (next === 'Scan') return nav.navigate('Scanner');
    if (next === 'Profile') return nav.navigate('Onboarding', { editing: true });
    if (next === 'History') return action === 'replace' ? nav.replace('History') : nav.navigate('History');
    return action === 'replace' ? nav.replace('Search', { query: '' }) : nav.navigate('Search', { query: '' });
  }
  return <View style={s.dock}>
    {destinations.map(name => {
      const selected = current === name;
      const color = selected || name === 'Scan' ? colors.brand : colors.ink3;
      return <Pressable key={name} accessibilityRole="button" accessibilityState={{ selected }}
        accessibilityLabel={name} onPress={() => open(name)} style={s.tab}>
        <View style={[s.icon, selected && s.selected, name === 'Scan' && s.scan]}>
          <Icon name={icons[name]} size={name === 'Scan' ? 28 : 22} color={name === 'Scan' ? 'white' : color} />
        </View>
        <Text style={{ fontWeight: selected ? '800' : '500', color, fontSize: 12, textAlign: 'center' }}>{name}</Text>
      </Pressable>;
    })}
  </View>;
}

const s = StyleSheet.create({
  dock: { flexDirection: 'row', backgroundColor: colors.surface, borderTopColor: colors.line, borderTopWidth: 1 },
  tab: { flex: 1, paddingVertical: 8, gap: 4, alignItems: 'center' },
  icon: { width: 48, height: 32, alignItems: 'center', justifyContent: 'center', borderRadius: 18 },
  selected: { backgroundColor: colors.brandSoft },
  scan: { height: 48, marginTop: -16, borderRadius: 24, backgroundColor: colors.brand },
});
