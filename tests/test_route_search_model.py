import pytest

from app.route_search_model import (
    EMPTY_METRICS,
    END_EQUALS_START,
    METRIC_NAMES,
    NO_VALUE,
    POINTS_LEFT_AREA,
    RouteSearchModel,
    RsState,
    format_count,
    format_length,
    format_time,
)
from core.algorithms import Algorithm, run_search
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



def search(model):
    area, start, end, algorithm = model.start_search()
    return run_search(area.graph, start, end, algorithm)


@pytest.fixture
def selected(ready):
    ready.click_node(0)
    ready.click_node(3)
    return ready


@pytest.mark.parametrize(
    ("meters", "text"),
    [(0, "0 m"), (850.4, "850 m"), (999.4, "999 m"), (1000, "1.00 km"), (1423.7, "1.42 km")],
)
def test_format_length(meters, text):
    assert format_length(meters) == text


def test_format_time_and_count():
    assert format_time(2_414_000) == "2.41 ms"
    assert format_time(0) == "0.00 ms"
    assert format_count(1842) == "1,842"
    assert format_count(7) == "7"


def test_start_search_requires_two_points(ready):
    ready.click_node(0)
    assert not ready.find_enabled
    with pytest.raises(RuntimeError):
        ready.start_search()


def test_searching_state_locks_inputs(selected):
    area, start, end, algorithm = selected.start_search()

    assert (area, start, end, algorithm) == (selected.area, 0, 3, Algorithm.DIJKSTRA)
    assert selected.state is RsState.SEARCHING
    assert selected.busy
    assert not (selected.find_enabled or selected.clear_enabled or selected.open_enabled)
    assert status(selected) == ("Searching (Dijkstra)…", "busy")
    assert selected.footer.metrics == (("Algorithm", "Dijkstra"), *EMPTY_METRICS[1:])


def test_route_found(selected):
    result = search(selected)
    selected.search_succeeded(result)

    assert selected.state is RsState.ROUTE_FOUND
    assert selected.result is result
    assert status(selected) == ("Route found", "success")
    assert dict(selected.footer.metrics) == {
        "Algorithm": "Dijkstra",
        "Route Length": "30 m",
        "Visited Nodes": "4",
        "Explored Edges": format_count(result.explored_edges),
        "Execution Time": format_time(result.elapsed_ns),
    }
    assert selected.find_enabled and selected.clear_enabled


def test_no_route_found_shows_actual_counts(make_graph):
    graph = make_graph({0: (0, 0), 1: (10, 0), 2: (20, 0)}, [(0, 1)])  # node 2 is isolated
    model = RouteSearchModel()
    model.start_loading()
    model.load_succeeded("split.osm")
    model.set_area(area_between(graph, 0, 20))
    model.click_node(0)
    model.click_node(2)

    result = search(model)
    model.search_succeeded(result)

    assert model.state is RsState.NO_ROUTE
    assert status(model) == ("No route found", "error")
    metrics = dict(model.footer.metrics)
    assert metrics["Route Length"] == NO_VALUE
    assert metrics["Visited Nodes"] == "2"
    assert metrics["Explored Edges"] == format_count(result.explored_edges)
    assert metrics["Execution Time"] != NO_VALUE
    assert model.find_enabled


def test_set_algorithm_clears_result_and_keeps_points(selected):
    selected.search_succeeded(search(selected))

    selected.set_algorithm(Algorithm.ASTAR)

    assert selected.result is None
    assert (selected.start, selected.end) == (0, 3)
    assert not selected.searching
    assert status(selected) == ("Ready to find route (A*)", "info")
    assert selected.footer.metrics == EMPTY_METRICS


def test_rerun_with_other_algorithm_replaces_result(selected):
    selected.search_succeeded(search(selected))
    selected.set_algorithm(Algorithm.ASTAR)
    result = search(selected)
    selected.search_succeeded(result)
    assert selected.result is result
    assert dict(selected.footer.metrics)["Algorithm"] == "A*"


def test_area_change_clears_result_and_keeps_points(selected, row_graph):
    selected.search_succeeded(search(selected))
    selected.set_area(area_between(row_graph, 0, 30))
    assert selected.result is None
    assert (selected.start, selected.end) == (0, 3)
    assert selected.state is RsState.READY


def test_click_and_clear_clear_result(selected):
    selected.search_succeeded(search(selected))
    selected.click_node(1)
    assert selected.result is None

    selected.click_node(2)
    selected.search_succeeded(search(selected))
    selected.clear()
    assert selected.result is None


def test_stale_result_is_ignored(selected):
    result = search(selected)
    selected.set_algorithm(Algorithm.ASTAR)
    selected.search_succeeded(result)
    assert selected.result is None
    assert not selected.searching


def test_search_failure(selected):
    selected.start_search()
    selected.search_failed("Unexpected error: ValueError: boom")
    assert not selected.searching
    assert status(selected) == ("Search failed: Unexpected error: ValueError: boom", "error")
    assert selected.footer.metrics == EMPTY_METRICS
    assert selected.find_enabled


def test_experiment_locks_open_and_find_only(selected):
    selected.set_experiment_running(True)
    assert not selected.find_enabled and not selected.open_enabled
    assert selected.clear_enabled and not selected.busy
    selected.set_experiment_running(False)
    assert selected.find_enabled and selected.open_enabled
