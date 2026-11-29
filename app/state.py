from PySide6.QtCore import QObject, Signal

from core.map_processor import MapData
from core.viewport import ActiveArea, Bounds, build_active_area


class AppState(QObject):
    """The single active map and active area shared by both tabs."""

    map_changed = Signal(object)  # MapData | None
    area_changed = Signal(object)  # ActiveArea | None
    busy_changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.map_data: MapData | None = None
        self.active_area: ActiveArea | None = None
        self.search_running = False
        self.experiment_running = False

    def set_map(self, map_data: MapData | None) -> None:
        """Replaces the map; listeners reset their dependent state (spec 3.3)."""
        self.map_data = map_data
        self.active_area = None
        self.map_changed.emit(map_data)
        self.area_changed.emit(None)

    def set_view_bounds(self, bounds: Bounds | None) -> None:
        """The only place that builds the active area (FR-22)."""
        if self.map_data is None or bounds is None:
            self.active_area = None
        else:
            lonlat_bounds = self.map_data.bounds_to_lonlat(bounds)
            self.active_area = build_active_area(self.map_data.graph, bounds, lonlat_bounds)
        self.area_changed.emit(self.active_area)

    def set_search_running(self, running: bool) -> None:
        if running != self.search_running:
            self.search_running = running
            self.busy_changed.emit()

    def set_experiment_running(self, running: bool) -> None:
        if running != self.experiment_running:
            self.experiment_running = running
            self.busy_changed.emit()
