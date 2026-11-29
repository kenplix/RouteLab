from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app.map_view import VIEWPORT_DEBOUNCE_MS, MapView, from_scene, to_scene
from core.map_processor import load_map

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def grid_map():
    return load_map(FIXTURES / "grid.osm")


@pytest.fixture
def view(qapp, grid_map):
    view = MapView()
    view.resize(800, 600)
    view.show()
    QTest.qWaitForWindowExposed(view)
    view.set_graph(grid_map.graph)
    yield view
    view.close()


def wait_debounce():
    QTest.qWait(VIEWPORT_DEBOUNCE_MS + 150)


def contains(outer, inner):
    return (
        outer.min_x <= inner.min_x
        and outer.min_y <= inner.min_y
        and outer.max_x >= inner.max_x
        and outer.max_y >= inner.max_y
    )


def send_mouse(view, kind, pos):
    buttons = Qt.MouseButton.LeftButton if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton
    event = QMouseEvent(
        kind,
        QPointF(pos),
        view.viewport().mapToGlobal(QPointF(pos)),
        Qt.MouseButton.LeftButton,
        buttons,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(view.viewport(), event)


def test_scene_round_trip():
    point = to_scene(573_300.5, 4_142_900.25)
    assert point.y() == -4_142_900.25
    assert from_scene(point) == (573_300.5, 4_142_900.25)


def test_set_graph_fits_full_extent(view, grid_map):
    assert contains(view.visible_bounds(), grid_map.bounds)
    assert view.node_layer.point_count == grid_map.graph.node_count
    assert not view.road_item.path().isEmpty()


def test_zoom_in_shrinks_and_fit_restores(view, grid_map):
    initial = view.visible_bounds()
    view.zoom_in()
    zoomed = view.visible_bounds()
    assert zoomed.width < initial.width and zoomed.height < initial.height
    view.zoom_out()
    view.zoom_out()
    assert view.visible_bounds().width > initial.width
    view.fit_map()
    assert contains(view.visible_bounds(), grid_map.bounds)
    assert view.visible_bounds().width == pytest.approx(initial.width)


def test_zoom_is_clamped(view):
    for _ in range(100):
        view.zoom_out()
    widest = view.visible_bounds().width
    view.zoom_out()
    assert view.visible_bounds().width == pytest.approx(widest)

    for _ in range(200):
        view.zoom_in()
    # About 0.05 m per pixel at the closest zoom.
    assert view.visible_bounds().width == pytest.approx(view.viewport().width() * 0.05, rel=0.01)


def test_viewport_changed_is_debounced(view):
    wait_debounce()
    received = []
    view.viewport_changed.connect(received.append)

    view.zoom_in()
    view.zoom_in()
    view.zoom_out()
    assert received == []
    wait_debounce()

    assert len(received) == 1
    assert received[0] == view.visible_bounds()


def test_click_emits_projected_coordinates(view, grid_map):
    clicks = []
    view.map_clicked.connect(lambda x, y: clicks.append((x, y)))
    node = grid_map.graph.node_ids[0]
    pos = view.mapFromScene(to_scene(*grid_map.graph.xy(node)))

    send_mouse(view, QEvent.Type.MouseButtonPress, pos)
    send_mouse(view, QEvent.Type.MouseButtonRelease, pos)

    assert len(clicks) == 1
    assert clicks[0] == pytest.approx(grid_map.graph.xy(node), abs=2.0)


def test_drag_is_not_a_click(view):
    clicks = []
    view.map_clicked.connect(lambda x, y: clicks.append((x, y)))
    send_mouse(view, QEvent.Type.MouseButtonPress, QPointF(200, 200))
    send_mouse(view, QEvent.Type.MouseButtonRelease, QPointF(230, 200))
    assert clicks == []


def test_navigation_can_be_disabled(view):
    clicks = []
    view.map_clicked.connect(lambda x, y: clicks.append((x, y)))
    before = view.visible_bounds()

    view.set_navigation_enabled(False)
    view.zoom_in()
    send_mouse(view, QEvent.Type.MouseButtonPress, QPointF(200, 200))
    send_mouse(view, QEvent.Type.MouseButtonRelease, QPointF(200, 200))

    assert clicks == []
    assert view.visible_bounds() == before
    assert not view.zoom_in_button.isEnabled()

    view.set_navigation_enabled(True)
    assert view.zoom_in_button.isEnabled()


def test_overlays(view, grid_map):
    graph = grid_map.graph
    view.set_markers(graph.xy(2), graph.xy(9))
    view.show_search([graph.xy(n) for n in (2, 5, 9)], [graph.edges[0], graph.edges[1]])
    assert (view.start_layer.point_count, view.end_layer.point_count) == (1, 1)
    assert view.visited_layer.point_count == 3
    assert not view.route_item.path().isEmpty()
    assert view.start_layer.zValue() > view.route_item.zValue() > view.visited_layer.zValue()

    view.clear_search()
    assert view.visited_layer.point_count == 0
    assert view.route_item.path().isEmpty()
    assert view.start_layer.point_count == 1

    view.set_markers(graph.xy(2), None)
    assert view.end_layer.point_count == 0


def test_navigation_does_not_modify_graph(view, grid_map):
    graph = grid_map.graph
    edges, nodes = graph.edges, graph.node_ids
    view.zoom_in()
    view.fit_map()
    assert view.graph is graph
    assert graph.edges == edges and graph.node_ids == nodes


def test_set_graph_none_clears_scene(view):
    received = []
    view.viewport_changed.connect(received.append)
    view.set_graph(None)
    wait_debounce()

    assert view.visible_bounds() is None
    assert view.road_item.path().isEmpty()
    assert view.node_layer.point_count == 0
    assert not any(b.isEnabled() for b in (view.zoom_in_button, view.zoom_out_button, view.fit_button))
    assert received == []
