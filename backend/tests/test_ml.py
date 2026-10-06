from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.ml import anomalies, forecast, recommendation


def make_budget():
    today = date.today()
    return SimpleNamespace(period_start=today.replace(day=1), period_end=today, monthly_limit=1000, categories={"Food": 300})


def make_transactions(count=8):
    now = datetime.now(timezone.utc)
    return [SimpleNamespace(id=i, occurred_at=now, amount=30 + i * 3, direction="expense", category="Food", recurring=False) for i in range(count)]


def test_forecast_contains_budget_comparison():
    result = forecast(make_budget(), make_transactions(), None)
    assert result["budget_limit"] == 1000
    assert result["predicted_end_of_month"] >= 0
    assert result["budget_status"] in {"on_track", "near_limit", "likely_exceeded"}


def test_sparse_history_is_labeled():
    result = forecast(make_budget(), make_transactions(2), None)
    assert result["reliability"] == "Sparse history"


def test_anomaly_output_is_review_signal():
    result = anomalies(make_transactions(), make_budget())
    assert result
    assert all("is_review" in item and "anomaly_score" in item for item in result)


def test_recommendation_is_optional_when_over_budget():
    result = forecast(make_budget(), [SimpleNamespace(id=i, occurred_at=datetime.now(timezone.utc), amount=160, direction="expense", category="Food", recurring=False) for i in range(8)], None)
    rec = recommendation(result)
    assert rec is None or rec["category"] == "Food"

