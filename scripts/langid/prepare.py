from __future__ import annotations

import argparse
import csv
import hashlib
import json
import unicodedata
from pathlib import Path


LABEL_ALIASES = {
    "shona": "shona",
    "sn": "shona",
    "english": "en",
    "eng": "en",
    "en": "en",
    "shona-english mixed": "mixed",
    "mixed": "mixed",
    "other": "other",
    "unclear": "unclear",
}


def normalize_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="CSV with text and adjudicated label")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--attribution", required=True)
    parser.add_argument("--rights", required=True)
    parser.add_argument("--license", dest="license_name", required=True)
    parser.add_argument("--source-url", default="")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    excluded: list[dict] = []
    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            text = normalize_text(row.get("text", ""))
            raw_label = row.get("adjudicated label") or row.get("label") or ""
            label = LABEL_ALIASES.get(raw_label.strip().lower(), raw_label.strip().lower())
            if not text or label not in {"shona", "en", "mixed", "other", "unclear"}:
                excluded.append({"reason": "missing_text_or_invalid_label", "row": row})
                continue
            group = (row.get("source/group") or row.get("group") or "").strip()
            content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            bucket = int(hashlib.sha256(content_hash.encode("ascii")).hexdigest(), 16) % 100
            split = "train" if bucket < 70 else "validation" if bucket < 85 else "test"
            rows.append(
                {
                    "text": text,
                    "label": label,
                    "group": group,
                    "hash": content_hash,
                    "split": split,
                }
            )

    by_hash: dict[str, list[dict]] = {}
    for row in rows:
        by_hash.setdefault(row["hash"], []).append(row)
    accepted: list[dict] = []
    contradictory: list[dict] = []
    duplicate: list[dict] = []
    for content_hash, matches in by_hash.items():
        labels = {match["label"] for match in matches}
        if len(labels) > 1:
            contradictory.append({"hash": content_hash, "labels": sorted(labels)})
            continue
        splits = {match["split"] for match in matches}
        if len(splits) > 1:
            duplicate.append({"hash": content_hash, "splits": sorted(splits)})
            match = sorted(matches, key=lambda item: {"train": 0, "validation": 1, "test": 2}[item["split"]])[0]
        else:
            match = matches[0]
        accepted.append(match)

    split_counts = {"train": 0, "validation": 0, "test": 0}
    for split in split_counts:
        split_rows = [row for row in accepted if row["split"] == split]
        split_counts[split] = len(split_rows)
        with (output_dir / f"{split}.jsonl").open("w", encoding="utf-8") as handle:
            for row in split_rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    manifest = {
        "source": args.source,
        "revision": args.revision,
        "source_url": args.source_url,
        "attribution": args.attribution,
        "rights": args.rights,
        "license": args.license_name,
        "normalization": "unicodedata.normalize('NFKC'), str.casefold(), collapse whitespace",
        "split_counts": split_counts,
        "excluded_rows": len(excluded),
        "excluded": excluded,
        "contradictory_duplicates": contradictory,
        "cross_split_duplicates_removed": duplicate,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({"split_counts": split_counts, "excluded": len(excluded)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
