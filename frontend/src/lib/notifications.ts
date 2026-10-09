import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldPlaySound: false, shouldSetBadge: false, shouldShowBanner: true, shouldShowList: true }),
});

export async function prepareNotifications() {
  if (!Device.isDevice) return false;
  const current = await Notifications.getPermissionsAsync();
  let status = current.status;
  if (status !== 'granted') status = (await Notifications.requestPermissionsAsync()).status;
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('budget-attention', { name: 'Budget attention', importance: Notifications.AndroidImportance.DEFAULT });
  }
  return status === 'granted';
}

export async function notifyAttention(title: string, body: string) {
  const allowed = await prepareNotifications();
  if (!allowed) return;
  await Notifications.scheduleNotificationAsync({ content: { title, body, color: '#3965FA', data: { screen: 'dashboard' }, ...(Platform.OS === 'android' ? { channelId: 'budget-attention' } : {}) }, trigger: null });
}
