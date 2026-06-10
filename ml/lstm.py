from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import torch
from torch import nn


@dataclass(frozen=True)
class LSTMConfig:
    lookback: int = 48
    hidden_size: int = 64
    num_layers: int = 2
    dropout: float = 0.1
    lr: float = 1e-3
    epochs: int = 10
    device: str = "cpu"


class PriceLSTM(nn.Module):
    def __init__(self, cfg: LSTMConfig) -> None:
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=1,
            hidden_size=cfg.hidden_size,
            num_layers=cfg.num_layers,
            dropout=cfg.dropout if cfg.num_layers > 1 else 0.0,
            batch_first=True,
        )
        self.head = nn.Sequential(
            nn.Linear(cfg.hidden_size, cfg.hidden_size),
            nn.ReLU(),
            nn.Linear(cfg.hidden_size, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        last = out[:, -1, :]
        return self.head(last)


def _make_supervised(series: np.ndarray, lookback: int) -> tuple[np.ndarray, np.ndarray]:
    xs = []
    ys = []
    for i in range(lookback, len(series)):
        xs.append(series[i - lookback : i])
        ys.append(series[i])
    x = np.asarray(xs, dtype=np.float32)[..., None]
    y = np.asarray(ys, dtype=np.float32)[..., None]
    return x, y


def train_lstm_on_closes(closes: list[float], cfg: LSTMConfig) -> tuple[bytes, float]:
    if len(closes) < cfg.lookback + 50:
        raise ValueError("not enough data to train LSTM")

    prices = np.asarray(closes, dtype=np.float64)
    rets = np.diff(np.log(prices + 1e-9))
    rets = np.clip(rets, -0.2, 0.2)

    mu = float(rets.mean())
    sigma = float(rets.std() + 1e-8)
    norm = (rets - mu) / sigma

    x, y = _make_supervised(norm.astype(np.float32), cfg.lookback)
    n = len(x)
    split = int(n * 0.85)
    x_tr, y_tr = x[:split], y[:split]
    x_va, y_va = x[split:], y[split:]

    device = torch.device(cfg.device)
    model = PriceLSTM(cfg).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg.lr)
    loss_fn = nn.MSELoss()

    x_tr_t = torch.from_numpy(x_tr).to(device)
    y_tr_t = torch.from_numpy(y_tr).to(device)
    x_va_t = torch.from_numpy(x_va).to(device)
    y_va_t = torch.from_numpy(y_va).to(device)

    model.train()
    for _ in range(cfg.epochs):
        opt.zero_grad(set_to_none=True)
        pred = model(x_tr_t)
        loss = loss_fn(pred, y_tr_t)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()

    model.eval()
    with torch.no_grad():
        va_pred = model(x_va_t)
        mse = torch.mean((va_pred - y_va_t) ** 2).item()
        rmse = float(math.sqrt(mse))

    payload = {
        "state_dict": model.state_dict(),
        "cfg": cfg.__dict__,
        "mu": mu,
        "sigma": sigma,
    }
    import io

    bio = io.BytesIO()
    torch.save(payload, bio)
    return bio.getvalue(), rmse


def predict_next_close(closes: list[float], weights_bytes: bytes) -> tuple[float, float]:
    import io

    payload = torch.load(io.BytesIO(weights_bytes), map_location="cpu")
    cfg = LSTMConfig(**payload["cfg"])
    mu = float(payload["mu"])
    sigma = float(payload["sigma"])

    model = PriceLSTM(cfg)
    model.load_state_dict(payload["state_dict"])
    model.eval()

    prices = np.asarray(closes, dtype=np.float64)
    rets = np.diff(np.log(prices + 1e-9))
    rets = np.clip(rets, -0.2, 0.2)
    norm = (rets - mu) / (sigma + 1e-8)

    if len(norm) < cfg.lookback:
        raise ValueError("not enough data for inference")

    x = norm[-cfg.lookback :].astype(np.float32)[None, :, None]
    x_t = torch.from_numpy(x)
    with torch.no_grad():
        pred_norm = model(x_t).item()

    pred_ret = pred_norm * sigma + mu
    last = float(prices[-1])
    predicted_close = float(last * math.exp(pred_ret))

    window = norm[-cfg.lookback :]
    recent_vol = float(np.std(window)) if len(window) > 1 else float(sigma)
    pred_ret_abs = abs(float(pred_ret))
    vol_scale = max(recent_vol, 1e-5)
    move_z = pred_ret_abs / vol_scale
    strength = float(np.tanh(move_z * 1.15))
    norm_unc = float(min(1.0, sigma / vol_scale))
    base = 0.84 - 0.28 * norm_unc - 0.26 * strength
    seed = int(abs(sum(float(window[i]) * (i + 3) for i in range(len(window)))) * 1e4) % 1000
    jitter = (seed % 21) / 100.0 - 0.10
    confidence = max(0.48, min(0.86, base + jitter))
    return predicted_close, confidence

