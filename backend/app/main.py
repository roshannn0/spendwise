from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hash_password, issue_session, normalize_email, revoke_token, user_for_token, verify_password
from .config import settings
from .db import Base, engine, ensure_legacy_auth_columns, get_db
from .ml import anomalies, forecast
from .models import AppUser, Budget, Feedback, Transaction
from .schemas import AuthLogin, AuthRegister, AuthResponse, BudgetCreate, BudgetUpdate, FeedbackCreate, SettingsUpdate, TransactionCreate, TransactionUpdate
from .services import active_transactions, app_state, budget_read, clear_user_data, current_budget, get_user, period_for_cadence, seed_demo, settings_read, transaction_read


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_legacy_auth_columns()
    with next(get_db()) as db:
        get_user(db)
        if settings.seed_demo_data:
            seed_demo(db)
    yield


app = FastAPI(title="Predictive Budgeting API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


def raw_bearer(authorization: str | None) -> str | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    return authorization.split(" ", 1)[1].strip()


def current_user(db: Session, authorization: str | None) -> AppUser:
    user = user_for_token(db, raw_bearer(authorization))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to continue.")
    return user


def user_read(user: AppUser) -> dict:
    return {"id": user.id, "display_name": user.display_name, "email": user.email, "is_demo": user.id == settings.demo_user_id}


def auth_response(db: Session, user: AppUser, token: str) -> dict:
    return {"token": token, "user": user_read(user), "needs_onboarding": current_budget(db, user.id) is None}


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "predictive-budgeting-api", "model_version": settings.model_version}


@app.post("/api/auth/register", response_model=AuthResponse)
def register(payload: AuthRegister, db: Session = Depends(get_db)):
    email = normalize_email(payload.email)
    if "@" not in email:
        raise HTTPException(400, "Enter a valid email address.")
    if db.scalar(select(AppUser).where(AppUser.email == email)):
        raise HTTPException(409, "An account with that email already exists.")
    user = AppUser(id=f"user-{uuid4().hex}", display_name=payload.display_name.strip(), email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return auth_response(db, user, issue_session(db, user))


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: AuthLogin, db: Session = Depends(get_db)):
    user = db.scalar(select(AppUser).where(AppUser.email == normalize_email(payload.email)))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect.")
    return auth_response(db, user, issue_session(db, user))


@app.post("/api/auth/demo", response_model=AuthResponse)
def demo_login(db: Session = Depends(get_db)):
    user = get_user(db)
    return auth_response(db, user, issue_session(db, user))


