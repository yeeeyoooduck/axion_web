from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from ml.sentiment import IMPACT_TO_CLASS, SentimentConfig, train_sentiment_classifier
from server.models import Candle, NewsArticle


def load_sentiment_weights_bytes(path: str) -> bytes | None:
    p = Path(path)
    if not p.is_file():
        return None
    return p.read_bytes()


def save_sentiment_weights_atomic(path: str, data: bytes) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)


async def find_close_at(
    session: AsyncSession,
    *,
    inst_id: str,
    bar: str,
    ts: dt.datetime,
) -> float | None:
    q = (
        select(Candle.close)
        .where(Candle.inst_id == inst_id, Candle.bar == bar, Candle.ts <= ts)
        .order_by(Candle.ts.desc())
        .limit(1)
    )
    row = (await session.execute(q)).scalar_one_or_none()
    return float(row) if row is not None else None


def return_to_label(ret_pct: float, threshold_pct: float) -> int:
    if ret_pct > threshold_pct:
        return IMPACT_TO_CLASS["positive"]
    if ret_pct < -threshold_pct:
        return IMPACT_TO_CLASS["negative"]
    return IMPACT_TO_CLASS["neutral"]


async def backfill_training_labels(session: AsyncSession, settings: Settings) -> int:
    horizon = dt.timedelta(minutes=settings.sentiment_horizon_minutes)
    threshold = settings.sentiment_label_threshold_pct
    now = dt.datetime.now(dt.UTC)

    q = (
        select(NewsArticle)
        .where(NewsArticle.training_label.is_(None))
        .where(NewsArticle.published_at <= now - horizon)
        .order_by(NewsArticle.published_at.asc())
        .limit(500)
    )
    articles = list((await session.execute(q)).scalars().all())
    labeled = 0

    for art in articles:
        t0 = art.published_at
        if t0.tzinfo is None:
            t0 = t0.replace(tzinfo=dt.UTC)
        t1 = t0 + horizon

        c0 = await find_close_at(
            session, inst_id=settings.okx_inst_id, bar=settings.okx_bar, ts=t0
        )
        c1 = await find_close_at(
            session, inst_id=settings.okx_inst_id, bar=settings.okx_bar, ts=t1
        )
        if c0 is None or c1 is None or c0 <= 0:
            continue

        ret_pct = (c1 - c0) / c0 * 100.0
        art.training_label = return_to_label(ret_pct, threshold)
        art.labeled_at = now
        labeled += 1

    if labeled:
        await session.commit()
    return labeled


def _norm_utc(t: dt.datetime) -> dt.datetime:
    if t.tzinfo is None:
        return t.replace(tzinfo=dt.UTC)
    return t.astimezone(dt.UTC)


async def fetch_labeled_training_corpus_up_to(
    session: AsyncSession,
    *,
    as_of: dt.datetime,
    horizon_minutes: int,
    min_samples: int,
) -> tuple[list[str], list[int]] | None:
    ao = _norm_utc(as_of)
    label_cutoff = ao - dt.timedelta(minutes=horizon_minutes)
    q = (
        select(NewsArticle)
        .where(
            NewsArticle.training_label.is_not(None),
            NewsArticle.published_at <= label_cutoff,
        )
        .order_by(NewsArticle.published_at.desc())
        .limit(5000)
    )
    rows = list((await session.execute(q)).scalars().all())
    if len(rows) < min_samples:
        return None

    texts: list[str] = []
    labels: list[int] = []
    for r in rows:
        text = f"{r.title}. {r.summary or ''}".strip()
        if not text:
            continue
        texts.append(text)
        labels.append(int(r.training_label))
    if len(texts) < min_samples:
        return None
    return texts, labels


async def fetch_labeled_training_corpus(
    session: AsyncSession,
    *,
    min_samples: int,
) -> tuple[list[str], list[int]] | None:
    q = (
        select(NewsArticle)
        .where(NewsArticle.training_label.is_not(None))
        .order_by(NewsArticle.published_at.desc())
        .limit(5000)
    )
    rows = list((await session.execute(q)).scalars().all())
    if len(rows) < min_samples:
        return None

    texts: list[str] = []
    labels: list[int] = []
    for r in rows:
        text = f"{r.title}. {r.summary or ''}".strip()
        if not text:
            continue
        texts.append(text)
        labels.append(int(r.training_label))
    if len(texts) < min_samples:
        return None
    return texts, labels


_POS_TEMPLATES = (
    "bitcoin price rises on strong demand",
    "btc gains as investors turn bullish",
    "positive momentum builds for bitcoin",
    "institutional inflows support btc rally",
)
_NEG_TEMPLATES = (
    "bitcoin drops amid risk-off sentiment",
    "btc falls on regulatory concerns",
    "selling pressure hits bitcoin market",
    "bearish outlook weighs on btc price",
)
_NEU_TEMPLATES = (
    "bitcoin trades sideways in narrow range",
    "btc holds steady as markets wait",
    "no major move in bitcoin price",
)


