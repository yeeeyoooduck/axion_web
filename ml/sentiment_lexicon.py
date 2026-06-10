from __future__ import annotations

import re

from ml.preprocess import clean_text

_POS = frozenset(
    """
    rally bull bullish surge soar moon pump gain gains rising rise rebound recovery
    uptrend breakout inflow inflows approval approved etf record high ATH optimism accumulate
    accumulation outperforms beat exceeds growth expand partnership launch support
    """.split()
)
_NEG = frozenset(
    """
    crash plunge dump bear bearish downtrend selloff sell-off short shorts liquidated
    pretty bearish bearish take
    hack hacked exploit stolen ban
    banned lawsuit sec probe fear panic warning collapse drop drops falling fall
    declines slump outflow outflows restriction restrictions delay rejected veto
    liquidation liquidations default crisis sanctions crackdown
    """.split()
)

_WORD_RE = re.compile(r"[a-z0-9']+")


def lexicon_sentiment(text: str) -> tuple[str, float, float] | None:
    normalized = clean_text(text)
    if not normalized:
        return None

    tokens = _WORD_RE.findall(normalized)
    if len(tokens) < 3:
        return None

    pos = sum(1 for t in tokens if t in _POS)
    neg = sum(1 for t in tokens if t in _NEG)
    if pos == 0 and neg == 0:
        return None

    diff = pos - neg
    if diff >= 1 and pos >= 1:
        conf = min(0.52 + 0.08 * diff, 0.85)
        base = min(conf * 0.95, 0.85)
        return "positive", conf, min(base + 0.08 * (diff % 3), 0.95)
    if diff <= -1 and neg >= 1:
        conf = min(0.52 + 0.08 * (-diff), 0.85)
        base = min(conf * 0.95, 0.85)
        return "negative", conf, -min(base + 0.08 * ((-diff) % 3), 0.95)
    return "neutral", 0.42, 0.0
