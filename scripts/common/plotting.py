"""Drawing, legend layout and aligned PDF export for the paper panels."""

import copy
import io
import os
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfFile, RendererPdf
from matplotlib.texmanager import TexManager
from matplotlib.transforms import Bbox

from .styles import (
    INITIAL_COLORS, INITIAL_FILLSTYLES, STYLE_PATH, TESTBED_ANNOTATION_FONT_SIZE,
    bandwidth_capacity_reference_style, comparison_bar_styles, comparison_line_styles,
    fixed_canvas_margins, get_marker_style, markerstyles, testbed_yellow_callout_style,
    window_average_overlay_styles,
)


@contextmanager
def paper_panel_context(enabled=True):
    """Apply the paper's Matplotlib defaults for one render."""
    if enabled:
        with plt.style.context(str(STYLE_PATH)):
            yield
    else:
        yield


def paper_panel(func):
    """Decorate one renderer with a scoped copy of ``paper.mplstyle``."""

    @wraps(func)
    def render_with_paper_panel(*args, **kwargs):
        with paper_panel_context():
            return func(*args, **kwargs)

    return render_with_paper_panel


def tex_line_metrics(text, fontsize):
    """Return the line height and extra gap above it in points."""
    # Matplotlib's TeX layout ignores Text.linespacing. The paper's 1.2
    # spacing adds 20% of the lower line's ascent, preserving its descent.
    _, height, descent = TexManager.get_text_width_height_descent(text, fontsize)
    return height, 0.2 * (height - descent)


def comparison_y_ticks(ax, *, nbins=9):
    """Keep tick density independent of the font settings active at export."""
    ax.locator_params(axis="y", nbins=nbins)


def wrap_legend_labels(ax, *, width_fraction=1.0):
    """Wrap long additive labels to the shared fixed-canvas plotting width.

    Preserve inherited legend typography and placement, and break before plus
    signs so component names remain intact at publication size.
    """
    legend = ax.get_legend()
    if legend is None:
        return
    ax.figure.canvas.draw()
    renderer = ax.figure.canvas.get_renderer()
    texts = legend.get_texts()
    if not texts:
        return
    overhead = legend.get_window_extent(renderer).width - max(
        text.get_window_extent(renderer).width for text in texts)
    canvas_width = ax.figure.bbox.width * (
        fixed_canvas_margins['right'] - fixed_canvas_margins['left'])
    available = min(ax.get_window_extent(renderer).width, canvas_width) * width_fraction - overhead
    for text in texts:
        label = text.get_text()
        parts = label.split('+')
        lines = [parts[0]]
        for part in parts[1:]:
            candidate = lines[-1] + '+' + part
            width, _, _ = renderer.get_text_width_height_descent(
                candidate, text.get_fontproperties(), ismath=False)
            if width > available:
                lines.append('+' + part)
            else:
                lines[-1] = candidate
        text.set_text('\n'.join(lines))


def comparison_legend(ax, *, handles=None, labels=None, fit_inside=False):
    """Lay out short comparison labels in columns without local overrides.

    Typography, placement, spacing and frame remain inherited from the paper
    style. Long labels retain the default single-column layout.
    """
    if handles is None or labels is None:
        handles, labels = ax.get_legend_handles_labels()
    columns = 2 if len(labels) > 2 else 1
    legend = ax.legend(handles, labels, ncols=columns)
    if fit_inside:
        # Keep the inherited font size; compact handles and spacing to fit.
        for handle_length, column_spacing in ((1.2, 1.0), (0.8, 0.6)):
            legend = ax.legend(handles, labels, ncols=columns, loc="upper center",
                               handlelength=handle_length, columnspacing=column_spacing)
            ax.figure.canvas.draw()
            renderer = ax.figure.canvas.get_renderer()
            if legend.get_window_extent(renderer).width <= ax.get_window_extent(renderer).width * 0.98:
                break
        else:
            legend = ax.legend(handles, labels, ncols=1, loc="upper center")
        return legend
    if columns == 2:
        ax.figure.canvas.draw()
        renderer = ax.figure.canvas.get_renderer()
        if legend.get_window_extent(renderer).width > ax.get_window_extent(renderer).width:
            # Shorten sample lines before falling back to a tall single column.
            legend = ax.legend(handles, labels, ncols=2, handlelength=1.2)
            ax.figure.canvas.draw()
            if legend.get_window_extent(renderer).width > ax.get_window_extent(renderer).width:
                legend = ax.legend(handles, labels, ncols=1)
    return legend


