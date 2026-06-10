from __future__ import annotations

from collections.abc import Sequence


def ema(values: Sequence[float], period: int) -> float | None:
    if period <= 0:
        raise ValueError("period must be > 0")
    if len(values) < period:
        return None

    k = 2 / (period + 1)
    e = sum(values[:period]) / period
    for v in values[period:]:
        e = (v - e) * k + e
    return e


def rsi(closes: Sequence[float], period: int) -> float | None:
    if period <= 0:
        raise ValueError("period must be > 0")
    if len(closes) < period + 1:
        return None

    gains = 0.0
    losses = 0.0
    for i in range(1, period + 1):
        diff = closes[i] - closes[i - 1]
        if diff >= 0:
            gains += diff
        else:
            losses -= diff

    avg_gain = gains / period
    avg_loss = losses / period

    for i in range(period + 1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gain = diff if diff > 0 else 0.0
        loss = (-diff) if diff < 0 else 0.0
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period

    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def ema_series(values: Sequence[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError("period must be > 0")
    if not values:
        return []

    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out

    k = 2 / (period + 1)
    e = sum(values[:period]) / period
    out[period - 1] = e
    for i in range(period, len(values)):
        e = (values[i] - e) * k + e
        out[i] = e
    return out


def rsi_series(closes: Sequence[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError("period must be > 0")
    out: list[float | None] = [None] * len(closes)
    if len(closes) < period + 1:
        return out

    gains = 0.0
    losses = 0.0
    for i in range(1, period + 1):
        diff = closes[i] - closes[i - 1]
        if diff >= 0:
            gains += diff
        else:
            losses -= diff

    avg_gain = gains / period
    avg_loss = losses / period

    def _rsi(ag: float, al: float) -> float:
        if al == 0:
            return 100.0
        rs = ag / al
        return 100.0 - (100.0 / (1.0 + rs))

    out[period] = _rsi(avg_gain, avg_loss)

    for i in range(period + 1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gain = diff if diff > 0 else 0.0
        loss = (-diff) if diff < 0 else 0.0
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        out[i] = _rsi(avg_gain, avg_loss)

    return out


def macd_series(
    closes: Sequence[float],
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    if fast_period <= 0 or slow_period <= 0 or signal_period <= 0:
        raise ValueError("periods must be > 0")
    if fast_period >= slow_period:
        raise ValueError("fast_period must be < slow_period")

    ema_fast = ema_series(closes, fast_period)
    ema_slow = ema_series(closes, slow_period)

    macd_line: list[float | None] = [None] * len(closes)
    for i in range(len(closes)):
        ef = ema_fast[i]
        es = ema_slow[i]
        if ef is not None and es is not None:
            macd_line[i] = ef - es

    signal: list[float | None] = [None] * len(closes)
    hist: list[float | None] = [None] * len(closes)

    idx_map: list[int] = []
    compact: list[float] = []
    for i, v in enumerate(macd_line):
        if v is not None:
            idx_map.append(i)
            compact.append(v)

    compact_signal = ema_series(compact, signal_period)
    for j, i in enumerate(idx_map):
        sv = compact_signal[j]
        signal[i] = sv
        ml = macd_line[i]
        if sv is not None and ml is not None:
            hist[i] = ml - sv

    return macd_line, signal, hist

