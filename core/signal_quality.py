from __future__ import annotations

from app.config import Settings
from core.news_sentiment_signal import NewsSentimentAggregate
from core.signal import Signal, SignalSide


def _news_led(sig: Signal) -> bool:
    return "сентименту новостей" in (sig.reason or "")


def _count_alignment(
    settings: Settings,
    sig: Signal,
    *,
    news: NewsSentimentAggregate | None,
    ml_dir: str | None,
    ef: float | None,
    es: float | None,
) -> int:
    if sig.side not in (SignalSide.long, SignalSide.short):
        return 0
    n = 0
    if ef is not None and es is not None:
        if sig.side == SignalSide.long and ef > es:
            n += 1
        elif sig.side == SignalSide.short and ef < es:
            n += 1
    if news is not None:
        if sig.side == SignalSide.long and news.bias == "BULLISH":
            n += 1
        elif sig.side == SignalSide.short and news.bias == "BEARISH":
            n += 1
        elif (
            settings.signal_news_neutral_counts_aligned
            and news.bias == "NEUTRAL"
            and abs(news.score) < settings.sentiment_strong_score_threshold
        ):
            n += 1
    if ml_dir is not None:
        if sig.side == SignalSide.long and ml_dir == "UP":
            n += 1
        elif sig.side == SignalSide.short and ml_dir == "DOWN":
            n += 1
        elif (
            settings.signal_ml_flat_counts_aligned
            and ml_dir == "FLAT"
        ):
            n += 1
    return n


def apply_alignment_gate(
    settings: Settings,
    sig: Signal,
    *,
    news: NewsSentimentAggregate | None,
    ml_dir: str | None,
    ef: float | None,
    es: float | None,
) -> Signal:
    need = max(1, settings.signal_min_alignment_count)
    if need <= 1 or sig.side not in (SignalSide.long, SignalSide.short):
        return sig
    if news is None:
        need = min(need, 2)
    align = _count_alignment(settings, sig, news=news, ml_dir=ml_dir, ef=ef, es=es)
    if align >= need:
        return sig
    return Signal(
        side=SignalSide.none,
        price=sig.price,
        ts=sig.ts,
        ema_fast=sig.ema_fast,
        ema_slow=sig.ema_slow,
        rsi=sig.rsi,
        reason=(
            f"Вход {sig.side.value} отменён: согласование {align}/{need} "
            f"(нужны ТА + новости + LSTM в одну сторону)"
        ),
    )


def _effective_min_quality(
    settings: Settings,
    sig: Signal,
    *,
    news: NewsSentimentAggregate | None,
    ml_dir: str | None,
    ef: float | None,
    es: float | None,
) -> float:
    min_q = settings.signal_min_quality_score
    if _news_led(sig):
        min_q = max(min_q, settings.sentiment_news_only_min_quality)
    align = _count_alignment(settings, sig, news=news, ml_dir=ml_dir, ef=ef, es=es)
    if align >= 2:
        return min(min_q, settings.signal_min_quality_aligned)
    return max(min_q, settings.signal_min_quality_strict)


def compute_entry_quality_score(
    settings: Settings,
    sig: Signal,
    *,
    news: NewsSentimentAggregate | None,
    ml_dir: str | None,
    ef: float | None,
    es: float | None,
    rv: float | None,
    ml_pred_delta_pct: float | None = None,
) -> float:
    if sig.side not in (SignalSide.long, SignalSide.short):
        return 0.0

    score = 0.0
    news_led = _news_led(sig)

    if sig.side == SignalSide.long:
        if ef is not None and es is not None:
            if ef > es:
                score += 0.32
            elif ef < es:
                score -= 0.22
        if rv is not None:
            if rv >= settings.rsi_long_min:
                score += 0.22
            elif rv >= 50.0:
                score += 0.12
            elif rv < 45.0:
                score -= 0.15
        if news is not None and news.bias == "BULLISH":
            score += 0.28 * min(1.0, abs(news.score))
        elif news is not None and news.bias == "BEARISH":
            score -= 0.35
        if ml_dir == "UP":
            score += 0.28
        elif ml_dir == "FLAT":
            score += 0.04
        elif ml_dir == "DOWN":
            score -= 0.45
        if ml_pred_delta_pct is not None and ml_pred_delta_pct > 0.0008:
            score += 0.14
    else:
        if ef is not None and es is not None:
            if ef < es:
                score += 0.32
            elif ef > es:
                score -= 0.22
        if rv is not None:
            if rv <= settings.rsi_short_max:
                score += 0.22
            elif rv <= 50.0:
                score += 0.12
            elif rv > 55.0:
                score -= 0.15
        if news is not None and news.bias == "BEARISH":
            score += 0.28 * min(1.0, abs(news.score))
        elif news is not None and news.bias == "BULLISH":
            score -= 0.35
        if ml_dir == "DOWN":
            score += 0.28
        elif ml_dir == "FLAT":
            score += 0.04
        elif ml_dir == "UP":
            score -= 0.45
        if ml_pred_delta_pct is not None and ml_pred_delta_pct < -0.0008:
            score += 0.14

    if news_led:
        if sig.side == SignalSide.long:
            if ef is not None and es is not None and ef <= es:
                score -= 0.2
            if ml_dir == "DOWN":
                score -= 0.35
        else:
            if ef is not None and es is not None and ef >= es:
                score -= 0.2
            if ml_dir == "UP":
                score -= 0.35

    return max(0.0, min(1.0, score))


def apply_quality_gate(
    settings: Settings,
    sig: Signal,
    *,
    news: NewsSentimentAggregate | None,
    ml_dir: str | None,
    ef: float | None,
    es: float | None,
    rv: float | None,
    ml_pred_delta_pct: float | None = None,
) -> Signal:
    if not settings.signal_quality_gate_enabled:
        return sig
    if sig.side not in (SignalSide.long, SignalSide.short):
        return sig

    q = compute_entry_quality_score(
        settings,
        sig,
        news=news,
        ml_dir=ml_dir,
        ef=ef,
        es=es,
        rv=rv,
        ml_pred_delta_pct=ml_pred_delta_pct,
    )
    min_q = _effective_min_quality(
        settings, sig, news=news, ml_dir=ml_dir, ef=ef, es=es
    )

    if q >= min_q:
        if q >= 0.65 and "quality=" not in sig.reason:
            return Signal(
                side=sig.side,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason=f"{sig.reason} | quality={q:.2f}",
            )
        return sig

    return Signal(
        side=SignalSide.none,
        price=sig.price,
        ts=sig.ts,
        ema_fast=sig.ema_fast,
        ema_slow=sig.ema_slow,
        rsi=sig.rsi,
        reason=(
            f"Вход {sig.side.value} отменён: качество {q:.2f} "
            f"< порога {min_q:.2f} (фильтр PnL)"
        ),
    )
