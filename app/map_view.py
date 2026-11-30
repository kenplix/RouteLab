from collections.abc import Sequence

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsView,
    QToolButton,
    QVBoxLayout,
)

from app import theme
from core.graph import Edge, Graph, Point
from core.viewport import Bounds

ZOOM_STEP = 1.2
WHEEL_PAN_PX = 40
MIN_SCALE_FACTOR = 4  # cannot zoom out past fit scale / 4
MAX_SCALE = 20.0  # pixels per meter, i.e. 0.05 m per pixel
FIT_MARGIN = 0.05
CLICK_TOLERANCE_PX = 4
VIEWPORT_DEBOUNCE_MS = 200
NODE_DIAMETER_PX = 7
MARKER_DIAMETER_PX = 16


def to_scene(x: float, y: float) -> QPointF:
    """Projected meters to scene coordinates; y is flipped so north is up."""
    return QPointF(x, -y)


def from_scene(point: QPointF) -> Point:
    return point.x(), -point.y()


def _cosmetic_pen(color: str, width: float) -> QPen:
    pen = QPen(QColor(color), width)
    pen.setCosmetic(True)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _polyline_path(polylines: Sequence[Sequence[Point]]) -> QPainterPath:
    path = QPainterPath()
    for polyline in polylines:
        path.addPolygon(QPolygonF([to_scene(x, y) for x, y in polyline]))
    return path


def _device_scale(painter: QPainter) -> float:
    """Cosmetic pen widths are device pixels, so they are scaled for HiDPI screens."""
    return painter.device().devicePixelRatio()


class RoutePathItem(QGraphicsPathItem):
    """Path with a cosmetic pen whose width is in logical pixels."""

    def __init__(self, color: str, width: float, z: float) -> None:
        super().__init__()
        self._color = color
        self._width = width
        self.setZValue(z)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setPen(_cosmetic_pen(self._color, self._width * _device_scale(painter)))
        painter.drawPath(self.path())


class NodeLayer(QGraphicsItem):
    """Circles with a constant on-screen size: round cosmetic pens drawn by one `drawPoints` call."""

    def __init__(self, fill: str, border: str, diameter: float, z: float) -> None:
        super().__init__()
        self._fill = fill
        self._border = border
        self._diameter = diameter
        self._polygon = QPolygonF()
        self._margin = 0.0
        self.setZValue(z)

    @property
    def point_count(self) -> int:
        return self._polygon.size()

    def set_points(self, points: Sequence[Point]) -> None:
        self.prepareGeometryChange()
        self._polygon = QPolygonF([to_scene(x, y) for x, y in points])

    def set_margin(self, margin: float) -> None:
        """Scene units that cover the marker radius at the smallest zoom."""
        self.prepareGeometryChange()
        self._margin = margin

    def boundingRect(self) -> QRectF:
        if self._polygon.isEmpty():
            return QRectF()
        m = self._margin
        return self._polygon.boundingRect().adjusted(-m, -m, m, m)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        scale = _device_scale(painter)
        for color, diameter in ((self._border, self._diameter), (self._fill, self._diameter - 3)):
            painter.setPen(_cosmetic_pen(color, diameter * scale))
            painter.drawPoints(self._polygon)


