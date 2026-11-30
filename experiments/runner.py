from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from core.algorithms import Algorithm, run_search
from core.map_processor import MapData
from core.viewport import ActiveArea, Bounds, LonLatBounds
from experiments.pairs import generate_pairs, min_pair_distance

# Spec 5.4.1.
POINT_PAIRS_OPTIONS = (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)
REPEATS_OPTIONS = (1, 5, 10, 15, 20)
SEED_OPTIONS = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 42)
DEFAULT_POINT_PAIRS, DEFAULT_REPEATS, DEFAULT_SEED = 50, 5, 42

ALGORITHMS = (Algorithm.DIJKSTRA, Algorithm.ASTAR)


@dataclass(frozen=True)
class ExperimentConfig:
    point_pairs: int = DEFAULT_POINT_PAIRS
    repeats: int = DEFAULT_REPEATS
    seed: int = DEFAULT_SEED

    def __post_init__(self) -> None:
        for name, value, options in (
            ("point_pairs", self.point_pairs, POINT_PAIRS_OPTIONS),
            ("repeats", self.repeats, REPEATS_OPTIONS),
            ("seed", self.seed, SEED_OPTIONS),
        ):
            if value not in options:
                raise ValueError(f"{name}={value} is not one of {options}")

    @property
    def total_runs(self) -> int:
        """2 × pairs × repeats (FR-34); used internally and in CSV, never shown in the UI."""
        return len(ALGORITHMS) * self.point_pairs * self.repeats


@dataclass(frozen=True)
class RunRecord:
    repeat: int  # 1-based
    pair_index: int  # 1-based
    algorithm: Algorithm
    start: int
    end: int
    found: bool
    length_m: float | None
    visited_nodes: int
    explored_edges: int
    elapsed_ns: int


@dataclass(frozen=True)
class ExperimentSnapshot:
    """Map, area, and settings frozen at the start of a series (FR-32, 8.2)."""

    map_file: str
    map_sha256: str
    crs: str
    bounds: Bounds
    lonlat_bounds: LonLatBounds | None
    node_count: int
    edge_count: int
    min_pair_distance_m: float
    config: ExperimentConfig
    started_at: datetime  # timezone-aware local time


@dataclass(frozen=True)
class ExperimentResult:
    snapshot: ExperimentSnapshot
    pairs: tuple[tuple[int, int], ...]
    records: tuple[RunRecord, ...] = field(repr=False)
    finished_at: datetime

    @property
    def executed_runs(self) -> int:
        return len(self.records)

    @property
    def duration(self) -> timedelta:
        """Whole series from the snapshot to the last run, including pair generation."""
        return self.finished_at - self.snapshot.started_at


class ExperimentCancelled(Exception):
    pass


def run_experiment(
    map_data: MapData,
    area: ActiveArea,
    config: ExperimentConfig,
    on_progress: Callable[[int, int], None] | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> ExperimentResult:
    """Runs both algorithms on the same pairs in every repeat; never returns a partial result (EX-05).

    Raises `NotEnoughPairsError` if the area is too small and `ExperimentCancelled` if stopped.
    """
    snapshot = ExperimentSnapshot(
        map_file=map_data.file_name,
        map_sha256=map_data.sha256,
        crs=map_data.crs,
        bounds=area.bounds,
        lonlat_bounds=area.lonlat_bounds,
        node_count=area.node_count,
        edge_count=area.edge_count,
        min_pair_distance_m=min_pair_distance(area.graph),
        config=config,
        started_at=datetime.now().astimezone(),
    )
    pairs = generate_pairs(area.graph, config.point_pairs, config.seed)
    total = config.total_runs
    records: list[RunRecord] = []
    for repeat in range(1, config.repeats + 1):
        for pair_index, (start, end) in enumerate(pairs, start=1):
            for algorithm in ALGORITHMS:
                if should_stop is not None and should_stop():
                    raise ExperimentCancelled
                result = run_search(area.graph, start, end, algorithm)
                # Scalars only: visited sets would keep up to 4000 node sets in memory.
                records.append(
                    RunRecord(
                        repeat=repeat,
                        pair_index=pair_index,
                        algorithm=algorithm,
                        start=start,
                        end=end,
                        found=result.found,
                        length_m=result.length_m,
                        visited_nodes=result.visited_nodes,
                        explored_edges=result.explored_edges,
                        elapsed_ns=result.elapsed_ns,
                    )
                )
                if on_progress is not None:
                    on_progress(len(records), total)
    return ExperimentResult(snapshot, tuple(pairs), tuple(records), datetime.now().astimezone())