def inside_bar_comparison_legend(ax):
    """Choose one or two legend columns inside axes with minimal bar headroom.

    Preserve row-major method order and inherited typography. Only raise the
    zero-based y limit when a bar beneath the legend needs additional clearance.
    """
    ax.figure.subplots_adjust(**fixed_canvas_margins)
    handles, labels = ax.get_legend_handles_labels()
    bars = [bar for container in ax.containers for bar in container
            if hasattr(bar, 'get_height')]
    maximum = max((bar.get_height() for bar in bars), default=0)
    baseline_upper = maximum * 1.15 if maximum else 1

    def place(columns):
        order = [i for column in range(columns)
                 for i in range(column, len(labels), columns)]
        return ax.legend(
            [handles[i] for i in order], [labels[i] for i in order],
            ncols=columns, loc="upper right", handlelength=1.2,
            columnspacing=0.8, labelspacing=0.3,
        )

    choices = []
    for columns in (1, 2):
        ax.set_ylim(0, baseline_upper)
        legend = place(columns)
        ax.figure.canvas.draw()
        renderer = ax.figure.canvas.get_renderer()
        box = legend.get_window_extent(renderer)
        axes_box = ax.get_window_extent(renderer)
        if box.x0 < axes_box.x0 or box.y0 <= axes_box.y0:
            continue
        fraction = (box.y0 - axes_box.y0) / axes_box.height - 0.025
        under_legend = [bar.get_height() for bar in bars
                        if bar.get_window_extent(renderer).x1 >= box.x0 - 3
                        and bar.get_window_extent(renderer).x0 <= box.x1 + 3]
        upper = max(baseline_upper, max(under_legend, default=0) / fraction)
        choices.append((upper, columns))
    upper, columns = min(choices)
    ax.set_ylim(0, upper)
    return place(columns)


def compact_line_legend(ax):
    """Wrap additive method labels into a compact legend over sparse curves.

    Keep the shared legend typography and automatic placement; wrapping to
    two thirds of the axes leaves space for high values at the right edge.
    """
    wrap_legend_labels(ax, width_fraction=0.65)
    for text in ax.get_legend().get_texts():
        text.set_text(text.get_text().replace(" (", "\n("))


# A context-local export batch never changes unrelated callers or rcParams.
_ALIGNED_EXPORTS = ContextVar("aligned_exports", default=None)


def _pdf_content_bbox(fig, bbox_extra_artists=None):
    """Measure content with PDF font metrics in the original figure coordinates."""
    original_dpi = fig.dpi
    pdf = PdfFile(io.BytesIO())
    try:
        width, height = fig.get_size_inches()
        fig.set_dpi(72)
        pdf.newPage(width, height)
        renderer = RendererPdf(pdf, original_dpi, height, width)
        fig.draw(renderer)
        return fig.get_tightbbox(renderer, bbox_extra_artists=bbox_extra_artists).frozen()
    finally:
        fig.set_dpi(original_dpi)
        pdf.close()


