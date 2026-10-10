from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import numpy as np

from .config import settings

FEATURE_NAMES = [
    "days_elapsed",
    "days_remaining",
    "budget_limit",
    "spent_to_date",
    "percent_used",
    "spend_last_3d",
    "spend_last_7d",
    "average_daily_spend",
    "recurring_total",
    "top_category_share",
    "top_category_velocity",
    "income_amount",
]


def _snapshot(budget: Any, transactions: list[Any], as_of: date | None = None) -> dict[str, Any]:
    today = as_of or date.today()
    start = budget.period_start
    end = budget.period_end
    days_elapsed = max(1, min((today - start).days + 1, (end - start).days + 1))
    days_remaining = max(0, (end - today).days)
    expenses = [t for t in transactions if t.direction == "expense" and start <= t.occurred_at.date() <= end]
    spent = sum(float(t.amount) for t in expenses)
    by_category: dict[str, float] = defaultdict(float)
    for t in expenses:
        by_category[t.category] += float(t.amount)
    last_3 = sum(float(t.amount) for t in expenses if (today - t.occurred_at.date()).days < 3)
    last_7 = sum(float(t.amount) for t in expenses if (today - t.occurred_at.date()).days < 7)
    top_category, top_amount = (max(by_category.items(), key=lambda x: x[1]) if by_category else (None, 0.0))
    category_budget = float((budget.categories or {}).get(top_category, 0) or 0)
    top_velocity = top_amount / max(1, days_elapsed)
    return {
        "today": today,
        "days_elapsed": days_elapsed,
        "days_remaining": days_remaining,
        "period_days": max(1, (end - start).days + 1),
        "budget_limit": float(budget.monthly_limit),
        "spent_to_date": spent,
        "percent_used": spent / max(1.0, float(budget.monthly_limit)),
        "spend_last_3d": last_3,
        "spend_last_7d": last_7,
        "average_daily_spend": spent / max(1, days_elapsed),
        "recurring_total": sum(float(t.amount) for t in expenses if t.recurring),
        "top_category": top_category,
        "top_category_amount": top_amount,
        "top_category_share": top_amount / max(1.0, spent),
        "top_category_velocity": top_velocity,
        "top_category_budget": category_budget,
        "transaction_count": len(expenses),
    }


def _feature_row(snapshot: dict[str, Any], income_amount: float | None = None) -> np.ndarray:
    return np.array([[snapshot.get(name, 0.0) if name != "income_amount" else float(income_amount or 0.0) for name in FEATURE_NAMES]])


def _period_for_date(day: date, cadence: str) -> tuple[date, date]:
    if cadence == "weekly":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    start = day.replace(day=1)
    return start, day.replace(day=calendar.monthrange(day.year, day.month)[1])


def _actual_training_data(budget: Any, transactions: list[Any], income_amount: float | None) -> tuple[np.ndarray, np.ndarray, int]:
    """Build supervised examples only from completed periods belonging to this user."""
    groups: dict[tuple[date, date], list[Any]] = defaultdict(list)
    cadence = getattr(budget, "cadence", None) or "monthly"
    for transaction in transactions:
        if transaction.direction != "expense":
            continue
        start, end = _period_for_date(transaction.occurred_at.date(), cadence)
        if end < budget.period_start:
            groups[(start, end)].append(transaction)

    rows: list[list[float]] = []
    targets: list[float] = []
    for (start, end), period_transactions in sorted(groups.items()):
        period_total = sum(float(t.amount) for t in period_transactions)
        period_budget = SimpleNamespace(
            period_start=start,
            period_end=end,
            monthly_limit=float(budget.monthly_limit),
            categories=budget.categories or {},
        )
        period_days = max(1, (end - start).days + 1)
        for fraction in (0.25, 0.5, 0.75):
            cutoff = start + timedelta(days=int((period_days - 1) * fraction))
            observed = [t for t in period_transactions if t.occurred_at.date() <= cutoff]
            if not observed:
                continue
            snapshot = _snapshot(period_budget, observed, as_of=cutoff)
            rows.append(_feature_row(snapshot, income_amount)[0].tolist())
            targets.append(max(period_total, snapshot["spent_to_date"]))
    return np.asarray(rows, dtype=float), np.asarray(targets, dtype=float), len(groups)


def _heuristic_forecast(snapshot: dict[str, Any]) -> float:
    daily = snapshot["average_daily_spend"]
    velocity = snapshot["spend_last_7d"] / 7 if snapshot["spend_last_7d"] else daily
    blended = daily * 0.65 + velocity * 0.35
    return max(snapshot["spent_to_date"], snapshot["spent_to_date"] + blended * snapshot["days_remaining"])


def _evidence(snapshot: dict[str, Any], prediction: float) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    if snapshot["top_category"]:
        evidence.append({"label": f"{snapshot['top_category']} spending", "value": f"RM{snapshot['top_category_amount']:.2f}", "detail": "Largest category so far"})
    if snapshot["spend_last_7d"]:
        evidence.append({"label": "Recent 7-day pace", "value": f"RM{snapshot['spend_last_7d']:.2f}", "detail": "Observed spending in the latest 7 days"})
    evidence.append({"label": "Time remaining", "value": f"{snapshot['days_remaining']} days", "detail": "Days left in the selected budget period"})
    if snapshot["recurring_total"]:
        evidence.append({"label": "Recurring commitments", "value": f"RM{snapshot['recurring_total']:.2f}", "detail": "Marked recurring in your entries"})
    return evidence[:4]


