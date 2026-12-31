import Svg, { Circle, G, Path, Rect } from 'react-native-svg';

/** Decorative food packet and scan frame. The pressable supplies the label. */
export function ScanArt() {
  return <Svg width={108} height={124} viewBox="0 0 108 124" accessible={false}>
    <Circle cx={54} cy={62} r={52} fill="#29835A" />
    <G rotation={10} origin="54,62">
      <Path d="M22 17H86L82 43V83L86 107H22L26 83V43Z" fill="#FCE2A3" />
      <Path d="M23 23H85M23 101H85" stroke="#C89E50" strokeWidth={2} />
      <Path d="M35 40Q42 24 54 39Q66 23 74 40Q52 54 35 40" fill="#146C43" />
      <Rect x={30} y={53} width={48} height={33} fill="white" rx={4} />
      {[34,37,41,43,47,51,56,59,62,66,71,74].map((x, i) =>
        <Path key={x} d={'M' + x + ' 58v22'} stroke="#172B23" strokeWidth={i % 3 + 1} />)}
    </G>
    <Path d="M8 52V42H18M90 42H100V52M8 80V90H18M90 90H100V80" stroke="white" strokeWidth={3} fill="none" />
    <Path d="M6 67H102" stroke="#96FFBF" strokeWidth={3} />
  </Svg>;
}
