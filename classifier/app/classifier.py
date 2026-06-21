from typing import TypedDict

from transformers import pipeline as hf_pipeline

from app.config import MODEL
from app.categories import CommentCategory


class Classification(TypedDict):
    label: str
    score: float


_pipeline = None


def load_pipeline() -> None:
    global _pipeline
    _pipeline = hf_pipeline("zero-shot-classification", model=MODEL)


def classify(texts: list[str]) -> list[Classification]:
    candidate_labels = [c.value for c in CommentCategory]
    results = _pipeline(texts, candidate_labels=candidate_labels)
    return [Classification(label=r["labels"][0], score=round(r["scores"][0], 4)) for r in results]
