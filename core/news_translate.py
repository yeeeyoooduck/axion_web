from __future__ import annotations

import asyncio
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from server.models import NewsArticle

_CYR_RE = re.compile(r"[\u0400-\u04FF]")


def _cyrillic_ratio(text: str) -> float:
    if not text:
        return 0.0
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    cyr = sum(1 for c in letters if _CYR_RE.match(c))
    return cyr / len(letters)


def _translate_sync(text: str, *, source: str = "auto") -> str:
    if not text or not text.strip():
        return text
    if _cyrillic_ratio(text) > 0.35:
        return text
    from deep_translator import GoogleTranslator

    chunk = text.strip()[:4500]
    return GoogleTranslator(source=source, target="ru").translate(chunk) or text


async def translate_text_to_ru(text: str) -> str:
    try:
        return await asyncio.to_thread(_translate_sync, text)
    except Exception:
        return text


async def translate_missing_ru_fields(
    session: AsyncSession,
    settings: Settings,
    *,
    limit: int = 50,
) -> int:
    if not settings.news_translate_enabled:
        return 0

    q = (
        select(NewsArticle)
        .where(NewsArticle.title_ru.is_(None))
        .order_by(NewsArticle.published_at.desc())
        .limit(limit)
    )
    rows = list((await session.execute(q)).scalars().all())
    for art in rows:
        art.title_ru = await translate_text_to_ru(art.title)
        body = art.summary or art.title
        art.summary_ru = await translate_text_to_ru(body) if body else art.title_ru
    if rows:
        await session.commit()
    return len(rows)


async def refresh_ru_translations(
    session: AsyncSession,
    settings: Settings,
    *,
    limit: int = 40,
) -> int:
    if not settings.news_translate_enabled:
        return 0

    q = (
        select(NewsArticle)
        .order_by(NewsArticle.published_at.desc())
        .limit(limit)
    )
    rows = list((await session.execute(q)).scalars().all())
    for art in rows:
        art.title_ru = await translate_text_to_ru(art.title)
        body = art.summary or art.title
        art.summary_ru = await translate_text_to_ru(body) if body else art.title_ru
    if rows:
        await session.commit()
    return len(rows)
