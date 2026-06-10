from __future__ import annotations

import datetime as dt

from celery.utils.log import get_task_logger
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from core.hybrid_signal import compute_hybrid_signal, format_hybrid_reason
from core.lstm_train import fetch_candles_chronological, closes_as_of, save_weights_atomic
from core.news_sentiment_signal import (
    fetch_news_sentiment_aggregate,
    fetch_news_sentiment_aggregate_with_weights,
)
from core.sentiment_train import (
    backfill_training_labels,
    load_sentiment_weights_bytes,
    save_sentiment_weights_atomic,
    train_sentiment_weights_up_to,
)
from core.signal import SignalSide
from ml.lstm import LSTMConfig, train_lstm_on_closes
from server.db import get_engine
from server.models import Prediction

log = get_task_logger(__name__)


def _end_indices(n_candles: int, increment: int) -> list[int]:
    if increment <= 0:
        increment = 1
    out: list[int] = []
    e = increment
    while e < n_candles:
        out.append(e)
        e += increment
    return out


async def delete_walk_forward_predictions(settings: Settings) -> int:
    engine = get_engine()
    async with AsyncSession(engine, expire_on_commit=False) as session:
        res = await session.execute(
            delete(Prediction).where(
                Prediction.inst_id == settings.okx_inst_id,
                Prediction.bar == settings.okx_bar,
                Prediction.model_name == "walk_forward",
            )
        )
        await session.commit()
        return int(res.rowcount or 0)


