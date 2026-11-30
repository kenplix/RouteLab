import math
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from statistics import fmean, median

from core.algorithms import Algorithm
from experiments.runner import ALGORITHMS, ExperimentResult, RunRecord

LENGTH_REL_TOL, LENGTH_ABS_TOL = 1e-9, 1e-6  # spec 7.7; absolute tolerance in meters


@dataclass(frozen=True)
class PairAlgorithmStats:
    visited_nodes: int
    explored_edges: int
    median_time_ms: float
    mean_time_ms: float
    length_m: float | None


@dataclass(frozen=True)
class PairSummary:
    pair_index: int
    start: int
    end: int
    by_algorithm: Mapping[Algorithm, PairAlgorithmStats]
    lengths_consistent: bool


@dataclass(frozen=True)
class AlgorithmSummary:
    algorithm: Algorithm
    runs: int
    mean_time_ms: float
    median_time_ms: float
    mean_visited_nodes: float
    median_visited_nodes: float
    mean_explored_edges: float
    found_runs: int


@dataclass(frozen=True)
class ExperimentSummary:
    pairs: tuple[PairSummary, ...]
    by_algorithm: Mapping[Algorithm, AlgorithmSummary]
    all_lengths_consistent: bool
    inconsistent_pairs: tuple[int, ...]


def lengths_match(a: float | None, b: float | None) -> bool:
    """Equal within the spec tolerance; two missing routes also match (7.7)."""
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=LENGTH_REL_TOL, abs_tol=LENGTH_ABS_TOL)


def _ms(records: list[RunRecord]) -> list[float]:
    return [record.elapsed_ns / 1e6 for record in records]


def _pair_stats(records: list[RunRecord]) -> PairAlgorithmStats:
    # Visited and explored counts are deterministic across repeats (NFR-07), so the first run is used.
    first = records[0]
    times = _ms(records)
    return PairAlgorithmStats(
        visited_nodes=first.visited_nodes,
        explored_edges=first.explored_edges,
        median_time_ms=median(times),
        mean_time_ms=fmean(times),
        length_m=first.length_m,
    )


def _algorithm_summary(algorithm: Algorithm, records: list[RunRecord]) -> AlgorithmSummary:
    times = _ms(records)
    visited = [record.visited_nodes for record in records]
    return AlgorithmSummary(
        algorithm=algorithm,
        runs=len(records),
        mean_time_ms=fmean(times),
        median_time_ms=median(times),
        mean_visited_nodes=fmean(visited),
        median_visited_nodes=median(visited),
        mean_explored_edges=fmean(record.explored_edges for record in records),
        found_runs=sum(record.found for record in records),
    )


def summarize(result: ExperimentResult) -> ExperimentSummary:
    """Per-pair statistics over repeats and per-algorithm statistics over all runs (FR-27)."""
    by_pair: dict[tuple[int, Algorithm], list[RunRecord]] = defaultdict(list)
    by_algorithm: dict[Algorithm, list[RunRecord]] = defaultdict(list)
    for record in result.records:
        by_pair[record.pair_index, record.algorithm].append(record)
        by_algorithm[record.algorithm].append(record)

    pairs = []
    for pair_index, (start, end) in enumerate(result.pairs, start=1):
        stats = {algorithm: _pair_stats(by_pair[pair_index, algorithm]) for algorithm in ALGORITHMS}
        consistent = lengths_match(*(stats[algorithm].length_m for algorithm in ALGORITHMS))
        pairs.append(PairSummary(pair_index, start, end, stats, consistent))

    inconsistent = tuple(pair.pair_index for pair in pairs if not pair.lengths_consistent)
    return ExperimentSummary(
        pairs=tuple(pairs),
        by_algorithm={a: _algorithm_summary(a, by_algorithm[a]) for a in ALGORITHMS},
        all_lengths_consistent=not inconsistent,
        inconsistent_pairs=inconsistent,
    )
