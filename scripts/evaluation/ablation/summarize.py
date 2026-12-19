"""Extract the four Figure 17 policies from one backbone workload summary."""

import argparse
import csv
from pathlib import Path


METHODS = {
    "bbm": "DT+Parallel+Proactive+Efficiency (BBM)",
    "bbm-bandwidth-agnostic": "DT+Parallel+Proactive",
    "dt-spill": "DT+Parallel",
    "dt": "DT",
}


def summarize(source: Path, output: Path) -> None:
    path = source / "bm-summary.csv"
    if not path.is_file():
        path = source / "across-load/bm-summary.csv"
    output.mkdir(parents=True, exist_ok=True)
    with path.open(newline="", encoding="utf-8-sig") as source_csv, \
            (output / "bm-summary.csv").open("w", newline="", encoding="utf-8") as target:
        reader = csv.DictReader(source_csv)
        writer = csv.DictWriter(target, reader.fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(row for row in reader if row["bm"] in METHODS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Processed backbone workload directory.")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        summarize(args.source, args.output_dir)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
