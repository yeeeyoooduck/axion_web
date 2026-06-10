from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass

from app.config import Settings
from core.indicators import ema, rsi
from core.news_sentiment_signal import NewsSentimentAggregate
from core.signal import Signal, SignalSide, generate_signal
from core.signal_quality import apply_alignment_gate, apply_quality_gate
from core.user_reason import format_news_plain
from ml.lstm import predict_next_close


def load_weights_bytes(path: str) -> bytes | None:
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None
    except Exception:
        return None


def _htf_ema_periods(settings: Settings) -> tuple[int, int]:
    ef = settings.signal_htf_ema_fast if settings.signal_htf_ema_fast is not None else settings.ema_fast
    es = settings.signal_htf_ema_slow if settings.signal_htf_ema_slow is not None else settings.ema_slow
    return ef, es


def _apply_htf_trend_filter(settings: Settings, rules_sig: Signal, htf_closes: list[float] | None) -> Signal:
    if not settings.signal_htf_enabled:
        return rules_sig
    if not htf_closes:
        return rules_sig
    if rules_sig.side not in (SignalSide.long, SignalSide.short):
        return rules_sig

    htf_ef_p, htf_es_p = _htf_ema_periods(settings)
    need = max(htf_ef_p, htf_es_p) + 2
    if not htf_closes or len(htf_closes) < need:
        return Signal(
            side=SignalSide.none,
            price=rules_sig.price,
            ts=rules_sig.ts,
            ema_fast=rules_sig.ema_fast,
            ema_slow=rules_sig.ema_slow,
            rsi=rules_sig.rsi,
            reason=f"Фильтр старшего ТФ ({settings.signal_htf_bar}): недостаточно истории для EMA",
        )

    h_ef = ema(htf_closes, htf_ef_p)
    h_es = ema(htf_closes, htf_es_p)
    if h_ef is None or h_es is None:
        return Signal(
            side=SignalSide.none,
            price=rules_sig.price,
            ts=rules_sig.ts,
            ema_fast=rules_sig.ema_fast,
            ema_slow=rules_sig.ema_slow,
            rsi=rules_sig.rsi,
            reason=f"Фильтр старшего ТФ ({settings.signal_htf_bar}): не удалось посчитать EMA",
        )

    bar_lbl = settings.signal_htf_bar
    if rules_sig.side == SignalSide.long and not (h_ef > h_es):
        return Signal(
            side=SignalSide.none,
            price=rules_sig.price,
            ts=rules_sig.ts,
            ema_fast=rules_sig.ema_fast,
            ema_slow=rules_sig.ema_slow,
            rsi=rules_sig.rsi,
            reason=f"LONG отменён: на {bar_lbl} EMA{htf_ef_p}≤EMA{htf_es_p} (нет бычьего тренда)",
        )
    if rules_sig.side == SignalSide.short and not (h_ef < h_es):
        return Signal(
            side=SignalSide.none,
            price=rules_sig.price,
            ts=rules_sig.ts,
            ema_fast=rules_sig.ema_fast,
            ema_slow=rules_sig.ema_slow,
            rsi=rules_sig.rsi,
            reason=f"SHORT отменён: на {bar_lbl} EMA{htf_ef_p}≥EMA{htf_es_p} (нет медвежьего тренда)",
        )

    return rules_sig


@dataclass(frozen=True)
class HybridComputeResult:
    sig: Signal
    predicted_close: float | None
    confidence: float | None
    ml_dir: str | None
    ef: float | None
    es: float | None
    rv: float | None
    news_bias: str | None = None
    news_score: float | None = None
    news_n: int | None = None


