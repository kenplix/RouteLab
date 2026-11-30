import csv
from pathlib import Path

from experiments.metrics import LENGTH_ABS_TOL, LENGTH_REL_TOL
from experiments.pairs import MIN_DISTANCE_RATIO
from experiments.runner import ExperimentResult

COLUMNS = (
    "repeat",
    "pair_index",
    "algorithm",
    "start_node",
    "end_node",
    "found",
    "route_length_m",
    "visited_nodes",
    "explored_edges",
    "execution_time_ns",
    "execution_time_ms",
)


def _yes_no(value: bool) -> str:
    return "yes" if value else "no"


def metadata(result: ExperimentResult, area_is_current: bool) -> list[tuple[str, str]]:
    """Always from the snapshot taken at the start of the series, never from the current area (FR-32)."""
    snapshot = result.snapshot
    config = snapshot.config
    b = snapshot.bounds
    lonlat = snapshot.lonlat_bounds
    return [
        ("app", "RouteLab"),
        ("map_file", snapshot.map_file),
        ("map_sha256", snapshot.map_sha256),
        ("crs", snapshot.crs),
        ("bounds_projected", f"{b.min_x:.3f}, {b.min_y:.3f}, {b.max_x:.3f}, {b.max_y:.3f}"),
        ("bounds_lonlat", ", ".join(f"{v:.7f}" for v in lonlat) if lonlat else ""),
        ("active_nodes", str(snapshot.node_count)),
        ("active_edges", str(snapshot.edge_count)),
        ("min_pair_distance_m", f"{snapshot.min_pair_distance_m:.3f}"),
        ("min_pair_distance_rule", f"{MIN_DISTANCE_RATIO:g} × diagonal of the largest component extent"),
        ("point_pairs", str(config.point_pairs)),
        ("repeats", str(config.repeats)),
        ("random_seed", str(config.seed)),
        ("planned_runs", str(config.total_runs)),
        ("executed_runs", str(result.executed_runs)),
        ("started_at", snapshot.started_at.isoformat(timespec="seconds")),
        ("finished_at", result.finished_at.isoformat(timespec="seconds")),
        ("area_is_current_at_export", _yes_no(area_is_current)),
        ("data_source", "Map data © OpenStreetMap contributors (ODbL)"),
        ("length_tolerance", f"rel={LENGTH_REL_TOL:g}, abs={LENGTH_ABS_TOL:g} m"),
    ]


def write_csv(path: Path, result: ExperimentResult, area_is_current: bool) -> None:
    with Path(path).open("w", encoding="utf-8", newline="") as file:
        for key, value in metadata(result, area_is_current):
            file.write(f"# {key}: {value}\n")
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(COLUMNS)
        for r in result.records:
            writer.writerow(
                (
                    r.repeat,
                    r.pair_index,
                    r.algorithm,
                    r.start,
                    r.end,
                    _yes_no(r.found),
                    "" if r.length_m is None else r.length_m,
                    r.visited_nodes,
                    r.explored_edges,
                    r.elapsed_ns,
                    r.elapsed_ns / 1e6,
                )
            )
