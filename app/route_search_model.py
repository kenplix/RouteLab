from dataclasses import dataclass
from enum import Enum, auto

NO_VALUE = "—"
METRIC_NAMES = ("Algorithm", "Route Length", "Visited Nodes", "Explored Edges", "Execution Time")
EMPTY_METRICS = tuple((name, NO_VALUE) for name in METRIC_NAMES)


class RsState(Enum):
    NO_MAP = auto()
    LOADING = auto()
    MAP_READY = auto()


@dataclass(frozen=True)
class FooterContent:
    status: str
    kind: str  # info | busy | success | error | warning
    metrics: tuple[tuple[str, str], ...] = EMPTY_METRICS


class RouteSearchModel:
    """What the Route Search tab displays, without Qt (spec 7.6)."""

    def __init__(self) -> None:
        self._file_name: str | None = None
        self._loading = False
        self._error: str | None = None

    @property
    def file_name(self) -> str | None:
        """Name of the successfully loaded map; kept while another file loads or fails (RS-09)."""
        return self._file_name

    @property
    def state(self) -> RsState:
        if self._loading:
            return RsState.LOADING
        return RsState.MAP_READY if self._file_name else RsState.NO_MAP

    def start_loading(self) -> None:
        self._loading = True
        self._error = None

    def load_succeeded(self, file_name: str) -> None:
        self._loading = False
        self._file_name = file_name

    def load_failed(self, message: str) -> None:
        self._loading = False
        self._error = message

    @property
    def footer(self) -> FooterContent:
        if self._loading:
            return FooterContent("Loading map…", "busy")
        if self._error is not None:
            return FooterContent(f"Failed to load map: {self._error}", "error")
        if self._file_name:
            return FooterContent("Select start point", "info")
        return FooterContent("No map loaded", "info")

    @property
    def open_enabled(self) -> bool:
        return not self._loading

    @property
    def find_enabled(self) -> bool:
        return False

    @property
    def clear_enabled(self) -> bool:
        return False
