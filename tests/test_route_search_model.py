import pytest

from app.route_search_model import (
    EMPTY_METRICS,
    END_EQUALS_START,
    METRIC_NAMES,
    NO_VALUE,
    POINTS_LEFT_AREA,
    RouteSearchModel,
    RsState,
)
from core.viewport import Bounds, build_active_area


def test_initial_state_is_no_map():
    model = RouteSearchModel()
    assert model.state is RsState.NO_MAP
    assert model.file_name is None
    assert (model.footer.status, model.footer.kind) == ("No map loaded", "info")
    assert model.open_enabled


def test_successful_load():
    model = RouteSearchModel()

    model.start_loading()
    assert model.state is RsState.LOADING
    assert (model.footer.status, model.footer.kind) == ("Loading map…", "busy")
    assert not model.open_enabled

    model.load_succeeded("map.osm")
    assert model.state is RsState.MAP_READY
    assert model.file_name == "map.osm"
    assert (model.footer.status, model.footer.kind) == ("Select start point", "info")
    assert model.open_enabled


def test_error_without_previous_map_returns_to_no_map():
    model = RouteSearchModel()
    model.start_loading()
    model.load_failed("The file is empty.")

    assert model.state is RsState.NO_MAP
    assert model.file_name is None
    assert model.footer.status == "Failed to load map: The file is empty."
    assert model.footer.kind == "error"
    assert model.open_enabled


def test_error_keeps_previous_map():
    model = RouteSearchModel()
    model.start_loading()
    model.load_succeeded("map.osm")
    model.start_loading()
    assert model.file_name == "map.osm"

    model.load_failed("The file is not well-formed XML.")

    assert model.state is RsState.MAP_READY
    assert model.file_name == "map.osm"
    assert model.footer.kind == "error"

    model.start_loading()
    assert model.footer.kind == "busy"


def test_footer_metrics_are_constant_placeholders_in_every_state():
    model = RouteSearchModel()
    footers = [model.footer]
    steps = [
        model.start_loading,
        lambda: model.load_failed("x"),
        model.start_loading,
        lambda: model.load_succeeded("map.osm"),
    ]
    for step in steps:
        step()
        footers.append(model.footer)
        assert not model.find_enabled and not model.clear_enabled

    for footer in footers:
        assert tuple(name for name, _ in footer.metrics) == METRIC_NAMES
        assert all(value == NO_VALUE for _, value in footer.metrics)



@pytest.fixture
def row_graph(make_graph):
    """Nodes 0..3 in a row at x = 0, 10, 20, 30."""
    return make_graph({n: (n * 10.0, 0.0) for n in range(4)}, [(0, 1), (1, 2), (2, 3)])


def area_between(graph, min_x, max_x):
    return build_active_area(graph, Bounds(min_x, -1, max_x, 1))


@pytest.fixture
def ready(row_graph):
    """A loaded map whose area covers the whole row."""
    model = RouteSearchModel()
    model.start_loading()
    model.load_succeeded("row.osm")
    model.reset_for_new_map()
    model.set_area(area_between(row_graph, 0, 30))
    return model


def status(model):
    return model.footer.status, model.footer.kind


def test_click_sequence(ready):
    assert ready.state is RsState.MAP_READY
    assert status(ready) == ("Select start point", "info")

    ready.click_node(0)
    assert (ready.start, ready.end, ready.state) == (0, None, RsState.START_SELECTED)
    assert status(ready) == ("Select end point", "info")
    assert not ready.find_enabled

    ready.click_node(3)
    assert (ready.start, ready.end, ready.state) == (0, 3, RsState.READY)
    assert status(ready) == ("Ready to find route (Dijkstra)", "info")
    assert ready.find_enabled

    ready.click_node(2)
    assert (ready.start, ready.end) == (2, None)
    assert not ready.find_enabled


def test_end_equal_to_start_is_rejected(ready):
    ready.click_node(1)
    ready.click_node(1)
    assert (ready.start, ready.end) == (1, None)
    assert status(ready) == (END_EQUALS_START, "warning")

    ready.click_node(2)
    assert (ready.start, ready.end) == (1, 2)
    assert status(ready) == ("Ready to find route (Dijkstra)", "info")


def test_click_outside_area_is_ignored(ready, row_graph):
    ready.set_area(area_between(row_graph, 0, 15))
    ready.click_node(3)
    assert ready.start is None


def test_area_change_drops_only_points_outside(ready, row_graph):
    ready.click_node(0)
    ready.click_node(3)

    ready.set_area(area_between(row_graph, 0, 25))

    assert (ready.start, ready.end) == (0, None)
    assert status(ready) == (POINTS_LEFT_AREA, "warning")
    assert not ready.find_enabled

    # The notice lasts until the next action; navigation without drops clears it (RS-10).
    ready.set_area(area_between(row_graph, 0, 25))
    assert status(ready) == ("Select end point", "info")


def test_area_change_drops_both_points(ready, row_graph):
    ready.click_node(0)
    ready.click_node(1)
    ready.set_area(area_between(row_graph, 15, 30))
    assert (ready.start, ready.end) == (None, None)
    assert status(ready) == (POINTS_LEFT_AREA, "warning")
    assert ready.state is RsState.MAP_READY


def test_dropped_start_keeps_end_and_next_click_fills_start(ready, row_graph):
    ready.click_node(0)
    ready.click_node(3)
    ready.set_area(area_between(row_graph, 5, 30))
    assert (ready.start, ready.end) == (None, 3)
    assert ready.state is RsState.MAP_READY

    ready.click_node(3)
    assert status(ready) == (END_EQUALS_START, "warning")
    ready.click_node(2)
    assert (ready.start, ready.end) == (2, 3)
    assert ready.find_enabled


def test_area_change_keeping_points_keeps_ready(ready, row_graph):
    ready.click_node(1)
    ready.click_node(2)
    ready.set_area(area_between(row_graph, 5, 25))
    assert (ready.start, ready.end) == (1, 2)
    assert ready.find_enabled


def test_clear_keeps_area_and_map(ready):
    area = ready.area
    ready.click_node(0)
    ready.click_node(1)
    assert ready.clear_enabled

    ready.clear()

    assert (ready.start, ready.end) == (None, None)
    assert ready.area is area
    assert ready.file_name == "row.osm"
    assert ready.state is RsState.MAP_READY
    assert not ready.clear_enabled


def test_reset_for_new_map_forgets_everything(ready):
    ready.click_node(0)
    ready.reset_for_new_map()
    assert (ready.start, ready.end, ready.area) == (None, None, None)
    ready.click_node(1)
    assert ready.start is None


def test_buttons_are_disabled_while_loading(ready):
    ready.click_node(0)
    ready.click_node(1)
    ready.start_loading()
    assert not ready.find_enabled and not ready.clear_enabled and not ready.open_enabled
    assert ready.footer.kind == "busy"


def test_footer_metrics_stay_placeholders_during_selection(ready):
    for node in (0, 1, 2):
        ready.click_node(node)
        assert ready.footer.metrics == EMPTY_METRICS
