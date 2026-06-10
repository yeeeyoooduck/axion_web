from __future__ import annotations

import datetime as dt
import os

from typing import Annotated

import aiohttp
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response

from api.okx import OkxPublicClient
from server.auth import create_access_token, get_current_user, hash_password, verify_password
from core.logging import configure_logging
from core.indicators import ema, rsi
from server.db import get_session
from server.models import Candle, NewsArticle, Prediction, User, UserAccount, UserTrade
from server.prediction_history import (
    aggregate_pnl_live_predictions,
    dedupe_live_predictions_per_candle,
    evaluates_at_iso,
    load_prediction_history_rows,
)


REQS = Counter("axion_api_requests_total", "Total API requests", ["path"])


app = FastAPI(title="AXION API", version="0.1.0")

_default_cors = "http://localhost:5173,http://localhost:3000,http://localhost:8080"
_cors_raw = os.getenv("CORS_ORIGINS", _default_cors) or _default_cors
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]
if not _cors_origins:
    _cors_origins = [o.strip() for o in _default_cors.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def metrics_middleware(request, call_next):
    REQS.labels(path=request.url.path).inc()
    return await call_next(request)


@app.on_event("startup")
async def startup() -> None:
    configure_logging()
    from server.migrate import main as migrate_main

    await migrate_main()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "env": os.getenv("ENV", "dev")}


@app.get("/public/signal-stats")
async def public_signal_stats(
    inst_id: str = "BTC-USDT",
    bar: str = "1H",
    warmup_skip: Annotated[int, Query(ge=0)] = 500,
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await aggregate_pnl_live_predictions(
        session, inst_id=inst_id, bar=bar, warmup_skip=warmup_skip
    )


@app.get("/metrics")
async def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


class AuthRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=6, max_length=256)


class AuthUserOut(BaseModel):
    id: int
    email: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUserOut


class OpenTradeRequest(BaseModel):
    symbol: str = Field(default="BTCUSDT", min_length=3, max_length=32)
    side: str = Field(min_length=4, max_length=5)  # long / short
    stake_usdt: float = Field(gt=0)
    leverage: int = Field(ge=1, le=125)
    entry_price: float = Field(gt=0)


class CloseTradeRequest(BaseModel):
    close_price: float = Field(gt=0)


class AutoTradingRequest(BaseModel):
    enabled: bool
    stake_usdt: float | None = Field(default=None, gt=0)
    leverage: int | None = Field(default=None, ge=1, le=125)


class TradeOut(BaseModel):
    id: int
    symbol: str
    side: str
    status: str
    stake_usdt: float
    leverage: int
    entry_price: float
    amount_btc: float
    close_price: float | None
    pnl_usdt: float | None
    pnl_pct: float | None
    opened_at: str
    closed_at: str | None


class AccountSummaryOut(BaseModel):
    balance_usdt: float
    auto_trading_enabled: bool
    auto_trade_stake_usdt: float
    auto_trade_leverage: int
    open_positions: list[TradeOut]


def _normalize_email(raw: str) -> str:
    email = raw.strip().lower()
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid email format")
    return email


def _trade_out(row: UserTrade) -> TradeOut:
    return TradeOut(
        id=row.id,
        symbol=row.symbol,
        side=row.side.lower(),
        status=row.status.lower(),
        stake_usdt=row.stake_usdt,
        leverage=row.leverage,
        entry_price=row.entry_price,
        amount_btc=row.amount_btc,
        close_price=row.close_price,
        pnl_usdt=row.pnl_usdt,
        pnl_pct=row.pnl_pct,
        opened_at=row.opened_at.isoformat(),
        closed_at=row.closed_at.isoformat() if row.closed_at else None,
    )


async def _load_open_trades(session: AsyncSession, user_id: int, symbol: str | None = None) -> list[UserTrade]:
    q = select(UserTrade).where(UserTrade.user_id == user_id, UserTrade.status == "OPEN")
    if symbol:
        q = q.where(UserTrade.symbol == symbol.upper())
    q = q.order_by(UserTrade.opened_at.desc())
    return list((await session.execute(q)).scalars().all())


