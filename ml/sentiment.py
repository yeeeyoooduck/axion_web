from __future__ import annotations

import io
import math
import os
from dataclasses import dataclass
from typing import Literal

import numpy as np
import torch
from torch import nn

from ml.preprocess import build_vocab, clean_text, encode_tokens, tokenize

ImpactLabel = Literal["positive", "negative", "neutral"]
CLASS_TO_IMPACT: dict[int, ImpactLabel] = {0: "negative", 1: "neutral", 2: "positive"}
IMPACT_TO_CLASS: dict[ImpactLabel, int] = {v: k for k, v in CLASS_TO_IMPACT.items()}


@dataclass(frozen=True)
class SentimentConfig:
    max_len: int = 64
    embed_dim: int = 64
    hidden_size: int = 64
    num_layers: int = 1
    dropout: float = 0.2
    lr: float = 1e-3
    epochs: int = 12
    batch_size: int = 32
    device: str = "cpu"


class TextSentimentLSTM(nn.Module):
    def __init__(self, vocab_size: int, cfg: SentimentConfig) -> None:
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, cfg.embed_dim, padding_idx=0)
        self.lstm = nn.LSTM(
            input_size=cfg.embed_dim,
            hidden_size=cfg.hidden_size,
            num_layers=cfg.num_layers,
            dropout=cfg.dropout if cfg.num_layers > 1 else 0.0,
            batch_first=True,
            bidirectional=True,
        )
        self.head = nn.Sequential(
            nn.Linear(cfg.hidden_size * 2, cfg.hidden_size),
            nn.ReLU(),
            nn.Dropout(cfg.dropout),
            nn.Linear(cfg.hidden_size, 3),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        emb = self.embedding(x)
        out, _ = self.lstm(emb)
        mask = (x != 0).float().unsqueeze(-1)
        pooled = (out * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
        return self.head(pooled)


def _texts_to_xy(texts: list[str], labels: list[int], vocab: dict[str, int], cfg: SentimentConfig) -> tuple[np.ndarray, np.ndarray]:
    xs = []
    for text in texts:
        tokens = tokenize(text, max_tokens=cfg.max_len)
        xs.append(encode_tokens(tokens, vocab, max_len=cfg.max_len))
    return np.asarray(xs, dtype=np.int64), np.asarray(labels, dtype=np.int64)


def train_sentiment_classifier(
    texts: list[str],
    labels: list[int],
    cfg: SentimentConfig | None = None,
) -> tuple[bytes, float]:
    if cfg is None:
        cfg = SentimentConfig()
    if len(texts) < 20:
        raise ValueError("not enough labeled news to train sentiment model")
    if len(texts) != len(labels):
        raise ValueError("texts and labels length mismatch")

    token_lists = [tokenize(t, max_tokens=cfg.max_len) for t in texts]
    vocab = build_vocab(token_lists)
    x, y = _texts_to_xy(texts, labels, vocab, cfg)

    n = len(x)
    split = max(int(n * 0.85), n - 5)
    x_tr, y_tr = x[:split], y[:split]
    x_va, y_va = x[split:], y[split:]

    device = torch.device(cfg.device)
    model = TextSentimentLSTM(len(vocab), cfg).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg.lr)
    from collections import Counter

    counts = Counter(int(l) for l in labels)
    class_w = [1.0 / max(counts.get(c, 1), 1) for c in range(3)]
    s = sum(class_w)
    class_w = [w / s * 3.0 for w in class_w]
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(class_w, dtype=torch.float32, device=device))

    x_tr_t = torch.from_numpy(x_tr).to(device)
    y_tr_t = torch.from_numpy(y_tr).to(device)
    x_va_t = torch.from_numpy(x_va).to(device)
    y_va_t = torch.from_numpy(y_va).to(device)

    model.train()
    for _ in range(cfg.epochs):
        perm = torch.randperm(len(x_tr_t))
        for start in range(0, len(x_tr_t), cfg.batch_size):
            batch_idx = perm[start : start + cfg.batch_size]
            bx = x_tr_t[batch_idx]
            by = y_tr_t[batch_idx]
            opt.zero_grad(set_to_none=True)
            logits = model(bx)
            loss = loss_fn(logits, by)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()

    model.eval()
    acc = 0.0
    if len(x_va_t) > 0:
        with torch.no_grad():
            pred = model(x_va_t).argmax(dim=1)
            acc = float((pred == y_va_t).float().mean().item())

    payload = {
        "state_dict": model.state_dict(),
        "cfg": cfg.__dict__,
        "vocab": vocab,
        "max_move_pct": float(os.getenv("SENTIMENT_MAX_MOVE_PCT", "1.2")),
    }
    bio = io.BytesIO()
    torch.save(payload, bio)
    return bio.getvalue(), acc


