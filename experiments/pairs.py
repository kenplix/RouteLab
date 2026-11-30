import math
import random

import numpy as np

from core.graph import Graph

MIN_DISTANCE_RATIO = 0.25
"""A pair's straight-line distance must be at least this share of the candidates' extent diagonal."""


class NotEnoughPairsError(ValueError):
    def __init__(self, requested: int, available: int) -> None:
        super().__init__(
            f"The active area has only {available} eligible pairs of connected nodes, "
            f"but {requested} were requested."
        )
        self.requested = requested
        self.available = available


def candidate_nodes(graph: Graph) -> list[int]:
    """Sorted nodes of the largest component; ties go to the component with the smallest id (FR-31)."""
    components = graph.connected_components()
    return sorted(components[0]) if components else []


def min_pair_distance(graph: Graph) -> float:
    """Meters; scales with the reachable part of the visible area, so zooming changes route lengths."""
    nodes = candidate_nodes(graph)
    if len(nodes) < 2:
        return 0.0
    xs, ys = zip(*map(graph.xy, nodes))
    return MIN_DISTANCE_RATIO * math.hypot(max(xs) - min(xs), max(ys) - min(ys))


def available_pair_count(graph: Graph, limit: int | None = None) -> int:
    """Unordered candidate pairs at least `min_pair_distance` apart; counting stops at `limit`."""
    nodes = candidate_nodes(graph)
    xy = np.array([graph.xy(node) for node in nodes], dtype=float).reshape(-1, 2)
    threshold = min_pair_distance(graph)
    count = 0
    for i in range(len(nodes) - 1):
        distances = np.hypot(xy[i + 1 :, 0] - xy[i, 0], xy[i + 1 :, 1] - xy[i, 1])
        count += int(np.count_nonzero(distances >= threshold))
        if limit is not None and count >= limit:
            return limit
    return count


def generate_pairs(graph: Graph, count: int, seed: int) -> list[tuple[int, int]]:
    """`count` distinct unordered pairs that are far enough apart (FR-31).

    The same graph, count, and seed give the same list (AC-25).
    """
    available = available_pair_count(graph, limit=count)
    if count > available:
        raise NotEnoughPairsError(count, available)
    nodes = candidate_nodes(graph)
    threshold = min_pair_distance(graph)
    rng = random.Random(seed)
    seen: set[frozenset[int]] = set()
    pairs: list[tuple[int, int]] = []
    while len(pairs) < count:
        a, b = rng.sample(nodes, 2)
        key = frozenset((a, b))
        if key in seen or math.dist(graph.xy(a), graph.xy(b)) < threshold:
            continue
        seen.add(key)
        pairs.append((a, b))
    return pairs
