from __future__ import annotations

import datetime as dt
import json
import os

import aiohttp
import redis
from celery.utils.log import get_task_logger
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from api.okx import CandleCollector, OkxPublicClient
from app.config import Settings, get_settings
from core.celery_app import celery_app
from core.hybrid_signal import compute_hybrid_signal, format_hybrid_reason, load_weights_bytes
from core.lstm_train import (
    closes_as_of,
    fetch_closes_for_training,
    fetch_candles_chronological,
    save_weights_atomic,
)
from core.news_sentiment_signal import NewsSentimentAggregate, fetch_news_sentiment_aggregate
from core.news_pipeline import reclassify_recent_articles, sync_news_and_sentiment
from core.sentiment_train import train_sentiment_from_db
from core.walk_forward import run_walk_forward_pipeline
from ml.lstm import LSTMConfig, train_lstm_on_closes
from server.db import get_engine, run_async_celery
from server.models import Candle as DBCandle, ModelMetadata, Prediction


log = get_task_logger(__name__)


async def truncate_predictions_table() -> None:
    engine = get_engine()
    async with AsyncSession(engine, expire_on_commit=False) as session:
        await session.execute(delete(Prediction))
        await session.commit()


def _redis() -> redis.Redis:
    url = os.getenv("REDIS_URL", "redis://redis:6379/0")
    return redis.Redis.from_url(url, decode_responses=True)


async def _insert_candles(session: AsyncSession, *, inst_id: str, bar: str, candles) -> int:
    rows = []
    for c in candles:
        rows.append(
            {
                "inst_id": inst_id,
                "bar": bar,
                "ts": c.ts,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "vol": c.vol,
                "vol_ccy": c.vol_ccy,
                "vol_ccy_quote": c.vol_ccy_quote,
                "confirm": c.confirm,
            }
        )
    if not rows:
        return 0

    stmt = insert(DBCandle).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["inst_id", "bar", "ts"],
        set_={
            "open": stmt.excluded.open,
            "high": stmt.excluded.high,
            "low": stmt.excluded.low,
            "close": stmt.excluded.close,
            "vol": stmt.excluded.vol,
            "vol_ccy": stmt.excluded.vol_ccy,
            "vol_ccy_quote": stmt.excluded.vol_ccy_quote,
            "confirm": stmt.excluded.confirm,
        },
    )
    res = await session.execute(stmt)
    return res.rowcount or 0


async def collect_candles_to_db(settings: Settings) -> dict:
    client = OkxPublicClient(settings.okx_base_url)
    collector = CandleCollector(client)
    total_inserted = 0
    got_any = False

    engine = get_engine()
    async with aiohttp.ClientSession() as http:
        await client.verify_connection(session=http)
        async with AsyncSession(engine, expire_on_commit=False) as session:
            async for chunk in collector.iter_fetch_recent_then_history(
                inst_id=settings.okx_inst_id,
                bar=settings.okx_bar,
                limit=settings.okx_limit,
                session=http,
            ):
                got_any = True
                inserted = await _insert_candles(
                    session, inst_id=settings.okx_inst_id, bar=settings.okx_bar, candles=chunk
                )
                await session.commit()
                total_inserted += inserted

    if not got_any:
        return {
            "insert_status": "no_data",
            "inserted": 0,
            "incremental_predictions": 0,
            "did_collect_predict": False,
            "last_signal": None,
        }

    return {
        "insert_status": "ok",
        "inserted": total_inserted,
        "incremental_predictions": 0,
        "did_collect_predict": False,
        "last_signal": None,
    }


async def _hybrid_news_and_htf(
    session: AsyncSession,
    settings: Settings,
    *,
    last_ts: dt.datetime,
) -> tuple[list[float] | None, NewsSentimentAggregate | None]:
    htf_closes = None
    if settings.signal_htf_enabled:
        htf_rows = await fetch_candles_chronological(
            session,
            inst_id=settings.okx_inst_id,
            bar=settings.signal_htf_bar,
            limit=settings.signal_htf_limit,
        )
        htf_closes = closes_as_of(htf_rows, last_ts)
    news = await fetch_news_sentiment_aggregate(session, settings, as_of=last_ts)
    return htf_closes, news


