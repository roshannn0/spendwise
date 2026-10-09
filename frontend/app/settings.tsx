import AsyncStorage from '@react-native-async-storage/async-storage';
import { Picker } from '@react-native-picker/picker';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Alert, Share, StyleSheet, Switch, Text, View } from 'react-native';
import { Button } from '../src/components/Button';
import { Field } from '../src/components/Field';
import { Navigation } from '../src/components/Navigation';
import { Card, Header, Label, Muted, Screen } from '../src/components/Screen';
import { colors, spacing } from '../src/constants/theme';
import { api } from '../src/lib/api';
import { notifyAttention, prepareNotifications } from '../src/lib/notifications';
import type { AppState } from '../src/lib/types';

export default function Settings() {
  const router = useRouter();
  const [state, setState] = useState<AppState | null>(null);
  const [limit, setLimit] = useState('3');
  const [name, setName] = useState('');
  const [budgetAmount, setBudgetAmount] = useState('');
  const [budgetCadence, setBudgetCadence] = useState<'monthly' | 'weekly'>('monthly');

  async function load() {
    try {
      const next = await api.state();
      setState(next);
      setLimit(String(next.settings.notification_limit));
      setName(next.settings.display_name);
      setBudgetAmount(next.budget ? String(next.budget.monthly_limit) : '');
      setBudgetCadence(next.budget?.cadence ?? 'monthly');
    } catch (e) {
      Alert.alert('Could not load settings', e instanceof Error ? e.message : 'Try again.');
    }
  }

  useEffect(() => { load(); }, []);

  if (!state) return <Screen><Header title="Settings" /></Screen>;

  async function save(patch: object) {
    try {
      const next = await api.settings(patch);
      setState((current) => current ? { ...current, settings: { ...current.settings, ...next } } : current);
    } catch (e) {
      Alert.alert('Could not save setting', e instanceof Error ? e.message : 'Try again.');
    }
  }

  async function saveBudget() {
    const amount = Number(budgetAmount);
    if (!amount || amount <= 0) {
      Alert.alert('Check your budget', 'Enter a budget amount greater than zero.');
      return;
    }
    try {
      await api.updateBudget({ monthly_limit: amount, cadence: budgetCadence });
      const next = await api.state();
      setState(next);
      setBudgetAmount(String(next.budget?.monthly_limit ?? amount));
      setBudgetCadence(next.budget?.cadence ?? budgetCadence);
      Alert.alert('Budget updated', `Your ${budgetCadence === 'weekly' ? 'weekly' : 'monthly'} budget is now active.`);
    } catch (e) {
      Alert.alert('Could not update budget', e instanceof Error ? e.message : 'Try again.');
    }
  }

  async function exportData() {
    try {
      const data = await api.exportData();
      await Share.share({ title: 'Spendwise data export', message: JSON.stringify(data, null, 2) });
    } catch (e) {
      Alert.alert('Export failed', e instanceof Error ? e.message : 'Try again.');
    }
  }

  function deleteData() {
    Alert.alert('Delete demo data?', 'This removes the budget, transactions, and feedback stored by this prototype.', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Delete', style: 'destructive', onPress: async () => { await api.deleteData(); await AsyncStorage.removeItem('spendwise.onboarded'); router.replace('/onboarding'); } },
    ]);
  }

  async function reset() {
    const next = await api.resetDemo();
    setState(next);
    setBudgetAmount(String(next.budget?.monthly_limit ?? ''));
    setBudgetCadence(next.budget?.cadence ?? 'monthly');
    Alert.alert('Demo reset', 'Synthetic demonstration entries have been restored for the active budget.');
  }

  async function signOut() {
    await api.logout();
    await AsyncStorage.removeItem('spendwise.onboarded');
    router.replace('/auth');
  }

  return <><Screen>
    <Header eyebrow="Control and transparency" title="Settings" subtitle="Understand what is stored, manage your active budget, and control alerts." />
    <Card tone="blue">
      <Label>Active budget</Label>
      <Muted>This budget repeats automatically each cycle. All graphs, forecasts, missions, and entries use this active budget period.</Muted>
      {state.budget ? <>
        <Field label="Budget amount (RM)" value={budgetAmount} onChangeText={setBudgetAmount} keyboardType="decimal-pad" />
        <Label>Budget repeats</Label>
        <View style={styles.picker}><Picker selectedValue={budgetCadence} onValueChange={(value) => setBudgetCadence(value)}><Picker.Item label="Every month" value="monthly" /><Picker.Item label="Every week" value="weekly" /></Picker></View>
        <Button variant="secondary" onPress={saveBudget}>Save budget</Button>
      </> : <Muted>Create a budget from onboarding before editing it here.</Muted>}
    </Card>
    <Card>
      <Label>Profile</Label>
      <Field label="Display name" value={name} onChangeText={setName} />
      <Button variant="secondary" onPress={() => save({ display_name: name })}>Save profile</Button>
      <Button variant="quiet" onPress={signOut}>Log out</Button>
    </Card>
    <Card>
      <View style={styles.row}><View style={styles.flex}><Label>Real device notifications</Label><Muted>Uses Expo Notifications for local phone alerts. Detailed financial information stays inside the app.</Muted></View><Switch value={state.settings.notifications_enabled} onValueChange={async (value) => { if (value) await prepareNotifications(); await save({ notifications_enabled: value }); }} trackColor={{ true: colors.blue }} /></View>
      <Field label="Maximum attention alerts per period" value={limit} onChangeText={setLimit} keyboardType="numeric" />
      <Button variant="secondary" onPress={() => save({ notification_limit: Number(limit) || 0 })}>Save notification limit</Button>
      <Button variant="quiet" onPress={() => notifyAttention('Spendwise test notification', 'This is a neutral local notification from your prototype.')}>Send test notification</Button>
    </Card>
    <Card>
      <Label>What the prototype stores</Label>
      <Muted>Manually entered budgets, transactions, preferences, forecast metadata, model version labels, and feedback responses. Synthetic development data is only used to make the demo immediately usable; it is not a bank feed.</Muted>
      <Muted>Current data retention is local prototype storage until you delete it. Production use would require a formal privacy review.</Muted>
      <Button variant="secondary" onPress={exportData}>Export my data</Button>
    </Card>
    <Card tone="blue"><Label>Model transparency</Label><Muted>Forecasts show the active budget period, qualifying transaction count, history level, evidence, and model version. Early history means the model has only a few active-budget entries, so the estimate may change as you log more.</Muted></Card>
    <Card>
      <Label>Data controls</Label>
      <Muted>Reset restores the seeded development-only records for the demo account. For a personal account, reset clears your local budget so you can start again.</Muted>
      <Button variant="quiet" onPress={reset}>Reset my budget</Button>
      <Button variant="danger" onPress={deleteData}>Delete my data</Button>
    </Card>
  </Screen><Navigation /></>;
}

const styles = StyleSheet.create({ row: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm }, flex: { flex: 1, gap: 4 }, picker: { borderWidth: 1, borderColor: colors.border, borderRadius: 12, overflow: 'hidden', marginVertical: spacing.xs } });
