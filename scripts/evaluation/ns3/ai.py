"""Readers and constants shared by the AI evaluation and appendix plots."""

from __future__ import annotations

import csv
import math
from pathlib import Path

from scripts.evaluation.ns3 import themis


GROUP_SIZE = 64
MESSAGE_SIZES = (32, 64, 128, 256)
TOPOLOGY = "8x16x8-400g"
METHODS = (
    ("bbm", "BBM"),
    ("dt", "DT-Hybrid"),
    (themis.key(themis.BASELINE), "Themis"),
    ("occamy", "Occamy-Hybrid"),
    ("pushout", "LQD-Hybrid"),
)
# The extra Figure 29 runs provide completion records without switch loss data.
CCT_ONLY_METHODS = set(themis.METHODS) - {key for key, _ in METHODS}


def scenario_name(message_size: int | str) -> str:
    return f"alltoallv-leaf-balanced{GROUP_SIZE}-skew08-msg{message_size}mb"


def summary(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        fields = set(reader.fieldnames or ())
        required = {
            "topology", "scenario", "bm", "group_size", "message_size_mb",
            "status", "avg_jct_ns", "max_jct_ns",
            "avg_switch_loss_rate", "worst_switch_loss_rate",
        }
        missing = sorted(required - fields)
        if missing or len(fields) != len(reader.fieldnames or ()):
            raise ValueError(f"{path}: missing or duplicate fields {missing}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"{path}: summary is empty")
    return rows


def rows(path: Path, methods) -> dict[tuple[int, str], dict[str, str]]:
    selected = {}
    scenarios = {scenario_name(size): size for size in MESSAGE_SIZES}
    for number, row in enumerate(summary(path), 2):
        scenario = row["scenario"]
        method = row["bm"]
        if row["topology"] != TOPOLOGY or scenario not in scenarios or method not in methods:
            continue
        size = scenarios[scenario]
        key = (size, method)
        if key in selected:
            raise ValueError(f"{path}:{number}: duplicate {scenario}/{method}")
        cct_only = row["status"] == "CCT_ONLY" and method in CCT_ONLY_METHODS
        if None in row or None in row.values() or (row["status"] != "OK" and not cct_only):
            raise ValueError(f"{path}:{number}: status is not OK")
        try:
            group = int(row["group_size"])
            message_size = int(row["message_size_mb"])
            avg_jct = float(row["avg_jct_ns"])
            max_jct = float(row["max_jct_ns"])
            if not cct_only:
                avg_loss = float(row["avg_switch_loss_rate"])
                worst_loss = float(row["worst_switch_loss_rate"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{path}:{number}: invalid numeric summary field") from exc
        if group != GROUP_SIZE or message_size != size:
            raise ValueError(f"{path}:{number}: invalid scenario dimensions")
        if not 0 < avg_jct <= max_jct < math.inf:
            raise ValueError(f"{path}:{number}: invalid completion times")
        if not cct_only and not 0 <= avg_loss <= worst_loss <= 1:
            raise ValueError(f"{path}:{number}: invalid switch loss rates")
        selected[key] = row
    for size in MESSAGE_SIZES:
        for method in methods:
            if (size, method) not in selected:
                raise ValueError(f"{path}: missing {size} MB/{method}")
    return selected


def normalized(rows, metric, baseline, methods):
    """Normalize a completion-time metric against a matching baseline row."""
    return {
        bm: [float(rows[size, bm][metric]) / float(rows[size, baseline][metric])
             for size in MESSAGE_SIZES]
        for bm in methods
    }
