"""Sentiment and emotion of what was said, from the words alone.

A small network on top of the sentence model that also scores answers, trained on GoEmotions (Google, Apache 2.0) by
tools/words/train.py. On that dataset's own test sentences: sentiment right 69% of the time, one of eight emotions 56%.
"""

from functools import lru_cache

import numpy as np

from .matching import MODELS, embed, windows

SENTIMENTS = ("neutral", "positive", "negative")
SENTIMENT_OF = {"happy": 1, "proud": 1, "hopeful": 1, "nervous": 2, "unsure": 0, "frustrated": 2, "disappointed": 2, "neutral": 0}
MIN_WORDS = 5
CLEAR = 0.5  # A positive or negative reading below this is called neutral.


@lru_cache
def _model() -> dict:
    with np.load(MODELS / "words" / "model.npz") as file:
        return {k: file[k] if k == "names" else file[k].astype(np.float32) for k in file}


def _emotions(vectors: np.ndarray) -> np.ndarray:
    m = _model()
    total = 0
    for net in (0, 1):
        hidden = np.maximum(0, vectors @ m[f"w{net}0"] + m[f"b{net}0"])
        out = hidden @ m[f"w{net}1"] + m[f"b{net}1"]
        weights = np.exp(out - out.max(1, keepdims=True))
        total = total + weights / weights.sum(1, keepdims=True)
    total = total * m["adjust"]
    return total / total.sum(1, keepdims=True)


def read(text: str) -> dict | None:
    """The share of each emotion, and the sentiment of each part in order. None when too little was said."""
    if len(text.split()) < MIN_WORDS:
        return None
    names = [str(n) for n in _model()["names"]]
    emotions = _emotions(embed(windows(text)))
    groups = np.array([SENTIMENT_OF[n] for n in names])
    sentiment = np.stack([emotions[:, groups == k].sum(1) for k in range(3)], 1)
    parts = [SENTIMENTS[row.argmax()] if row[1:].max() >= CLEAR else "neutral" for row in sentiment]
    return {"parts": parts, "emotions": {n: round(float(v), 3) for n, v in zip(names, emotions.mean(0))}}
