"""Convert the two ns-3 motivation-02 runs to the tables for Figures 24 and 25."""

import argparse
import csv
from decimal import Decimal, DecimalException
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .config import CROSSCHECK_CONFIG, CROSSCHECK_METHODS
else:
    from config import CROSSCHECK_CONFIG, CROSSCHECK_METHODS


WINDOW_US = CROSSCHECK_CONFIG["window_us"]
BIN_US = CROSSCHECK_CONFIG["bin_us"]
TIMES = range(0, WINDOW_US, BIN_US)
OCCUPANCY = "buffer-occupancy.csv"
THROUGHPUT = "memory-throughput.csv"


def _records(path, *fields):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream, strict=True)
        header = reader.fieldnames or []
        if len(set(header)) != len(header) or not set(fields) <= set(header):
            raise ValueError(f"{path}: missing or duplicate columns, expected {fields}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path}:{reader.line_num}: malformed record")
            try:
                values = tuple(Decimal(row[field]) for field in fields)
            except DecimalException as exc:
                raise ValueError(f"{path}:{reader.line_num}: invalid number") from exc
            if any(not value.is_finite() or value < 0 for value in values):
                raise ValueError(f"{path}:{reader.line_num}: invalid negative or nonfinite value")
            yield values


def _occupancy(path, memory):
    # Preserve the paper's event timestamps and take the last state at each instant.
    events = {0.0: 0}
    last = None
    previous = 0
    for time, allocated in _records(path, "time", f"allocated_{memory}_bytes"):
        if time < previous or allocated != allocated.to_integral_value():
            raise ValueError(f"{path}: unordered events or fractional byte count")
        previous = time
        time_us = float(time) * 1_000_000
        if time_us <= WINDOW_US:
            last = int(allocated)
            events[time_us] = last
    if last is None:
        raise ValueError(f"{path}: no occupancy events in the comparison window")
    events[float(WINDOW_US)] = last
    return events.items()


def _throughput(path):
    # Use exact decimal seconds at bin boundaries. Gaps before, between and
    # after the reported intervals contribute zero to the full-bin average.
    bins = [[Decimal(0), Decimal(0)] for _ in TIMES]
    divisor = Decimal(BIN_US * 1_000_000_000)
    previous = 0
    observed = False
    for start, end, read, write in _records(path, "start", "end", "read_rate", "write_rate"):
        if start < previous or end <= start:
            raise ValueError(f"{path}: invalid or overlapping throughput intervals")
        previous = end
        left = start * 1_000_000
        right = min(end * 1_000_000, WINDOW_US)
        while left < right:
            observed = True
            index = int(left // BIN_US)
            stop = min(right, (index + 1) * BIN_US)
            scale = (stop - left) / divisor
            bins[index][0] += read * scale
            bins[index][1] += write * scale
            left = stop
    if not observed:
        raise ValueError(f"{path}: no throughput intervals in the comparison window")
    return bins


def _publish(stage, output):
    occupancy, throughput = output / OCCUPANCY, output / THROUGHPUT
    for target in (occupancy, throughput):
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f"Expected a regular output file at {target}")
    # Roll back the first replacement if publishing the second table fails.
    backup = stage / "previous.csv"
    if occupancy.exists():
        backup.hardlink_to(occupancy)
    (stage / OCCUPANCY).replace(occupancy)
    try:
        (stage / THROUGHPUT).replace(throughput)
    except OSError:
        if backup.exists():
            backup.replace(occupancy)
        else:
            occupancy.unlink()
        raise


def summarize(source: Path, output: Path) -> None:
    if output.is_symlink():
        raise ValueError(f"Refusing to publish through a symlink: {output}")
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp)
        rates = {}
        with (stage / OCCUPANCY).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(("method", "memory", "time_us", "allocated_bytes"))
            for method in CROSSCHECK_METHODS:
                root = source / method
                suffix = f"star-sim-test-05-{method}.csv"
                log = root / "run.log"
                if log.exists() and "Simulation Done at sim time:" not in log.read_text(encoding="utf-8"):
                    raise ValueError(f"{log}: incomplete simulation")
                for memory in ("sram", "dram"):
                    path = root / memory / f"{memory}-buffer-usage-{suffix}"
                    writer.writerows((method, memory, t, n) for t, n in _occupancy(path, memory))
                rates[method] = _throughput(root / "dram" / f"dram-throughput-{suffix}")

        with (stage / THROUGHPUT).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            fields = [f"{bm}_dram_{op}_gbps" for bm in CROSSCHECK_METHODS for op in ("read", "write")]
            writer.writerow(["time_us", *fields])
            for i, t in enumerate(TIMES):
                values = [format(v.normalize(), "f") for bm in CROSSCHECK_METHODS for v in rates[bm][i]]
                writer.writerow([t, *values])
        _publish(stage, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Raw star-sim-motivation-02 directory.")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        summarize(args.source, args.output_dir)
    except (OSError, ValueError, csv.Error, DecimalException) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