@dataclass(frozen=True)
class SentimentPrediction:
    impact: ImpactLabel
    confidence: float
    score_pct: float
    class_probs: tuple[float, float, float]


def _impact_from_probs(
    probs: tuple[float, float, float],
    *,
    max_move_pct: float,
    min_margin: float | None = None,
) -> tuple[ImpactLabel, float, float]:
    if min_margin is None:
        min_margin = float(os.getenv("SENTIMENT_INFER_MIN_MARGIN", "0.12"))
    p_neg, p_neu, p_pos = probs[0], probs[1], probs[2]
    ordered = sorted(((p_neg, "negative"), (p_neu, "neutral"), (p_pos, "positive")), reverse=True)
    (p_top, impact_top), (p_second, _) = ordered[0], ordered[1]
    margin = p_top - p_second

    if margin < min_margin:
        return "neutral", float(p_neu), 0.0

    if impact_top == "neutral":
        if p_pos >= 0.32 and p_pos >= p_neg + 0.1:
            impact_top, p_top = "positive", p_pos
            margin = p_pos - max(p_neg, p_neu)
        elif p_neg >= 0.32 and p_neg >= p_pos + 0.1:
            impact_top, p_top = "negative", p_neg
            margin = p_neg - max(p_pos, p_neu)
        else:
            return "neutral", float(p_neu), 0.0
        if margin < min_margin:
            return "neutral", float(p_neu), 0.0

    conf = float(p_top)
    scale = 0.52 + 0.38 * float(p_top) + 0.1 * float(margin)
    raw = margin * max_move_pct * scale
    score_pct = min(raw, max_move_pct) if impact_top == "positive" else -min(raw, max_move_pct) if impact_top == "negative" else 0.0
    return impact_top, conf, score_pct


def diversify_score_pct(score_pct: float, text: str, *, max_move_pct: float = 1.2) -> float:
    if abs(score_pct) < 0.02:
        return score_pct
    h = sum(ord(c) for c in (text or "")[:240])
    spread = max_move_pct * 0.28
    delta = ((h % 19) - 9) / 9.0 * spread
    sign = 1.0 if score_pct > 0 else -1.0
    mag = max(0.22, min(max_move_pct * 0.92, abs(score_pct) + delta * 0.22))
    return sign * round(mag, 3)


def predict_sentiment(text: str, weights_bytes: bytes) -> SentimentPrediction:
    payload = torch.load(io.BytesIO(weights_bytes), map_location="cpu")
    cfg = SentimentConfig(**payload["cfg"])
    vocab: dict[str, int] = payload["vocab"]

    model = TextSentimentLSTM(len(vocab), cfg)
    model.load_state_dict(payload["state_dict"])
    model.eval()

    combined = clean_text(text)
    tokens = tokenize(combined, max_tokens=cfg.max_len)
    x = encode_tokens(tokens, vocab, max_len=cfg.max_len)
    x_t = torch.tensor([x], dtype=torch.long)

    with torch.no_grad():
        logits = model(x_t)[0]
        probs = torch.softmax(logits, dim=0).tolist()

    prob_t = (float(probs[0]), float(probs[1]), float(probs[2]))
    max_move = float(payload.get("max_move_pct", os.getenv("SENTIMENT_MAX_MOVE_PCT", "1.2")))
    min_margin = float(os.getenv("SENTIMENT_INFER_MIN_MARGIN", "0.12"))
    impact, confidence, score_pct = _impact_from_probs(
        prob_t, max_move_pct=max_move, min_margin=min_margin
    )

    return SentimentPrediction(
        impact=impact,
        confidence=confidence,
        score_pct=score_pct,
        class_probs=prob_t,
    )


def format_score_pct(score_pct: float) -> str:
    if abs(score_pct) < 0.04:
        return "0.0%"
    sign = "+" if score_pct > 0 else ""
    return f"{sign}{abs(score_pct):.2f}%"
