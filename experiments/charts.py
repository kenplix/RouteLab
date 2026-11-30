"""Comparison charts for an experiment summary (spec 5.6). Pure Matplotlib, no Qt.

Every function clears the axes first and draws only values from the summary.
"""

import math
from typing import Literal

from matplotlib.axes import Axes
from matplotlib.ticker import MaxNLocator

from core.algorithms import Algorithm
from experiments.metrics import ExperimentSummary
from experiments.runner import ALGORITHMS

DIJKSTRA_COLOR = "#1a73e8"  # blue
ASTAR_COLOR = "#8b5cf6"  # purple
ALGORITHM_COLORS = {Algorithm.DIJKSTRA: DIJKSTRA_COLOR, Algorithm.ASTAR: ASTAR_COLOR}
MISMATCH_COLOR = "#d93025"
MAX_LISTED_PAIRS = 10
FONT_SIZE = 8


def _style(ax: Axes, ylabel: str) -> None:
    ax.set_ylabel(ylabel, fontsize=FONT_SIZE)
    ax.tick_params(labelsize=FONT_SIZE)
    ax.spines[["top", "right"]].set_visible(False)


def _plot_algorithm_bars(ax: Axes, values: list[float], labels: list[str], ylabel: str) -> None:
    ax.clear()
    bars = ax.bar(
        [algorithm.value for algorithm in ALGORITHMS],
        values,
        color=[ALGORITHM_COLORS[algorithm] for algorithm in ALGORITHMS],
        width=0.6,
    )
    ax.bar_label(bars, labels, padding=2, fontsize=FONT_SIZE, fontweight="bold")
    ax.margins(y=0.15)
    ax.set_xlim(-0.8, 1.8)  # room for value labels wider than the bars
    _style(ax, ylabel)


def _format_ms(value: float) -> str:
    return f"{value:.1f} ms" if value >= 1 else f"{value:.3g} ms"


def plot_execution_time(
    ax: Axes, summary: ExperimentSummary | None, statistic: Literal["median", "mean"]
) -> None:
    ax.clear()
    if summary is None:
        return
    values = [getattr(summary.by_algorithm[a], f"{statistic}_time_ms") for a in ALGORITHMS]
    _plot_algorithm_bars(ax, values, [_format_ms(v) for v in values], "Time (ms)")


def plot_visited_nodes(ax: Axes, summary: ExperimentSummary | None) -> None:
    ax.clear()
    if summary is None:
        return
    values = [summary.by_algorithm[a].mean_visited_nodes for a in ALGORITHMS]
    _plot_algorithm_bars(ax, values, [f"{value:,.0f}" for value in values], "Visited Nodes")


def plot_route_lengths(ax: Axes, summary: ExperimentSummary | None) -> None:
    """Per-pair grouped bars in km; pairs that differ beyond the tolerance get a red outline."""
    ax.clear()
    if summary is None:
        return
    pair_numbers = [pair.pair_index for pair in summary.pairs]
    width = 0.4
    for offset, algorithm in zip((-width / 2, width / 2), ALGORITHMS):
        lengths = [pair.by_algorithm[algorithm].length_m for pair in summary.pairs]
        bars = ax.bar(
            [number + offset for number in pair_numbers],
            [math.nan if length is None else length / 1000 for length in lengths],
            width=width,
            color=ALGORITHM_COLORS[algorithm],
            label=algorithm.value,
        )
        for bar, pair in zip(bars, summary.pairs):
            if not pair.lengths_consistent:
                bar.set_edgecolor(MISMATCH_COLOR)
                bar.set_linewidth(1.5)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))
    ax.set_xlabel("Pair #", fontsize=FONT_SIZE)
    ax.margins(y=0.25)  # headroom for the legend
    ax.legend(loc="upper center", ncols=2, fontsize=FONT_SIZE, frameon=False)
    _style(ax, "Length (km)")


def length_comparison_text(summary: ExperimentSummary) -> tuple[bool, str]:
    """(all lengths consistent, message for the summary card)."""
    total = len(summary.pairs)
    if summary.all_lengths_consistent:
        return True, (
            f"Both algorithms found routes with the same length for all {total} pairs "
            "(within tolerance)."
        )
    listed = ", ".join(f"#{index}" for index in summary.inconsistent_pairs[:MAX_LISTED_PAIRS])
    if len(summary.inconsistent_pairs) > MAX_LISTED_PAIRS:
        listed += ", …"
    return False, (
        f"Route lengths differ for {len(summary.inconsistent_pairs)} of {total} pairs: {listed}"
    )
