from __future__ import annotations

import bisect
import datetime as dt
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from server.models import Candle, Prediction


def _norm_utc(t: dt.datetime) -> dt.datetime:
    if t.tzinfo is None:
        return t.replace(tzinfo=dt.UTC)
    return t.astimezone(dt.UTC)


def _is_settled_trade(row: dict) -> bool:
    return (
        row.get("outcome_status") == "settled"
        and row.get("profit_pct") is not None
        and row.get("side") in ("LONG", "SHORT")
    )


def _compound_mult(rows: list[dict]) -> float:
    c = 1.0
    for r in rows:
        c *= 1.0 + float(r["profit_pct"]) / 100.0
    return c


def summarize_pnl_rows(rows: list[dict]) -> dict[str, float | int]:
    settled = [r for r in rows if _is_settled_trade(r)]
    if not settled:
        return {
            "closed_trades": 0,
            "wins": 0,
            "sum_pct": 0.0,
            "compound_pct": 0.0,
        }
    sum_pct = sum(float(r["profit_pct"]) for r in settled)
    compound_pct = (_compound_mult(settled) - 1.0) * 100.0
    wins = sum(1 for r in settled if float(r["profit_pct"]) > 0)
    return {
        "closed_trades": len(settled),
        "wins": wins,
        "sum_pct": round(sum_pct, 2),
        "compound_pct": round(compound_pct, 2),
    }


def bar_to_timedelta(bar: str) -> timedelta:
    b = bar.strip().lower().replace("utc", "").strip()
    try:
        if b.endswith("m"):
            return timedelta(minutes=int(b[:-1]))
        if b.endswith("h"):
            return timedelta(hours=int(b[:-1]))
        if b.endswith("d"):
            return timedelta(days=int(b[:-1]))
        if b.endswith("w"):
            return timedelta(weeks=int(b[:-1]))
    except ValueError:
        pass
    return timedelta(hours=1)


def _evaluates_at(pred_ts: dt.datetime, horizon_minutes: int) -> dt.datetime:
    if pred_ts.tzinfo is None:
        pred_ts = pred_ts.replace(tzinfo=dt.UTC)
    return pred_ts + timedelta(minutes=max(0, horizon_minutes))


def evaluates_at_iso(pred: Prediction) -> str:
    return _evaluates_at(pred.ts, pred.horizon_minutes).isoformat()


def dedupe_live_predictions_per_candle(rows: list[Prediction], *, limit: int | None) -> list[Prediction]:
    seen_live: set[tuple[str, str, dt.datetime]] = set()
    out: list[Prediction] = []
    for r in rows:
        if r.model_name in ("hybrid", "rules"):
            k = (r.inst_id, r.bar, _norm_utc(r.ts))
            if k in seen_live:
                continue
            seen_live.add(k)
        out.append(r)
        if limit is not None and len(out) >= limit:
            break
    return out


def _attach_predicted_vs_actual_pct(row: dict) -> None:
    pc = row.get("predicted_close")
    ec = row.get("exit_close")
    if pc is None or ec is None:
        return
    try:
        pc_f = float(pc)
        ec_f = float(ec)
    except (TypeError, ValueError):
        return
    if ec_f <= 0:
        return
    row["ml_abs_err_pct"] = abs(pc_f - ec_f) / ec_f * 100.0


async def aggregate_pnl_live_predictions(
    session: AsyncSession,
    *,
    inst_id: str,
    bar: str,
    warmup_skip: int,
    settings: Settings | None = None,
) -> dict[str, float | int]:
    warmup_skip = max(0, warmup_skip)
    q = (
        select(Prediction)
        .where(
            Prediction.inst_id == inst_id,
            Prediction.bar == bar,
            Prediction.model_name.in_(("hybrid", "rules")),
        )
        .order_by(Prediction.ts.desc(), Prediction.created_at.desc())
    )
    rows = list((await session.execute(q)).scalars().all())
    deduped = dedupe_live_predictions_per_candle(rows, limit=None)
    chrono = list(reversed(deduped))
    trimmed_pred = chrono[warmup_skip:] if warmup_skip else chrono

    empty = {
        "warmup_skip": warmup_skip,
        "closed_trades": 0,
        "wins": 0,
        "sum_pct": 0.0,
        "compound_pct": 0.0,
    }
    if not trimmed_pred:
        return empty

    cfg = settings or get_settings()
    enriched = await load_prediction_history_rows(
        session, inst_id=inst_id, bar=bar, predictions=trimmed_pred, settings=cfg
    )
    if not enriched:
        return {**empty, "warmup_skip": warmup_skip}

    stats = summarize_pnl_rows(enriched)

    out = {
        "warmup_skip": warmup_skip,
        "closed_trades": int(stats["closed_trades"]),
        "wins": int(stats["wins"]),
        "sum_pct": float(stats["sum_pct"]),
        "compound_pct": float(stats["compound_pct"]),
    }
    if stats["closed_trades"] > 0:
        out["calculator_total_return_pct"] = float(stats["compound_pct"])
        first_ts = dt.datetime.fromisoformat(str(enriched[0]["ts"]))
        last_ts = dt.datetime.fromisoformat(str(enriched[-1]["ts"]))
        span_days = max(1.0, (last_ts - first_ts).total_seconds() / 86400.0)
        out["history_months_estimate"] = round(max(1.0, span_days / 30.437), 1)
    return out