def _apply_sentiment_priority(
    settings: Settings,
    rules_sig: Signal,
    news: NewsSentimentAggregate | None,
) -> Signal:
    if news is None or not settings.sentiment_filter_signals:
        return rules_sig

    w_pct = int(settings.sentiment_signal_weight * 100)
    block_thr = settings.sentiment_block_score_threshold
    strong_thr = settings.sentiment_strong_score_threshold

    base = rules_sig

    if (
        base.side == SignalSide.long
        and news.bias == "BEARISH"
        and abs(news.score) >= block_thr
        and news.n_articles >= settings.sentiment_min_articles
    ):
        return Signal(
            side=SignalSide.none,
            price=base.price,
            ts=base.ts,
            ema_fast=base.ema_fast,
            ema_slow=base.ema_slow,
            rsi=base.rsi,
            reason=(
                f"LONG отменён: медвежий сентимент новостей ({news.summary}), "
                f"приоритет ленты {w_pct}%"
            ),
        )

    if (
        base.side == SignalSide.short
        and news.bias == "BULLISH"
        and abs(news.score) >= block_thr
        and news.n_articles >= settings.sentiment_min_articles
    ):
        return Signal(
            side=SignalSide.none,
            price=base.price,
            ts=base.ts,
            ema_fast=base.ema_fast,
            ema_slow=base.ema_slow,
            rsi=base.rsi,
            reason=(
                f"SHORT отменён: бычий сентимент новостей ({news.summary}), "
                f"приоритет ленты {w_pct}%"
            ),
        )

    if not settings.sentiment_can_open_without_ta:
        if base.side in (SignalSide.long, SignalSide.short) and news.bias != "NEUTRAL":
            align = (base.side == SignalSide.long and news.bias == "BULLISH") or (
                base.side == SignalSide.short and news.bias == "BEARISH"
            )
            if align and abs(news.score) >= block_thr:
                return Signal(
                    side=base.side,
                    price=base.price,
                    ts=base.ts,
                    ema_fast=base.ema_fast,
                    ema_slow=base.ema_slow,
                    rsi=base.rsi,
                    reason=f"{base.reason} | Подтверждено новостями ({news.summary})",
                )
        return base

    if base.side in (SignalSide.long, SignalSide.short) and news.bias != "NEUTRAL":
        align = (base.side == SignalSide.long and news.bias == "BULLISH") or (
            base.side == SignalSide.short and news.bias == "BEARISH"
        )
        if align and abs(news.score) >= block_thr:
            return Signal(
                side=base.side,
                price=base.price,
                ts=base.ts,
                ema_fast=base.ema_fast,
                ema_slow=base.ema_slow,
                rsi=base.rsi,
                reason=f"{base.reason} | Подтверждено новостями ({news.summary})",
            )

    return base


def _lstm_aligns_with_news(
    settings: Settings,
    news: NewsSentimentAggregate | None,
    side: SignalSide,
    ml_dir: str | None,
) -> bool:
    if news is None or ml_dir is None:
        return False
    thr = settings.sentiment_lstm_override_score
    if side == SignalSide.long and news.bias == "BULLISH" and abs(news.score) >= thr:
        return ml_dir in ("UP", "FLAT")
    if side == SignalSide.short and news.bias == "BEARISH" and abs(news.score) >= thr:
        return ml_dir in ("DOWN", "FLAT")
    return False


