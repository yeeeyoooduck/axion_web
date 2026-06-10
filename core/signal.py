from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from enum import Enum

from core.indicators import ema, rsi


class SignalSide(str, Enum):
    long = "LONG"
    short = "SHORT"
    none = "NO_SIGNAL"


@dataclass(frozen=True)
class Signal:
    side: SignalSide
    price: float
    ts: dt.datetime
    ema_fast: float | None
    ema_slow: float | None
    rsi: float | None
    reason: str


def generate_signal(
    *,
    closes: list[float],
    ts: dt.datetime,
    price: float,
    ema_fast_period: int,
    ema_slow_period: int,
    rsi_period: int,
    rsi_long_min: float,
    rsi_short_max: float,
    min_ema_gap_pct: float = 0.0,
) -> Signal:
    ef = ema(closes, ema_fast_period)
    es = ema(closes, ema_slow_period)
    rv = rsi(closes, rsi_period)

    if ef is None or es is None or rv is None:
        return Signal(
            side=SignalSide.none,
            price=price,
            ts=ts,
            ema_fast=ef,
            ema_slow=es,
            rsi=rv,
            reason="Недостаточно данных для расчёта индикаторов",
        )

    if min_ema_gap_pct > 0 and price > 0:
        gap_pct = abs(ef - es) / price * 100.0
        if gap_pct < min_ema_gap_pct:
            return Signal(
                side=SignalSide.none,
                price=price,
                ts=ts,
                ema_fast=ef,
                ema_slow=es,
                rsi=rv,
                reason=(
                    f"Зазор EMA ({gap_pct:.3f}% цены) меньше минимума {min_ema_gap_pct}% — вход отменён"
                ),
            )

    if ef > es and rv >= rsi_long_min:
        return Signal(
            side=SignalSide.long,
            price=price,
            ts=ts,
            ema_fast=ef,
            ema_slow=es,
            rsi=rv,
            reason=f"EMA{ema_fast_period} выше EMA{ema_slow_period} и RSI>={rsi_long_min}",
        )

    if ef < es and rv <= rsi_short_max:
        return Signal(
            side=SignalSide.short,
            price=price,
            ts=ts,
            ema_fast=ef,
            ema_slow=es,
            rsi=rv,
            reason=f"EMA{ema_fast_period} ниже EMA{ema_slow_period} и RSI<={rsi_short_max}",
        )

    return Signal(
        side=SignalSide.none,
        price=price,
        ts=ts,
        ema_fast=ef,
        ema_slow=es,
        rsi=rv,
        reason="Условия LONG/SHORT не выполнены",
    )

