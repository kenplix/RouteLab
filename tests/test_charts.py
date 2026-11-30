from dataclasses import replace

import pytest
from matplotlib.figure import Figure

from experiments.charts import (
    ASTAR_COLOR,
    DIJKSTRA_COLOR,
    MISMATCH_COLOR,
    length_comparison_text,
    plot_execution_time,
    plot_route_lengths,
    plot_visited_nodes,
)


@pytest.fixture
def ax():
    return Figure().add_subplot()


def heights(ax):
    return [patch.get_height() for patch in ax.patches]


def colors(ax):
    return [patch.get_facecolor() for patch in ax.patches]


def hex_to_rgba(value):
    return tuple(int(value[i : i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,)


@pytest.mark.parametrize(("statistic", "expected"), [("median", (12.6, 6.1)), ("mean", (14.0, 7.0))])
def test_execution_time_bars(ax, make_summary, statistic, expected):
    plot_execution_time(ax, make_summary(), statistic)
    assert heights(ax) == pytest.approx(expected)
    assert colors(ax) == [hex_to_rgba(DIJKSTRA_COLOR), hex_to_rgba(ASTAR_COLOR)]
    assert [t.get_text() for t in ax.texts] == [f"{expected[0]:.1f} ms", f"{expected[1]:.1f} ms"]
    assert ax.get_ylabel() == "Time (ms)"


def test_small_times_keep_precision(ax, make_summary):
    summary = make_summary()
    by_algorithm = {a: replace(s, median_time_ms=0.0523) for a, s in summary.by_algorithm.items()}
    plot_execution_time(ax, replace(summary, by_algorithm=by_algorithm), "median")
    assert ax.texts[0].get_text() == "0.0523 ms"


def test_visited_nodes_bars(ax, make_summary):
    plot_visited_nodes(ax, make_summary())
    assert heights(ax) == pytest.approx([602, 270])
    assert [t.get_text() for t in ax.texts] == ["602", "270"]
    assert colors(ax) == [hex_to_rgba(DIJKSTRA_COLOR), hex_to_rgba(ASTAR_COLOR)]
    assert ax.get_ylabel() == "Visited Nodes"


def test_route_lengths_one_group_per_pair(ax, make_summary):
    plot_route_lengths(ax, make_summary(pairs=7))
    assert len(ax.patches) == 14
    assert heights(ax)[:7] == pytest.approx([i for i in range(1, 8)])  # km
    assert {p.get_edgecolor() for p in ax.patches} == {(0.0, 0.0, 0.0, 0.0)}


def test_route_lengths_highlight_inconsistent_pairs(ax, make_summary):
    plot_route_lengths(ax, make_summary(pairs=4, differing=(2,)))
    outlined = [i for i, p in enumerate(ax.patches) if p.get_edgecolor() == hex_to_rgba(MISMATCH_COLOR)]
    assert outlined == [1, 5]  # pair 2 of both algorithms


def test_plots_redraw_from_scratch_and_none_draws_nothing(ax, make_summary):
    plot_visited_nodes(ax, make_summary())
    plot_visited_nodes(ax, make_summary())
    assert len(ax.patches) == 2
    for plot in (plot_visited_nodes, plot_route_lengths, lambda a, s: plot_execution_time(a, s, "mean")):
        plot(ax, None)
        assert not ax.patches and not ax.texts


def test_length_text_consistent_uses_actual_pair_count(make_summary):
    assert length_comparison_text(make_summary(pairs=50)) == (
        True,
        "Both algorithms found routes with the same length for all 50 pairs (within tolerance).",
    )
    assert "all 10 pairs" in length_comparison_text(make_summary(pairs=10))[1]


def test_length_text_lists_differing_pairs(make_summary):
    assert length_comparison_text(make_summary(pairs=50, differing=(3, 17))) == (
        False,
        "Route lengths differ for 2 of 50 pairs: #3, #17",
    )


def test_length_text_lists_at_most_ten_pairs(make_summary):
    consistent, text = length_comparison_text(make_summary(pairs=20, differing=tuple(range(1, 16))))
    assert not consistent
    assert text == "Route lengths differ for 15 of 20 pairs: " + ", ".join(f"#{i}" for i in range(1, 11)) + ", …"
