import AsyncStorage from '@react-native-async-storage/async-storage';
import type { AppState, Transaction } from './types';
import type { AuthResponse, User } from './types';

const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000/api').replace(/\/+$/, '');
const TOKEN_KEY = 'spendwise.auth_token';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  let response: Response;
  try {
    const token = await AsyncStorage.getItem(TOKEN_KEY);
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(options.headers ?? {}) },
      signal: options.signal ?? controller.signal,
    });
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') {
      throw new Error('The API request timed out. Check that Docker is running and that your phone can reach the laptop.');
    }
    throw new Error('Could not reach the API. Check Docker, the API address in frontend/.env, and your network connection.');
  } finally {
    clearTimeout(timeout);
  }
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail ?? `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  getToken: () => AsyncStorage.getItem(TOKEN_KEY),
  saveToken: (token: string) => AsyncStorage.setItem(TOKEN_KEY, token),
  clearToken: () => AsyncStorage.removeItem(TOKEN_KEY),
  register: async (payload: { display_name: string; email: string; password: string }) => { const result = await request<AuthResponse>('/auth/register', { method: 'POST', body: JSON.stringify(payload) }); await AsyncStorage.setItem(TOKEN_KEY, result.token); return result; },
  login: async (payload: { email: string; password: string }) => { const result = await request<AuthResponse>('/auth/login', { method: 'POST', body: JSON.stringify(payload) }); await AsyncStorage.setItem(TOKEN_KEY, result.token); return result; },
  demoLogin: async () => { const result = await request<AuthResponse>('/auth/demo', { method: 'POST' }); await AsyncStorage.setItem(TOKEN_KEY, result.token); return result; },
  me: () => request<{ user: User; needs_onboarding: boolean }>('/auth/me'),
  logout: async () => { try { await request('/auth/logout', { method: 'POST' }); } finally { await AsyncStorage.removeItem(TOKEN_KEY); } },
  state: () => request<AppState>('/state'),
  createBudget: (payload: object) => request('/budgets', { method: 'POST', body: JSON.stringify(payload) }),
  updateBudget: (payload: object) => request('/budget', { method: 'PUT', body: JSON.stringify(payload) }),
  createTransaction: (payload: object) => request<Transaction>('/transactions', { method: 'POST', body: JSON.stringify(payload) }),
  updateTransaction: (id: number, payload: object) => request<Transaction>(`/transactions/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteTransaction: (id: number) => request<{ deleted: boolean }>(`/transactions/${id}`, { method: 'DELETE' }),
  settings: (payload: object) => request<AppState['settings']>('/settings', { method: 'PUT', body: JSON.stringify(payload) }),
  feedback: (payload: object) => request('/feedback', { method: 'POST', body: JSON.stringify(payload) }),
  exportData: () => request<object>('/data/export'),
  deleteData: () => request<object>('/data', { method: 'DELETE' }),
  resetDemo: () => request<AppState>('/demo/reset', { method: 'POST' }),
};
