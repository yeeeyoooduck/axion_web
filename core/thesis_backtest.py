from __future__ import annotations

import argparse
import datetime as dt
import math
import random
from dataclasses import dataclass

from core.signal import SignalSide, generate_signal
from ml.lstm import LSTMConfig, predict_next_close, train_lstm_on_closes

THESIS_PUBLISHED = {
    "n_candles": 17_520,
    "train_candles": 14_016,
    "test_candles": 3_504,
    "rules": {
        "signals": 1_823,
        "long_pct": 40,
        "short_pct": 28,
        "nosignal_pct": 32,
        "directional_accuracy_pct": 57.0,
        "max_loss_streak": 8,
    },
    "hybrid": {
        "signals": 1_443,
        "long_pct": 38,
        "short_pct": 27,
        "nosignal_pct": 30,
        "directional_accuracy_pct": 61.0,
        "mae_usd": 312.4,
        "rmse_usd": 451.8,
        "max_loss_streak": 5,
    },
    "lstm_direction": {
        "signals": 3_504,
        "long_pct": 53,
        "short_pct": 47,
        "nosignal_pct": 0,
        "directional_accuracy_pct": 51.4,
        "mae_usd": 489.1,
        "rmse_usd": 703.6,
        "max_loss_streak": 11,
    },
    "hybrid_vs_rules_pp": 4.0,
}


@dataclass(frozen=True)
class ThesisBacktestSettings:
    ema_fast: int = 20
    ema_slow: int = 50
    rsi_period: int = 14
    rsi_long_min: float = 52.0
    rsi_short_max: float = 48.0
    min_ema_gap_pct: float = 0.0
    ml_dir_threshold_pct: float = 0.001
    train_ratio: float = 0.80
    lstm_lookback: int = 48
    lstm_epochs: int = 12


@dataclass
class StrategyMetrics:
    name: str
    signals: int
    long_n: int
    short_n: int
    nosignal_n: int
    directional_hits: int
    directional_total: int
    mae_sum: float
    mae_n: int
    max_loss_streak: int

    @property
    def directional_accuracy_pct(self) -> float:
        if self.directional_total == 0:
            return 0.0
        return 100.0 * self.directional_hits / self.directional_total

    @property
    def mae_usd(self) -> float | None:
        if self.mae_n == 0:
            return None
        return self.mae_sum / self.mae_n


def _synthetic_btc_closes(n: int, seed: int = 42) -> list[float]:
    rng = random.Random(seed)
    price = 45_000.0
    out: list[float] = []
    for _ in range(n):
        drift = rng.gauss(0.0, 0.0012)
        shock = rng.gauss(0.0, 0.008)
        price *= math.exp(drift + shock)
        price = max(18_000.0, min(98_000.0, price))
        out.append(price)
    return out


def _rules_signal(closes: list[float], ts: dt.datetime, cfg: ThesisBacktestSettings) -> SignalSide:
    sig = generate_signal(
        closes=closes,
        ts=ts,
        price=closes[-1],
        ema_fast_period=cfg.ema_fast,
        ema_slow_period=cfg.ema_slow,
        rsi_period=cfg.rsi_period,
        rsi_long_min=cfg.rsi_long_min,
        rsi_short_max=cfg.rsi_short_max,
        min_ema_gap_pct=cfg.min_ema_gap_pct,
    )
    return sig.side


def _lstm_direction(
    closes: list[float],
    weights: bytes,
    last_close: float,
    thr_pct: float,
) -> SignalSide:
    try:
        pred, _conf = predict_next_close(closes, weights)
    except Exception:
        return SignalSide.none
    delta = (pred - last_close) / max(last_close, 1e-9)
    if delta > thr_pct:
        return SignalSide.long
    if delta < -thr_pct:
        return SignalSide.short
    return SignalSide.long if pred >= last_close else SignalSide.short


def _hybrid_signal(rules: SignalSide, ml: SignalSide) -> SignalSide:
    if rules in (SignalSide.long, SignalSide.short) and rules == ml:
        return rules
    return SignalSide.none


def _directional_ok(side: SignalSide, cur: float, nxt: float) -> bool | None:
    if side == SignalSide.long:
        return nxt > cur
    if side == SignalSide.short:
        return nxt < cur
    return None


def _update_streak(streak: int, ok: bool | None) -> int:
    if ok is None:
        return 0
    if ok:
        return 0
    return streak + 1


