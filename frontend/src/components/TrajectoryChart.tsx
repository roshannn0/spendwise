import { useMemo, useState } from 'react';
import { Dimensions, Pressable, StyleSheet, Text, View } from 'react-native';
import { colors, spacing } from '../constants/theme';
import type { AppState } from '../lib/types';

type Mode = 'current' | 'projected';

export function TrajectoryChart({ points }: { points: AppState['trajectory'] }) {
  const [mode, setMode] = useState<Mode>('current');
  const width = Math.max(260, Dimensions.get('window').width - 64);
  const height = 170;
  const chart = useMemo(() => {
    if (!points.length) return { dots: [], lines: [], budgetY: 0, max: 0, last: 0 };
    const max = Math.max(...points.map((point) => Math.max(point.budget_limit, point.current_spending, point.projected_spending ?? 0)), 1);
    const step = Math.max(1, Math.ceil(points.length / 16));
    const selected = points.filter((_, index) => index % step === 0 || index === points.length - 1);
    const values = selected.map((point) => mode === 'current' ? point.current_spending : (point.projected_spending ?? point.current_spending));
    const coords = values.map((value, index) => ({ x: (index / Math.max(1, values.length - 1)) * width, y: height - (value / max) * (height - 18) }));
    const lines = coords.slice(1).map((point, index) => { const previous = coords[index]; const dx = point.x - previous.x; const dy = point.y - previous.y; return { left: previous.x, top: previous.y, length: Math.sqrt(dx * dx + dy * dy), angle: Math.atan2(dy, dx) }; });
    return { dots: coords, lines, budgetY: height - (points[0].budget_limit / max) * (height - 18), max, last: values[values.length - 1] ?? 0 };
  }, [mode, points, width]);
  if (!points.length) return <View style={styles.empty}><Text style={styles.emptyTitle}>Your trajectory will appear here</Text><Text style={styles.emptyText}>Log a few entries to see current and projected spending.</Text></View>;
  return <View><View style={[styles.chart, { width, height }]}><View style={[styles.budgetLine, { top: chart.budgetY, width }]} /><Text style={styles.budgetLabel}>BUDGET</Text>{chart.lines.map((line, index) => <View key={`line-${index}`} style={[styles.line, { left: line.left, top: line.top, width: line.length, transform: [{ rotate: `${line.angle}rad` }] }]} />)}{chart.dots.map((point, index) => <View key={`dot-${index}`} style={[styles.dot, { left: point.x - 4, top: point.y - 4 }]} />)}<Text style={styles.axisStart}>{points[0].date.slice(5)}</Text><Text style={styles.axisEnd}>{points[points.length - 1].date.slice(5)}</Text></View><View style={styles.legend}><View style={styles.legendItem}><View style={styles.legendDot} /><Text style={styles.legendText}>{mode === 'current' ? 'Recorded spending' : 'Projected spending'}</Text></View><Text style={styles.total}>RM{chart.last.toFixed(0)}</Text></View><View style={styles.slider}><Pressable onPress={() => setMode('current')} style={[styles.sliderButton, mode === 'current' && styles.sliderActive]}><Text style={[styles.sliderText, mode === 'current' && styles.sliderActiveText]}>Current spending</Text></Pressable><Pressable onPress={() => setMode('projected')} style={[styles.sliderButton, mode === 'projected' && styles.sliderActive]}><Text style={[styles.sliderText, mode === 'projected' && styles.sliderActiveText]}>Projected spending</Text></Pressable></View></View>;
}

const styles = StyleSheet.create({ chart: { backgroundColor: colors.card, borderRadius: 16, overflow: 'hidden', marginTop: spacing.sm }, budgetLine: { position: 'absolute', height: 1, borderTopWidth: 1, borderStyle: 'dashed', borderColor: colors.red, left: 0 }, budgetLabel: { position: 'absolute', right: 8, top: 4, color: colors.redDark, fontSize: 9, fontWeight: '900' }, line: { position: 'absolute', height: 3, backgroundColor: colors.blue, borderRadius: 3, transformOrigin: 'left center' }, dot: { position: 'absolute', width: 8, height: 8, borderRadius: 4, backgroundColor: colors.blue, borderWidth: 2, borderColor: colors.card }, axisStart: { position: 'absolute', bottom: 4, left: 4, color: colors.muted, fontSize: 10 }, axisEnd: { position: 'absolute', bottom: 4, right: 4, color: colors.muted, fontSize: 10 }, legend: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: spacing.xs }, legendItem: { flexDirection: 'row', alignItems: 'center', gap: 6 }, legendDot: { width: 9, height: 9, borderRadius: 5, backgroundColor: colors.blue }, legendText: { color: colors.muted, fontSize: 12 }, total: { color: colors.navy, fontWeight: '900', fontSize: 16 }, slider: { flexDirection: 'row', backgroundColor: colors.paleBlue, padding: 4, borderRadius: 14, marginTop: spacing.sm }, sliderButton: { flex: 1, alignItems: 'center', paddingVertical: 10, borderRadius: 11 }, sliderActive: { backgroundColor: colors.card, shadowColor: colors.navy, shadowOpacity: 0.1, shadowRadius: 4, elevation: 1 }, sliderText: { color: colors.muted, fontSize: 12, fontWeight: '800' }, sliderActiveText: { color: colors.blue }, empty: { paddingVertical: spacing.lg }, emptyTitle: { color: colors.navy, fontWeight: '900', fontSize: 16 }, emptyText: { color: colors.muted, marginTop: 4, lineHeight: 20 } });
