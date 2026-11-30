from pathlib import Path

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QMessageBox

from app.main_window import WINDOW_SIZE, MainWindow
from app.route_search_model import RsState
from app.widgets import FOOTER_HEIGHT, SIDEBAR_WIDTH, Footer

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def window(qapp):
    window = MainWindow()
    yield window
    window.close()


@pytest.fixture
def warnings(monkeypatch):
    calls = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: calls.append(text))
    return calls


def load(window, wait_until, name):
    rs = window.route_search
    rs.load_file(FIXTURES / name)
    assert rs.model.state is RsState.LOADING
    assert rs.loading_overlay.isVisibleTo(rs)
    assert not rs.empty_prompt.isVisibleTo(rs)
    assert not rs.open_button.isEnabled()
    wait_until(lambda: rs.model.state is not RsState.LOADING)


def views(window):
    return [window.route_search, window.experiments]


def test_main_window_has_two_tabs(window):
    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]

    assert window.windowTitle() == "RouteLab"
    assert titles == ["Route Search", "Experiments"]
    assert [window.tabs.widget(i) for i in range(2)] == views(window)


def test_tabs_share_one_app_state(window):
    assert window.route_search.state is window.state
    assert window.experiments.state is window.state


def test_attribution_is_present_in_both_tabs(window):
    for view in views(window):
        texts = [label.text() for label in view.findChildren(QLabel)]
        assert any("OpenStreetMap" in text and "contributors" in text for text in texts)
        assert any("Author: Oleksandr Tolstoi" in text for text in texts)


def test_footers_and_sidebars_have_the_same_fixed_size(window):
    for view in views(window):
        assert view.footer.minimumHeight() == view.footer.maximumHeight() == FOOTER_HEIGHT
        assert view.sidebar.minimumWidth() == view.sidebar.maximumWidth() == SIDEBAR_WIDTH


def test_initial_controls(window):
    rs, ex = window.route_search, window.experiments
    assert rs.dijkstra_radio.isChecked() and not rs.astar_radio.isChecked()
    assert rs.algorithm_group.exclusive()
    assert not rs.find_button.isEnabled() and not rs.clear_button.isEnabled()
    assert not ex.run_button.isEnabled() and not ex.export_button.isEnabled()
    assert ex.nodes_value.text() == ex.edges_value.text() == "—"
    for view in views(window):
        assert view.footer.status_label.text().startswith("No map loaded")


def test_footer_api(qapp):
    footer = Footer()

    footer.set_metrics([("Algorithm", "Dijkstra"), ("Visited Nodes", "84")])
    footer.set_metrics([("Algorithm", "A*")])
    footer.set_status("Running experiment", "busy")
    footer.set_progress(62)

    assert footer.metrics == [("Algorithm", "A*")]
    assert [label.text() for label in footer.findChildren(QLabel) if "Algorithm" in label.text()] == [
        "Algorithm: <b>A*</b>"
    ]
    assert footer.status_label.text() == "Running experiment"
    assert not footer.progress_bar.isHidden()
    assert footer.progress_bar.value() == 62
    assert footer.progress_label.text() == "62%"

    footer.set_progress(None)
    assert footer.progress_bar.isHidden() and footer.progress_label.isHidden()
    with pytest.raises(KeyError):
        footer.set_status("x", "unknown")


def test_loading_a_map_updates_both_tabs(window, wait_until, warnings):
    window.show()
    QTest.qWaitForWindowExposed(window)
    rs = window.route_search
    assert rs.stack.currentWidget() is rs.empty_page

    load(window, wait_until, "grid.osm")

    assert warnings == []
    assert rs.model.state is RsState.MAP_READY
    assert rs.stack.currentWidget() is rs.map_view
    assert not rs.loading_overlay.isVisibleTo(rs)
    assert rs.file_label.text() == window.experiments.file_label.text() == "grid.osm"
    assert rs.footer.status_label.text() == "Select start point"
    assert window.state.map_data.file_name == "grid.osm"
    assert rs.map_view.graph is window.state.map_data.graph
    assert window.state.active_area.node_count == window.state.map_data.graph.node_count


def test_failed_load_keeps_previous_map(window, wait_until, warnings):
    window.show()
    load(window, wait_until, "grid.osm")
    map_data = window.state.map_data

    load(window, wait_until, "corrupt.osm")

    rs = window.route_search
    assert len(warnings) == 1 and warnings[0]
    assert window.state.map_data is map_data
    assert rs.map_view.graph is map_data.graph
    assert rs.stack.currentWidget() is rs.map_view
    assert rs.file_label.text() == "grid.osm"
    assert rs.footer.status_label.text().startswith("Failed to load map:")
    assert rs.open_button.isEnabled()


