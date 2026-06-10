from __future__ import annotations

import datetime as dt

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Candle(Base):
    __tablename__ = "candles"

    inst_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    bar: Mapped[str] = mapped_column(String(16), primary_key=True)
    ts: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), primary_key=True)

    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)

    vol: Mapped[float] = mapped_column(Float, nullable=False)
    vol_ccy: Mapped[float | None] = mapped_column(Float, nullable=True)
    vol_ccy_quote: Mapped[float | None] = mapped_column(Float, nullable=True)

    confirm: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    inst_id: Mapped[str] = mapped_column(String(32), nullable=False)
    bar: Mapped[str] = mapped_column(String(16), nullable=False)
    ts: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    horizon_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False, default="rules")

    predicted_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    side: Mapped[str] = mapped_column(String(16), nullable=False, default="NO_SIGNAL")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")

    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: dt.datetime.now(dt.UTC)
    )

    window_len: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verification_ts: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    ml_abs_err_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    directional_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class ModelMetadata(Base):
    __tablename__ = "model_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False, default="dev")
    trained_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    mape: Mapped[float | None] = mapped_column(Float, nullable=True)

    params_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: dt.datetime.now(dt.UTC)
    )


class UserAccount(Base):
    __tablename__ = "user_accounts"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), index=True, nullable=False)
    balance_usdt: Mapped[float] = mapped_column(Float, nullable=False, default=10_000.0)
    auto_trading_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    auto_trade_stake_usdt: Mapped[float] = mapped_column(Float, nullable=False, default=1000.0)
    auto_trade_leverage: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: dt.datetime.now(dt.UTC)
    )


class UserTrade(Base):
    __tablename__ = "user_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)

    symbol: Mapped[str] = mapped_column(String(32), nullable=False, default="BTCUSDT")
    side: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="OPEN")

    stake_usdt: Mapped[float] = mapped_column(Float, nullable=False)
    leverage: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    amount_btc: Mapped[float] = mapped_column(Float, nullable=False)

    close_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl_usdt: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    opened_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: dt.datetime.now(dt.UTC)
    )
    closed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_id: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)

    published_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    title_ru: Mapped[str | None] = mapped_column(String(512), nullable=True)
    summary_ru: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="RSS")
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    impact: Mapped[str | None] = mapped_column(String(16), nullable=True)
    score_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    training_label: Mapped[int | None] = mapped_column(Integer, nullable=True)
    labeled_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: dt.datetime.now(dt.UTC)
    )


