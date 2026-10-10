export type Transaction = {
  id: number; occurred_at: string; amount: number; direction: string; merchant: string;
  category: string; recurring: boolean; correction_state: string;
};
export type User = { id: string; display_name: string; email: string | null; is_demo: boolean };
export type AuthResponse = { token: string; user: User; needs_onboarding: boolean };
export type Forecast = {
  predicted_end_of_month: number | null; budget_limit: number; budget_difference: number | null;
  budget_status: string; reliability: string; transaction_count: number; days_remaining: number;
  evidence: { label: string; value: string; detail: string }[]; explanation: string;
  model_version: string; generated_at: string; training_data_source: string;
  training_periods: number; training_examples: number;
};
export type AppState = {
  budget: { id: number; period_start: string; period_end: string; cadence: 'monthly' | 'weekly'; monthly_limit: number; categories: Record<string, number> } | null;
  budget_status: { spent_to_date: number; remaining_budget: number; percent_used: number; status: string } | null;
  forecast: Forecast | null;
  anomalies: { transaction_id: number; anomaly_score: number; is_review: boolean; reason: string; model_version: string }[];
  recommendation: { id: string; category: string | null; severity: string; message: string; rationale: string[]; actions: string[] } | null;
  transactions: Transaction[];
  settings: { display_name: string; income_cadence: string | null; income_amount: number | null; notifications_enabled: boolean; notification_limit: number; snooze_until: string | null; consent_given: boolean };
  trajectory: { date: string; current_spending: number; projected_spending: number | null; budget_limit: number }[];
  gamification: { points: number; level: number; streak_days: number; completed_missions: number; missions: { id: string; title: string; detail: string; progress: number; target: number; complete: boolean }[] };
};