async def _get_or_create_account(
    session: AsyncSession, user_id: int, *, user_email: str | None = None
) -> UserAccount:
    account = (await session.execute(select(UserAccount).where(UserAccount.user_id == user_id))).scalars().first()
    if account is not None:
        if not account.email:
            if user_email is None:
                user_email = (
                    await session.execute(select(User.email).where(User.id == user_id))
                ).scalar_one_or_none()
            if user_email:
                account.email = user_email
                await session.flush()
        return account
    initial_balance = float(os.getenv("DEMO_INITIAL_BALANCE_USDT", "10000"))
    if user_email is None:
        user_email = (await session.execute(select(User.email).where(User.id == user_id))).scalar_one_or_none()
    if not user_email:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User email not found")
    account = UserAccount(user_id=user_id, email=user_email, balance_usdt=initial_balance)
    session.add(account)
    await session.flush()
    return account


async def _account_summary(session: AsyncSession, user_id: int) -> AccountSummaryOut:
    account = await _get_or_create_account(session, user_id)
    open_rows = await _load_open_trades(session, user_id)
    return AccountSummaryOut(
        balance_usdt=round(account.balance_usdt, 6),
        auto_trading_enabled=account.auto_trading_enabled,
        auto_trade_stake_usdt=account.auto_trade_stake_usdt,
        auto_trade_leverage=account.auto_trade_leverage,
        open_positions=[_trade_out(r) for r in open_rows],
    )


@app.post("/auth/register", response_model=AuthResponse)
async def auth_register(payload: AuthRequest, session: AsyncSession = Depends(get_session)) -> AuthResponse:
    email = _normalize_email(payload.email)
    exists = (await session.execute(select(User).where(User.email == email))).scalars().first()
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(email=email, password_hash=hash_password(payload.password))
    session.add(user)
    await session.flush()
    await _get_or_create_account(session, user.id, user_email=user.email)
    await session.commit()
    await session.refresh(user)
    return AuthResponse(
        access_token=create_access_token(user_id=user.id, email=user.email),
        user=AuthUserOut(id=user.id, email=user.email),
    )


@app.post("/auth/login", response_model=AuthResponse)
async def auth_login(payload: AuthRequest, session: AsyncSession = Depends(get_session)) -> AuthResponse:
    email = _normalize_email(payload.email)
    user = (await session.execute(select(User).where(User.email == email))).scalars().first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is inactive")
    return AuthResponse(
        access_token=create_access_token(user_id=user.id, email=user.email),
        user=AuthUserOut(id=user.id, email=user.email),
    )


@app.get("/auth/me", response_model=AuthUserOut)
async def auth_me(current_user: User = Depends(get_current_user)) -> AuthUserOut:
    return AuthUserOut(id=current_user.id, email=current_user.email)