async def signal_and_predict_from_db(settings: Settings, *, persist_to_db: bool = True) -> dict:
    engine = get_engine()
    async with AsyncSession(engine, expire_on_commit=False) as session:
        candles = await fetch_candles_chronological(
            session,
            inst_id=settings.okx_inst_id,
            bar=settings.okx_bar,
            limit=settings.okx_limit,
        )
        if not candles:
            log.warning("signal_skip_no_candles_in_db")
            return {"signal_status": "no_candles"}

        closes = [c.close for c in candles]
        last = candles[-1]
        htf_closes, news = await _hybrid_news_and_htf(session, settings, last_ts=last.ts)

        h = compute_hybrid_signal(
            settings,
            closes,
            last_ts=last.ts,
            last_close=last.close,
            htf_closes=htf_closes,
            news=news,
        )
        sig = h.sig
        reason = format_hybrid_reason(settings, h)

        pred = Prediction(
            inst_id=settings.okx_inst_id,
            bar=settings.okx_bar,
            ts=last.ts,
            horizon_minutes=60,
            model_name="hybrid" if h.predicted_close is not None else "rules",
            predicted_close=h.predicted_close,
            confidence=h.confidence,
            side=sig.side.value,
            reason=reason,
            created_at=dt.datetime.now(dt.UTC),
        )
        if persist_to_db:
            await session.execute(
                delete(Prediction).where(
                    Prediction.inst_id == settings.okx_inst_id,
                    Prediction.bar == settings.okx_bar,
                    Prediction.ts == last.ts,
                    Prediction.model_name.in_(("hybrid", "rules")),
                )
            )
            session.add(pred)
            await session.commit()

    r = _redis()
    r.set(
        f"axion:latest:{settings.okx_inst_id}:{settings.okx_bar}",
        sig.side.value,
        ex=300,
    )

    return {
        "signal_status": "ok",
        "side": sig.side.value,
        "ts": last.ts.isoformat(),
        "close": last.close,
    }


async def backfill_predictions_from_db(settings: Settings) -> dict:
    engine = get_engine()
    max_rows = min(100_000, max(settings.okx_limit, 1))
    async with AsyncSession(engine, expire_on_commit=False) as session:
        cnt_q = (
            select(func.count())
            .select_from(DBCandle)
            .where(
                DBCandle.inst_id == settings.okx_inst_id,
                DBCandle.bar == settings.okx_bar,
            )
        )
        n = int((await session.execute(cnt_q)).scalar() or 0)
        cap = min(max(n, 1), max_rows)
        candles = await fetch_candles_chronological(
            session,
            inst_id=settings.okx_inst_id,
            bar=settings.okx_bar,
            limit=cap,
        )
        if not candles:
            return {"status": "no_candles", "inserted": 0}

        await session.execute(
            delete(Prediction).where(
                Prediction.inst_id == settings.okx_inst_id,
                Prediction.bar == settings.okx_bar,
                Prediction.model_name.in_(("hybrid", "rules")),
            )
        )
        await session.commit()

        htf_rows = []
        if settings.signal_htf_enabled:
            htf_rows = await fetch_candles_chronological(
                session,
                inst_id=settings.okx_inst_id,
                bar=settings.signal_htf_bar,
                limit=settings.signal_htf_limit,
            )

        closes: list[float] = []
        preds: list[Prediction] = []
        lstm_weights: bytes | None = load_weights_bytes(settings.lstm_weights_path)
        lstm_cfg = LSTMConfig(
            epochs=settings.backfill_lstm_epochs,
            device=os.getenv("LSTM_DEVICE", "cpu"),
        )
        retrains = 0
        for i, c in enumerate(candles):
            closes.append(c.close)
            if settings.backfill_train_lstm and len(closes) >= settings.backfill_lstm_min_window:
                need = lstm_weights is None or (
                    i > 0 and i % max(1, settings.backfill_lstm_retrain_every) == 0
                )
                if need:
                    try:
                        lstm_weights, _rmse = train_lstm_on_closes(closes, lstm_cfg)
                        retrains += 1
                    except Exception:
                        log.exception("backfill_lstm_train_failed i=%s", i)

            htf_closes = closes_as_of(htf_rows, c.ts) if settings.signal_htf_enabled else None
            news = await fetch_news_sentiment_aggregate(session, settings, as_of=c.ts)
            h = compute_hybrid_signal(
                settings,
                closes,
                last_ts=c.ts,
                last_close=c.close,
                htf_closes=htf_closes,
                news=news,
                lstm_weights=lstm_weights,
            )
            pred = Prediction(
                inst_id=settings.okx_inst_id,
                bar=settings.okx_bar,
                ts=c.ts,
                horizon_minutes=60,
                model_name="hybrid" if h.predicted_close is not None else "rules",
                predicted_close=h.predicted_close,
                confidence=h.confidence,
                side=h.sig.side.value,
                reason=format_hybrid_reason(settings, h),
                created_at=c.ts,
            )
            preds.append(pred)

        session.add_all(preds)
        await session.commit()
        if settings.backfill_train_lstm and lstm_weights is not None:
            save_weights_atomic(settings.lstm_weights_path, lstm_weights)

        log.info(
            "predictions_backfill_ok candles=%s preds=%s lstm_retrains=%s",
            len(candles),
            len(preds),
            retrains,
        )
        return {
            "status": "ok",
            "inserted": len(preds),
            "lstm_retrains": retrains,
            "backfill_train_lstm": settings.backfill_train_lstm,
        }