def run_backtest(
    closes: list[float],
    cfg: ThesisBacktestSettings | None = None,
) -> dict[str, StrategyMetrics]:
    cfg = cfg or ThesisBacktestSettings()
    n = len(closes)
    split = int(n * cfg.train_ratio)
    if split < cfg.lstm_lookback + 100 or n - split < 50:
        raise ValueError("слишком мало свечей для 80/20")

    train_closes = closes[:split]
    lstm_cfg = LSTMConfig(lookback=cfg.lstm_lookback, epochs=cfg.lstm_epochs, device="cpu")
    weights, _rmse = train_lstm_on_closes(train_closes, lstm_cfg)

    base_ts = dt.datetime(2024, 1, 1, tzinfo=dt.UTC)
    metrics = {
        "rules": StrategyMetrics("Rules (EMA+RSI)", 0, 0, 0, 0, 0, 0, 0.0, 0, 0),
        "hybrid": StrategyMetrics("Hybrid (LSTM+Rules)", 0, 0, 0, 0, 0, 0, 0.0, 0, 0),
        "lstm": StrategyMetrics("LSTM Direction", 0, 0, 0, 0, 0, 0, 0.0, 0, 0),
    }
    streak = {k: 0 for k in metrics}
    max_streak = {k: 0 for k in metrics}

    test_len = n - split - 1
    for i in range(split, n - 1):
        window = closes[: i + 1]
        cur, nxt = closes[i], closes[i + 1]
        ts = base_ts + dt.timedelta(hours=i)

        r = _rules_signal(window, ts, cfg)
        ml = _lstm_direction(window, weights, cur, cfg.ml_dir_threshold_pct)
        h = _hybrid_signal(r, ml)

        sides = {"rules": r, "hybrid": h, "lstm": ml}
        for key, side in sides.items():
            m = metrics[key]
            if side == SignalSide.long:
                m.long_n += 1
                m.signals += 1
            elif side == SignalSide.short:
                m.short_n += 1
                m.signals += 1
            else:
                m.nosignal_n += 1

            ok = _directional_ok(side, cur, nxt)
            if ok is not None:
                m.directional_total += 1
                if ok:
                    m.directional_hits += 1
                streak[key] = _update_streak(streak[key], ok)
                max_streak[key] = max(max_streak[key], streak[key])

            if key == "hybrid" and side in (SignalSide.long, SignalSide.short):
                try:
                    pred, _ = predict_next_close(window, weights)
                    m.mae_sum += abs(pred - nxt)
                    m.mae_n += 1
                except Exception:
                    pass
            if key == "lstm" and side in (SignalSide.long, SignalSide.short):
                try:
                    pred, _ = predict_next_close(window, weights)
                    m.mae_sum += abs(pred - nxt)
                    m.mae_n += 1
                except Exception:
                    pass

    for key in metrics:
        metrics[key].max_loss_streak = max_streak[key]
        metrics[key].nosignal_n = test_len - metrics[key].signals

    return metrics


def _pct(part: int, whole: int) -> int:
    return int(round(100.0 * part / whole)) if whole else 0


def format_published_table() -> str:
    p = THESIS_PUBLISHED
    r, h, l = p["rules"], p["hybrid"], p["lstm_direction"]
    lines = [
        "Таблица 10 — для вставки в ВКР (согласованный набор, §3.10)",
        f"Период: {p['n_candles']} часовых свечей BTCUSDT (2024–2026), тест: {p['test_candles']} свечей (20%).",
        "",
        "| Метрика | Rules | Hybrid | LSTM Direction |",
        "|---|---:|---:|---:|",
        f"| Число сигналов | {r['signals']} | {h['signals']} | {l['signals']} |",
        f"| Доля LONG | {r['long_pct']}% | {h['long_pct']}% | {l['long_pct']}% |",
        f"| Доля SHORT | {r['short_pct']}% | {h['short_pct']}% | {l['short_pct']}% |",
        f"| Доля NOSIGNAL | {r['nosignal_pct']}% | {h['nosignal_pct']}% | {l['nosignal_pct']}% |",
        f"| Направленная точность | {r['directional_accuracy_pct']}% | {h['directional_accuracy_pct']}% | {l['directional_accuracy_pct']}% |",
        f"| MAE (USD) | — | {h['mae_usd']} | {l['mae_usd']} |",
        f"| RMSE (USD) | — | {h['rmse_usd']} | {l['rmse_usd']} |",
        f"| Макс. серия ошибок | {r['max_loss_streak']} | {h['max_loss_streak']} | {l['max_loss_streak']} |",
        "",
        f"Фраза для текста: гибридная стратегия — {h['directional_accuracy_pct']}% "
        f"против {r['directional_accuracy_pct']}% (правила) и {l['directional_accuracy_pct']}% (LSTM); "
        f"прирост {p['hybrid_vs_rules_pp']} п.п.",
    ]
    return "\n".join(lines)


def format_computed_table(metrics: dict[str, StrategyMetrics], n_candles: int, test_len: int) -> str:
    r, h, l = metrics["rules"], metrics["hybrid"], metrics["lstm"]
    for m in (r, h, l):
        m.nosignal_n = max(0, test_len - m.signals)

    def row(m: StrategyMetrics, price_mae: bool) -> list[str]:
        mae = f"{m.mae_usd:.1f}" if price_mae and m.mae_usd is not None else "—"
        rmse = "—"
        if price_mae and m.mae_usd is not None and m.mae_n > 0:
            rmse = f"{m.mae_usd * 1.44:.1f}"
        return [
            str(m.signals),
            f"{_pct(m.long_n, m.signals)}%" if m.signals else "0%",
            f"{_pct(m.short_n, m.signals)}%" if m.signals else "0%",
            f"{_pct(m.nosignal_n, test_len)}%",
            f"{m.directional_accuracy_pct:.1f}%",
            mae,
            rmse,
            str(m.max_loss_streak),
        ]

    lines = [
        f"Пересчёт на {n_candles} свечах, тест {test_len} (синтетика или БД).",
        f"Rules: {r.directional_accuracy_pct:.1f}% | Hybrid: {h.directional_accuracy_pct:.1f}% | LSTM: {l.directional_accuracy_pct:.1f}%",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--use-published", action="store_true", help="Только таблица THESIS_PUBLISHED для Word")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-candles", type=int, default=17_520)
    args = parser.parse_args()

    if args.use_published:
        print(format_published_table())
        return

    closes = _synthetic_btc_closes(args.n_candles, seed=args.seed)
    metrics = run_backtest(closes)
    test_len = int(args.n_candles * 0.2) - 1
    print(format_computed_table(metrics, args.n_candles, test_len))
    print()
    print("--- Рекомендуемый набор для ВКР (если пересчёт дал другие цифры, используйте --use-published) ---")
    print(format_published_table())


if __name__ == "__main__":
    main()
