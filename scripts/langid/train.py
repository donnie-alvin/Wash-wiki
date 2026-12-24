from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepared-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    return parser.parse_args()


def pick_threshold(validation_text: list[str], validation_labels: list[str], model) -> tuple[float | None, dict]:
    probabilities = model.predict_proba(validation_text)
    class_order = [str(value) for value in model.classes_]
    selected_cutoff = None
    report: dict = {"cutoffs": []}

    for cutoff_index in range(50, 100):
        cutoff = cutoff_index / 100
        predictions = []
        for scores in probabilities:
            max_index = max(range(len(scores)), key=lambda index: float(scores[index]))
            max_score = float(scores[max_index])
            predictions.append(class_order[max_index] if max_score >= cutoff else "Uncertain")

        row = {"cutoff": cutoff, "coverage": {}, "precision": {}}
        qualifying = True
        for emitted_class in ("en", "shona"):
            emitted_indices = [index for index, value in enumerate(predictions) if value == emitted_class]
            if len(emitted_indices) < 20:
                qualifying = False
                row["coverage"][emitted_class] = len(emitted_indices) / len(predictions)
                row["precision"][emitted_class] = None
                continue
            true_positive = sum(
                1
                for index in emitted_indices
                if validation_labels[index] == emitted_class
            )
            precision = true_positive / len(emitted_indices)
            row["coverage"][emitted_class] = len(emitted_indices) / len(predictions)
            row["precision"][emitted_class] = precision
            if precision < 0.90:
                qualifying = False

        report["cutoffs"].append(row)
        if qualifying:
            selected_cutoff = cutoff

    return (selected_cutoff, report)


def main() -> int:
    args = parse_args()
    prepared_dir = Path(args.prepared_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    train_rows = read_jsonl(prepared_dir / "train.jsonl")
    validation_rows = read_jsonl(prepared_dir / "validation.jsonl")
    train_rows = [row for row in train_rows if row["label"] in {"en", "shona"}]
    validation_rows = [row for row in validation_rows if row["label"] in {"en", "shona"}]
    if not train_rows or not validation_rows:
        raise SystemExit("prepared training and validation sets require monolingual rows")

    model = Pipeline(
        [
            ("tfidf", TfidfVectorizer(analyzer="char", ngram_range=(3, 5), lowercase=True)),
            ("classifier", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )
    model.fit(
        [row["text"] for row in train_rows],
        [row["label"] for row in train_rows],
    )

    threshold, threshold_report = pick_threshold(
        [row["text"] for row in validation_rows],
        [row["label"] for row in validation_rows],
        model,
    )
    report = {
        "gate": "PASS" if threshold is not None else "BLOCKED",
        "threshold": threshold,
        "threshold_selection": threshold_report,
        "class_order": [str(value) for value in model.classes_],
    }

    if threshold is not None:
        joblib.dump(model, output_dir / "model.joblib")
        metadata = {
            "schema": "washwiki-langid-v1",
            "model_file": "model.joblib",
            "threshold": threshold,
            "class_order": [str(value) for value in model.classes_],
            "normalization": "unicodedata.normalize('NFKC'), str.casefold(), collapse whitespace",
            "seed": 42,
            "vectorizer": {"analyzer": "char", "ngram_range": [3, 5]},
            "classifier": "sklearn.linear_model.LogisticRegression",
        }
        (output_dir / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    (output_dir / "training-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