async def _maybe_rebuild_predictions_for_algo_version(settings: Settings) -> dict | None:
    ver = settings.signal_algo_version.strip()
    if not ver:
        return None
    r = _redis()
    key = "axion:signal_algo_version"
    if r.get(key) == ver:
        return None
    if not r.set("axion:rebuild_predictions_lock", "1", nx=True, ex=7200):
        log.info("rebuild_predictions_skipped_lock")
        return {"status": "skipped_lock"}
    try:
        log.info("rebuild_predictions_start version=%s", ver)
        result = await backfill_predictions_from_db(settings)
        r.set(key, ver)
        log.info("rebuild_predictions_done version=%s inserted=%s", ver, result.get("inserted"))
        return result
    finally:
        try:
            r.delete("axion:rebuild_predictions_lock")
        except Exception:
            pass


async def _pipeline_tick_async() -> dict:
    settings = get_settings()
    rebuild = await _maybe_rebuild_predictions_for_algo_version(settings)
    if settings.news_sync_enabled:
        try:
            await sync_news_and_sentiment(settings)
        except Exception:
            log.exception("pipeline_news_sync_failed")
    ins = await collect_candles_to_db(settings)

    engine = get_engine()
    async with AsyncSession(engine, expire_on_commit=False) as session:
        q_candles = select(func.count()).select_from(DBCandle).where(
            DBCandle.inst_id == settings.okx_inst_id,
            DBCandle.bar == settings.okx_bar,
        )
        q_pred = select(func.count()).select_from(Prediction).where(
            Prediction.inst_id == settings.okx_inst_id,
            Prediction.bar == settings.okx_bar,
            Prediction.model_name.in_(("hybrid", "rules")),
        )
        candle_count = int((await session.execute(q_candles)).scalar() or 0)
        pred_count = int((await session.execute(q_pred)).scalar() or 0)
        expected = min(candle_count, min(100_000, max(settings.okx_limit, 1)))
        q_lc = (
            select(DBCandle.ts)
            .where(
                DBCandle.inst_id == settings.okx_inst_id,
                DBCandle.bar == settings.okx_bar,
            )
            .order_by(DBCandle.ts.desc())
            .limit(1)
        )
        q_lp = (
            select(Prediction.ts)
            .where(
                Prediction.inst_id == settings.okx_inst_id,
                Prediction.bar == settings.okx_bar,
                Prediction.model_name.in_(("hybrid", "rules")),
            )
            .order_by(Prediction.ts.desc())
            .limit(1)
        )
        latest_candle_ts = (await session.execute(q_lc)).scalar()
        latest_pred_ts = (await session.execute(q_lp)).scalar()

    need_backfill = candle_count > 0 and (
        pred_count != expected
        or latest_pred_ts is None
        or (
            latest_candle_ts is not None
            and latest_pred_ts is not None
            and latest_candle_ts > latest_pred_ts
        )
    )
    if need_backfill:
        await backfill_predictions_from_db(settings)

    sig = ins.get("last_signal") or {}
    if not (
        ins.get("did_collect_predict")
        and sig.get("signal_status") == "ok"
    ):
        sig = await signal_and_predict_from_db(settings)

    if sig.get("signal_status") == "ok":
        out = {
            "status": "ok",
            "inserted": ins.get("inserted", 0),
            "side": sig["side"],
            "ts": sig["ts"],
            "close": sig["close"],
        }
        if rebuild:
            out["predictions_rebuilt"] = rebuild.get("inserted", 0)
        return out

    if ins.get("insert_status") == "no_data":
        return {"status": "no_data", "inserted": ins.get("inserted", 0)}

    return {
        "status": sig.get("signal_status", "no_signal_path"),
        "inserted": ins.get("inserted", 0),
    }


def _pipeline_tick_sync() -> dict:
    return run_async_celery(_pipeline_tick_async())


@celery_app.task(name="axion.tick")
def tick() -> dict:
    return _pipeline_tick_sync()


@celery_app.task(name="axion.collect_and_signal")
def collect_and_signal() -> dict:
    return _pipeline_tick_sync()