async def bootstrap_synthetic_from_candles(
    session: AsyncSession,
    settings: Settings,
    *,
    max_samples: int = 400,
) -> tuple[list[str], list[int]] | None:
    from core.lstm_train import fetch_closes_for_training

    closes = await fetch_closes_for_training(
        session,
        inst_id=settings.okx_inst_id,
        bar=settings.okx_bar,
        limit=settings.lstm_train_candle_limit,
    )
    if len(closes) < 120:
        return None

    threshold = settings.sentiment_label_threshold_pct
    texts: list[str] = []
    labels: list[int] = []
    import random

    rng = random.Random(42)
    for i in range(1, len(closes)):
        c0, c1 = closes[i - 1], closes[i]
        if c0 <= 0:
            continue
        ret_pct = (c1 - c0) / c0 * 100.0
        label = return_to_label(ret_pct, threshold)
        if label == IMPACT_TO_CLASS["positive"]:
            text = rng.choice(_POS_TEMPLATES)
        elif label == IMPACT_TO_CLASS["negative"]:
            text = rng.choice(_NEG_TEMPLATES)
        else:
            text = rng.choice(_NEU_TEMPLATES)
        texts.append(text)
        labels.append(label)
        if len(texts) >= max_samples:
            break
    if len(texts) < settings.sentiment_min_labeled_for_train:
        return None
    return texts, labels


async def train_sentiment_from_db(settings: Settings) -> dict:
    engine_path = settings.sentiment_weights_path
    min_samples = settings.sentiment_min_labeled_for_train

    from server.db import get_engine

    engine = get_engine()
    async with AsyncSession(engine, expire_on_commit=False) as session:
        await backfill_training_labels(session, settings)
        corpus = await fetch_labeled_training_corpus(session, min_samples=min(20, min_samples))
        texts: list[str] = []
        labels: list[int] = []
        if corpus is not None:
            texts, labels = list(corpus[0]), list(corpus[1])
        had_news = len(texts) >= 15
        added_syn = False

        if len(texts) < min_samples and settings.sentiment_bootstrap_synthetic:
            syn = await bootstrap_synthetic_from_candles(
                session,
                settings,
                max_samples=max(min_samples - len(texts), 80),
            )
            if syn is not None:
                st, sl = syn
                cap = max(min_samples - len(texts), 0)
                texts.extend(st[:cap])
                labels.extend(sl[:cap])
                added_syn = cap > 0

        if had_news and added_syn:
            source = "news+synthetic"
        elif had_news:
            source = "news"
        else:
            source = "synthetic"

        if len(texts) < min(20, min_samples):
            return {"status": "too_few_labeled", "min_samples": min_samples, "have": len(texts)}

    cfg = SentimentConfig(
        epochs=int(os.getenv("SENTIMENT_EPOCHS", "12")),
        device=os.getenv("SENTIMENT_DEVICE", "cpu"),
    )
    weights, acc = train_sentiment_classifier(texts, labels, cfg)
    save_sentiment_weights_atomic(engine_path, weights)

    from server.db import get_engine as ge
    import json

    async with AsyncSession(ge(), expire_on_commit=False) as session:
        from server.models import ModelMetadata

        meta = ModelMetadata(
            model_name="sentiment",
            version=dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ"),
            trained_at=dt.datetime.now(dt.UTC),
            mae=None,
            rmse=None,
            mape=acc,
            params_json=json.dumps(
                {**cfg.__dict__, "samples": len(texts), "val_accuracy": acc},
                default=str,
            ),
        )
        session.add(meta)
        await session.commit()

    return {"status": "ok", "accuracy": acc, "samples": len(texts), "source": source}


async def train_sentiment_weights_up_to(
    session: AsyncSession,
    settings: Settings,
    *,
    as_of: dt.datetime,
    epochs: int | None = None,
) -> tuple[bytes, float] | None:
    corpus = await fetch_labeled_training_corpus_up_to(
        session,
        as_of=as_of,
        horizon_minutes=settings.sentiment_horizon_minutes,
        min_samples=settings.sentiment_min_labeled_for_train,
    )
    if corpus is None and settings.sentiment_bootstrap_synthetic:
        corpus = await bootstrap_synthetic_from_candles(session, settings)
    if corpus is None:
        return None

    texts, labels = corpus
    cfg = SentimentConfig(
        epochs=epochs or int(os.getenv("SENTIMENT_EPOCHS", "12")),
        device=os.getenv("SENTIMENT_DEVICE", "cpu"),
    )
    weights, acc = train_sentiment_classifier(texts, labels, cfg)
    return weights, acc