def forecast(budget: Any, transactions: list[Any], income_amount: float | None, history_transactions: list[Any] | None = None) -> dict[str, Any]:
    snapshot = _snapshot(budget, transactions)
    prediction = _heuristic_forecast(snapshot)
    model_used = "run-rate-baseline"
    training_periods = 0
    training_examples = 0
    history_transactions = history_transactions or transactions
    if snapshot["transaction_count"] >= 6 and history_transactions:
        try:
            from xgboost import XGBRegressor

            x_train, y_train, training_periods = _actual_training_data(budget, history_transactions, income_amount)
            training_examples = len(x_train)
            if training_periods < 2 or training_examples < 6:
                raise ValueError("Not enough completed user periods for supervised training")
            model = XGBRegressor(
                objective="reg:squarederror", n_estimators=80, max_depth=4, learning_rate=0.05,
                subsample=0.8, colsample_bytree=0.8, min_child_weight=3,
                reg_alpha=0.1, reg_lambda=1.0, random_state=42, n_jobs=1,
            )
            model.fit(x_train, y_train, verbose=False)
            prediction = float(max(snapshot["spent_to_date"], model.predict(_feature_row(snapshot, income_amount))[0]))
            model_used = "actual-history-xgboost"
        except Exception:
            model_used = "run-rate-baseline"
    reliability = "Early history" if snapshot["transaction_count"] < 6 else ("Building confidence" if snapshot["transaction_count"] < 12 else "Established history")
    difference = prediction - snapshot["budget_limit"]
    status = "likely_exceeded" if difference > 0 else ("near_limit" if difference > -snapshot["budget_limit"] * 0.1 else "on_track")
    explanation = (
        f"The forecast is influenced mostly by {snapshot['top_category']} spending and the current daily pace."
        if snapshot["top_category"] else "Add a few transactions to build a more useful personalized forecast."
    )
    return {
        "predicted_end_of_month": round(prediction, 2),
        "budget_limit": round(snapshot["budget_limit"], 2),
        "budget_difference": round(difference, 2),
        "budget_status": status,
        "reliability": reliability,
        "transaction_count": snapshot["transaction_count"],
        "days_remaining": snapshot["days_remaining"],
        "evidence": _evidence(snapshot, prediction),
        "explanation": explanation,
        "model_version": f"{settings.model_version}:{model_used}",
        "training_data_source": "this user's transaction history",
        "training_periods": training_periods,
        "training_examples": training_examples,
        "generated_at": datetime.now(timezone.utc),
        "snapshot": snapshot,
    }


def _transaction_row(transaction: Any, snapshot: dict[str, Any]) -> list[float]:
    return [
        float(transaction.amount),
        float((snapshot["today"] - transaction.occurred_at.date()).days),
        1.0 if transaction.recurring else 0.0,
        float(hash(transaction.category) % 17),
        float(transaction.occurred_at.hour),
    ]


def anomalies(transactions: list[Any], budget: Any) -> list[dict[str, Any]]:
    snapshot = _snapshot(budget, transactions)
    expenses = [t for t in transactions if t.direction == "expense"]
    if len(expenses) < 5:
        return []
    rows = np.array([_transaction_row(t, snapshot) for t in expenses])
    scores: np.ndarray
    try:
        from sklearn.ensemble import IsolationForest

        detector = IsolationForest(n_estimators=200, contamination="auto", max_samples="auto", random_state=42)
        detector.fit(rows)
        raw = -detector.decision_function(rows)
        scores = (raw - raw.min()) / max(1e-9, raw.max() - raw.min())
    except Exception:
        amounts = np.array([float(t.amount) for t in expenses])
        scores = np.abs(amounts - np.median(amounts)) / max(1, np.std(amounts))
        scores = np.clip(scores / max(1, scores.max()), 0, 1)
    threshold = float(np.quantile(scores, 0.85)) if len(scores) >= 6 else 0.8
    result = []
    for t, score in zip(expenses, scores):
        deviation = float(t.amount) / max(1, np.median([float(e.amount) for e in expenses]))
        reason = f"RM{t.amount:.2f} is {deviation:.1f}x your recent median amount."
        if t.category != snapshot.get("top_category") and score >= threshold:
            reason += f" It is also outside your most common category pattern ({t.category})."
        result.append({"transaction_id": t.id, "anomaly_score": round(float(score), 3), "is_review": bool(score >= threshold), "reason": reason, "model_version": f"{settings.model_version}:isolation-forest"})
    return sorted(result, key=lambda x: x["anomaly_score"], reverse=True)


def recommendation(forecast_result: dict[str, Any]) -> dict[str, Any] | None:
    if forecast_result["budget_status"] == "on_track":
        return None
    snap = forecast_result["snapshot"]
    category = snap.get("top_category") or "discretionary spending"
    severity = "high" if forecast_result["budget_status"] == "likely_exceeded" else "caution"
    gap = abs(forecast_result["budget_difference"])
    message = f"Consider reviewing {category} spending if it reflects your current plan."
    rationale = [
        f"The forecast is RM{gap:.2f} {'above' if forecast_result['budget_difference'] > 0 else 'near'} your monthly budget.",
        f"{category} is your largest spending area so far.",
        f"There are {forecast_result['days_remaining']} days left in this period.",
    ]
    return {"id": "recommendation-current", "category": category, "severity": severity, "message": message, "rationale": rationale, "actions": ["accepted", "dismissed", "unhelpful", "snoozed"]}
