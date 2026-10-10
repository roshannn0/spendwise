from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SettingsRead(BaseModel):
    display_name: str
    income_cadence: str | None
    income_amount: float | None
    notifications_enabled: bool
    notification_limit: int
    snooze_until: datetime | None
    consent_given: bool


class SettingsUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    income_cadence: str | None = None
    income_amount: float | None = Field(default=None, ge=0)
    notifications_enabled: bool | None = None
    notification_limit: int | None = Field(default=None, ge=0, le=20)
    snooze_until: datetime | None = None
    consent_given: bool | None = None


class BudgetUpdate(BaseModel):
    monthly_limit: float = Field(gt=0)
    cadence: Literal["monthly", "weekly"] = "monthly"
    categories: dict[str, float] | None = None


class AuthRegister(BaseModel):
    display_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class AuthLogin(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserRead(BaseModel):
    id: str
    display_name: str
    email: str | None
    is_demo: bool


class AuthResponse(BaseModel):
    token: str
    user: UserRead
    needs_onboarding: bool


class BudgetCreate(BaseModel):
    period_start: date
    period_end: date
    cadence: Literal["monthly", "weekly"] = "monthly"
    monthly_limit: float = Field(gt=0)
    categories: dict[str, float] = Field(default_factory=dict)
    income_cadence: str | None = None
    income_amount: float | None = Field(default=None, ge=0)
    consent_given: bool = False


class BudgetRead(BaseModel):
    id: int
    period_start: date
    period_end: date
    cadence: Literal["monthly", "weekly"]
    monthly_limit: float
    categories: dict[str, float]


class TransactionCreate(BaseModel):
    occurred_at: datetime
    amount: float = Field(gt=0)
    direction: Literal["expense", "income"] = "expense"
    merchant: str = Field(default="", max_length=120)
    category: str = Field(min_length=1, max_length=64)
    recurring: bool = False


class TransactionUpdate(BaseModel):
    occurred_at: datetime | None = None
    amount: float | None = Field(default=None, gt=0)
    direction: Literal["expense", "income"] | None = None
    merchant: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, min_length=1, max_length=64)
    recurring: bool | None = None


class TransactionRead(BaseModel):
    id: int
    occurred_at: datetime
    amount: float
    direction: str
    merchant: str
    category: str
    recurring: bool
    correction_state: str


class FeedbackCreate(BaseModel):
    item_type: Literal["forecast", "anomaly", "recommendation"]
    item_id: str
    action: Literal["accepted", "dismissed", "unhelpful", "normal", "change_category", "flag_correction", "snoozed"]
    metadata: dict[str, Any] = Field(default_factory=dict)


class BudgetStatus(BaseModel):
    spent_to_date: float
    remaining_budget: float
    percent_used: float
    status: str


class ForecastRead(BaseModel):
    predicted_end_of_month: float | None
    budget_limit: float
    budget_difference: float | None
    budget_status: str
    reliability: str
    transaction_count: int
    days_remaining: int
    evidence: list[dict[str, Any]]
    explanation: str
    model_version: str
    generated_at: datetime
    training_data_source: str
    training_periods: int
    training_examples: int


class AnomalyRead(BaseModel):
    transaction_id: int
    anomaly_score: float
    is_review: bool
    reason: str
    model_version: str


class RecommendationRead(BaseModel):
    id: str
    category: str | None
    severity: str
    message: str
    rationale: list[str]
    actions: list[str]


class TrajectoryPoint(BaseModel):
    date: date
    current_spending: float
    projected_spending: float | None
    budget_limit: float


class GamificationRead(BaseModel):
    points: int
    level: int
    streak_days: int
    completed_missions: int
    missions: list[dict[str, Any]]


class AppState(BaseModel):
    budget: BudgetRead | None
    budget_status: BudgetStatus | None
    forecast: ForecastRead | None
    anomalies: list[AnomalyRead]
    recommendation: RecommendationRead | None
    transactions: list[TransactionRead]
    settings: SettingsRead
    trajectory: list[TrajectoryPoint]
    gamification: GamificationRead
