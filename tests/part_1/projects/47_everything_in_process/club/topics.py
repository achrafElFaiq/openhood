from functools import lru_cache
from pathlib import Path

import joblib

MODEL_FILE = Path(__file__).parent / "models" / "topics.joblib"


@lru_cache
def load_model():
    return joblib.load(MODEL_FILE)


def predict_topic(text: str) -> str:
    return load_model().predict([text])[0]
