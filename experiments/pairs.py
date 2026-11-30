import random

from core.graph import Graph


class NotEnoughPairsError(ValueError):
    def __init__(self, requested: int, available: int) -> None:
        super().__init__(
            f"The active area has only {available} unique pairs of connected nodes, "
            f"but {requested} were requested."
        )
        self.requested = requested
        self.available = available


def candidate_nodes(graph: Graph) -> list[int]:
    """Sorted nodes of the largest component; ties go to the component with the smallest id (FR-31)."""
    components = graph.connected_components()
    return sorted(components[0]) if components else []


def available_pair_count(graph: Graph) -> int:
    n = len(candidate_nodes(graph))
    return n * (n - 1) // 2


def generate_pairs(graph: Graph, count: int, seed: int) -> list[tuple[int, int]]:
    """`count` distinct unordered pairs; the same graph, count, and seed give the same list (AC-25)."""
    nodes = candidate_nodes(graph)
    available = len(nodes) * (len(nodes) - 1) // 2
    if count > available:
        raise NotEnoughPairsError(count, available)
    rng = random.Random(seed)
    seen: set[frozenset[int]] = set()
    pairs: list[tuple[int, int]] = []
    while len(pairs) < count:
        a, b = rng.sample(nodes, 2)
        if (key := frozenset((a, b))) not in seen:
            seen.add(key)
            pairs.append((a, b))
    return pairs