async def compute_walk_forward_predictions(settings: Settings) -> dict:
    inc = max(1, settings.walk_forward_increment)
    train_on = settings.walk_forward_train_enabled
    engine = get_engine()
    async with AsyncSession(engine, expire_on_commit=False) as session:
        await backfill_training_labels(session, settings)

        candles = await fetch_candles_chronological(
            session,
            inst_id=settings.okx_inst_id,
            bar=settings.okx_bar,
            limit=settings.okx_limit,
        )
        if len(candles) < inc + 1:
            log.warning("walk_forward_too_short n=%s inc=%s", len(candles), inc)
            return {"status": "too_short", "n": len(candles), "increment": inc, "rows": []}

        htf_rows = []
        if settings.signal_htf_enabled:
            htf_rows = await fetch_candles_chronological(
                session,
                inst_id=settings.okx_inst_id,
                bar=settings.signal_htf_bar,
                limit=settings.signal_htf_limit,
            )

        ends = _end_indices(len(candles), inc)
        if settings.walk_forward_max_steps is not None and settings.walk_forward_max_steps > 0:
            ends = ends[-settings.walk_forward_max_steps :]

        lstm_weights: bytes | None = None
        sentiment_weights: bytes | None = load_sentiment_weights_bytes(
            settings.sentiment_weights_path
        )
        last_lstm_train_step = -1
        last_sentiment_train_step = -1
        lstm_retrains = 0
        sentiment_retrains = 0
        last_lstm_rmse: float | None = None
        last_sentiment_acc: float | None = None

        lstm_retrain_every = max(1, settings.walk_forward_lstm_retrain_every_steps)
        sentiment_retrain_every = max(1, settings.walk_forward_sentiment_retrain_every_steps)
        lstm_cfg = LSTMConfig(
            epochs=settings.walk_forward_lstm_epochs,
            device="cpu",
        )

        base_time = dt.datetime.now(dt.UTC)
        rows: list[Prediction] = []
        for step_i, end_idx in enumerate(ends):
            subset = candles[:end_idx]
            closes = [c.close for c in subset]
            last = subset[-1]
            nxt = candles[end_idx]

            if train_on and settings.walk_forward_train_lstm:
                need_train = (
                    lstm_weights is None
                    or step_i - last_lstm_train_step >= lstm_retrain_every
                )
                if need_train and len(closes) >= settings.walk_forward_lstm_min_window:
                    try:
                        lstm_weights, last_lstm_rmse = train_lstm_on_closes(closes, lstm_cfg)
                        last_lstm_train_step = step_i
                        lstm_retrains += 1
                    except Exception:
                        log.exception("walk_forward_lstm_train_failed end_idx=%s", end_idx)

            if train_on and settings.walk_forward_train_sentiment:
                need_st = (
                    sentiment_weights is None
                    or step_i - last_sentiment_train_step >= sentiment_retrain_every
                )
                if need_st:
                    trained = await train_sentiment_weights_up_to(
                        session,
                        settings,
                        as_of=last.ts,
                        epochs=settings.walk_forward_sentiment_epochs,
                    )
                    if trained is not None:
                        sentiment_weights, last_sentiment_acc = trained
                        last_sentiment_train_step = step_i
                        sentiment_retrains += 1

            htf_closes = closes_as_of(htf_rows, last.ts) if settings.signal_htf_enabled else None

            if train_on and sentiment_weights is not None:
                news = await fetch_news_sentiment_aggregate_with_weights(
                    session, settings, as_of=last.ts, weights_bytes=sentiment_weights
                )
            else:
                news = await fetch_news_sentiment_aggregate(session, settings, as_of=last.ts)

            h = compute_hybrid_signal(
                settings,
                closes,
                last_ts=last.ts,
                last_close=last.close,
                htf_closes=htf_closes,
                news=news,
                lstm_weights=lstm_weights,
            )
            train_note = ""
            if train_on:
                parts = []
                if settings.walk_forward_train_lstm:
                    parts.append(f"LSTM×{lstm_retrains}")
                    if last_lstm_rmse is not None:
                        parts.append(f"rmse={last_lstm_rmse:.4f}")
                if settings.walk_forward_train_sentiment:
                    parts.append(f"sent×{sentiment_retrains}")
                if parts:
                    train_note = " | WF_train=" + " ".join(parts)

            reason = (
                f"{format_hybrid_reason(settings, h)}"
                f"{train_note} | WF окно={end_idx} свечей, проверка по следующей свече"
            )

            ml_ae_pct = None
            if h.predicted_close is not None and nxt.close > 0:
                ml_ae_pct = abs(h.predicted_close - nxt.close) / nxt.close * 100.0

            dir_ok: bool | None = None
            if h.sig.side == SignalSide.long:
                dir_ok = nxt.close > last.close
            elif h.sig.side == SignalSide.short:
                dir_ok = nxt.close < last.close

            rows.append(
                Prediction(
                    inst_id=settings.okx_inst_id,
                    bar=settings.okx_bar,
                    ts=last.ts,
                    horizon_minutes=60,
                    model_name="walk_forward",
                    predicted_close=h.predicted_close,
                    confidence=h.confidence,
                    side=h.sig.side.value,
                    reason=reason,
                    window_len=end_idx,
                    verification_ts=nxt.ts,
                    verification_close=nxt.close,
                    ml_abs_err_pct=ml_ae_pct,
                    directional_ok=dir_ok,
                    created_at=base_time + dt.timedelta(microseconds=step_i + 1),
                )
            )

    if settings.walk_forward_save_final_weights and train_on:
        if lstm_weights is not None:
            save_weights_atomic(settings.lstm_weights_path, lstm_weights)
        if sentiment_weights is not None:
            save_sentiment_weights_atomic(settings.sentiment_weights_path, sentiment_weights)

    log.info(
        "walk_forward_compute_ok steps=%s increment=%s lstm_retrains=%s sentiment_retrains=%s",
        len(rows),
        inc,
        lstm_retrains,
        sentiment_retrains,
    )
    return {
        "status": "ok",
        "rows": rows,
        "steps_written": len(rows),
        "increment": inc,
        "candles_used": len(candles),
        "lstm_retrains": lstm_retrains,
        "sentiment_retrains": sentiment_retrains,
        "last_lstm_rmse": last_lstm_rmse,
        "last_sentiment_acc": last_sentiment_acc,
        "weights_saved": settings.walk_forward_save_final_weights and train_on,
    }


async def persist_walk_forward_rows(rows: list[Prediction]) -> None:
    if not rows:
        return
    engine = get_engine()
    async with AsyncSession(engine, expire_on_commit=False) as session:
        session.add_all(rows)
        await session.commit()


async def run_walk_forward_pipeline(settings: Settings) -> dict:
    deleted = await delete_walk_forward_predictions(settings)
    result = await compute_walk_forward_predictions(settings)
    if result.get("status") != "ok":
        result["deleted"] = deleted
        return result
    rows = result.pop("rows", [])
    await persist_walk_forward_rows(rows)
    result["deleted"] = deleted
    result["inserted"] = len(rows)
    return result
