from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    okx_base_url: str = "https://www.okx.com"
    okx_inst_id: str = "BTC-USDT"
    okx_bar: str = "1H"
    okx_limit: int = 5000
    okx_collect_predict_every: int = 24

    walk_forward_increment: int = 10
    walk_forward_train_enabled: bool = True
    walk_forward_train_lstm: bool = True
    walk_forward_train_sentiment: bool = True
    walk_forward_lstm_epochs: int = 6
    walk_forward_lstm_min_window: int = 150
    walk_forward_lstm_retrain_every_steps: int = 2
    walk_forward_sentiment_epochs: int = 8
    walk_forward_sentiment_retrain_every_steps: int = 5
    walk_forward_max_steps: int | None = None
    walk_forward_save_final_weights: bool = True

    lstm_weights_path: str = "ml/weights.pt"

    cryptopanic_api_key: str | None = None
    news_rss_url: str = "https://cointelegraph.com/rss/tag/bitcoin"
    news_fetch_limit: int = 30
    news_translate_enabled: bool = True
    news_reclassify_on_sync: bool = True
    news_sync_enabled: bool = True
    news_sync_interval_seconds: int = 900
    sentiment_weights_path: str = "ml/sentiment_weights.pt"
    sentiment_train_enabled: bool = True
    sentiment_train_interval_seconds: int = 86400
    sentiment_horizon_minutes: int = 60
    sentiment_label_threshold_pct: float = 0.35
    sentiment_min_labeled_for_train: int = 40
    sentiment_bootstrap_synthetic: bool = True

    sentiment_filter_signals: bool = True
    sentiment_signal_weight: float = 0.65
    sentiment_signal_lookback_hours: int = 6
    sentiment_strong_score_threshold: float = 0.22
    sentiment_block_score_threshold: float = 0.18
    sentiment_min_articles: int = 1
    sentiment_can_open_without_ta: bool = False
    sentiment_news_only_min_quality: float = 0.55

    lstm_train_enabled: bool = True
    lstm_train_interval_seconds: int = 86400
    lstm_train_candle_limit: int = 8000
    lstm_min_candles_for_train: int = 200

    ml_filter_signals: bool = True
    ml_require_direction: bool = True
    ml_min_confidence: float = 0.35
    ml_allow_flat_min_confidence: float = 0.99
    ml_strict_direction_only: bool = False
    sentiment_lstm_override_score: float = 0.32

    backfill_train_lstm: bool = True
    backfill_lstm_retrain_every: int = 120
    backfill_lstm_epochs: int = 5
    backfill_lstm_min_window: int = 150

    signal_quality_gate_enabled: bool = True
    signal_min_quality_score: float = 0.50
    signal_min_quality_aligned: float = 0.48
    signal_min_quality_strict: float = 0.58
    signal_min_alignment_count: int = 2
    signal_require_ml_pred_sign: bool = False
    signal_ml_flat_counts_aligned: bool = True
    signal_news_neutral_counts_aligned: bool = True
    signal_require_full_ema_stack: bool = False
    signal_require_price_vs_slow_ema: bool = True
    signal_rsi_long_max: float = 72.0
    signal_rsi_short_min: float = 28.0
    signal_algo_version: str = "v7-balance"

    ema_fast: int = 20
    ema_slow: int = 50

    rsi_period: int = 14
    rsi_long_min: float = 52.0
    rsi_short_max: float = 48.0

    signal_min_ema_gap_pct: float = 0.03
    sentiment_news_relax_gap_score: float = 0.3
    sentiment_news_min_ema_gap_pct: float = 0.0
    signal_rsi_long_margin: float = 0.0
    signal_rsi_short_margin: float = 0.0

    signal_htf_enabled: bool = True
    signal_htf_bar: str = "4H"
    signal_htf_limit: int = 800
    signal_htf_ema_fast: int | None = None
    signal_htf_ema_slow: int | None = None

    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9

    sentiment_max_move_pct: float = 1.2
    sentiment_display_scale: float = 1.0
    sentiment_infer_min_margin: float = 0.12


def get_settings() -> Settings:
    return Settings()
