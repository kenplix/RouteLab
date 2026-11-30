from dataclasses import dataclass
from enum import Enum, auto

from core.algorithms import Algorithm, SearchResult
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
    SEARCHING = auto()  # RS-06
    ROUTE_FOUND = auto()  # RS-07
    NO_ROUTE = auto()  # RS-08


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


def format_length(meters: float) -> str:
    return f"{meters:.0f} m" if meters < 1000 else f"{meters / 1000:.2f} km"


def format_time(elapsed_ns: int) -> str:
    return f"{elapsed_ns / 1e6:.2f} ms"


def format_count(count: int) -> str:
    return f"{count:,}"


class RouteSearchModel:
    """What the Route Search tab displays, without Qt (spec 7.6)."""

    def __init__(self) -> None:
        self._algorithm = Algorithm.DIJKSTRA
        self._file_name: str | None = None
        self._loading = False
        self._searching = False
        self._experiment_running = False
        self._area: ActiveArea | None = None
        self._start: int | None = None
        self._end: int | None = None
        self._result: SearchResult | None = None
        self._notice: tuple[str, str] | None = None  # (text, kind) until the next action

    @property
    def algorithm(self) -> Algorithm:
        return self._algorithm

    @property
    def result(self) -> SearchResult | None:
        """The single latest run (FR-18); cleared whenever its inputs change."""
        return self._result

    @property
    def searching(self) -> bool:
        return self._searching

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
        if self._searching:
            return RsState.SEARCHING
        if self._result is not None:
            return RsState.ROUTE_FOUND if self._result.found else RsState.NO_ROUTE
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
        """Invalidates the result; points outside the new area are dropped (RS-10)."""
        self._area = area
        self._result = None
        self._notice = None
        before = (self._start, self._end)
        self._start, self._end = (node if self._in_area(node) else None for node in before)
        if (self._start, self._end) != before:
            self._notice = (POINTS_LEFT_AREA, "warning")

    def click_node(self, node: int) -> None:
        """Fills the missing point (start first); with both set, starts a new selection (7.4)."""
        if not self._in_area(node):
            return
        self._result = None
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
        """Removes points, the result, and notices; the map, area, zoom, and algorithm stay (7.6)."""
        self._start = self._end = None
        self._result = None
        self._notice = None

    def reset_for_new_map(self) -> None:
        self.clear()
        self._area = None

    def set_algorithm(self, algorithm: Algorithm) -> None:
        """Clears the result and never starts a search (AC-13)."""
        if algorithm is not self._algorithm:
            self._algorithm = algorithm
            self._result = None
            self._notice = None

    def set_experiment_running(self, running: bool) -> None:
        """A running series locks Open File and Find Route so its timings stay clean (7.6)."""
        self._experiment_running = running

    def start_search(self) -> tuple[ActiveArea, int, int, Algorithm]:
        """Returns the immutable snapshot the worker searches on."""
        if not self.find_enabled:
            raise RuntimeError("Find Route is not available in the current state")
        self._searching = True
        self._result = None
        self._notice = None
        return self._area, self._start, self._end, self._algorithm

    def search_succeeded(self, result: SearchResult) -> None:
        self._searching = False
        if (result.start, result.end, result.algorithm) == (self._start, self._end, self._algorithm):
            self._result = result

    def search_failed(self, message: str) -> None:
        self._searching = False
        self._notice = (f"Search failed: {message}", "error")

    def _in_area(self, node: int | None) -> bool:
        return node is not None and self._area is not None and self._area.contains_node(node)

    @property
    def footer(self) -> FooterContent:
        if self._loading:
            return FooterContent("Loading map…", "busy")
        if self._searching:
            metrics = (("Algorithm", str(self._algorithm)), *EMPTY_METRICS[1:])
            return FooterContent(f"Searching ({self._algorithm})…", "busy", metrics)
        if self._notice is not None:
            return FooterContent(*self._notice)
        if (result := self._result) is not None:
            metrics = (
                ("Algorithm", str(result.algorithm)),
                ("Route Length", format_length(result.length_m) if result.found else NO_VALUE),
                ("Visited Nodes", format_count(result.visited_nodes)),
                ("Explored Edges", format_count(result.explored_edges)),
                ("Execution Time", format_time(result.elapsed_ns)),
            )
            if result.found:
                return FooterContent("Route found", "success", metrics)
            return FooterContent("No route found", "error", metrics)
        if self.state is RsState.READY:
            return FooterContent(f"Ready to find route ({self._algorithm})", "info")
        return FooterContent(_STATUS[self.state], "info")

    @property
    def busy(self) -> bool:
        """Loading or searching: inputs that change the search data are locked."""
        return self._loading or self._searching

    @property
    def open_enabled(self) -> bool:
        return not self.busy and not self._experiment_running

    @property
    def find_enabled(self) -> bool:
        """Both points exist and lie in the active area (AC-20); also after a result (RS-07, RS-08)."""
        points_valid = self._in_area(self._start) and self._in_area(self._end)
        return not self.busy and not self._experiment_running and points_valid

    @property
    def clear_enabled(self) -> bool:
        has_points = self._start is not None or self._end is not None
        return not self.busy and self._file_name is not None and has_points
