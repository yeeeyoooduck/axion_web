from __future__ import annotations

import datetime as dt

import os
import tempfile

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from server.models import Candle as DBCandle


def _norm_ts(t: dt.datetime) -> dt.datetime:
    if t.tzinfo is None:
        return t.replace(tzinfo=dt.UTC)
    return t.astimezone(dt.UTC)


async def fetch_candles_chronological(
    session: AsyncSession,
    *,
    inst_id: str,
    bar: str,
    limit: int,
) -> list[DBCandle]:
    cap = min(max(limit, 1), 100_000)
    q = (
        select(DBCandle)
        .where(DBCandle.inst_id == inst_id, DBCandle.bar == bar)
        .order_by(DBCandle.ts.desc())
        .limit(cap)
    )
    rows = list((await session.execute(q)).scalars().all())
    rows.reverse()
    return rows


async def fetch_closes_as_of(
    session: AsyncSession,
    *,
    inst_id: str,
    bar: str,
    limit: int,
    as_of_ts: dt.datetime,
) -> list[float]:
    candles = await fetch_candles_chronological(session, inst_id=inst_id, bar=bar, limit=limit)
    ao = _norm_ts(as_of_ts)
    return [c.close for c in candles if _norm_ts(c.ts) <= ao]


def closes_as_of(htf_rows: list[DBCandle], as_of_ts: dt.datetime) -> list[float]:
    ao = _norm_ts(as_of_ts)
    return [c.close for c in htf_rows if _norm_ts(c.ts) <= ao]


async def fetch_closes_for_training(
    session: AsyncSession,
    *,
    inst_id: str,
    bar: str,
    limit: int,
) -> list[float]:
    candles = await fetch_candles_chronological(session, inst_id=inst_id, bar=bar, limit=limit)
    return [c.close for c in candles]


def save_weights_atomic(path: str, weights_bytes: bytes) -> None:
    abs_path = os.path.abspath(path)
    directory = os.path.dirname(abs_path) or "."
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".weights_", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(weights_bytes)
        os.replace(tmp_path, abs_path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise
