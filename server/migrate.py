from __future__ import annotations

import asyncio

from sqlalchemy import text

from server.db import get_engine
from server.models import Base


_PREDICTION_ALTER = [
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS window_len INTEGER",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS verification_ts TIMESTAMP WITH TIME ZONE",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS verification_close DOUBLE PRECISION",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS ml_abs_err_pct DOUBLE PRECISION",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS directional_ok BOOLEAN",
]

_NEWS_ARTICLE_ALTER = [
    "ALTER TABLE news_articles ADD COLUMN IF NOT EXISTS title_ru VARCHAR(512)",
    "ALTER TABLE news_articles ADD COLUMN IF NOT EXISTS summary_ru TEXT",
]

_USER_ACCOUNT_ALTER = [
    "ALTER TABLE user_accounts ADD COLUMN IF NOT EXISTS email VARCHAR(320)",
    "UPDATE user_accounts ua SET email = u.email FROM users u WHERE ua.user_id = u.id AND (ua.email IS NULL OR ua.email = '')",
    "ALTER TABLE user_accounts ALTER COLUMN email SET NOT NULL",
    "CREATE INDEX IF NOT EXISTS ix_user_accounts_email ON user_accounts (email)",
    "ALTER TABLE user_accounts ADD COLUMN IF NOT EXISTS auto_trading_enabled BOOLEAN NOT NULL DEFAULT FALSE",
    "ALTER TABLE user_accounts ADD COLUMN IF NOT EXISTS auto_trade_stake_usdt DOUBLE PRECISION NOT NULL DEFAULT 1000",
    "ALTER TABLE user_accounts ADD COLUMN IF NOT EXISTS auto_trade_leverage INTEGER NOT NULL DEFAULT 10",
]


async def main() -> None:
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if engine.dialect.name == "postgresql":
            for stmt in _PREDICTION_ALTER:
                await conn.execute(text(stmt))
            for stmt in _NEWS_ARTICLE_ALTER:
                await conn.execute(text(stmt))
            for stmt in _USER_ACCOUNT_ALTER:
                await conn.execute(text(stmt))


if __name__ == "__main__":
    asyncio.run(main())