def compute_hybrid_signal(
    settings: Settings,
    closes: list[float],
    *,
    last_ts: dt.datetime,
    last_close: float,
    htf_closes: list[float] | None = None,
    news: NewsSentimentAggregate | None = None,
    lstm_weights: bytes | None = None,
) -> HybridComputeResult:
    ef = ema(closes, settings.ema_fast)
    es = ema(closes, settings.ema_slow)
    rv = rsi(closes, settings.rsi_period)

    rsi_long_eff = settings.rsi_long_min + settings.signal_rsi_long_margin
    rsi_short_eff = settings.rsi_short_max - settings.signal_rsi_short_margin

    min_gap = settings.signal_min_ema_gap_pct
    if (
        news is not None
        and news.bias in ("BULLISH", "BEARISH")
        and abs(news.score) >= settings.sentiment_news_relax_gap_score
    ):
        min_gap = min(min_gap, settings.sentiment_news_min_ema_gap_pct)

    rules_sig = generate_signal(
        closes=closes,
        ts=last_ts,
        price=last_close,
        ema_fast_period=settings.ema_fast,
        ema_slow_period=settings.ema_slow,
        rsi_period=settings.rsi_period,
        rsi_long_min=rsi_long_eff,
        rsi_short_max=rsi_short_eff,
        min_ema_gap_pct=min_gap,
    )

    rules_sig = _apply_htf_trend_filter(settings, rules_sig, htf_closes)
    sig = _apply_sentiment_priority(settings, rules_sig, news)

    if (
        settings.signal_require_full_ema_stack
        and settings.signal_require_price_vs_slow_ema
        and sig.side in (SignalSide.long, SignalSide.short)
        and es is not None
        and ef is not None
    ):
        if sig.side == SignalSide.long and not (last_close >= ef >= es):
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason="LONG отменён: нужна структура цена ≥ EMA_fast ≥ EMA_slow",
            )
        elif sig.side == SignalSide.short and not (last_close <= ef <= es):
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason="SHORT отменён: нужна структура цена ≤ EMA_fast ≤ EMA_slow",
            )
    elif (
        settings.signal_require_price_vs_slow_ema
        and sig.side in (SignalSide.long, SignalSide.short)
        and es is not None
    ):
        if sig.side == SignalSide.long and last_close < es:
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason="LONG отменён: цена ниже медленной EMA (нет бычьей структуры)",
            )
        elif sig.side == SignalSide.short and last_close > es:
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason="SHORT отменён: цена выше медленной EMA (нет медвежьей структуры)",
            )

    if sig.side in (SignalSide.long, SignalSide.short) and rv is not None:
        if sig.side == SignalSide.long and rv > settings.signal_rsi_long_max:
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason=f"LONG отменён: RSI={rv:.1f} перекуплен (>{settings.signal_rsi_long_max})",
            )
        elif sig.side == SignalSide.short and rv < settings.signal_rsi_short_min:
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason=f"SHORT отменён: RSI={rv:.1f} перепродан (<{settings.signal_rsi_short_min})",
            )

    weights = lstm_weights if lstm_weights is not None else load_weights_bytes(settings.lstm_weights_path)
    predicted_close = None
    confidence = None
    ml_dir = None
    if weights is not None:
        try:
            predicted_close, confidence = predict_next_close(closes, weights)
            delta = (predicted_close - last_close) / max(last_close, 1e-9)
            thr = float(os.getenv("ML_DIR_THRESHOLD_PCT", "0.001"))
            ml_dir = "UP" if delta > thr else "DOWN" if delta < -thr else "FLAT"
        except Exception:
            predicted_close = None
            confidence = None
            ml_dir = None

    if (
        settings.ml_filter_signals
        and ml_dir is not None
        and sig.side in (SignalSide.long, SignalSide.short)
        and not _lstm_aligns_with_news(settings, news, sig.side, ml_dir)
    ):
        if sig.side == SignalSide.long and ml_dir == "DOWN":
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason=f"Фильтр: LSTM={ml_dir} против LONG",
            )
        elif sig.side == SignalSide.short and ml_dir == "UP":
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason=f"Фильтр: LSTM={ml_dir} против SHORT",
            )

    if (
        settings.ml_require_direction
        and sig.side in (SignalSide.long, SignalSide.short)
        and not _lstm_aligns_with_news(settings, news, sig.side, ml_dir)
    ):
        conf = confidence if confidence is not None else 0.0
        low_conf = conf < settings.ml_min_confidence
        flat_ok = (
            not settings.ml_strict_direction_only
            and ml_dir == "FLAT"
            and conf >= settings.ml_allow_flat_min_confidence
            and not low_conf
        )

        if sig.side == SignalSide.long:
            dir_ok = ml_dir == "UP" or flat_ok
            if not dir_ok or (ml_dir == "UP" and low_conf):
                sig = Signal(
                    side=SignalSide.none,
                    price=sig.price,
                    ts=sig.ts,
                    ema_fast=sig.ema_fast,
                    ema_slow=sig.ema_slow,
                    rsi=sig.rsi,
                    reason=(
                        f"Фильтр ML: LONG нужен UP (или FLAT при conf≥{settings.ml_allow_flat_min_confidence:.2f}), "
                        f"сейчас {ml_dir or 'нет'} conf={conf:.2f}"
                    ),
                )
        elif sig.side == SignalSide.short:
            dir_ok = ml_dir == "DOWN" or flat_ok
            if not dir_ok or (ml_dir == "DOWN" and low_conf):
                sig = Signal(
                    side=SignalSide.none,
                    price=sig.price,
                    ts=sig.ts,
                    ema_fast=sig.ema_fast,
                    ema_slow=sig.ema_slow,
                    rsi=sig.rsi,
                    reason=(
                        f"Фильтр ML: SHORT нужен DOWN (или FLAT при conf≥{settings.ml_allow_flat_min_confidence:.2f}), "
                        f"сейчас {ml_dir or 'нет'} conf={conf:.2f}"
                    ),
                )

    ml_pred_delta_pct = None
    if predicted_close is not None and last_close > 0:
        ml_pred_delta_pct = (predicted_close - last_close) / last_close

    if (
        settings.signal_require_ml_pred_sign
        and sig.side in (SignalSide.long, SignalSide.short)
        and ml_pred_delta_pct is not None
    ):
        if sig.side == SignalSide.long and ml_pred_delta_pct <= 0:
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason="LONG отменён: LSTM прогнозирует не рост на следующей свече",
            )
        elif sig.side == SignalSide.short and ml_pred_delta_pct >= 0:
            sig = Signal(
                side=SignalSide.none,
                price=sig.price,
                ts=sig.ts,
                ema_fast=sig.ema_fast,
                ema_slow=sig.ema_slow,
                rsi=sig.rsi,
                reason="SHORT отменён: LSTM прогнозирует не падение на следующей свече",
            )

    sig = apply_alignment_gate(
        settings,
        sig,
        news=news,
        ml_dir=ml_dir,
        ef=ef,
        es=es,
    )

    sig = apply_quality_gate(
        settings,
        sig,
        news=news,
        ml_dir=ml_dir,
        ef=ef,
        es=es,
        rv=rv,
        ml_pred_delta_pct=ml_pred_delta_pct,
    )

    return HybridComputeResult(
        sig=sig,
        predicted_close=predicted_close,
        confidence=confidence,
        ml_dir=ml_dir,
        ef=ef,
        es=es,
        rv=rv,
        news_bias=news.bias if news else None,
        news_score=news.score if news else None,
        news_n=news.n_articles if news else None,
    )


def format_hybrid_reason(settings: Settings, res: HybridComputeResult) -> str:
    sig = res.sig
    ef, es, rv = res.ef, res.es, res.rv
    pc, md, cf = res.predicted_close, res.ml_dir, res.confidence
    return (
        f"{sig.reason}"
        + (
            f" | EMA{settings.ema_fast}={ef:.4f} EMA{settings.ema_slow}={es:.4f} RSI{settings.rsi_period}={rv:.2f}"
            if (ef is not None and es is not None and rv is not None)
            else ""
        )
        + (
            f" | ML_pred={pc:.2f} ML_dir={md} conf={cf:.2f}"
            if (pc is not None and md is not None and cf is not None)
            else ""
        )
        + (
            f" | {format_news_plain(res.news_bias, res.news_score, res.news_n)}"
            if res.news_bias is not None and res.news_score is not None and res.news_n is not None
            else ""
        )
    )
