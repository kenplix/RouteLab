import re
from datetime import timedelta
from pathlib import Path

import pytest

from app.experiments_model import (
    COMPLETED_TEXT,
    NO_MAP_TEXT,
    NOT_ENOUGH_PAIRS_TEXT,
    PAIRS_TOO_HIGH_TEXT,
    READY_TEXT,
    RUNNING_TEXT,
    STALE_TEXT,
    ExperimentsModel,
    ExState,
    format_duration,
)
from core.map_processor import load_map
from core.viewport import Bounds, build_active_area
from experiments.runner import POINT_PAIRS_OPTIONS, run_experiment

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def grid_map():
    return load_map(FIXTURES / "grid.osm")  # 9 nodes, 36 pairs


def full_area(map_data):
    return build_active_area(map_data.graph, map_data.bounds, map_data.bounds_to_lonlat(map_data.bounds))


def southern_row(map_data):
    """Nodes 2, 3, 10 only: 3 pairs."""
    b = map_data.bounds
    mid_y = (map_data.graph.xy(2)[1] + map_data.graph.xy(5)[1]) / 2
    return build_active_area(map_data.graph, Bounds(b.min_x, b.min_y, b.max_x, mid_y))


@pytest.fixture
def ready(grid_map):
    model = ExperimentsModel()
    model.set_map(grid_map)
    model.set_area(full_area(grid_map))
    model.set_point_pairs(10)
    model.set_repeats(1)
    return model


def complete(model):
    map_data, area, config = model.start_run()
    model.run_succeeded(run_experiment(map_data, area, config))


def footer(model):
    return model.footer.status, model.footer.kind, model.footer.progress


def test_no_map(grid_map):
    model = ExperimentsModel()
    assert model.state is ExState.NO_MAP
    assert footer(model) == (NO_MAP_TEXT, "info", None)
    assert not model.run_enabled and not model.export_enabled
    assert (model.config.point_pairs, model.config.repeats, model.config.seed) == (50, 5, 42)


def test_map_and_area_make_it_ready(ready):
    assert ready.state is ExState.READY
    assert ready.available_pairs == 36
    assert ready.disabled_pair_options == frozenset({40, 50, 60, 70, 80, 90, 100})
    assert ready.run_enabled
    assert footer(ready) == (READY_TEXT, "info", None)


def test_selected_pairs_above_available_block_run(ready):
    ready.set_point_pairs(50)
    assert not ready.run_enabled
    assert ready.config.point_pairs == 50  # never changed silently (FR-35)
    assert footer(ready) == (PAIRS_TOO_HIGH_TEXT, "warning", None)


def test_fewer_than_ten_pairs(ready, grid_map):
    ready.set_area(southern_row(grid_map))
    assert ready.available_pairs == 3
    assert ready.disabled_pair_options == frozenset(POINT_PAIRS_OPTIONS)
    assert not ready.run_enabled
    assert footer(ready) == (NOT_ENOUGH_PAIRS_TEXT, "warning", None)


def test_running_locks_settings_and_export(ready):
    map_data, area, config = ready.start_run()
    assert (map_data, area, config) == (ready.map_data, ready.area, ready.config)
    assert ready.state is ExState.RUNNING
    assert not (ready.run_enabled or ready.export_enabled or ready.settings_enabled)
    assert footer(ready) == (RUNNING_TEXT, "busy", 0)

    ready.set_repeats(5)
    assert ready.config.repeats == 1  # refused while running

    with pytest.raises(RuntimeError):
        ready.start_run()


def test_progress_percentages(ready):
    ready.start_run()
    assert ready.progress(1, 20) is True
    assert ready.footer.progress == 5
    assert ready.progress(1, 20) is False
    assert ready.progress(7, 20) is True
    assert ready.footer.progress == 35
    ready.progress(20, 20)
    assert ready.footer.progress == 100


def test_success_enables_export(ready):
    complete(ready)
    assert ready.state is ExState.COMPLETED
    assert ready.export_enabled and ready.run_enabled and ready.settings_enabled
    assert len(ready.summary.pairs) == 10
    assert not ready.stale
    assert footer(ready) == (COMPLETED_TEXT, "success", None)
    assert ready.footer.metrics == (("Total Time", format_duration(ready.result.duration)),)


@pytest.mark.parametrize("change", ["set_point_pairs", "set_repeats", "set_seed"])
def test_changing_a_setting_clears_results(ready, change):
    complete(ready)
    getattr(ready, change)({"set_point_pairs": 20, "set_repeats": 5, "set_seed": 7}[change])
    assert ready.state is ExState.READY
    assert ready.result is None and ready.summary is None
    assert not ready.export_enabled


def test_selecting_the_same_value_keeps_results(ready):
    complete(ready)
    ready.set_point_pairs(10)
    assert ready.result is not None


def test_area_change_marks_results_stale(ready, grid_map):
    complete(ready)
    snapshot = ready.result.snapshot

    ready.set_area(southern_row(grid_map))

    assert ready.stale
    assert ready.result.snapshot is snapshot
    assert ready.area.node_count == 3  # current area sizes are shown (EX-06)
    assert ready.export_enabled
    assert footer(ready) == (STALE_TEXT, "warning", None)
    assert ready.footer.metrics[0][0] == "Total Time"  # the stale result keeps its duration

    ready.set_area(full_area(grid_map))
    assert not ready.stale


def test_area_change_during_run_marks_result_stale(ready, grid_map):
    map_data, area, config = ready.start_run()
    ready.set_area(southern_row(grid_map))
    ready.run_succeeded(run_experiment(map_data, area, config))
    assert ready.stale


def test_new_map_resets(ready, grid_map):
    complete(ready)
    ready.set_map(grid_map)
    assert ready.result is None and ready.area is None
    assert ready.available_pairs == 0
    assert not ready.run_enabled

    ready.set_map(None)
    assert ready.state is ExState.NO_MAP


def test_failure_keeps_no_result(ready):
    ready.start_run()
    ready.run_failed("Unexpected error: ValueError: boom")
    assert ready.state is ExState.ERROR
    assert ready.result is None and not ready.export_enabled
    assert ready.run_enabled
    assert footer(ready) == ("Experiment failed: Unexpected error: ValueError: boom", "error", None)

    ready.set_seed(7)
    assert ready.state is ExState.READY


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(0.04, "40 ms"), (1, "1.0 s"), (12.34, "12.3 s"), (59.94, "59.9 s"), (60, "1 min 00 s"), (125.4, "2 min 05 s"),
     (3600, "1 h 00 min"), (3725, "1 h 02 min")],
)
def test_format_duration(seconds, expected):
    assert format_duration(timedelta(seconds=seconds)) == expected


def test_no_total_time_without_a_completed_series(ready):
    assert ready.footer.metrics == ()
    ready.start_run()
    assert ready.footer.metrics == ()
    ready.run_failed("x")
    assert ready.footer.metrics == ()


def test_footer_never_shows_numeric_settings(ready, grid_map):
    texts = [ready.footer.status]
    ready.start_run()
    ready.progress(5, 20)
    texts.append(ready.footer.status)
    ready.run_failed("x")
    texts.append(ready.footer.status)
    complete(ready)
    texts.append(ready.footer.status)
    ready.set_area(southern_row(grid_map))
    texts.append(ready.footer.status)
    for text in texts:
        assert not re.search(r"\d", text), text
