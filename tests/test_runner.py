from pathlib import Path

import pytest

from core.algorithms import Algorithm
from core.map_processor import load_map
from core.viewport import Bounds, build_active_area
from experiments.pairs import NotEnoughPairsError, generate_pairs, min_pair_distance
from experiments.runner import (
    DEFAULT_POINT_PAIRS,
    DEFAULT_REPEATS,
    DEFAULT_SEED,
    POINT_PAIRS_OPTIONS,
    REPEATS_OPTIONS,
    ExperimentCancelled,
    ExperimentConfig,
    run_experiment,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def grid_map():
    return load_map(FIXTURES / "grid.osm")


@pytest.fixture(scope="module")
def grid_area(grid_map):
    return build_active_area(
        grid_map.graph, grid_map.bounds, grid_map.bounds_to_lonlat(grid_map.bounds)
    )


SMALL = ExperimentConfig(point_pairs=10, repeats=5, seed=1)


def test_config_defaults_and_total_runs():
    config = ExperimentConfig()
    assert (config.point_pairs, config.repeats, config.seed) == (50, 5, 42)
    assert (DEFAULT_POINT_PAIRS, DEFAULT_REPEATS, DEFAULT_SEED) == (50, 5, 42)
    assert config.total_runs == 500
    totals = [ExperimentConfig(p, r).total_runs for p in POINT_PAIRS_OPTIONS for r in REPEATS_OPTIONS]
    assert (min(totals), max(totals)) == (20, 4000)


@pytest.mark.parametrize(
    "kwargs", [{"point_pairs": 15}, {"point_pairs": 0}, {"repeats": 2}, {"seed": 43}, {"seed": -1}]
)
def test_config_rejects_values_outside_the_lists(kwargs):
    with pytest.raises(ValueError):
        ExperimentConfig(**kwargs)


def test_runs_both_algorithms_on_the_same_pairs(grid_map, grid_area):
    result = run_experiment(grid_map, grid_area, SMALL)

    assert result.executed_runs == len(result.records) == SMALL.total_runs == 100
    assert list(result.pairs) == generate_pairs(grid_area.graph, 10, seed=1)
    expected_order = [
        (repeat, index, algorithm, *pair)
        for repeat in range(1, 6)
        for index, pair in enumerate(result.pairs, start=1)
        for algorithm in (Algorithm.DIJKSTRA, Algorithm.ASTAR)
    ]
    assert [(r.repeat, r.pair_index, r.algorithm, r.start, r.end) for r in result.records] == expected_order
    assert all(r.found and r.length_m > 0 and r.elapsed_ns >= 0 for r in result.records)
    assert result.finished_at >= result.snapshot.started_at


def test_progress_reaches_total(grid_map, grid_area):
    progress = []
    run_experiment(grid_map, grid_area, SMALL, on_progress=lambda done, total: progress.append((done, total)))
    assert progress == [(done, 100) for done in range(1, 101)]


def test_should_stop_cancels_without_a_result(grid_map, grid_area):
    calls = []

    def should_stop():
        calls.append(1)
        return len(calls) > 7

    with pytest.raises(ExperimentCancelled):
        run_experiment(grid_map, grid_area, SMALL, should_stop=should_stop)
    assert len(calls) == 8


def test_snapshot_freezes_map_area_and_settings(grid_map, grid_area):
    result = run_experiment(grid_map, grid_area, SMALL)
    snapshot = result.snapshot
    assert (snapshot.map_file, snapshot.map_sha256, snapshot.crs) == (
        grid_map.file_name,
        grid_map.sha256,
        grid_map.crs,
    )
    assert snapshot.bounds == grid_area.bounds
    assert snapshot.lonlat_bounds == grid_area.lonlat_bounds
    assert (snapshot.node_count, snapshot.edge_count) == (grid_area.node_count, grid_area.edge_count)
    assert snapshot.min_pair_distance_m == pytest.approx(min_pair_distance(grid_area.graph))
    assert snapshot.config is SMALL
    assert snapshot.started_at.tzinfo is not None


def test_too_small_area_raises(grid_map):
    b = grid_map.bounds
    tiny = build_active_area(grid_map.graph, Bounds(b.min_x, b.min_y, b.min_x + 100, b.min_y + 1))
    with pytest.raises(NotEnoughPairsError):
        run_experiment(grid_map, tiny, SMALL)
