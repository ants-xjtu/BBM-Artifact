"""Extract the Themis rows for Figures 26–30 from one ns-3 workload."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory


def extract(source, target):
    """Preserve the native columns and report which loads need VOQ tables."""
    loads = set()
    with source.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if "bm" not in (reader.fieldnames or ()):
            raise ValueError(f"{source}: missing bm column")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", newline="", encoding="utf-8") as out:
            writer = csv.DictWriter(out, reader.fieldnames, lineterminator="\n")
            writer.writeheader()
            written = 0
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError(f"{source}:{reader.line_num}: malformed row")
                if row["bm"] == "themis" or row["bm"].startswith("themis-sbm-"):
                    writer.writerow(row)
                    written += 1
                    if "load_label" in row:
                        loads.add(row["load_label"])
            if not written:
                raise ValueError(f"{source}: no Themis records")
    return loads


def summarize(source, output):
    ai = source.name == "leaf-spine-ai"
    summary = Path("ai-workload-summary.csv" if ai else "across-load/bm-summary.csv")
    output.mkdir(parents=True, exist_ok=True)
    # Stage all tables so a missing load cannot mix old and new hit rates.
    with TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp)
        loads = extract(source / summary, stage / summary)
        if not ai:
            if not loads:
                raise ValueError(f"{source / summary}: missing Themis loads")
            for label in loads:
                if not label or label in (".", "..") or Path(label).name != label:
                    raise ValueError(f"{source / summary}: invalid load label {label!r}")
                table = Path("by-load") / label / "voq-hit-rate-summary.csv"
                extract(source / table, stage / table)
        for table in stage.rglob("*.csv"):
            destination = output / table.relative_to(stage)
            destination.parent.mkdir(parents=True, exist_ok=True)
            table.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Processed ns-3 workload directory.")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        summarize(args.source, args.output_dir)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