@contextmanager
def aligned_exports(groups, *, fixed_canvas=True):
    """Batch PDF basenames into groups sharing axes geometry and tight bounds.

    Existing renderers may close their figures after calling ``savefig``; the
    batch retains figure references and the export-time style until flush.
    Unlisted files keep the normal independent crop. Each group must be complete.
    Set fixed_canvas=False to preserve the shared style's native subplot
    geometry, as used by the Motivation renderers.
    """
    groups = tuple(tuple(group) for group in groups)
    names = [name for group in groups for name in group]
    if not groups or any(len(group) < 2 for group in groups):
        raise ValueError("each aligned group needs at least two PDF names")
    if len(names) != len(set(names)) or any(Path(n).suffix.lower() != '.pdf' for n in names):
        raise ValueError("aligned groups require unique PDF basenames")
    if _ALIGNED_EXPORTS.get() is not None:
        raise ValueError("aligned export contexts cannot be nested")
    pending = {}
    token = _ALIGNED_EXPORTS.set((set(names), pending))
    try:
        yield
        missing = set(names) - pending.keys()
        if missing:
            raise ValueError("incomplete aligned export group: " + ', '.join(sorted(missing)))
        exports = []
        for group in groups:
            bounds = []
            geometry = None
            for name in group:
                fig, output, kwargs, rc = pending[name]
                with mpl.rc_context(rc):
                    if fixed_canvas:
                        fig.subplots_adjust(**fixed_canvas_margins)
                    box = _pdf_content_bbox(fig, kwargs.get("bbox_extra_artists"))
                    current = (tuple(fig.get_size_inches()),
                               tuple(tuple(ax.get_position().bounds) for ax in fig.axes))
                    if geometry is not None and current != geometry:
                        raise ValueError("aligned panels require identical canvas and axes geometry")
                    geometry = current
                    bounds.append(box)
            shared = Bbox.union(bounds)
            exports.extend((pending[name], shared) for name in group)
        for (fig, output, kwargs, rc), shared in exports:
            with mpl.rc_context(rc):
                fig.savefig(str(output), **dict(kwargs, bbox_inches=shared, pad_inches=0))
    finally:
        _ALIGNED_EXPORTS.reset(token)


def savefig(fig, output, fixed_canvas=False, *, pdf_size_decimals=None, **kwargs):
    """Export all visible content with no added outer padding.

    ``fixed_canvas`` retains the shared subplot layout for existing callers,
    but the exported page is always cropped to content.  Panel page dimensions
    may therefore differ when their labels or legends have different extents.
    For individual PDFs, pdf_size_decimals rounds the page size in points
    without moving the lower-left corner of the content.
    """
    if fixed_canvas:
        fig.subplots_adjust(**fixed_canvas_margins)

    batch = _ALIGNED_EXPORTS.get()
    if batch is not None and isinstance(output, (str, os.PathLike)) and Path(output).name in batch[0]:
        name = Path(output).name
        if name in batch[1]:
            raise ValueError("duplicate aligned export: " + name)
        batch[1][name] = (fig, output, dict(kwargs), copy.deepcopy(dict(mpl.rcParams)))
        return
    box = 'tight'
    if pdf_size_decimals is not None:
        box = _pdf_content_bbox(fig, kwargs.get("bbox_extra_artists"))
        box.x1 = box.x0 + round(box.width * 72, pdf_size_decimals) / 72
        box.y1 = box.y0 + round(box.height * 72, pdf_size_decimals) / 72
    kwargs.update(bbox_inches=box, pad_inches=0)
    fig.savefig(os.fspath(output) if isinstance(output, (str, os.PathLike)) else output, **kwargs)


class Plot:
    ''' Plot figures with matplotlib

    Attributes:
        fig, ax: Figure and Axes objects of matplotlib
    '''

    def __init__(self, nplots=1):
        plt.style.use(str(STYLE_PATH))
        self.fig, axes = plt.subplots(nrows=nplots, ncols=1, sharex=True)
        if nplots == 1:
            self.axes = (axes, )
        else:
            self.axes = axes
        self.ax = self.axes[0]
        self.set_ax_style()

    def set_ax_style(self):
        for ax in self.axes:
            ax.minorticks_on()
            ax.grid(
                visible=True, axis='both', which='major',
                ls=(0, (0.2, 2)),
                linewidth=mpl.rcParams['grid.linewidth'],
                alpha=0.8,
            )

    def get_plot_args(self, axid=0):
        return {'zorder': 100}


class LinePlot(Plot):
    ''' Plot lines

    Attributes:
        n_lines: # of plotted lines
        colors: A list of line colors
    '''

    def __init__(self, nplots=1):
        super().__init__(nplots)
        self.n_lines = [0] * len(self.axes)
        self.colors = INITIAL_COLORS

    def get_plot_args(self, axid=0):
        ''' Get plotting arguments
        '''
        plot_args = super().get_plot_args(axid)
        if self.n_lines[axid] < len(self.colors):
            plot_args['color'] = self.colors[self.n_lines[axid]]
        return plot_args

    def plot(self, x, y, axid=0, **kwargs):
        ''' Plot data

        Args:
            x, y: A list of values for plotting
        '''
        plot_args = self.get_plot_args(axid)
        plot_args.update(kwargs)
        lines = self.axes[axid].plot(x, y, **plot_args)
        self.n_lines[axid] += 1
        if 'label' in plot_args:
            self.axes[axid].legend()
        return lines

    def set_colors(self, colors):
        self.colors = copy.deepcopy(colors)


