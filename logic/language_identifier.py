"""Optional, local-only experimental language suggestion."""

from __future__ import annotations

import json
import os
import unicodedata
from pathlib import Path
from typing import Any


SCHEMA = "washwiki-langid-v1"
MAX_CHARACTERS = 5_000
MIN_LETTERS = 15
MIN_WORDS = 3
_CACHE: dict[str, tuple[Any, dict[str, Any]]] = {}


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    normalized = normalized.casefold()
    return " ".join(normalized.split())


def text_is_eligible(text: str) -> bool:
    if not isinstance(text, str) or len(text) > MAX_CHARACTERS:
        return False
    letter_count = sum(
        1
        for character in text
        if unicodedata.category(character).startswith("L")
    )
    if letter_count < MIN_LETTERS:
        return False
    if len(normalize_text(text).split()) < MIN_WORDS:
        return False
    return True


def _load_artifact(model_dir: str) -> tuple[Any, dict[str, Any]] | None:
    if model_dir in _CACHE:
        return _CACHE[model_dir]

    try:
        import joblib

        root = Path(model_dir)
        metadata_path = root / "metadata.json"
        with metadata_path.open("r", encoding="utf-8") as handle:
            metadata = json.load(handle)

        if metadata.get("schema") != SCHEMA:
            return None
        threshold = metadata.get("threshold")
        class_order = metadata.get("class_order")
        model_file = metadata.get("model_file")
        if (
            not isinstance(threshold, (int, float))
            or not 0.50 <= float(threshold) <= 0.99
            or not isinstance(class_order, list)
            or set(class_order) != {"shona", "en"}
            or len(class_order) != 2
            or not isinstance(model_file, str)
        ):
            return None

        model_path = root / model_file
        model = joblib.load(model_path)
        model_classes = getattr(model, "classes_", None)
        if model_classes is None:
            return None
        normalized_classes = [
            "shona" if str(value).lower() in {"shona", "sn"} else str(value).lower()
            for value in model_classes
        ]
        if set(normalized_classes) != {"shona", "en"}:
            return None
        if normalized_classes != class_order:
            return None

        _CACHE[model_dir] = (model, metadata)
        return _CACHE[model_dir]
    except Exception:
        return None


def suggest_language(text: str) -> str:
    if os.environ.get("WASHWIKI_LANGID_ENABLED") != "1":
        return "uncertain"
    if not text_is_eligible(text):
        return "uncertain"

    model_dir = os.environ.get("WASHWIKI_LANGID_MODEL_DIR")
    if not model_dir:
        return "uncertain"

    loaded = _load_artifact(model_dir)
    if loaded is None:
        return "uncertain"

    model, metadata = loaded
    try:
        probabilities = model.predict_proba([normalize_text(text)])
        scores = probabilities[0]
        metadata_classes = metadata["class_order"]
        model_classes = getattr(model, "classes_", [])
        normalized_model_classes = [
            "shona" if str(value).lower() in {"shona", "sn"} else str(value).lower()
            for value in model_classes
        ]
        if list(normalized_model_classes) != list(metadata_classes):
            return "uncertain"

        best_index = max(range(len(scores)), key=lambda index: float(scores[index]))
        best_score = float(scores[best_index])
        threshold = float(metadata["threshold"])
        if best_score < threshold:
            return "uncertain"
        predicted = metadata_classes[best_index]
        if predicted == "en":
            return "en"
        if predicted == "shona":
            return "shona"
        return "uncertain"
    except Exception:
        return "uncertain"


def get_language_suggestion(text: str, current_language: str) -> dict[str, str] | None:
    prediction = suggest_language(text)
    if prediction == "uncertain":
        return None
    if prediction == current_language:
        return None
    return {"language": prediction}
