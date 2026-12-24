from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import joblib

from logic.language_identifier import text_is_eligible


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def read_review_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--corpus-test", required=True)
    parser.add_argument("--review-csv", default="")
    parser.add_argument("--output", required=True)
    return parser.parse_args()


def confusion_metrics(rows: list[dict], predictions: list[str]) -> dict:
    labels = ["shona", "en", "mixed", "other", "unclear"]
    confusion = {
        expected: {predicted: sum(
            1
            for row, prediction in zip(rows, predictions)
            if row["label"] == expected and prediction == predicted
        ) for predicted in labels + ["Uncertain"]}
        for expected in labels
    }
    metrics = {}
    for label in ("shona", "en"):
        true_positive = confusion[label][label]
        emitted = sum(confusion[expected][label] for expected in labels)
        actual = sum(confusion[label].values())
        precision = true_positive / emitted if emitted else None
        recall = true_positive / actual if actual else None
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision is not None and recall is not None and (precision + recall)
            else None
        )
        metrics[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "emitted": emitted,
            "actual": actual,
        }
    coverage = sum(
        1
        for row, prediction in zip(rows, predictions)
        if row["label"] in {"shona", "en"}
        and prediction in {"shona", "en"}
    ) / sum(1 for row in rows if row["label"] in {"shona", "en"})
    monolingual_coverage = {}
    for label in ("shona", "en"):
        eligible_rows = [
            (row, prediction)
            for row, prediction in zip(rows, predictions)
            if row["label"] == label
        ]
        denominator = len(eligible_rows)
        monolingual_coverage[label] = (
            sum(1 for _, prediction in eligible_rows if prediction in {"shona", "en"})
            / denominator
            if denominator
            else None
        )
    bucket_emission = {}
    for bucket in ("mixed", "other", "unclear"):
        bucket_rows = [
            (row, prediction)
            for row, prediction in zip(rows, predictions)
            if row["label"] == bucket
        ]
        eligible_rows = [
            item for item in bucket_rows if text_is_eligible(item[0]["text"])
        ]
        bucket_emission[bucket] = {
            "all_count": len(bucket_rows),
            "all_shona_en_count": sum(
                1 for _, prediction in bucket_rows if prediction in {"shona", "en"}
            ),
            "all_emission_rate": (
                sum(
                    1
                    for _, prediction in bucket_rows
                    if prediction in {"shona", "en"}
                )
                / len(bucket_rows)
                if bucket_rows
                else None
            ),
            "eligible_count": len(eligible_rows),
            "eligible_shona_en_count": sum(
                1 for _, prediction in eligible_rows if prediction in {"shona", "en"}
            ),
            "eligible_emission_rate": (
                sum(
                    1
                    for _, prediction in eligible_rows
                    if prediction in {"shona", "en"}
                )
                / len(eligible_rows)
                if eligible_rows
                else None
            ),
        }
    return {
        "confusion": confusion,
        "metrics": metrics,
        "coverage": coverage,
        "monolingual_coverage": monolingual_coverage,
        "mixed_other_unclear_emission": bucket_emission,
    }


def evaluate(rows: list[dict], model, threshold: float) -> dict:
    predictions: list[str] = []
    for row in rows:
        text = row["text"]
        if not text_is_eligible(text):
            predictions.append("Uncertain")
            continue
        probabilities = model.predict_proba([text])[0]
        index = max(range(len(probabilities)), key=lambda item: float(probabilities[item]))
        score = float(probabilities[index])
        predictions.append(str(model.classes_[index]) if score >= threshold else "Uncertain")
    return {
        "count": len(rows),
        "predictions": predictions,
        "summary": confusion_metrics(rows, predictions),
    }


def main() -> int:
    args = parse_args()
    model_dir = Path(args.model_dir)
    metadata = json.loads((model_dir / "metadata.json").read_text(encoding="utf-8"))
    model = joblib.load(model_dir / metadata["model_file"])
    threshold = float(metadata["threshold"])

    corpus_rows = read_jsonl(Path(args.corpus_test))
    corpus = evaluate(corpus_rows, model, threshold)

    review = None
    if args.review_csv:
        review_rows = read_review_csv(Path(args.review_csv))
        normalized_rows = []
        for row in review_rows:
            text = row.get("text", "")
            label = row.get("adjudicated label", "").strip().lower()
            normalized_rows.append(
                {
                    "text": text,
                    "label": {
                        "Shona": "shona",
                        "English": "en",
                        "Shona-English mixed": "mixed",
                        "other": "other",
                        "unclear": "unclear",
                    }.get(row.get("adjudicated label", "").strip(), label),
                    "domain": row.get("domain", ""),
                }
            )
        review = evaluate(normalized_rows, model, threshold)

    report = {
        "threshold": threshold,
        "model_metadata": metadata,
        "corpus_test": corpus["summary"],
        "corpus_count": corpus["count"],
        "independent_review": review["summary"] if review else None,
        "independent_review_count": review["count"] if review else 0,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