class LinePointPlot(LinePlot):
    ''' Plot data with line points

    Attributes:
        markerstyles:
            A list of marker styles.
            Each item is a dictionary representing the marker-style-related
            arguments passed to the plot function.
    '''

    def __init__(self, nplots=1):
        super().__init__(nplots)
        self.markerstyles = copy.deepcopy(markerstyles)

    def get_plot_args(self, axid=0):
        ''' Get plotting arguments
        '''
        plot_args = super().get_plot_args(axid)
        if self.n_lines[axid] < len(self.markerstyles):
            plot_args.update(self.markerstyles[self.n_lines[axid]])
        return plot_args


class StackPlot(Plot):
    def plot(self, x, *ys, labels=(), axid=0, **kwargs):
        plot_args = {}
        if len(INITIAL_COLORS) < len(ys) and 'colors' not in kwargs:
            print(
                '[Warning] It\'s better to provide the color argument.'
                'Build-in color types are too few.',
            )
        plot_args['colors'] = INITIAL_COLORS[:len(ys)]
        plot_args['alpha'] = 0.8
        plot_args.update(kwargs)
        stacks = self.axes[axid].stackplot(
            x, *ys,
            labels=labels,
            **plot_args,
        )
        yval = (0, ) * len(ys[0])
        for y, color in zip(ys, plot_args['colors']):
            yval = np.sum((yval, y), axis=0)
            self.axes[axid].plot(x, yval, color=color)
        self.ax.legend()
        return stacks


class BarPlot(Plot):
    ''' Plot bars

    Attributes:
        n_groups: # of groups
        yvals: A list of y values
        n_bars: # of bars per group (# of xvals)
    '''

    def __init__(self):
        super().__init__(1)
        self.n_groups = 0
        self.yvals = []
        self.plot_args = []
        self.n_bars = -1
        self.total_bar_width = 0.8

    def get_plot_args(self):
        ''' Get plotting arguments
        '''
        plot_args = super().get_plot_args(0)
        plot_args.update(INITIAL_FILLSTYLES[self.n_groups])
        plot_args['capstyle'] = 'round'
        plot_args['joinstyle'] = 'round'
        return plot_args

    def insert_yvals(self, yvals, **plot_kwargs):
        ''' Insert y values (bar heights)
        This does not actually plot.
        As plotting needs to know the number of groups

        Args:
            yvals: A list of y values
            plot_kwargs: args for plotting
        '''
        self.yvals.append(yvals)
        plot_args = self.get_plot_args()
        plot_args.update(plot_kwargs)
        self.plot_args.append(plot_args)
        self.n_groups += 1
        if self.n_bars < 0:
            self.n_bars = len(yvals)
        if self.n_bars != len(yvals):
            print('ERROR: Number of y values does not consistent.')

    def plot(self, xlabels=None, **kwargs):
        ''' Plotting data

        Args:
            xlabels: A list of labels to show on x axis
            kwargs: global plotting args
        '''
        barcontainers = []
        self.bar_width = self.total_bar_width / self.n_groups
        xval = np.arange(self.n_bars)
        for idx in range(0, self.n_groups):
            yval = self.yvals[idx]
            plot_args = self.plot_args[idx]
            plot_args.update(kwargs)
            container = self.ax.bar(
                xval+idx*self.bar_width, yval,
                width=0.8*self.bar_width,
                **plot_args,
            )
            barcontainers.append(container)
            if 'label' in plot_args:
                self.ax.legend()
        if xlabels is not None:
            self.set_xticklabels(xlabels)
        return barcontainers

    def set_xticklabels(self, labels, **kwargs):
        ''' Plotting data

        Args:
            labels: A list of labels to show on x axis
            kwargs: other arguments
        '''
        xval = np.arange(len(labels))
        locs = xval + (self.n_groups - 1) * self.bar_width / 2
        self.ax.set_xticks(locs, labels, **kwargs)
