from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from ml.sentiment import predict_sentiment
from server.models import NewsArticle

NewsBias = Literal["BULLISH", "BEARISH", "NEUTRAL"]

_IMPACT_SCORE = {
    "positive": 1.0,
    "negative": -1.0,
    "neutral": 0.0,
}


@dataclass(frozen=True)
class NewsSentimentAggregate:
    bias: NewsBias
    score: float
    confidence: float
    n_articles: int
    summary: str


async def fetch_news_sentiment_aggregate(
    session: AsyncSession,
    settings: Settings,
    *,
    as_of: dt.datetime | None = None,
) -> NewsSentimentAggregate | None:
    if not settings.sentiment_filter_signals:
        return None

    end = as_of or dt.datetime.now(dt.UTC)
    if end.tzinfo is None:
        end = end.replace(tzinfo=dt.UTC)
    since = end - dt.timedelta(hours=settings.sentiment_signal_lookback_hours)

    q = (
        select(NewsArticle)
        .where(
            NewsArticle.impact.is_not(None),
            NewsArticle.published_at >= since,
            NewsArticle.published_at <= end,
        )
        .order_by(NewsArticle.published_at.desc())
        .limit(100)
    )
    articles = list((await session.execute(q)).scalars().all())
    if not articles:
        return None

    weighted = 0.0
    total_w = 0.0
    conf_sum = 0.0
    for art in articles:
        impact = (art.impact or "neutral").lower()
        base = _IMPACT_SCORE.get(impact, 0.0)
        w = float(art.confidence or 0.5)
        weighted += base * w
        total_w += w
        conf_sum += w

    if total_w <= 0:
        return None

    score = weighted / total_w
    confidence = conf_sum / len(articles)
    thr = settings.sentiment_strong_score_threshold
    if score >= thr:
        bias: NewsBias = "BULLISH"
    elif score <= -thr:
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    pos = sum(1 for a in articles if (a.impact or "") == "positive")
    neg = sum(1 for a in articles if (a.impact or "") == "negative")
    summary = f"новостей={len(articles)} (+{pos}/−{neg}), score={score:+.2f}"

    return NewsSentimentAggregate(
        bias=bias,
        score=score,
        confidence=confidence,
        n_articles=len(articles),
        summary=summary,
    )


async def fetch_news_sentiment_aggregate_with_weights(
    session: AsyncSession,
    settings: Settings,
    *,
    as_of: dt.datetime,
    weights_bytes: bytes,
) -> NewsSentimentAggregate | None:
    if not settings.sentiment_filter_signals:
        return None

    end = as_of
    if end.tzinfo is None:
        end = end.replace(tzinfo=dt.UTC)
    since = end - dt.timedelta(hours=settings.sentiment_signal_lookback_hours)

    q = (
        select(NewsArticle)
        .where(
            NewsArticle.published_at >= since,
            NewsArticle.published_at <= end,
        )
        .order_by(NewsArticle.published_at.desc())
        .limit(100)
    )
    articles = list((await session.execute(q)).scalars().all())
    if not articles:
        return None

    weighted = 0.0
    total_w = 0.0
    conf_sum = 0.0
    pos = neg = 0
    for art in articles:
        text = f"{art.title}. {art.summary or ''}".strip()
        if not text:
            continue
        try:
            pred = predict_sentiment(text, weights_bytes)
        except Exception:
            continue
        impact = pred.impact
        base = _IMPACT_SCORE.get(impact, 0.0)
        w = float(pred.confidence)
        weighted += base * w
        total_w += w
        conf_sum += w
        if impact == "positive":
            pos += 1
        elif impact == "negative":
            neg += 1

    if total_w <= 0:
        return None

    score = weighted / total_w
    confidence = conf_sum / max(len(articles), 1)
    thr = settings.sentiment_strong_score_threshold
    if score >= thr:
        bias: NewsBias = "BULLISH"
    elif score <= -thr:
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    summary = f"новостей={len(articles)} (+{pos}/−{neg}), score={score:+.2f} [WF-модель]"
    return NewsSentimentAggregate(
        bias=bias,
        score=score,
        confidence=confidence,
        n_articles=len(articles),
        summary=summary,
    )
