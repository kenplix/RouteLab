import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core.graph import Edge, Graph  # noqa: E402


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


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
