from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Forecast:
    predicted_close: float | None
    confidence: float | None
    model_name: str
    note: str = ""


class BaselineEMA:
    def __init__(self, use_ema_period: int | None = None) -> None:
        self.use_ema_period = use_ema_period

    def predict(self, closes: list[float]) -> Forecast:
        if not closes:
            return Forecast(None, None, "baseline", "no closes")
        return Forecast(predicted_close=closes[-1], confidence=None, model_name="baseline")


class LSTMStub:
    def __init__(self, weights_path: str = "ml/weights.pt") -> None:
        self.weights_path = weights_path

    def predict(self, closes: list[float]) -> Forecast:
        return Forecast(
            predicted_close=None,
            confidence=None,
            model_name="lstm",
            note="LSTM weights not provided; connect trained model to enable inference",
        )

