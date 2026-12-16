"""Shared publication palette, marks, annotations and page geometry."""

from pathlib import Path

import matplotlib as mpl
from matplotlib.markers import CapStyle, JoinStyle, MarkerStyle

STYLE_PATH = Path(__file__).with_name("paper.mplstyle")
fixed_canvas_margins = {"left": 0.20, "right": 0.94, "bottom": 0.20, "top": 0.95}

# Keep this order stable across line, bar and stacked plots.
ROSE, BLUE, GREEN, ORANGE = "#A8385E", "#3874B0", "#00A000", "#F25900"
PLUM, GOLD, BLACK, GRAY = "#500050", "#FFB700", "#000000", "#808080"
INITIAL_COLORS = (ROSE, BLUE, GREEN, ORANGE, PLUM, GOLD, BLACK, GRAY)

# Event markers and shaded phases in the FPGA panels.
DROP_FACE = "#FFE6E6"
PHASE_FACE = "#FFF0B8"
PHASE_TEXT = "#3F3F3F"
CALLOUT_FACE = "#FFF2B2"
CALLOUT_TEXT = "#806000"
RESERVE_FACE = "#DCEAF7"
RESERVE_TEXT = "#356F9F"
ACCUMULATION_FACE = "#FFF7D6"
SRAM_ARROW = "#3978B5"
BANDWIDTH_TEXT = "#5F5F5F"
TESTBED_ANNOTATION_FONT_SIZE = 28


def get_marker_style(marker):
    return MarkerStyle(marker, joinstyle=JoinStyle.round, capstyle=CapStyle.round)


def _marker(marker, **kwargs):
    return {"marker": get_marker_style(marker), "markevery": 1, **kwargs}


markerstyles = (
    _marker("o", markersize=15, markerfacecolor="White"),
    _marker("s", markerfacecolor="White"),
    _marker("x"),
    _marker(">", markersize=15),
    _marker("+", markersize=20, markerfacecolor="White"),
    _marker("*", markersize=20),
    _marker("d", markersize=12),
)

INITIAL_FILLSTYLES = (
    {"linewidth": 2, "facecolor": ROSE, "edgecolor": ROSE},
    {"linewidth": 2, "facecolor": "#A0A0A0", "edgecolor": "#A0A0A0"},
    *(
        {"linewidth": 2, "edgecolor": color, "fill": False, "hatch": hatch}
        for color, hatch in zip(
            (BLUE, GREEN, ORANGE, PLUM, GOLD, GRAY),
            ("////", r"//\\", "--", "/.", "xx", ".."),
        )
    ),
)


def _palette(keys, skip_first_color):
    palette = INITIAL_COLORS[1:] if skip_first_color else INITIAL_COLORS
    if len(set(keys)) != len(keys):
        raise ValueError("comparison series must be unique")
    if len(keys) > len(palette):
        raise ValueError("shared comparison styles exhausted")
    return palette


def comparison_line_styles(series_order, *, skip_first_color=True):
    keys = tuple(series_order)
    palette = _palette(keys, skip_first_color)
    return {key: {"color": color, "linestyle": "-"} for key, color in zip(keys, palette)}


def comparison_bar_styles(method_order, *, skip_first_color=True):
    keys = tuple(method_order)
    palette = _palette(keys, skip_first_color)
    return {
        key: dict(template, facecolor=color, edgecolor=color)
        for key, color, template in zip(keys, palette, INITIAL_FILLSTYLES)
    }


def bandwidth_capacity_reference_style():
    return {
        "color": ROSE,
        "linestyle": "--",
        "linewidth": mpl.rcParams["lines.linewidth"],
        "zorder": 100,
    }


def testbed_yellow_callout_style():
    return {
        "fontsize": TESTBED_ANNOTATION_FONT_SIZE,
        "color": CALLOUT_TEXT,
        "bbox": {
            "boxstyle": "round,pad=0.25",
            "facecolor": CALLOUT_FACE,
            "edgecolor": GOLD,
            "linewidth": 1.1,
            "alpha": 0.90,
        },
        "arrowprops": {"arrowstyle": "->", "color": CALLOUT_TEXT, "linewidth": 1.4},
    }


def window_average_overlay_styles():
    """Black connector and circular markers for bar overlays."""
    return {
        "line": {"color": "black", "linestyle": "-",
                 "linewidth": mpl.rcParams["lines.linewidth"], "zorder": 101},
        "point": {"marker": "o", "linestyle": "None",
                  "markersize": mpl.rcParams["lines.markersize"],
                  "markeredgecolor": "black", "markerfacecolor": "white",
                  "markeredgewidth": mpl.rcParams["lines.markeredgewidth"], "zorder": 102},
    }