class MapView(QGraphicsView):
    viewport_changed = Signal(object)  # Bounds, debounced
    map_clicked = Signal(float, float)  # projected x, y

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.SmartViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setBackgroundBrush(QColor(theme.SURFACE))

        self.road_item = QGraphicsPathItem()
        # A 1 device-pixel hairline uses Qt's fast cosmetic stroker; wider antialiased pens
        # repaint ~30x slower.
        self.road_item.setPen(_cosmetic_pen(theme.ROAD, 1))
        self.route_item = RoutePathItem(theme.ROUTE, 3, z=3)
        self.node_layer = NodeLayer(theme.NODE_FILL, theme.NODE_BORDER, NODE_DIAMETER_PX, z=1)
        self.visited_layer = NodeLayer(theme.VISITED, theme.VISITED, NODE_DIAMETER_PX, z=2)
        self.start_layer = NodeLayer(theme.START, theme.SURFACE, MARKER_DIAMETER_PX, z=4)
        self.end_layer = NodeLayer(theme.END, theme.SURFACE, MARKER_DIAMETER_PX, z=4)
        self._node_layers = (self.node_layer, self.visited_layer, self.start_layer, self.end_layer)
        for item in (self.road_item, self.route_item, *self._node_layers):
            self.scene().addItem(item)

        self._graph: Graph | None = None
        self._extent = QRectF()
        self._min_scale = 0.0
        self._navigation_enabled = True
        self._press_pos: QPointF | None = None

        self._debounce = QTimer(self, singleShot=True, interval=VIEWPORT_DEBOUNCE_MS)
        self._debounce.timeout.connect(self._emit_viewport)
        self.horizontalScrollBar().valueChanged.connect(self._schedule_viewport)
        self.verticalScrollBar().valueChanged.connect(self._schedule_viewport)

        self.tools = QFrame(self, objectName="mapTools")
        tools_layout = QVBoxLayout(self.tools)
        tools_layout.setContentsMargins(2, 2, 2, 2)
        tools_layout.setSpacing(0)
        self.zoom_in_button = self._tool_button("+", "Zoom In", self.zoom_in)
        self.zoom_out_button = self._tool_button("−", "Zoom Out", self.zoom_out)
        self.fit_button = self._tool_button("⤢", "Fit Map", self.fit_map)
        for button in (self.zoom_in_button, self.zoom_out_button, self.fit_button):
            tools_layout.addWidget(button)
        self._update_tools()

    def _tool_button(self, text: str, tip: str, slot) -> QToolButton:
        button = QToolButton(text=text, toolTip=tip, autoRaise=True)
        button.clicked.connect(slot)
        return button

    @property
    def graph(self) -> Graph | None:
        return self._graph

    def set_graph(self, graph: Graph | None) -> None:
        """Rebuilds the scene; None clears it. The graph itself is never modified."""
        self._graph = graph
        self.set_markers(None, None)
        self.clear_search()
        if graph is None:
            self.road_item.setPath(QPainterPath())
            self.node_layer.set_points([])
            self._extent = QRectF()
            self.setSceneRect(QRectF())
            self._debounce.stop()
        else:
            self.road_item.setPath(_polyline_path([edge.geometry for edge in graph.edges]))
            self.node_layer.set_points([graph.xy(node) for node in graph.node_ids])
            extent = self.node_layer.boundingRect().united(self.road_item.boundingRect())
            margin = max(extent.width(), extent.height()) * FIT_MARGIN or 50.0
            self._extent = extent.adjusted(-margin, -margin, margin, margin)
            # Room to pan around the map even at the smallest zoom.
            pad = max(self._extent.width(), self._extent.height()) * MIN_SCALE_FACTOR
            self.setSceneRect(self._extent.adjusted(-pad, -pad, pad, pad))
            self.fit_map()
        self._update_tools()

    def fit_map(self) -> None:
        if self._graph is None:
            return
        self.fitInView(self._extent, Qt.AspectRatioMode.KeepAspectRatio)
        self._min_scale = self._scale() / MIN_SCALE_FACTOR
        for layer in self._node_layers:
            layer.set_margin(MARKER_DIAMETER_PX / self._min_scale)
        self._schedule_viewport()

    def zoom_in(self) -> None:
        self._zoom(ZOOM_STEP, QGraphicsView.ViewportAnchor.AnchorViewCenter)

    def zoom_out(self) -> None:
        self._zoom(1 / ZOOM_STEP, QGraphicsView.ViewportAnchor.AnchorViewCenter)

    def visible_bounds(self) -> Bounds | None:
        if self._graph is None:
            return None
        rect = self.mapToScene(self.viewport().rect()).boundingRect()
        return Bounds(rect.left(), -rect.bottom(), rect.right(), -rect.top())

    def set_markers(self, start: Point | None, end: Point | None) -> None:
        self.start_layer.set_points([start] if start else [])
        self.end_layer.set_points([end] if end else [])

    def show_search(self, visited_xy: Sequence[Point], route_edges: Sequence[Edge]) -> None:
        self.visited_layer.set_points(visited_xy)
        self.route_item.setPath(_polyline_path([edge.geometry for edge in route_edges]))

    def clear_search(self) -> None:
        self.show_search([], [])

    def set_navigation_enabled(self, enabled: bool) -> None:
        """Pan, zoom, tool buttons, and clicks."""
        self._navigation_enabled = enabled
        mode = QGraphicsView.DragMode.ScrollHandDrag if enabled else QGraphicsView.DragMode.NoDrag
        self.setDragMode(mode)
        self._update_tools()

    def _can_navigate(self) -> bool:
        return self._navigation_enabled and self._graph is not None

    def _update_tools(self) -> None:
        for button in (self.zoom_in_button, self.zoom_out_button, self.fit_button):
            button.setEnabled(self._can_navigate())

    def _scale(self) -> float:
        return self.transform().m11()

    def _zoom(self, factor: float, anchor: QGraphicsView.ViewportAnchor) -> None:
        if not self._can_navigate():
            return
        current = self._scale()
        target = min(max(current * factor, self._min_scale), MAX_SCALE)
        if target == current:
            return
        previous_anchor = self.transformationAnchor()
        self.setTransformationAnchor(anchor)
        self.scale(target / current, target / current)
        self.setTransformationAnchor(previous_anchor)
        self._schedule_viewport()

    def _schedule_viewport(self) -> None:
        if self._graph is not None:
            self._debounce.start()

    def _emit_viewport(self) -> None:
        if (bounds := self.visible_bounds()) is not None:
            self.viewport_changed.emit(bounds)

    def wheelEvent(self, event) -> None:
        """Touchpad: a two-finger swipe pans, Ctrl+scroll (pinch on Windows/Linux) zooms.

        A mouse reports no pixels: the wheel zooms and Shift+wheel pans horizontally.
        """
        if self._can_navigate():
            angle, pixels = event.angleDelta(), event.pixelDelta()
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self._zoom(ZOOM_STEP ** (angle.y() / 120), self.transformationAnchor())
            elif not pixels.isNull():
                # Exact pixels: the map follows the fingers.
                self._pan(pixels.x(), pixels.y())
            elif abs(angle.x()) > abs(angle.y()):
                self._pan(angle.x() / 120 * WHEEL_PAN_PX, 0)  # one notch is WHEEL_PAN_PX
            else:
                self._zoom(ZOOM_STEP ** (angle.y() / 120), self.transformationAnchor())
        event.accept()

    def viewportEvent(self, event) -> bool:
        """The macOS touchpad pinch arrives as a native zoom gesture; `value` is the relative change."""
        if (
            event.type() == QEvent.Type.NativeGesture
            and event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture
        ):
            self._zoom(1 + event.value(), self.transformationAnchor())
            event.accept()
            return True
        return super().viewportEvent(event)

    def _pan(self, dx: float, dy: float) -> None:
        """Moves the content by (dx, dy) screen pixels; Qt's default scrolling ignores pixel deltas."""
        for bar, delta in ((self.horizontalScrollBar(), dx), (self.verticalScrollBar(), dy)):
            bar.setValue(bar.value() - round(delta))

    def keyPressEvent(self, event) -> None:
        # Arrow keys would scroll the view and change the active area.
        if self._can_navigate():
            super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        press_pos, self._press_pos = self._press_pos, None
        if event.button() != Qt.MouseButton.LeftButton or press_pos is None or not self._can_navigate():
            return
        if (event.position() - press_pos).manhattanLength() < CLICK_TOLERANCE_PX:
            self.map_clicked.emit(*from_scene(self.mapToScene(event.position().toPoint())))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.tools.adjustSize()
        self.tools.move(self.width() - self.tools.width() - 10, 10)
        self._schedule_viewport()