@celery_app.task(name="axion.rebuild_predictions")
def rebuild_predictions() -> dict:
    settings = get_settings()
    r = _redis()
    r.delete("axion:signal_algo_version")
    if not r.set("axion:rebuild_predictions_lock", "1", nx=True, ex=7200):
        log.info("rebuild_predictions_skipped_lock")
        return {"status": "skipped_lock"}
    try:
        log.info("rebuild_predictions_force_start version=%s", settings.signal_algo_version)
        result = run_async_celery(backfill_predictions_from_db(settings))
        r.set("axion:signal_algo_version", settings.signal_algo_version.strip())
        log.info("rebuild_predictions_force_done inserted=%s", result.get("inserted"))
        return result
    finally:
        try:
            r.delete("axion:rebuild_predictions_lock")
        except Exception:
            pass


async def _train_lstm_from_db_async() -> dict:
    settings = get_settings()
    if not settings.lstm_train_enabled:
        log.info("lstm_train_disabled")
        return {"status": "disabled"}

    r = _redis()
    if not r.set("axion:lstm_train_lock", "1", nx=True, ex=3600):
        log.info("lstm_train_skipped_lock")
        return {"status": "skipped_lock"}

    try:
        engine = get_engine()
        async with AsyncSession(engine, expire_on_commit=False) as session:
            closes = await fetch_closes_for_training(
                session,
                inst_id=settings.okx_inst_id,
                bar=settings.okx_bar,
                limit=settings.lstm_train_candle_limit,
            )

        if len(closes) < settings.lstm_min_candles_for_train:
            log.warning("train_skip_short_history n=%s", len(closes))
            return {"status": "too_few_candles", "n": len(closes)}

        cfg = LSTMConfig(epochs=int(os.getenv("LSTM_EPOCHS", "10")))
        weights, rmse = train_lstm_on_closes(closes, cfg)
        save_weights_atomic(settings.lstm_weights_path, weights)

        async with AsyncSession(engine, expire_on_commit=False) as session:
            meta = ModelMetadata(
                model_name="lstm",
                version=dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ"),
                trained_at=dt.datetime.now(dt.UTC),
                rmse=rmse,
                mae=None,
                mape=None,
                params_json=json.dumps({**cfg.__dict__, "candles_used": len(closes)}, default=str),
            )
            session.add(meta)
            await session.commit()

        log.info("lstm_train_ok rmse=%s candles_used=%s", rmse, len(closes))
        return {"status": "ok", "rmse": rmse, "candles_used": len(closes)}
    except Exception as e:
        log.exception("train_lstm_failed")
        return {"status": "error", "error": repr(e)}
    finally:
        try:
            r.delete("axion:lstm_train_lock")
        except Exception:
            pass


@celery_app.task(name="axion.train_lstm_from_db")
def train_lstm_from_db() -> dict:
    return run_async_celery(_train_lstm_from_db_async())


@celery_app.task(name="axion.sync_news_sentiment")
def sync_news_sentiment() -> dict:
    settings = get_settings()
    if not settings.news_sync_enabled:
        return {"status": "disabled"}
    try:
        return run_async_celery(sync_news_and_sentiment(settings))
    except Exception as e:
        log.exception("sync_news_failed")
        return {"status": "error", "error": repr(e)}


async def _train_sentiment_from_db_async() -> dict:
    settings = get_settings()
    if not settings.sentiment_train_enabled:
        return {"status": "disabled"}

    r = _redis()
    if not r.set("axion:sentiment_train_lock", "1", nx=True, ex=3600):
        return {"status": "skipped_lock"}

    try:
        result = await train_sentiment_from_db(settings)
        if result.get("status") == "ok":
            await sync_news_and_sentiment(settings)
            engine = get_engine()
            async with AsyncSession(engine, expire_on_commit=False) as session:
                await reclassify_recent_articles(session, settings)
        return result
    except Exception as e:
        log.exception("train_sentiment_failed")
        return {"status": "error", "error": repr(e)}
    finally:
        try:
            r.delete("axion:sentiment_train_lock")
        except Exception:
            pass


@celery_app.task(name="axion.train_sentiment_from_db")
def train_sentiment_task() -> dict:
    return run_async_celery(_train_sentiment_from_db_async())


@celery_app.task(name="axion.run_walk_forward_train", bind=True)
def run_walk_forward_train(self) -> dict:
    settings = get_settings()
    if not settings.walk_forward_train_enabled:
        return {"status": "disabled"}

    r = _redis()
    if not r.set("axion:walk_forward_lock", "1", nx=True, ex=14_400):
        log.info("walk_forward_skipped_lock")
        return {"status": "skipped_lock"}

    try:
        result = run_async_celery(run_walk_forward_pipeline(settings))
        log.info("walk_forward_done %s", {k: v for k, v in result.items() if k != "rows"})
        return result
    except Exception as e:
        log.exception("walk_forward_failed")
        return {"status": "error", "error": repr(e)}
    finally:
        try:
            r.delete("axion:walk_forward_lock")
        except Exception:
            pass
