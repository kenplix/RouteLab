from dataclasses import dataclass, replace
from datetime import timedelta
from enum import Enum, auto

from core.map_processor import MapData
from core.viewport import ActiveArea
from experiments.metrics import ExperimentSummary, summarize
from experiments.pairs import available_pair_count
from experiments.runner import POINT_PAIRS_OPTIONS, ExperimentConfig, ExperimentResult

NO_MAP_TEXT = "No map loaded. Open an .osm file in the Route Search tab."
READY_TEXT = "Ready to run experiment"
NOT_ENOUGH_PAIRS_TEXT = (
    "Not enough point pairs in the active area. Zoom out in Route Search to expand it."
)
PAIRS_TOO_HIGH_TEXT = (
    "Selected Point Pairs is not available for the current area. Choose a smaller value."
)
RUNNING_TEXT = "Running experiment…"
COMPLETED_TEXT = "Experiment Completed"
STALE_TEXT = (
    "Results refer to the previous map area. Run the experiment again for the current area."
)


def format_duration(duration: timedelta) -> str:
    seconds = duration.total_seconds()
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 60:
        return f"{seconds:.1f} s"
    minutes, whole_seconds = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    return f"{minutes} min {whole_seconds:02d} s"


class ExState(Enum):
    NO_MAP = auto()  # EX-01
    READY = auto()  # EX-02
    RUNNING = auto()  # EX-03
    COMPLETED = auto()  # EX-04; EX-06 is `stale` on top of it
    ERROR = auto()  # EX-05


@dataclass(frozen=True)
class ExperimentsFooter:
    """Never contains numeric settings or the total run count (FR-36, AC-30)."""

    status: str
    kind: str  # info | busy | success | error | warning
    progress: int | None = None  # percentage of completed runs while running
    metrics: tuple[tuple[str, str], ...] = ()  # "Total Time" of a completed series


class ExperimentsModel:
    """What the Experiments tab displays, without Qt (spec 7.7)."""

    def __init__(self) -> None:
        self._config = ExperimentConfig()
        self._map: MapData | None = None
        self._area: ActiveArea | None = None
        self._available_pairs = 0
        self._running = False
        self._percent = 0
        self._result: ExperimentResult | None = None
        self._summary: ExperimentSummary | None = None
        self._error: str | None = None

    @property
    def config(self) -> ExperimentConfig:
        return self._config

    @property
    def map_data(self) -> MapData | None:
        return self._map

    @property
    def area(self) -> ActiveArea | None:
        return self._area

    @property
    def result(self) -> ExperimentResult | None:
        return self._result

    @property
    def summary(self) -> ExperimentSummary | None:
        return self._summary

    @property
    def available_pairs(self) -> int:
        return self._available_pairs

    @property
    def state(self) -> ExState:
        if self._map is None:
            return ExState.NO_MAP
        if self._running:
            return ExState.RUNNING
        if self._result is not None:
            return ExState.COMPLETED
        return ExState.ERROR if self._error is not None else ExState.READY

    @property
    def stale(self) -> bool:
        """The result was measured on another area (EX-06); it and its metadata stay unchanged."""
        if self._result is None or self._running:
            return False
        return self._area is None or self._area.bounds != self._result.snapshot.bounds

    def set_map(self, map_data: MapData | None) -> None:
        """A new file drops the results (3.3)."""
        self._map = map_data
        self._area = None
        self._available_pairs = 0
        self._clear_results()

    def set_area(self, area: ActiveArea | None) -> None:
        self._area = area
        # Only comparisons with the options matter, so counting stops at the largest one.
        limit = max(POINT_PAIRS_OPTIONS)
        self._available_pairs = available_pair_count(area.graph, limit) if area is not None else 0

    def set_point_pairs(self, value: int) -> None:
        self._set_config(point_pairs=value)

    def set_repeats(self, value: int) -> None:
        self._set_config(repeats=value)

    def set_seed(self, value: int) -> None:
        self._set_config(seed=value)

    def _set_config(self, **change: int) -> None:
        """Refused while running; a real change clears the results and export (FR-37, AC-32)."""
        config = replace(self._config, **change)
        if self._running or config == self._config:
            return
        self._config = config
        self._clear_results()

    def _clear_results(self) -> None:
        self._result = None
        self._summary = None
        self._error = None

    def start_run(self) -> tuple[MapData, ActiveArea, ExperimentConfig]:
        if not self.run_enabled:
            raise RuntimeError("Run Experiment is not available in the current state")
        self._running = True
        self._percent = 0
        self._clear_results()
        return self._map, self._area, self._config

    def progress(self, completed: int, total: int) -> bool:
        """Stores the percentage of completed runs; True when the integer percentage changed."""
        percent = 100 * completed // total
        changed = percent != self._percent
        self._percent = percent
        return changed

    def run_succeeded(self, result: ExperimentResult) -> None:
        self._running = False
        self._result = result
        self._summary = summarize(result)

    def run_failed(self, message: str) -> None:
        """No partial results are kept (EX-05)."""
        self._running = False
        self._error = message

    @property
    def disabled_pair_options(self) -> frozenset[int]:
        """Point Pairs values that the current area cannot provide (FR-35)."""
        return frozenset(option for option in POINT_PAIRS_OPTIONS if option > self._available_pairs)

    @property
    def run_enabled(self) -> bool:
        return (
            self._map is not None
            and self._area is not None
            and not self._running
            and self._config.point_pairs <= self._available_pairs
        )

    @property
    def export_enabled(self) -> bool:
        return self._result is not None and not self._running

    @property
    def settings_enabled(self) -> bool:
        return not self._running

    @property
    def footer(self) -> ExperimentsFooter:
        state = self.state
        if state is ExState.NO_MAP:
            return ExperimentsFooter(NO_MAP_TEXT, "info")
        if state is ExState.RUNNING:
            return ExperimentsFooter(RUNNING_TEXT, "busy", self._percent)
        if state is ExState.COMPLETED:
            total = (("Total Time", format_duration(self._result.duration)),)
            if self.stale:
                return ExperimentsFooter(STALE_TEXT, "warning", metrics=total)
            return ExperimentsFooter(COMPLETED_TEXT, "success", metrics=total)
        if state is ExState.ERROR:
            return ExperimentsFooter(f"Experiment failed: {self._error}", "error")
        if self._available_pairs < min(POINT_PAIRS_OPTIONS):
            return ExperimentsFooter(NOT_ENOUGH_PAIRS_TEXT, "warning")
        if self._config.point_pairs > self._available_pairs:
            return ExperimentsFooter(PAIRS_TOO_HIGH_TEXT, "warning")
        return ExperimentsFooter(READY_TEXT, "info")
