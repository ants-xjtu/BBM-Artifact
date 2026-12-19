"""Extract the four Figure 17 policies from one backbone workload summary."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory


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
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        if not {"bm", "load_percent", "status", "drop_rate"} <= set(columns):
            raise ValueError(f"{path}: missing ablation columns")
        rows = [row for row in reader if row["bm"] in METHODS]

    expected = {(bm, load) for bm in METHODS for load in range(20, 100, 10)}
    for row in rows:
        if None in row or None in row.values() or row["status"] != "OK":
            raise ValueError(f"{path}: incomplete ablation record for {row['bm']}")
        key = (row["bm"], float(row["load_percent"]))
        if key not in expected:
            raise ValueError(f"{path}: duplicate or unexpected ablation record {key}")
        expected.remove(key)
    if expected:
        raise ValueError(f"{path}: missing ablation records {sorted(expected)}")

    target = output / "bm-summary.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / target.name
        with staged.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        staged.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Processed backbone workload directory.")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        summarize(args.source, args.output_dir)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
