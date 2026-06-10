from __future__ import annotations

import datetime as dt
from collections.abc import AsyncIterator
from dataclasses import dataclass

import aiohttp


@dataclass(frozen=True)
class Candle:
    ts: dt.datetime
    open: float
    high: float
    low: float
    close: float
    vol: float
    confirm: bool = True
    vol_ccy: float | None = None
    vol_ccy_quote: float | None = None


class OkxPublicClient:
    def __init__(self, base_url: str) -> None:
        self._base_url = base_url.rstrip("/")

    async def verify_connection(self, *, session: aiohttp.ClientSession) -> None:
        url = f"{self._base_url}/api/v5/public/time"
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            resp.raise_for_status()
            payload = await resp.json()
        if payload.get("code") not in ("0", 0, None):
            raise RuntimeError(f"OKX time endpoint error: {payload!r}")

    async def fetch_candles(
        self,
        *,
        inst_id: str,
        bar: str,
        limit: int,
        session: aiohttp.ClientSession,
        after: int | None = None,
        history: bool = False,
    ) -> list[Candle]:
        endpoint = "history-candles" if history else "candles"
        url = f"{self._base_url}/api/v5/market/{endpoint}"
        params: dict[str, str] = {"instId": inst_id, "bar": bar, "limit": str(limit)}
        if after is not None:
            params["after"] = str(after)

        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            resp.raise_for_status()
            payload = await resp.json()

        data = payload.get("data") or []
        candles: list[Candle] = []
        for row in data:
            ts_ms = int(row[0])
            candles.append(
                Candle(
                    ts=dt.datetime.fromtimestamp(ts_ms / 1000, tz=dt.UTC),
                    open=float(row[1]),
                    high=float(row[2]),
                    low=float(row[3]),
                    close=float(row[4]),
                    vol=float(row[5]),
                    vol_ccy=float(row[6]) if row[6] not in (None, "") else None,
                    vol_ccy_quote=float(row[7]) if row[7] not in (None, "") else None,
                    confirm=(str(row[8]) == "1"),
                )
            )

        candles.sort(key=lambda c: c.ts)
        return candles

    async def fetch_last_price(
        self,
        *,
        inst_id: str,
        session: aiohttp.ClientSession,
    ) -> float:
        url = f"{self._base_url}/api/v5/market/ticker"
        params = {"instId": inst_id}
        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            resp.raise_for_status()
            payload = await resp.json()
        if payload.get("code") not in ("0", 0, None):
            raise RuntimeError(f"OKX ticker error: {payload!r}")
        data = payload.get("data") or []
        if not data:
            raise RuntimeError(f"OKX ticker empty for {inst_id}")
        return float(data[0]["last"])


class CandleCollector:
    def __init__(self, client: OkxPublicClient) -> None:
        self._client = client

    async def iter_fetch_recent_then_history(
        self,
        *,
        inst_id: str,
        bar: str,
        limit: int,
        session: aiohttp.ClientSession,
    ) -> AsyncIterator[list[Candle]]:
        recent = await self._client.fetch_candles(
            inst_id=inst_id, bar=bar, limit=min(limit, 300), session=session, history=False
        )
        if not recent:
            return
        if len(recent) >= limit:
            yield recent[-limit:]
            return

        chunks_oldest_first: list[list[Candle]] = [recent]
        out = list(recent)
        while len(out) < limit:
            oldest_ms = int(out[0].ts.timestamp() * 1000)
            batch = await self._client.fetch_candles(
                inst_id=inst_id,
                bar=bar,
                limit=min(300, limit - len(out)),
                after=oldest_ms,
                session=session,
                history=True,
            )
            if not batch:
                break
            out = batch + out
            chunks_oldest_first.insert(0, batch)

        for chunk in chunks_oldest_first:
            yield chunk

    async def fetch_recent_then_history(
        self,
        *,
        inst_id: str,
        bar: str,
        limit: int,
        session: aiohttp.ClientSession,
    ) -> list[Candle]:
        merged: list[Candle] = []
        async for chunk in self.iter_fetch_recent_then_history(
            inst_id=inst_id, bar=bar, limit=limit, session=session
        ):
            merged.extend(chunk)
        return merged

