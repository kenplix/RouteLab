from pathlib import Path

import pytest

from app.state import AppState
from core.map_processor import load_map
from core.viewport import Bounds

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def grid_map():
    return load_map(FIXTURES / "grid.osm")


@pytest.fixture
def state(qapp):
    return AppState()


def record(state):
    events = []
    state.map_changed.connect(lambda value: events.append(("map", value)))
    state.area_changed.connect(lambda value: events.append(("area", value)))
    state.busy_changed.connect(lambda: events.append(("busy", None)))
    return events


def test_initial_state(state):
    assert state.map_data is None
    assert state.active_area is None
    assert not state.search_running
    assert not state.experiment_running


def test_set_map_emits_map_then_area(state, grid_map):
    events = record(state)
    state.set_map(grid_map)
    assert events == [("map", grid_map), ("area", None)]
    assert state.map_data is grid_map


def test_set_view_bounds_builds_active_area(state, grid_map):
    state.set_map(grid_map)
    events = record(state)

    state.set_view_bounds(grid_map.bounds)

    area = state.active_area
    assert events == [("area", area)]
    assert (area.node_count, area.edge_count) == (9, 12)
    assert area.bounds == grid_map.bounds
    assert area.lonlat_bounds == pytest.approx(grid_map.bounds_to_lonlat(grid_map.bounds))


def test_partial_bounds_keep_only_inner_edges(state, grid_map):
    state.set_map(grid_map)
    graph = grid_map.graph
    # Southern row only: nodes 2, 3, 10 and edges 2-3, 3-10.
    mid_y = (graph.xy(2)[1] + graph.xy(5)[1]) / 2
    b = grid_map.bounds
    state.set_view_bounds(Bounds(b.min_x, b.min_y, b.max_x, mid_y))
    assert set(state.active_area.graph.node_ids) == {2, 3, 10}
    assert state.active_area.edge_count == 2


def test_new_map_resets_area(state, grid_map):
    state.set_map(grid_map)
    state.set_view_bounds(grid_map.bounds)
    state.set_map(grid_map)
    assert state.active_area is None


def test_clearing_map(state, grid_map):
    state.set_map(grid_map)
    state.set_view_bounds(grid_map.bounds)
    events = record(state)

    state.set_map(None)
    state.set_view_bounds(grid_map.bounds)

    assert state.map_data is None
    assert state.active_area is None
    assert events == [("map", None), ("area", None), ("area", None)]


def test_busy_signals_fire_only_on_change(state):
    events = record(state)
    state.set_search_running(True)
    state.set_search_running(True)
    state.set_experiment_running(True)
    state.set_experiment_running(True)
    state.set_search_running(False)
    state.set_experiment_running(False)
    state.set_experiment_running(False)
    assert len(events) == 4
    assert not state.search_running and not state.experiment_running
