"""Shared ns-3 workload and method configuration for runs and plots."""

from __future__ import annotations

from pathlib import Path


BACKBONE = ("mawi-trace", "sndlib")
MOTIVATION = "star-sim-motivation-02"

BACKBONE_PATHS = {
    "sndlib": Path("sndlib-traffic-matrix") /
              "brain/20120901-0000-group_weighted-grouped-50G-ports-128-epoch-sum-720-epoch-400us",
    "mawi-trace": Path("mawi-trace/50G-400us-400us-timeslice-400us/prefix-ecmp-8way"),
}

BACKBONE_LOADS = tuple(range(20, 100, 10))
BACKBONE_FIGURE_14_Y_MAX = 23.83485

THEMIS_BASELINE = (8, 0.25)
THEMIS_ORIGINAL = "themis"
THEMIS_GROUPS = {
    "fixed-in0p25": tuple((out, 0.25) for out in (2, 4, 8, 16)),
    "fixed-out8": tuple((8, inp) for inp in (0.125, 0.25, 0.5, 1.0)),
    "fixed-ratio32": ((4, 0.125), THEMIS_BASELINE, (16, 0.5)),
    "varying-ratio": ((2, 1.0), (4, 0.5), THEMIS_BASELINE, (16, 0.125)),
}
THEMIS_PLOTTED_PAIRS = tuple(dict.fromkeys(pair for pairs in THEMIS_GROUPS.values() for pair in pairs))


def themis_key(pair):
    """Translate a paper label to the simulator BM identifier."""
    if pair == THEMIS_ORIGINAL:
        return THEMIS_ORIGINAL
    out, inp = pair
    return f"themis-sbm-o{out:g}-i{inp:g}".replace(".", "p")


THEMIS_METHODS = (THEMIS_ORIGINAL, *(themis_key(pair) for pair in THEMIS_PLOTTED_PAIRS))
SELECTED_THEMIS = themis_key(THEMIS_BASELINE)

BACKBONE_METHODS = {
    "bbm": "BBM",
    "dt": "DT-Hybrid",
    SELECTED_THEMIS: "Themis",
    "occamy": "Occamy-Hybrid",
    "pushout": "LQD-Hybrid",
}
ABLATION_METHODS = {
    "bbm": "DT+Parallel+Proactive+Efficiency (BBM)",
    "bbm-bandwidth-agnostic": "DT+Parallel+Proactive",
    "dt-spill": "DT+Parallel",
    "dt": "DT",
}

AI_GROUP_SIZE = 64
AI_MESSAGE_SIZES = (32, 64, 128, 256)
AI_TOPOLOGY = "8x16x8-400g"
AI_METHODS = (
    ("bbm", "BBM"),
    ("dt", "DT-Hybrid"),
    (SELECTED_THEMIS, "Themis"),
    ("occamy", "Occamy-Hybrid"),
    ("pushout", "LQD-Hybrid"),
)


def ai_scenario_name(message_size: int | str) -> str:
    return f"alltoallv-leaf-balanced{AI_GROUP_SIZE}-skew08-msg{message_size}mb"


def methods_for(group: str, workload: str) -> tuple[str, ...]:
    """Return the full BM set for one top-level task."""
    if group == "themis-sweep":
        if workload not in (*BACKBONE, "leaf-spine-ai"):
            raise ValueError(f"unsupported Themis workload: {workload}")
        return THEMIS_METHODS
    if group != "ns3-main":
        raise ValueError(f"unsupported ns-3 task group: {group}")
    if workload in BACKBONE:
        return tuple(dict.fromkeys((*BACKBONE_METHODS, *ABLATION_METHODS)))
    if workload == "leaf-spine-ai":
        return tuple(key for key, _ in AI_METHODS)
    raise ValueError(f"unsupported ns-3 workload: {workload}")
