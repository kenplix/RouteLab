from dataclasses import dataclass
from enum import Enum, auto

from core.algorithms import Algorithm
from core.viewport import ActiveArea

NO_VALUE = "—"
METRIC_NAMES = ("Algorithm", "Route Length", "Visited Nodes", "Explored Edges", "Execution Time")
EMPTY_METRICS = tuple((name, NO_VALUE) for name in METRIC_NAMES)

POINTS_LEFT_AREA = "Selected points left the visible area. Select them again."
END_EQUALS_START = "End point must differ from start point."


class RsState(Enum):
    NO_MAP = auto()  # RS-01
    LOADING = auto()  # RS-02
    MAP_READY = auto()  # RS-03
    START_SELECTED = auto()  # RS-04
    READY = auto()  # RS-05


@dataclass(frozen=True)
class FooterContent:
    status: str
    kind: str  # info | busy | success | error | warning
    metrics: tuple[tuple[str, str], ...] = EMPTY_METRICS


_STATUS = {
    RsState.NO_MAP: "No map loaded",
    RsState.MAP_READY: "Select start point",
    RsState.START_SELECTED: "Select end point",
}


class RouteSearchModel:
    """What the Route Search tab displays, without Qt (spec 7.6)."""

    def __init__(self) -> None:
        self.algorithm = Algorithm.DIJKSTRA
        self._file_name: str | None = None
        self._loading = False
        self._area: ActiveArea | None = None
        self._start: int | None = None
        self._end: int | None = None
        self._notice: tuple[str, str] | None = None  # (text, kind) until the next action

    @property
    def file_name(self) -> str | None:
        """Name of the successfully loaded map; kept while another file loads or fails (RS-09)."""
        return self._file_name

    @property
    def area(self) -> ActiveArea | None:
        return self._area

    @property
    def start(self) -> int | None:
        return self._start

    @property
    def end(self) -> int | None:
        return self._end

    @property
    def state(self) -> RsState:
        if self._loading:
            return RsState.LOADING
        if not self._file_name:
            return RsState.NO_MAP
        if self._start is None:
            return RsState.MAP_READY
        return RsState.START_SELECTED if self._end is None else RsState.READY

    def start_loading(self) -> None:
        self._loading = True
        self._notice = None

    def load_succeeded(self, file_name: str) -> None:
        self._loading = False
        self._file_name = file_name

    def load_failed(self, message: str) -> None:
        self._loading = False
        self._notice = (f"Failed to load map: {message}", "error")

    def set_area(self, area: ActiveArea | None) -> None:
        """Points outside the new area are dropped (RS-10)."""
        self._area = area
        self._notice = None
        before = (self._start, self._end)
        self._start, self._end = (node if self._in_area(node) else None for node in before)
        if (self._start, self._end) != before:
            self._notice = (POINTS_LEFT_AREA, "warning")

    def click_node(self, node: int) -> None:
        """Fills the missing point (start first); with both set, starts a new selection (7.4)."""
        if not self._in_area(node):
            return
        self._notice = None
        if self._start is not None and self._end is not None:
            self._start, self._end = node, None
        elif node in (self._start, self._end):
            self._notice = (END_EQUALS_START, "warning")
        elif self._start is None:
            self._start = node
        else:
            self._end = node

    def clear(self) -> None:
        """Removes points and notices; the map, area, zoom, and algorithm stay (7.6)."""
        self._start = self._end = None
        self._notice = None

    def reset_for_new_map(self) -> None:
        self.clear()
        self._area = None

    def _in_area(self, node: int | None) -> bool:
        return node is not None and self._area is not None and self._area.contains_node(node)

    @property
    def footer(self) -> FooterContent:
        if self._loading:
            return FooterContent("Loading map…", "busy")
        if self._notice is not None:
            return FooterContent(*self._notice)
        if self.state is RsState.READY:
            return FooterContent(f"Ready to find route ({self.algorithm})", "info")
        return FooterContent(_STATUS[self.state], "info")

    @property
    def open_enabled(self) -> bool:
        return not self._loading

    @property
    def find_enabled(self) -> bool:
        """Only in RS-05: both points exist and lie in the active area (AC-20)."""
        return not self._loading and self._in_area(self._start) and self._in_area(self._end)

    @property
    def clear_enabled(self) -> bool:
        has_points = self._start is not None or self._end is not None
        return not self._loading and self._file_name is not None and has_points