async def load_prediction_history_rows(
    session: AsyncSession,
    *,
    inst_id: str,
    bar: str,
    predictions: list[Prediction],
    settings: Settings | None = None,
) -> list[dict]:
    if not predictions:
        return []

    bar_td = bar_to_timedelta(bar)
    min_ts = min(p.ts for p in predictions)
    latest_sig = max(p.ts for p in predictions)
    max_horizon_m = max(p.horizon_minutes for p in predictions)
    upper = latest_sig + timedelta(minutes=max_horizon_m) + 3 * bar_td

    q = (
        select(Candle)
        .where(
            Candle.inst_id == inst_id,
            Candle.bar == bar,
            Candle.ts >= min_ts,
            Candle.ts <= upper,
        )
        .order_by(Candle.ts.asc())
    )
    candle_rows = list((await session.execute(q)).scalars().all())
    ts_list = [_norm_utc(c.ts) for c in candle_rows]
    closes = [c.close for c in candle_rows]

    out: list[dict] = []
    for p in predictions:
        ev = _evaluates_at(p.ts, p.horizon_minutes)
        pts = _norm_utc(p.ts)
        base = {
            "id": p.id,
            "inst_id": p.inst_id,
            "bar": p.bar,
            "ts": p.ts.isoformat(),
            "side": p.side,
            "reason": p.reason,
            "predicted_close": p.predicted_close,
            "confidence": p.confidence,
            "model_name": p.model_name,
            "window_len": p.window_len,
            "created_at": p.created_at.isoformat(),
            "horizon_minutes": p.horizon_minutes,
            "evaluates_at": ev.isoformat(),
            "entry_close": None,
            "exit_bar_ts": None,
            "exit_close": None,
            "profit_pct": None,
            "ml_abs_err_pct": p.ml_abs_err_pct,
            "directional_ok": p.directional_ok,
            "outcome_status": "no_trade",
        }

        if p.verification_close is not None and p.verification_ts is not None:
            idx = bisect.bisect_left(ts_list, pts)
            if idx >= len(ts_list) or ts_list[idx] != pts:
                base["outcome_status"] = "missing_entry"
                _attach_predicted_vs_actual_pct(base)
                out.append(base)
                continue
            entry = closes[idx]
            base["entry_close"] = entry
            exit_c = p.verification_close
            exit_ts_n = _norm_utc(p.verification_ts)
            base["exit_bar_ts"] = exit_ts_n.isoformat()
            base["exit_close"] = exit_c
            base["outcome_status"] = "settled" if p.side in ("LONG", "SHORT") else "no_trade"

            if p.side == "LONG" and entry > 0:
                base["profit_pct"] = (exit_c - entry) / entry * 100.0
            elif p.side == "SHORT" and entry > 0:
                base["profit_pct"] = (entry - exit_c) / entry * 100.0

            _attach_predicted_vs_actual_pct(base)
            out.append(base)
            continue

        if p.side not in ("LONG", "SHORT"):
            _attach_predicted_vs_actual_pct(base)
            out.append(base)
            continue

        idx = bisect.bisect_left(ts_list, pts)
        if idx >= len(ts_list) or ts_list[idx] != pts:
            base["outcome_status"] = "missing_entry"
            _attach_predicted_vs_actual_pct(base)
            out.append(base)
            continue

        entry = closes[idx]
        base["entry_close"] = entry

        if idx + 1 >= len(ts_list):
            base["outcome_status"] = "pending"
            _attach_predicted_vs_actual_pct(base)
            out.append(base)
            continue

        exit_c = closes[idx + 1]
        exit_ts = ts_list[idx + 1]
        base["exit_bar_ts"] = exit_ts.isoformat()
        base["exit_close"] = exit_c
        base["outcome_status"] = "settled"

        if entry <= 0:
            base["profit_pct"] = None
        elif p.side == "LONG":
            base["profit_pct"] = (exit_c - entry) / entry * 100.0
        else:
            base["profit_pct"] = (entry - exit_c) / entry * 100.0

        _attach_predicted_vs_actual_pct(base)
        out.append(base)

    return out
