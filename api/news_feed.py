from __future__ import annotations

import datetime as dt
import hashlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any

import aiohttp

from ml.preprocess import plain_text_from_html


@dataclass(frozen=True)
class RawNewsItem:
    external_id: str
    published_at: dt.datetime
    title: str
    summary: str
    source: str
    url: str | None


def _parse_rss_datetime(value: str | None) -> dt.datetime:
    if not value:
        return dt.datetime.now(dt.UTC)
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=dt.UTC)
        return parsed.astimezone(dt.UTC)
    except Exception:
        return dt.datetime.now(dt.UTC)


async def fetch_rss_news(
    session: aiohttp.ClientSession,
    *,
    url: str,
    limit: int = 30,
) -> list[RawNewsItem]:
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=25)) as resp:
        resp.raise_for_status()
        body = await resp.text()

    root = ET.fromstring(body)
    channel = root.find("channel")
    if channel is None:
        channel = root

    items: list[RawNewsItem] = []
    for item in channel.findall("item")[:limit]:
        title_el = item.find("title")
        desc_el = item.find("description")
        link_el = item.find("link")
        pub_el = item.find("pubDate")

        title = plain_text_from_html((title_el.text or "").strip()) if title_el is not None else ""
        if not title:
            continue
        raw_desc = (desc_el.text or "").strip() if desc_el is not None else ""
        summary = plain_text_from_html(raw_desc, max_len=4000)
        link = (link_el.text or "").strip() if link_el is not None else None
        published_at = _parse_rss_datetime(pub_el.text if pub_el is not None else None)

        ext = hashlib.sha256(f"{link or ''}:{title}".encode()).hexdigest()[:32]
        items.append(
            RawNewsItem(
                external_id=f"rss:{ext}",
                published_at=published_at,
                title=title,
                summary=summary[:2000],
                source="RSS",
                url=link,
            )
        )
    return items


async def fetch_cryptopanic_news(
    session: aiohttp.ClientSession,
    *,
    api_key: str,
    currencies: str = "BTC",
    filter_kind: str = "important",
    limit: int = 30,
) -> list[RawNewsItem]:
    params = {
        "auth_token": api_key,
        "currencies": currencies,
        "filter": filter_kind,
        "public": "true",
    }
    url = "https://cryptopanic.com/api/v1/posts/"
    async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=25)) as resp:
        resp.raise_for_status()
        data: dict[str, Any] = await resp.json()

    results = data.get("results") or data.get("data") or []
    items: list[RawNewsItem] = []
    for row in results[:limit]:
        title = plain_text_from_html((row.get("title") or "").strip())
        if not title:
            continue
        body = (row.get("description") or row.get("body") or "").strip()
        summary = plain_text_from_html(body, max_len=4000) if body else ""
        published_raw = row.get("published_at") or row.get("created_at")
        if isinstance(published_raw, str):
            published_at = dt.datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
            if published_at.tzinfo is None:
                published_at = published_at.replace(tzinfo=dt.UTC)
        else:
            published_at = dt.datetime.now(dt.UTC)

        source_obj = row.get("source") or {}
        source = (source_obj.get("title") or source_obj.get("domain") or "CryptoPanic").strip()
        url_post = row.get("url") or row.get("original_url")
        pk = row.get("id") or row.get("pk")
        external_id = f"cp:{pk}" if pk is not None else f"cp:{hashlib.sha256(title.encode()).hexdigest()[:16]}"

        items.append(
            RawNewsItem(
                external_id=external_id,
                published_at=published_at,
                title=title,
                summary=summary,
                source=source,
                url=url_post,
            )
        )
    return items


async def fetch_news_batch(
    session: aiohttp.ClientSession,
    *,
    rss_url: str,
    cryptopanic_api_key: str | None,
    limit: int = 30,
) -> list[RawNewsItem]:
    if cryptopanic_api_key:
        try:
            return await fetch_cryptopanic_news(
                session, api_key=cryptopanic_api_key, limit=limit
            )
        except Exception:
            pass
    return await fetch_rss_news(session, url=rss_url, limit=limit)
