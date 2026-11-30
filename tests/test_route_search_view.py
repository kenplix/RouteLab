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
    assert not view.map_view.zoom_in_button.isEnabled()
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
