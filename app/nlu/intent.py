"""Intent classifier — the "small model" of the brief.

TF-IDF on the normalised text (character 2–5-grams, robust to typos and Arabizi spelling, plus word
1–2-grams) → multinomial logistic regression. Trains in seconds on a laptop, runs locally, free.
Model file: models/intent.joblib (rebuilt automatically when the training data changes)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from app.core.config import DATA_DIR, MODELS_DIR
from app.nlu.normalize import norm

TRAIN_DIR = DATA_DIR / "training"
TRAIN_FILE = TRAIN_DIR / "intents.jsonl"          # generated from templates (tools/build_training.py)
# Hand-written-style messages by a second author (Codex), more realistic than templates: weighted x2.
EXTRA_FILES = ("codex_en_fr.jsonl", "codex_ar_arabizi.jsonl")
EXTRA_WEIGHT = 2.0
MODEL_FILE = MODELS_DIR / "intent.joblib"


@dataclass(frozen=True)
class IntentPrediction:
    intent: str
    confidence: float
    ranking: tuple[tuple[str, float], ...]


def _files() -> list:
    return [TRAIN_FILE] + [TRAIN_DIR / n for n in EXTRA_FILES if (TRAIN_DIR / n).exists()]


def _load_rows() -> list[dict]:
    rows = []
    for path in _files():
        weight = 1.0 if path == TRAIN_FILE else EXTRA_WEIGHT
        with path.open(encoding="utf-8") as f:
            rows += [{**json.loads(line), "_w": weight} for line in f if line.strip()]
    return rows


def _data_hash() -> str:
    h = hashlib.sha256()
    for path in _files():
        h.update(path.read_bytes())
    return h.hexdigest()[:16]


def build_pipeline() -> Pipeline:
    features = FeatureUnion([
        ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True)),
        ("words", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=1, sublinear_tf=True,
                                  token_pattern=r"(?u)\b\w+\b")),
    ])
    clf = LogisticRegression(C=8.0, max_iter=3000, class_weight="balanced")
    return Pipeline([("features", features), ("clf", clf)])


def train(save: bool = True) -> Pipeline:
    rows = _load_rows()
    pipe = build_pipeline()
    pipe.fit([norm(r["text"]) for r in rows], [r["intent"] for r in rows],
             clf__sample_weight=np.array([r["_w"] for r in rows]))
    if save:
        MODELS_DIR.mkdir(exist_ok=True)
        joblib.dump({"pipeline": pipe, "data_hash": _data_hash()}, MODEL_FILE)
    return pipe


@lru_cache(maxsize=1)
def model() -> Pipeline:
    if MODEL_FILE.exists():
        stored = joblib.load(MODEL_FILE)
        if stored.get("data_hash") == _data_hash():
            return stored["pipeline"]
    return train(save=True)


def predict(text: str) -> IntentPrediction:
    pipe = model()
    probs = pipe.predict_proba([norm(text)])[0]
    classes = pipe.classes_
    order = np.argsort(probs)[::-1]
    ranking = tuple((str(classes[i]), float(probs[i])) for i in order[:3])
    return IntentPrediction(ranking[0][0], ranking[0][1], ranking)


if __name__ == "__main__":
    train()
    print(f"trained on {len(_load_rows())} messages -> {MODEL_FILE}")