def test_failed_first_load_stays_on_empty_page(window, wait_until, warnings):
    load(window, wait_until, "not_osm.osm")

    rs = window.route_search
    assert window.state.map_data is None
    assert rs.stack.currentWidget() is rs.empty_page
    assert rs.empty_prompt.isVisibleTo(rs)
    assert not rs.file_label.isVisibleTo(rs)
    assert window.experiments.file_label.text() == "—"
    assert "<osm>" in warnings[0]


def test_new_map_replaces_previous(window, wait_until, warnings):
    window.show()
    load(window, wait_until, "grid.osm")
    load(window, wait_until, "parallel_ways.osm")

    assert window.state.map_data.file_name == "parallel_ways.osm"
    assert window.experiments.file_label.text() == "parallel_ways.osm"
    assert window.route_search.map_view.graph.node_count == 4


@pytest.fixture
def loaded(window, wait_until, warnings):
    window.show()
    QTest.qWaitForWindowExposed(window)
    load(window, wait_until, "grid.osm")
    return window


def click_node(window, node):
    window.route_search.map_view.map_clicked.emit(*window.state.map_data.graph.xy(node))


def test_selecting_points_shows_markers_and_enables_find(loaded):
    rs = loaded.route_search
    assert not rs.find_button.isEnabled() and not rs.clear_button.isEnabled()

    click_node(loaded, 2)
    assert rs.footer.status_label.text() == "Select end point"
    assert rs.start_hint.text() == "(selected)" and rs.start_hint.toolTip() == "OSM node 2"
    assert rs.end_hint.text() == "(click on map)"
    assert rs.map_view.start_layer.point_count == 1 and rs.map_view.end_layer.point_count == 0
    assert rs.clear_button.isEnabled() and not rs.find_button.isEnabled()

    click_node(loaded, 9)
    assert rs.footer.status_label.text() == "Ready to find route (Dijkstra)"
    assert rs.map_view.end_layer.point_count == 1
    assert rs.find_button.isEnabled()


def test_zooming_away_from_a_point_keeps_it(loaded, wait_until):
    rs = loaded.route_search
    graph = loaded.state.map_data.graph
    click_node(loaded, 5)  # near the center of the grid
    click_node(loaded, 10)  # dead end on the east edge

    while rs.map_view.visible_bounds().max_x >= graph.xy(10)[0]:
        rs.map_view.zoom_in()
    wait_until(lambda: not loaded.state.active_area.contains_node(10))

    # The point left the visible area, which only matters to Experiments (7.3).
    assert loaded.state.active_area.node_count < graph.node_count
    assert (rs.model.start, rs.model.end) == (5, 10)
    assert rs.map_view.end_layer.point_count == 1
    assert rs.find_button.isEnabled()
    assert rs.footer.status_label.text() == "Ready to find route (Dijkstra)"


def test_clear_keeps_map_and_zoom(loaded):
    rs = loaded.route_search
    rs.map_view.zoom_in()
    transform = rs.map_view.transform()
    click_node(loaded, 2)
    click_node(loaded, 3)

    rs.clear_button.click()

    assert (rs.model.start, rs.model.end) == (None, None)
    assert rs.map_view.start_layer.point_count == 0
    assert rs.map_view.transform() == transform
    assert loaded.state.map_data.file_name == "grid.osm"
    assert rs.footer.status_label.text() == "Select start point"


def test_loading_another_map_resets_points(loaded, wait_until):
    click_node(loaded, 2)
    click_node(loaded, 3)
    load(loaded, wait_until, "parallel_ways.osm")

    rs = loaded.route_search
    assert (rs.model.start, rs.model.end) == (None, None)
    assert rs.map_view.start_layer.point_count == 0
    assert rs.model.graph is loaded.state.map_data.graph


def test_both_tabs_use_the_same_file_section_title(window):
    for view in views(window):
        titles = [label.text() for label in view.findChildren(QLabel) if label.objectName() == "sectionTitle"]
        assert titles[0] == "Map File"


def test_window_opens_at_its_minimum_size(window):
    assert window.minimumSize() == window.size()
    assert (window.width(), window.height()) == WINDOW_SIZE


def test_results_table_headers_are_not_clipped_at_minimum_size(window, make_summary, qapp):
    window.show()
    window.tabs.setCurrentWidget(window.experiments)
    table = window.experiments.table
    window.experiments.results_model.set_summary(make_summary(pairs=50))
    qapp.processEvents()
    header = table.horizontalHeader()
    for section in range(header.count()):
        assert header.sectionSize(section) >= header.sectionSizeHint(section)
    assert not table.horizontalScrollBar().isVisible()