@app.get("/api/auth/me")
def me(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    return {"user": user_read(user), "needs_onboarding": current_budget(db, user.id) is None}


@app.post("/api/auth/logout")
def logout(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    revoke_token(db, raw_bearer(authorization))
    return {"logged_out": True}


@app.get("/api/state")
@app.get("/api/demo/state")
def state(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    return app_state(db, current_user(db, authorization).id)


@app.get("/api/budgets")
def list_budgets(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    return [budget_read(x) for x in db.scalars(select(Budget).where(Budget.user_id == user.id).order_by(Budget.created_at.desc()))]


@app.post("/api/budgets")
def create_budget(payload: BudgetCreate, authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    if sum(payload.categories.values()) > payload.monthly_limit * 1.05:
        raise HTTPException(400, "Category limits cannot be substantially higher than the monthly budget.")
    period_start, period_end = period_for_cadence(payload.cadence)
    user.income_cadence = payload.income_cadence
    user.income_amount = payload.income_amount
    user.consent_given = payload.consent_given
    budget = current_budget(db, user.id)
    if budget:
        budget.period_start = period_start
        budget.period_end = period_end
        budget.cadence = payload.cadence
        budget.monthly_limit = payload.monthly_limit
        budget.categories = payload.categories
    else:
        budget = Budget(user_id=user.id, period_start=period_start, period_end=period_end, cadence=payload.cadence, monthly_limit=payload.monthly_limit, categories=payload.categories)
        db.add(budget)
    db.commit()
    db.refresh(budget)
    return budget_read(budget)


@app.put("/api/budget")
def update_budget(payload: BudgetUpdate, authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    budget = current_budget(db, user.id)
    if not budget:
        raise HTTPException(404, "Create a budget before changing its settings.")
    if payload.categories is not None and sum(payload.categories.values()) > payload.monthly_limit * 1.05:
        raise HTTPException(400, "Category limits cannot be substantially higher than the budget amount.")
    period_start, period_end = period_for_cadence(payload.cadence)
    budget.period_start = period_start
    budget.period_end = period_end
    budget.cadence = payload.cadence
    budget.monthly_limit = payload.monthly_limit
    if payload.categories is not None:
        budget.categories = payload.categories
    db.commit()
    db.refresh(budget)
    return budget_read(budget)


@app.get("/api/transactions")
def list_transactions(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    budget = current_budget(db, user.id)
    transactions = list(db.scalars(select(Transaction).where(Transaction.user_id == user.id).order_by(Transaction.occurred_at.desc())))
    return [transaction_read(x) for x in active_transactions(budget, transactions)]


@app.post("/api/transactions")
def create_transaction(payload: TransactionCreate, authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    budget = current_budget(db, user.id)
    if not budget:
        raise HTTPException(400, "Create a budget before adding a transaction.")
    if payload.occurred_at.date() < budget.period_start or payload.occurred_at.date() > budget.period_end:
        raise HTTPException(400, "Transaction date must be inside the current budget period.")
    t = Transaction(user_id=user.id, budget_id=budget.id, occurred_at=payload.occurred_at, amount=payload.amount, direction=payload.direction, merchant=payload.merchant.strip(), category=payload.category.strip(), recurring=payload.recurring)
    db.add(t)
    db.commit()
    db.refresh(t)
    return transaction_read(t)


@app.put("/api/transactions/{transaction_id}")
def update_transaction(transaction_id: int, payload: TransactionUpdate, authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    budget = current_budget(db, user.id)
    if not budget:
        raise HTTPException(404, "No active budget exists.")
    transaction = db.scalar(select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == user.id))
    if not transaction or transaction.budget_id != budget.id:
        raise HTTPException(404, "That transaction is not in the active budget period.")
    if payload.occurred_at is not None and (payload.occurred_at.date() < budget.period_start or payload.occurred_at.date() > budget.period_end):
        raise HTTPException(400, "Transaction date must be inside the current budget period.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(transaction, field, value.strip() if isinstance(value, str) and field in {"merchant", "category"} else value)
    db.commit()
    db.refresh(transaction)
    return transaction_read(transaction)


@app.delete("/api/transactions/{transaction_id}")
def delete_transaction(transaction_id: int, authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    budget = current_budget(db, user.id)
    transaction = db.scalar(select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == user.id))
    if not transaction or not budget or transaction.budget_id != budget.id:
        raise HTTPException(404, "That transaction is not in the active budget period.")
    db.delete(transaction)
    db.commit()
    return {"deleted": True, "transaction_id": transaction_id}


@app.get("/api/forecast")
def get_forecast(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    budget = current_budget(db, user.id)
    if not budget:
        raise HTTPException(404, "No budget exists yet.")
    all_transactions = list(db.scalars(select(Transaction).where(Transaction.user_id == user.id)))
    transactions = active_transactions(budget, all_transactions)
    result = forecast(budget, transactions, user.income_amount, history_transactions=all_transactions)
    result.pop("snapshot", None)
    return result


@app.get("/api/anomalies")
def get_anomalies(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    budget = current_budget(db, user.id)
    if not budget:
        return []
    transactions = list(db.scalars(select(Transaction).where(Transaction.user_id == user.id)))
    transactions = active_transactions(budget, transactions)
    return anomalies(transactions, budget)


@app.get("/api/settings")
def get_settings(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    return settings_read(current_user(db, authorization))


@app.put("/api/settings")
def update_settings(payload: SettingsUpdate, authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return settings_read(user)


@app.post("/api/feedback")
def create_feedback(payload: FeedbackCreate, authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    db.add(Feedback(user_id=user.id, item_type=payload.item_type, item_id=payload.item_id, action=payload.action, metadata_json=payload.metadata))
    if payload.action == "snoozed":
        from datetime import timedelta
        user.snooze_until = datetime.now(timezone.utc) + timedelta(days=7)
    db.commit()
    return {"recorded": True, "action": payload.action}


@app.get("/api/data/export")
def export_data(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    return {"user": settings_read(user), "budgets": [budget_read(x) for x in db.scalars(select(Budget).where(Budget.user_id == user.id))], "transactions": [transaction_read(x) for x in db.scalars(select(Transaction).where(Transaction.user_id == user.id))], "exported_at": datetime.now(timezone.utc)}


@app.delete("/api/data")
def delete_data(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    clear_user_data(db, user.id)
    return {"deleted": True, "message": "Your budget, transactions, and feedback were deleted."}


@app.post("/api/demo/reset")
def reset_demo(authorization: Annotated[str | None, Header()] = None, db: Session = Depends(get_db)):
    user = current_user(db, authorization)
    clear_user_data(db, user.id)
    if user.id == settings.demo_user_id:
        seed_demo(db)
    return app_state(db, user.id)