@app.get("/account/summary", response_model=AccountSummaryOut)
async def account_summary(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AccountSummaryOut:
    return await _account_summary(session, current_user.id)


@app.post("/account/auto-trading", response_model=AccountSummaryOut)
async def account_auto_trading(
    payload: AutoTradingRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AccountSummaryOut:
    account = await _get_or_create_account(session, current_user.id)
    account.auto_trading_enabled = payload.enabled
    if payload.stake_usdt is not None:
        account.auto_trade_stake_usdt = payload.stake_usdt
    if payload.leverage is not None:
        account.auto_trade_leverage = payload.leverage
    await session.commit()
    return await _account_summary(session, current_user.id)


@app.get("/account/trades/history", response_model=list[TradeOut])
async def account_trades_history(
    status_filter: str = Query(default="all", alias="status"),
    limit: int = Query(default=500, ge=1, le=5000),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list[TradeOut]:
    q = select(UserTrade).where(UserTrade.user_id == current_user.id)
    status_norm = status_filter.strip().upper()
    if status_norm in {"OPEN", "CLOSED"}:
        q = q.where(UserTrade.status == status_norm)
    q = q.order_by(UserTrade.opened_at.desc()).limit(limit)
    rows = list((await session.execute(q)).scalars().all())
    return [_trade_out(r) for r in rows]


@app.post("/account/trades/open", response_model=AccountSummaryOut)
async def account_open_trade(
    payload: OpenTradeRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AccountSummaryOut:
    side = payload.side.strip().lower()
    if side not in {"long", "short"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="side must be long or short")

    account = await _get_or_create_account(session, current_user.id)
    if payload.stake_usdt > account.balance_usdt:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient balance")
    if payload.stake_usdt * payload.leverage > account.balance_usdt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Insufficient balance for leveraged notional",
        )

    amount_btc = (payload.stake_usdt * payload.leverage) / payload.entry_price
    if amount_btc <= 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid trade size")

    row = UserTrade(
        user_id=current_user.id,
        symbol=payload.symbol.upper(),
        side=side,
        status="OPEN",
        stake_usdt=payload.stake_usdt,
        leverage=payload.leverage,
        entry_price=payload.entry_price,
        amount_btc=amount_btc,
    )
    account.balance_usdt -= payload.stake_usdt
    session.add(row)
    await session.commit()
    return await _account_summary(session, current_user.id)


@app.post("/account/trades/{trade_id}/close", response_model=AccountSummaryOut)
async def account_close_trade(
    trade_id: int,
    payload: CloseTradeRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AccountSummaryOut:
    trade = (
        await session.execute(
            select(UserTrade).where(
                UserTrade.id == trade_id,
                UserTrade.user_id == current_user.id,
                UserTrade.status == "OPEN",
            )
        )
    ).scalars().first()
    if trade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Open trade not found")

    account = await _get_or_create_account(session, current_user.id)
    close_price = payload.close_price
    pnl_usdt = (
        (close_price - trade.entry_price) * trade.amount_btc
        if trade.side == "long"
        else (trade.entry_price - close_price) * trade.amount_btc
    )
    pnl_pct = (pnl_usdt / trade.stake_usdt * 100.0) if trade.stake_usdt > 0 else None

    trade.close_price = close_price
    trade.pnl_usdt = pnl_usdt
    trade.pnl_pct = pnl_pct
    trade.status = "CLOSED"
    trade.closed_at = dt.datetime.now(dt.UTC)
    account.balance_usdt += trade.stake_usdt + pnl_usdt

    await session.commit()
    return await _account_summary(session, current_user.id)


@app.get("/candles/latest")
async def latest_candle(
    inst_id: str = "BTC-USDT",
    bar: str = "1H",
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> dict | None:
    del current_user
    q = (
        select(Candle)
        .where(Candle.inst_id == inst_id, Candle.bar == bar)
        .order_by(Candle.ts.desc())
        .limit(1)
    )
    row = (await session.execute(q)).scalars().first()
    if not row:
        return None
    return {
        "inst_id": row.inst_id,
        "bar": row.bar,
        "ts": row.ts.isoformat(),
        "open": row.open,
        "high": row.high,
        "low": row.low,
        "close": row.close,
        "vol": row.vol,
        "confirm": row.confirm,
    }


def _okx_base_url() -> str:
    return os.getenv("OKX_BASE_URL", "https://www.okx.com").rstrip("/")


async def _patch_last_candle_live(inst_id: str, payload: list[dict]) -> list[dict]:
    if not payload:
        return payload
    client = OkxPublicClient(_okx_base_url())
    try:
        async with aiohttp.ClientSession() as http:
            price = await client.fetch_last_price(inst_id=inst_id, session=http)
    except Exception:
        return payload
    last = dict(payload[-1])
    last["close"] = price
    last["high"] = max(float(last["high"]), price)
    last["low"] = min(float(last["low"]), price)
    return [*payload[:-1], last]


@app.get("/candles/recent")
async def candles_recent(
    inst_id: str = "BTC-USDT",
    bar: str = "1H",
    limit: int = 300,
    live: bool = Query(True, description="Подмешать текущую цену OKX в последнюю свечу"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    del current_user
    cap = min(max(limit, 1), 10_000)
    q = (
        select(Candle)
        .where(Candle.inst_id == inst_id, Candle.bar == bar)
        .order_by(Candle.ts.desc())
        .limit(cap)
    )
    rows = list((await session.execute(q)).scalars().all())
    rows.sort(key=lambda c: c.ts)
    payload = [
        {
            "inst_id": r.inst_id,
            "bar": r.bar,
            "ts": r.ts.isoformat(),
            "open": r.open,
            "high": r.high,
            "low": r.low,
            "close": r.close,
            "vol": r.vol,
            "confirm": r.confirm,
        }
        for r in rows
    ]
    if live and payload:
        payload = await _patch_last_candle_live(inst_id, payload)
    return payload


@app.get("/predictions/latest")
async def latest_prediction(
    inst_id: str = "BTC-USDT",
    bar: str = "1H",
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> dict | None:
    del current_user
    q = (
        select(Prediction)
        .where(Prediction.inst_id == inst_id, Prediction.bar == bar)
        .order_by(Prediction.created_at.desc())
        .limit(1)
    )
    row = (await session.execute(q)).scalars().first()
    if not row:
        return None
    return {
        "id": row.id,
        "inst_id": row.inst_id,
        "bar": row.bar,
        "ts": row.ts.isoformat(),
        "side": row.side,
        "reason": row.reason,
        "predicted_close": row.predicted_close,
        "confidence": row.confidence,
        "model_name": row.model_name,
        "created_at": row.created_at.isoformat(),
    }


@app.get("/predictions/history")
async def predictions_history(
    inst_id: str = "BTC-USDT",
    bar: str = "1H",
    limit: Annotated[int | None, Query(description="Размер страницы после дедупа; не задавать или ≤0 — все строки")] = None,
    offset: Annotated[int, Query(description="Смещение после дедупа (список по ts DESC)")] = 0,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    del current_user
    offset = max(offset, 0)
    total_q = (
        select(func.count(func.distinct(Prediction.ts)))
        .where(
            Prediction.inst_id == inst_id,
            Prediction.bar == bar,
            Prediction.model_name.in_(("hybrid", "rules")),
        )
    )
    total_deduped = int((await session.execute(total_q)).scalar() or 0)

    q_base = (
        select(Prediction)
        .where(
            Prediction.inst_id == inst_id,
            Prediction.bar == bar,
            Prediction.model_name.in_(("hybrid", "rules")),
        )
        .order_by(Prediction.ts.desc(), Prediction.created_at.desc())
    )
    if limit is None or limit <= 0:
        rows = list((await session.execute(q_base)).scalars().all())
        rows = dedupe_live_predictions_per_candle(rows, limit=None)
        rows = rows[offset:]
        enriched = await load_prediction_history_rows(session, inst_id=inst_id, bar=bar, predictions=rows)
        return {"items": enriched, "total": total_deduped}

    cap = max(limit, 1)
    fetch_n = min(max((cap + offset) * 25, cap + offset), 500_000)
    q = q_base.limit(fetch_n)
    rows = list((await session.execute(q)).scalars().all())
    rows = dedupe_live_predictions_per_candle(rows, limit=None)
    rows = rows[offset : offset + cap]
    enriched = await load_prediction_history_rows(session, inst_id=inst_id, bar=bar, predictions=rows)
    return {"items": enriched, "total": total_deduped}


@app.get("/predictions/pnl-summary")
async def predictions_pnl_summary(
    inst_id: str = "BTC-USDT",
    bar: str = "1H",
    warmup_skip: Annotated[int, Query(ge=0, description="Пропустить N самых старых свечей (прогрев)")] = 500,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    del current_user
    return await aggregate_pnl_live_predictions(
        session, inst_id=inst_id, bar=bar, warmup_skip=warmup_skip
    )


@app.get("/predictions/previous")
async def predictions_previous(
    inst_id: str = "BTC-USDT",
    bar: str = "1H",
    limit: int = 3,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    del current_user
    cap = min(max(limit, 1), 100)
    q = (
        select(Prediction)
        .where(
            Prediction.inst_id == inst_id,
            Prediction.bar == bar,
            Prediction.model_name.in_(("hybrid", "rules")),
        )
        .order_by(Prediction.created_at.desc())
        .offset(1)
        .limit(cap)
    )
    rows = list((await session.execute(q)).scalars().all())
    enriched = await load_prediction_history_rows(session, inst_id=inst_id, bar=bar, predictions=rows)
    return enriched


@app.get("/signals/latest")
async def latest_signal(
    inst_id: str = "BTC-USDT",
    bar: str = "1H",
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> dict | None:
    del current_user
    q_c = (
        select(Candle)
        .where(Candle.inst_id == inst_id, Candle.bar == bar)
        .order_by(Candle.ts.desc())
        .limit(300)
    )
    candles = list((await session.execute(q_c)).scalars().all())
    if not candles:
        return None
    candles.sort(key=lambda c: c.ts)
    closes = [c.close for c in candles]
    last = candles[-1]
    display_close = last.close
    try:
        client = OkxPublicClient(_okx_base_url())
        async with aiohttp.ClientSession() as http:
            display_close = await client.fetch_last_price(inst_id=inst_id, session=http)
        closes[-1] = display_close
    except Exception:
        pass

    q_p = (
        select(Prediction)
        .where(
            Prediction.inst_id == inst_id,
            Prediction.bar == bar,
            Prediction.model_name.in_(("hybrid", "rules")),
            Prediction.ts == last.ts,
        )
        .order_by(Prediction.created_at.desc())
        .limit(1)
    )
    pred = (await session.execute(q_p)).scalars().first()

    from app.config import get_settings

    s = get_settings()
    ef = ema(closes, s.ema_fast)
    es = ema(closes, s.ema_slow)
    rv = rsi(closes, s.rsi_period)

    return {
        "inst_id": inst_id,
        "bar": bar,
        "ts": last.ts.isoformat(),
        "close": display_close,
        "ema_fast": ef,
        "ema_slow": es,
        "rsi": rv,
        "prediction": None
        if not pred
        else {
            "id": pred.id,
            "side": pred.side,
            "reason": pred.reason,
            "predicted_close": pred.predicted_close,
            "confidence": pred.confidence,
            "model_name": pred.model_name,
            "created_at": pred.created_at.isoformat(),
            "horizon_minutes": pred.horizon_minutes,
            "evaluates_at": evaluates_at_iso(pred),
        },
    }


class NewsFeedItemOut(BaseModel):
    id: str
    time: str
    title: str
    summary: str
    impact: str
    score: str
    impact_label: str = "Ожидаемый сдвиг BTC (~1 ч)"
    impact_explanation: str = ""
    score_raw: float | None = None
    source: str
    tags: list[str]
    url: str | None = None
    confidence: float | None = None
    published_at: str | None = None


@app.get("/news/feed", response_model=list[NewsFeedItemOut])
async def news_feed(
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    session: AsyncSession = Depends(get_session),
) -> list[NewsFeedItemOut]:
    from core.news_pipeline import article_to_api_dict

    q = (
        select(NewsArticle)
        .where(NewsArticle.impact.is_not(None))
        .order_by(NewsArticle.published_at.desc())
        .limit(limit)
    )
    rows = list((await session.execute(q)).scalars().all())
    return [NewsFeedItemOut(**article_to_api_dict(r)) for r in rows]


@app.post("/tasks/collect")
async def trigger_collect(current_user: User = Depends(get_current_user)) -> dict:
    del current_user
    from core.tasks import collect_and_signal

    r = collect_and_signal.delay()
    return {"task_id": r.id}


@app.post("/tasks/walk-forward-train")
async def trigger_walk_forward_train(current_user: User = Depends(get_current_user)) -> dict:
    del current_user
    from core.tasks import run_walk_forward_train

    r = run_walk_forward_train.delay()
    return {
        "task_id": r.id,
        "hint": "Модели переобучаются на каждом окне; полный прогон может занять часы",
    }


@app.post("/tasks/rebuild-predictions")
async def trigger_rebuild_predictions(current_user: User = Depends(get_current_user)) -> dict:
    del current_user
    from core.tasks import rebuild_predictions

    r = rebuild_predictions.delay()
    return {"task_id": r.id, "hint": "Подождите 1–5 мин, обновите страницу истории"}

