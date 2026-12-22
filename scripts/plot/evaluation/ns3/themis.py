"""Themis identifiers re-exported for evaluation and appendix readers."""

from scripts.experiments.ns3.config import (
    THEMIS_BASELINE as BASELINE,
    THEMIS_GROUPS as GROUPS,
    THEMIS_METHODS as METHODS,
    THEMIS_ORIGINAL as ORIGINAL,
    THEMIS_PLOTTED_PAIRS as PLOTTED_PAIRS,
    themis_key as key,
)


def legend_label(pair):
    if pair == ORIGINAL:
        return "Original Themis"
    return f"Themis-sbm ({pair[0]:g}/{pair[1]:g})"
