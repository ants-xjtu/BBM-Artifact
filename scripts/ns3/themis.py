"""Themis parameter comparisons shared by backbone and AI plots."""

import copy

import matplotlib.pyplot as plt

from scripts.common import plotting as myplot


BASELINE = (8, 0.25)
ORIGINAL = "themis"
GROUPS = {
    "fixed-in0p25": tuple((out, 0.25) for out in (2, 4, 8, 16)),
    "fixed-out8": tuple((8, inp) for inp in (0.125, 0.25, 0.5, 1.0)),
    "fixed-ratio32": ((4, 0.125), BASELINE, (16, 0.5)),
    "varying-ratio": ((2, 1.0), (4, 0.5), BASELINE, (16, 0.125)),
}
PLOTTED_PAIRS = tuple(dict.fromkeys(pair for pairs in GROUPS.values() for pair in pairs))


def key(pair):
    """Translate a paper label to the BM identifier used by the simulator."""
    if pair == ORIGINAL:
        return ORIGINAL
    out, inp = pair
    return f"themis-sbm-o{out:g}-i{inp:g}".replace(".", "p")


def legend_label(pair):
    if pair == ORIGINAL:
        return "Original Themis"
    return f"Themis-sbm ({pair[0]:g}/{pair[1]:g})"


METHODS = (ORIGINAL, *(key(pair) for pair in PLOTTED_PAIRS))


def comparison_styles(pairs, metric):
    """Use the shared styles and keep the 8/0.25 style across all panels."""
    pairs = tuple(pairs)
    factory = (
        myplot.comparison_bar_styles
        if metric == "ai64-max-cct"
        else myplot.comparison_line_styles
    )
    if BASELINE in pairs:
        style_order = (
            ORIGINAL,
            BASELINE,
            *(pair for pair in pairs if pair not in (ORIGINAL, BASELINE)),
        )
    else:
        style_order = pairs
    shared_styles = factory(style_order, skip_first_color=False)
    if metric != "ai64-max-cct":
        for index, pair in enumerate(style_order):
            shared_styles[pair].update(copy.deepcopy(myplot.markerstyles[index]))
    else:
        # Override positional defaults with the semantic shared fill style,
        # including solid fill and no hatch when the template omits them.
        for style in shared_styles.values():
            style.setdefault("hatch", "")
            style.setdefault("fill", True)
    return {pair: shared_styles[pair] for pair in pairs}


def build_figure(values, group, x, metric):
    pairs = (ORIGINAL, *GROUPS[group])
    ai = metric == "ai64-max-cct"
    styles = comparison_styles(pairs, metric)
    if ai:
        plot = myplot.BarPlot()
        for pair in pairs:
            plot.insert_yvals(values[key(pair)],
                              label=legend_label(pair), **styles[pair])
        plot.plot(xlabels=[str(v) for v in x])
    else:
        plot = myplot.LinePointPlot()
        for pair in pairs:
            plot.plot(x, values[key(pair)],
                      label=legend_label(pair), **styles[pair])
        plot.ax.set_xlim(min(x) - 3, max(x) + 3)
        plot.ax.set_xticks(x, [str(v) for v in x])
    plot.ax.set_xlabel("Message Size (MB)" if ai else r"Load (\%)")
    plot.ax.set_ylabel("Normalized CCT" if ai else r"Packet Loss Rate (\%)")
    myplot.comparison_y_ticks(plot.ax, nbins=5)
    all_y = [v for pair in pairs for v in values[key(pair)]]
    lower, upper = min(0, min(all_y)), max(all_y)
    span = upper - lower or 1
    plot.ax.set_ylim(lower - (0.08 * span if lower < 0 else 0),
                     upper + span)
    plot.fig.subplots_adjust(**myplot.fixed_canvas_margins)
    legend = myplot.comparison_legend(plot.ax)
    # Reserve only the data-dependent vertical space needed by the shared legend.
    plot.fig.canvas.draw()
    legend_bottom = legend.get_window_extent(plot.fig.canvas.get_renderer()).y0
    safe_fraction = (legend_bottom - plot.ax.bbox.y0) / plot.ax.bbox.height - 0.03
    if safe_fraction > 0 and upper > plot.ax.get_ylim()[0]:
        bottom = plot.ax.get_ylim()[0]
        plot.ax.set_ylim(bottom, bottom + (upper - bottom) / safe_fraction)
    return plot.fig


def render_sweep(values, x, metric, output):
    """Draw the four parameter comparisons from already selected curves."""
    names = {group: f"themis-selection-{group}-{metric}.pdf" for group in GROUPS}
    with myplot.aligned_exports((tuple(names.values()),)):
        for group, name in names.items():
            fig = build_figure(values, group, x, metric)
            try:
                myplot.savefig(fig, output / name, fixed_canvas=True)
            finally:
                plt.close(fig)
