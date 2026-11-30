from dataclasses import dataclass
from enum import Enum, auto

from core.algorithms import Algorithm, SearchResult
from core.graph import Graph

NO_VALUE = "—"
METRIC_NAMES = ("Algorithm", "Route Length", "Visited Nodes", "Explored Edges", "Execution Time")
EMPTY_METRICS = tuple((name, NO_VALUE) for name in METRIC_NAMES)

POINTS_EQUAL = "Start and end points must be different nodes."


class PointRole(Enum):
    START = auto()
    END = auto()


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
    """What the Route Search tab displays, without Qt (spec 7.6).

    It works on the whole loaded graph: panning and zooming never touch points or results.
    """

    def __init__(self) -> None:
        self._algorithm = Algorithm.DIJKSTRA
        self._file_name: str | None = None
        self._loading = False
        self._searching = False
        self._experiment_running = False
        self._graph: Graph | None = None
        self._start: int | None = None
        self._end: int | None = None
        self._target = PointRole.START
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
    def graph(self) -> Graph | None:
        """The whole loaded road network, the search space of Route Search (4.2)."""
        return self._graph

    @property
    def target(self) -> PointRole:
        """The point that the next map click sets (7.4)."""
        return self._target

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

    def dismiss_notice(self) -> bool:
        """Panning and zooming end footer notices (7.6); True if there was one."""
        dismissed = self._notice is not None
        self._notice = None
        return dismissed

    @property
    def points_editable(self) -> bool:
        return self._graph is not None and not self.busy

    def set_target(self, role: PointRole) -> None:
        """Chooses which point the next click sets, so a placed point can be refined (7.4)."""
        if self.points_editable:
            self._target = role

    def click_node(self, node: int) -> None:
        """Sets the target point; the other point, if missing, becomes the next target (7.4)."""
        if not self.points_editable or not self._graph.has_node(node):
            return
        current, other = (
            (self._start, self._end) if self._target is PointRole.START else (self._end, self._start)
        )
        if node == current:
            return
        self._notice = None
        if node == other:
            self._notice = (POINTS_EQUAL, "warning")
            return
        self._result = None
        if self._target is PointRole.START:
            self._start = node
            self._target = PointRole.END if self._end is None else self._target
        else:
            self._end = node
            self._target = PointRole.START if self._start is None else self._target

    def clear(self) -> None:
        """Removes points, the result, and notices; the map, zoom, and algorithm stay (7.6)."""
        self._start = self._end = None
        self._target = PointRole.START
        self._result = None
        self._notice = None

    def reset_for_new_map(self, graph: Graph | None = None) -> None:
        self.clear()
        self._graph = graph

    def set_algorithm(self, algorithm: Algorithm) -> None:
        """Clears the result and never starts a search (AC-13)."""
        if algorithm is not self._algorithm:
            self._algorithm = algorithm
            self._result = None
            self._notice = None

    def set_experiment_running(self, running: bool) -> None:
        """A running series locks Open File and Find Route so its timings stay clean (7.6)."""
        self._experiment_running = running

    def start_search(self) -> tuple[Graph, int, int, Algorithm]:
        """Returns the immutable snapshot the worker searches on: the whole graph."""
        if not self.find_enabled:
            raise RuntimeError("Find Route is not available in the current state")
        self._searching = True
        self._result = None
        self._notice = None
        return self._graph, self._start, self._end, self._algorithm

    def search_succeeded(self, result: SearchResult) -> None:
        self._searching = False
        if (result.start, result.end, result.algorithm) == (self._start, self._end, self._algorithm):
            self._result = result

    def search_failed(self, message: str) -> None:
        self._searching = False
        self._notice = (f"Search failed: {message}", "error")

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
        """Both points are set (AC-20); also after a result (RS-07, RS-08)."""
        has_points = self._start is not None and self._end is not None
        return not self.busy and not self._experiment_running and has_points

    @property
    def clear_enabled(self) -> bool:
        has_points = self._start is not None or self._end is not None
        return not self.busy and self._file_name is not None and has_points
