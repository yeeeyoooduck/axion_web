from __future__ import annotations

import os
from datetime import timedelta

from celery import Celery


def make_celery() -> Celery:
    broker = os.getenv("CELERY_BROKER_URL", "redis://redis:6379/0")
    backend = os.getenv("CELERY_RESULT_BACKEND", broker)
    app = Celery("axion", broker=broker, backend=backend, include=["core.tasks"])
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
    )

    pipeline_interval = int(
        os.getenv("PIPELINE_INTERVAL_SECONDS") or os.getenv("SIGNAL_INTERVAL_SECONDS") or "60"
    )
    beat_schedule = {
        "pipeline-tick": {
            "task": "axion.tick",
            "schedule": timedelta(seconds=pipeline_interval),
        },
    }

    train_enabled = os.getenv("LSTM_TRAIN_ENABLED", "true").lower() not in ("0", "false", "no")
    if train_enabled:
        train_interval = int(os.getenv("LSTM_TRAIN_INTERVAL_SECONDS", "86400"))
        beat_schedule["train-lstm-from-db"] = {
            "task": "axion.train_lstm_from_db",
            "schedule": timedelta(seconds=train_interval),
        }

    news_sync_enabled = os.getenv("NEWS_SYNC_ENABLED", "true").lower() not in ("0", "false", "no")
    if news_sync_enabled:
        news_interval = int(os.getenv("NEWS_SYNC_INTERVAL_SECONDS", "900"))
        beat_schedule["sync-news-sentiment"] = {
            "task": "axion.sync_news_sentiment",
            "schedule": timedelta(seconds=news_interval),
        }

    sentiment_train_enabled = os.getenv("SENTIMENT_TRAIN_ENABLED", "true").lower() not in (
        "0",
        "false",
        "no",
    )
    if sentiment_train_enabled:
        st_interval = int(os.getenv("SENTIMENT_TRAIN_INTERVAL_SECONDS", "86400"))
        beat_schedule["train-sentiment-from-db"] = {
            "task": "axion.train_sentiment_from_db",
            "schedule": timedelta(seconds=st_interval),
        }

    wf_enabled = os.getenv("WALK_FORWARD_BEAT_ENABLED", "false").lower() not in (
        "0",
        "false",
        "no",
    )
    if wf_enabled:
        wf_interval = int(os.getenv("WALK_FORWARD_INTERVAL_SECONDS", "604800"))
        beat_schedule["walk-forward-train"] = {
            "task": "axion.run_walk_forward_train",
            "schedule": timedelta(seconds=wf_interval),
        }

    app.conf.beat_schedule = beat_schedule
    return app


celery_app = make_celery()

import core.tasks  # noqa: E402,F401
