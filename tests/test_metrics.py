from datetime import datetime, timezone

import pytest

from core.algorithms import Algorithm
from core.viewport import Bounds
from experiments.metrics import LENGTH_ABS_TOL, lengths_match, summarize
from experiments.runner import ExperimentConfig, ExperimentResult, ExperimentSnapshot, RunRecord

D, A = Algorithm.DIJKSTRA, Algorithm.ASTAR
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def make_result(records, pairs):
    snapshot = ExperimentSnapshot(
        map_file="grid.osm",
        map_sha256="0" * 64,
        crs="EPSG:32610",
        bounds=Bounds(0, 0, 100, 100),
        lonlat_bounds=None,
        node_count=9,
        edge_count=12,
        min_pair_distance_m=0.0,
        config=ExperimentConfig(point_pairs=10, repeats=5, seed=42),
        started_at=NOW,
    )
    return ExperimentResult(snapshot, tuple(pairs), tuple(records), NOW)


def record(repeat, pair_index, algorithm, ms, visited, length=100.0, explored=None):
    return RunRecord(
        repeat=repeat,
        pair_index=pair_index,
        algorithm=algorithm,
        start=1,
        end=2,
        found=length is not None,
        length_m=length,
        visited_nodes=visited,
        explored_edges=explored if explored is not None else visited * 2,
        elapsed_ns=int(ms * 1e6),
    )


@pytest.fixture
def summary():
    # Pair 1: Dijkstra 1, 2, 6 ms (median 2, mean 3); A* 1, 1, 4 ms (median 1, mean 2).
    # Pair 2: Dijkstra 3 ms x3; A* 2 ms x3; lengths differ beyond tolerance.
    records = []
    for repeat, (d1, a1) in enumerate([(1, 1), (2, 1), (6, 4)], start=1):
        records += [record(repeat, 1, D, d1, 10), record(repeat, 1, A, a1, 4)]
        records += [record(repeat, 2, D, 3, 20, 200.0), record(repeat, 2, A, 2, 8, 200.5)]
    return summarize(make_result(records, [(1, 2), (3, 4)]))


def test_pair_statistics(summary):
    pair = summary.pairs[0]
    assert (pair.pair_index, pair.start, pair.end) == (1, 1, 2)
    d, a = pair.by_algorithm[D], pair.by_algorithm[A]
    assert (d.median_time_ms, d.mean_time_ms) == pytest.approx((2.0, 3.0))
    assert (a.median_time_ms, a.mean_time_ms) == pytest.approx((1.0, 2.0))
    assert (d.visited_nodes, d.explored_edges, d.length_m) == (10, 20, 100.0)
    assert (a.visited_nodes, a.explored_edges) == (4, 8)
    assert pair.lengths_consistent


def test_algorithm_statistics_over_all_runs(summary):
    d = summary.by_algorithm[D]
    assert d.runs == 6 and d.found_runs == 6
    assert d.mean_time_ms == pytest.approx((1 + 2 + 6 + 3 * 3) / 6)
    assert d.median_time_ms == pytest.approx(3.0)
    assert d.mean_visited_nodes == pytest.approx(15.0)
    assert d.median_visited_nodes == pytest.approx(15.0)
    assert d.mean_explored_edges == pytest.approx(30.0)
    assert summary.by_algorithm[A].median_time_ms == pytest.approx(2.0)  # 1, 1, 2, 2, 2, 4


def test_inconsistent_lengths_are_reported(summary):
    assert not summary.pairs[1].lengths_consistent
    assert not summary.all_lengths_consistent
    assert summary.inconsistent_pairs == (2,)


def test_all_consistent():
    records = [record(1, 1, D, 1, 5, 123.456), record(1, 1, A, 1, 3, 123.456 + 1e-7)]
    summary = summarize(make_result(records, [(1, 2)]))
    assert summary.all_lengths_consistent and summary.inconsistent_pairs == ()


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (100.0, 100.0, True),
        (100.0, 100.0 + LENGTH_ABS_TOL / 2, True),
        (0.0, LENGTH_ABS_TOL / 2, True),
        (0.0, LENGTH_ABS_TOL * 2, False),
        (1e6, 1e6 * (1 + 5e-10), True),  # within the relative tolerance
        (1e6, 1e6 + 0.01, False),
        (None, None, True),
        (None, 100.0, False),
        (100.0, None, False),
    ],
)
def test_lengths_match(a, b, expected):
    assert lengths_match(a, b) is expected
