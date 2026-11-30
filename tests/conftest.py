import math
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.graph import Edge, Graph  # noqa: E402


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture
def wait_until(qapp):
    """Processes Qt events until `predicate()` is true or the timeout expires."""

    def wait(predicate, timeout_s: float = 10.0) -> None:
        deadline = time.monotonic() + timeout_s
        while not predicate():
            if time.monotonic() > deadline:
                pytest.fail("Timed out waiting for the condition")
            QTest.qWait(10)

    return wait


def build_graph(nodes, edge_specs) -> Graph:
    """Edge specs are (u, v) or (u, v, length); ids are assigned in order, geometry is straight."""
    edges = []
    for edge_id, spec in enumerate(edge_specs):
        u, v = spec[:2]
        (x1, y1), (x2, y2) = nodes[u], nodes[v]
        length = spec[2] if len(spec) == 3 else math.hypot(x2 - x1, y2 - y1)
        edges.append(Edge(edge_id, u, v, length, ((x1, y1), (x2, y2))))
    return Graph(nodes, edges)


def build_grid(size: int, spacing: float = 10.0) -> Graph:
    """Square grid; node id = row * size + col."""
    nodes = {r * size + c: (c * spacing, r * spacing) for r in range(size) for c in range(size)}
    specs = [(n, n + 1) for n in nodes if n % size != size - 1]
    specs += [(n, n + size) for n in nodes if n + size in nodes]
    return build_graph(nodes, specs)


@pytest.fixture
def make_graph():
    return build_graph


@pytest.fixture
def make_grid():
    return build_grid


@pytest.fixture
def make_summary():
    """Synthetic summary: Dijkstra median/mean 12.6/14 ms, A* 6.1/7 ms; `differing` pairs have different lengths."""
    from core.algorithms import Algorithm
    from experiments.metrics import (
        AlgorithmSummary,
        ExperimentSummary,
        PairAlgorithmStats,
        PairSummary,
    )

    D, A = Algorithm.DIJKSTRA, Algorithm.ASTAR

    def build(pairs: int = 5, differing: tuple[int, ...] = ()) -> ExperimentSummary:
        def stats(visited, length):
            return PairAlgorithmStats(visited, visited * 2, 1.0, 1.5, length)

        pair_summaries = tuple(
            PairSummary(
                i,
                1,
                2,
                {D: stats(600, 1000.0 * i), A: stats(300, 1000.0 * i + (5.0 if i in differing else 0))},
                i not in differing,
            )
            for i in range(1, pairs + 1)
        )
        by_algorithm = {
            D: AlgorithmSummary(D, pairs * 5, 14.0, 12.6, 602.0, 600.0, 1204.0, pairs * 5),
            A: AlgorithmSummary(A, pairs * 5, 7.0, 6.1, 270.0, 270.0, 540.0, pairs * 5),
        }
        return ExperimentSummary(pair_summaries, by_algorithm, not differing, tuple(differing))

    return build
