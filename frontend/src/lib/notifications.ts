import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldPlaySound: false, shouldSetBadge: false, shouldShowBanner: true, shouldShowList: true }),
});

type PermissionResult = { granted?: boolean; status?: string };

function permissionWasGranted(result: PermissionResult) {
  return result.granted ?? result.status === 'granted';
}

export async function prepareNotifications() {
  if (!Device.isDevice) return false;
  const current = await Notifications.getPermissionsAsync() as unknown as PermissionResult;
  let allowed = permissionWasGranted(current);
  if (!allowed) {
    const requested = await Notifications.requestPermissionsAsync() as unknown as PermissionResult;
    allowed = permissionWasGranted(requested);
  }
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('budget-attention', { name: 'Budget attention', importance: Notifications.AndroidImportance.DEFAULT });
  }
  return allowed;
}

export async function notifyAttention(title: string, body: string) {
  const allowed = await prepareNotifications();
  if (!allowed) return;
  await Notifications.scheduleNotificationAsync({ content: { title, body, color: '#3965FA', data: { screen: 'dashboard' }, ...(Platform.OS === 'android' ? { channelId: 'budget-attention' } : {}) }, trigger: null });
}
