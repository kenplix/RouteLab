from pathlib import Path

import pytest
from PySide6.QtTest import QTest

from app.route_search_model import EMPTY_METRICS
from app.route_search_view import RouteSearchView
from app.state import AppState
from core.map_processor import load_map

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def view(qapp):
    view = RouteSearchView(AppState())
    view.resize(1000, 700)
    view.show()
    QTest.qWaitForWindowExposed(view)
    view._load_succeeded(load_map(FIXTURES / "grid.osm"))
    yield view
    view.close()


def select(view, start, end):
    graph = view.state.map_data.graph
    for node in (start, end):
        view.map_view.map_clicked.emit(*graph.xy(node))


def find_route(view, wait_until):
    view.find_button.click()
    wait_until(lambda: not view.model.searching)


def test_find_route_shows_route_and_metrics(view, wait_until):
    select(view, 7, 9)
    assert view.find_button.isEnabled()

    view.find_button.click()
    assert view.model.searching
    assert view.state.search_running
    assert not view.find_button.isEnabled() and not view.clear_button.isEnabled()
    assert not view.open_button.isEnabled() and not view.astar_radio.isEnabled()
    assert view.map_view.zoom_in_button.isEnabled()  # exploring the map stays possible
    wait_until(lambda: not view.model.searching)

    assert view.footer.status_label.text() == "Route found"
    metrics = dict(view.footer.metrics)
    assert metrics["Algorithm"] == "Dijkstra"
    assert metrics["Route Length"].endswith(" m")
    assert not view.state.search_running
    assert not view.map_view.route_item.path().isEmpty()
    assert view.map_view.visited_layer.point_count == view.model.result.visited_nodes
    assert view.find_button.isEnabled() and view.astar_radio.isEnabled()
    assert view.map_view.zoom_in_button.isEnabled()


def test_switching_algorithm_resets_result_without_running(view, wait_until):
    select(view, 7, 9)
    find_route(view, wait_until)

    view.astar_radio.setChecked(True)

    assert view.model.result is None
    assert not view.model.searching
    assert tuple(view.footer.metrics) == EMPTY_METRICS
    assert view.footer.status_label.text() == "Ready to find route (A*)"
    assert view.map_view.route_item.path().isEmpty()
    assert view.map_view.visited_layer.point_count == 0
    assert view.map_view.start_layer.point_count == view.map_view.end_layer.point_count == 1

    find_route(view, wait_until)
    assert dict(view.footer.metrics)["Algorithm"] == "A*"


def test_both_algorithms_find_the_same_length(view, wait_until):
    select(view, 4, 10)
    lengths = []
    for radio in (view.dijkstra_radio, view.astar_radio):
        radio.setChecked(True)
        find_route(view, wait_until)
        lengths.append(view.model.result.length_m)
    assert lengths[0] == pytest.approx(lengths[1])


def test_clear_removes_result(view, wait_until):
    select(view, 7, 9)
    find_route(view, wait_until)
    view.clear_button.click()
    assert view.model.result is None
    assert view.map_view.route_item.path().isEmpty()
    assert view.footer.status_label.text() == "Select start point"


def test_running_experiment_disables_find_and_open(view):
    select(view, 7, 9)
    view.state.set_experiment_running(True)
    assert not view.find_button.isEnabled() and not view.open_button.isEnabled()
    assert view.map_view.zoom_in_button.isEnabled()
    view.state.set_experiment_running(False)
    assert view.find_button.isEnabled() and view.open_button.isEnabled()


def test_navigation_keeps_points_result_and_visited_nodes(view, wait_until):
    select(view, 7, 9)
    find_route(view, wait_until)
    visited = view.map_view.visited_layer.point_count
    status = view.footer.status_label.text()

    for _ in range(6):
        view.map_view.zoom_in()
    view.map_view.horizontalScrollBar().setValue(view.map_view.horizontalScrollBar().value() + 300)
    wait_until(lambda: view.state.active_area is not None and view.state.active_area.node_count < 12)

    assert (view.model.start, view.model.end) == (7, 9)
    assert view.model.result is not None
    assert view.map_view.visited_layer.point_count == visited and visited > 0
    assert not view.map_view.route_item.path().isEmpty()
    assert view.map_view.start_layer.point_count == view.map_view.end_layer.point_count == 1
    assert view.footer.status_label.text() == status
    assert view.find_button.isEnabled()


def test_points_can_be_set_anywhere_on_the_map(view):
    graph = view.state.map_data.graph
    for _ in range(6):
        view.map_view.zoom_in()
    bounds = view.map_view.visible_bounds()
    outside = [n for n in graph.node_ids if not bounds.min_x <= graph.xy(n)[0] <= bounds.max_x]
    assert outside  # the visible area is a small part of the map

    view.map_view.map_clicked.emit(*graph.xy(outside[0]))
    assert view.model.start == outside[0]


def test_point_rows_choose_which_point_the_next_click_sets(view, wait_until):
    select(view, 7, 9)
    find_route(view, wait_until)
    assert view.end_row.property("active") is True and view.start_row.property("active") is False

    view.start_row.clicked.emit()
    assert view.start_row.property("active") is True and view.end_row.property("active") is False
    view.map_view.map_clicked.emit(*view.state.map_data.graph.xy(4))

    assert (view.model.start, view.model.end) == (4, 9)
    assert view.model.result is None and view.map_view.route_item.path().isEmpty()
    assert view.find_button.isEnabled()


def test_clicking_a_point_row_is_ignored_while_searching(view, wait_until):
    select(view, 7, 9)
    view.find_button.click()
    view.start_row.clicked.emit()
    assert view.model.target.name == "END"
    wait_until(lambda: not view.model.searching)


def test_clear_makes_the_start_point_the_target_again(view):
    select(view, 7, 9)
    view.clear_button.click()
    assert view.start_row.property("active") is True
