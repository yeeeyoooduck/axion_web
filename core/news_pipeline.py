from __future__ import annotations

import datetime as dt

import aiohttp
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from api.news_feed import RawNewsItem, fetch_news_batch
from app.config import Settings
from core.sentiment_train import load_sentiment_weights_bytes
from core.news_translate import translate_missing_ru_fields
from ml.preprocess import plain_text_from_html
from app.config import get_settings
from ml.sentiment import diversify_score_pct, format_score_pct, predict_sentiment
from ml.sentiment_lexicon import lexicon_sentiment
from server.models import NewsArticle


def _article_text(title: str, summary: str) -> str:
    return f"{title.strip()}. {(summary or '').strip()}".strip(". ").strip()


def _classify_article(text: str, weights: bytes | None) -> tuple[str, float, float]:
    mv = get_settings().sentiment_max_move_pct
    lex = lexicon_sentiment(text)
    if lex is not None and lex[0] != "neutral":
        impact, conf, score = lex
        return impact, conf, diversify_score_pct(score, text, max_move_pct=mv)
    if weights is not None:
        try:
            pred = predict_sentiment(text, weights)
            return (
                pred.impact,
                pred.confidence,
                diversify_score_pct(pred.score_pct, text, max_move_pct=mv),
            )
        except Exception:
            pass
    if lex is not None:
        impact, conf, score = lex
        return impact, conf, diversify_score_pct(score, text, max_move_pct=mv)
    return "neutral", 0.35, 0.0


async def upsert_raw_news(session: AsyncSession, items: list[RawNewsItem]) -> int:
    if not items:
        return 0
    rows = []
    for it in items:
        rows.append(
            {
                "external_id": it.external_id,
                "published_at": it.published_at,
                "title": plain_text_from_html(it.title),
                "summary": plain_text_from_html(it.summary or "", max_len=4000),
                "source": it.source,
                "url": it.url,
            }
        )
    stmt = insert(NewsArticle).values(rows)
    stmt = stmt.on_conflict_do_nothing(index_elements=["external_id"])
    res = await session.execute(stmt)
    return res.rowcount or 0


async def reclassify_recent_articles(
    session: AsyncSession,
    settings: Settings,
    *,
    limit: int = 80,
) -> int:
    weights = load_sentiment_weights_bytes(settings.sentiment_weights_path)
    q = (
        select(NewsArticle)
        .order_by(NewsArticle.published_at.desc())
        .limit(limit)
    )
    articles = list((await session.execute(q)).scalars().all())
    for art in articles:
        text = _article_text(art.title, art.summary)
        impact, confidence, score_pct = _classify_article(text, weights)
        art.impact = impact
        art.confidence = confidence
        art.score_pct = score_pct
    if articles:
        await session.commit()
    return len(articles)


async def classify_unscored_articles(
    session: AsyncSession,
    settings: Settings,
    *,
    limit: int = 50,
) -> int:
    weights = load_sentiment_weights_bytes(settings.sentiment_weights_path)
    q = (
        select(NewsArticle)
        .where(NewsArticle.impact.is_(None))
        .order_by(NewsArticle.published_at.desc())
        .limit(limit)
    )
    articles = list((await session.execute(q)).scalars().all())
    if not articles:
        return 0

    for art in articles:
        text = _article_text(art.title, art.summary)
        impact, confidence, score_pct = _classify_article(text, weights)
        art.impact = impact
        art.confidence = confidence
        art.score_pct = score_pct

    await session.commit()
    return len(articles)


async def classify_all_recent_articles(
    session: AsyncSession,
    settings: Settings,
    *,
    limit: int | None = None,
) -> int:
    lim = limit or settings.news_fetch_limit
    weights = load_sentiment_weights_bytes(settings.sentiment_weights_path)
    q = (
        select(NewsArticle)
        .order_by(NewsArticle.published_at.desc())
        .limit(lim)
    )
    articles = list((await session.execute(q)).scalars().all())
    for art in articles:
        text = _article_text(art.title, art.summary)
        impact, confidence, score_pct = _classify_article(text, weights)
        art.impact = impact
        art.confidence = confidence
        art.score_pct = score_pct
    if articles:
        await session.commit()
    return len(articles)


async def sanitize_html_in_stored_articles(session: AsyncSession) -> int:
    q = select(NewsArticle).where(NewsArticle.summary.contains("<"))
    rows = list((await session.execute(q)).scalars().all())
    for art in rows:
        art.summary = plain_text_from_html(art.summary or "", max_len=4000)
        if "<" in (art.title or ""):
            art.title = plain_text_from_html(art.title)
    if rows:
        await session.commit()
    return len(rows)


async def sync_news_and_sentiment(settings: Settings) -> dict:
    async with aiohttp.ClientSession() as http:
        raw = await fetch_news_batch(
            http,
            rss_url=settings.news_rss_url,
            cryptopanic_api_key=settings.cryptopanic_api_key,
            limit=settings.news_fetch_limit,
        )

    from server.db import get_engine

    engine = get_engine()
    inserted = 0
    classified = 0
    reclassified = 0
    translated = 0
    async with AsyncSession(engine, expire_on_commit=False) as session:
        inserted = await upsert_raw_news(session, raw)
        await session.commit()
        sanitized = await sanitize_html_in_stored_articles(session)
        classified = await classify_unscored_articles(session, settings)
        if settings.news_reclassify_on_sync:
            reclassified = await classify_all_recent_articles(session, settings)
        translated = await translate_missing_ru_fields(
            session, settings, limit=max(settings.news_fetch_limit, 50)
        )

    return {
        "status": "ok",
        "fetched": len(raw),
        "inserted": inserted,
        "classified": classified,
        "reclassified": reclassified,
        "translated": translated,
        "sanitized": sanitized,
    }


def article_to_api_dict(art: NewsArticle) -> dict:
    pub = art.published_at
    if pub.tzinfo is None:
        pub = pub.replace(tzinfo=dt.UTC)
    local = pub.astimezone(dt.UTC)
    time_str = local.strftime("%H:%M")
    impact = art.impact or "neutral"
    cfg = get_settings()
    text = _article_text(art.title, art.summary)
    score_raw = float(art.score_pct or 0.0)
    score_raw = diversify_score_pct(score_raw, text, max_move_pct=cfg.sentiment_max_move_pct)
    score_display = score_raw * cfg.sentiment_display_scale
    score = format_score_pct(score_display)
    impact_explanation = (
        "Ожидаемый порядок сдвига цены BTC за ~1 час по тону новости. "
        "Не PnL сделки и не размер позиции."
    )
    tags = ["BTC"]
    if art.source:
        tags.append(art.source[:24])
    title_display = (art.title_ru or art.title).strip()
    summary_display = (art.summary_ru or art.summary or art.title).strip()
    return {
        "id": str(art.id),
        "time": time_str,
        "title": plain_text_from_html(title_display),
        "summary": plain_text_from_html(summary_display, max_len=4000),
        "impact": impact,
        "score": score,
        "score_raw": score_raw,
        "impact_label": "Ожидаемый сдвиг BTC (~1 ч)",
        "impact_explanation": impact_explanation,
        "source": f"{art.source} · ИИ",
        "tags": tags,
        "url": art.url,
        "confidence": art.confidence,
        "published_at": pub.isoformat(),
    }
