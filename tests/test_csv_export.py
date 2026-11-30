import csv
import hashlib
from dataclasses import replace
from pathlib import Path

import pytest

from core.map_processor import load_map
from core.viewport import Bounds, build_active_area
from experiments.csv_export import COLUMNS, write_csv
from experiments.runner import ExperimentConfig, run_experiment

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def grid_map():
    return load_map(FIXTURES / "grid.osm")


@pytest.fixture(scope="module")
def result(grid_map):
    area = build_active_area(grid_map.graph, grid_map.bounds, grid_map.bounds_to_lonlat(grid_map.bounds))
    return run_experiment(grid_map, area, ExperimentConfig(point_pairs=10, repeats=1, seed=42))


def read(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    meta = dict(line[2:].split(": ", 1) for line in lines if line.startswith("# "))
    rows = list(csv.reader(line for line in lines if not line.startswith("#")))
    return meta, rows


def test_metadata(tmp_path, result, grid_map):
    path = tmp_path / "series.csv"
    write_csv(path, result, area_is_current=True)
    meta, _ = read(path)

    assert meta["app"] == "RouteLab"
    assert meta["map_file"] == "grid.osm"
    assert meta["map_sha256"] == hashlib.sha256((FIXTURES / "grid.osm").read_bytes()).hexdigest()
    assert meta["crs"] == grid_map.crs
    assert [float(v) for v in meta["bounds_projected"].split(",")] == pytest.approx(
        [grid_map.bounds.min_x, grid_map.bounds.min_y, grid_map.bounds.max_x, grid_map.bounds.max_y], abs=1e-3
    )
    assert [float(v) for v in meta["bounds_lonlat"].split(",")] == pytest.approx(
        list(result.snapshot.lonlat_bounds), abs=1e-7
    )
    assert (meta["active_nodes"], meta["active_edges"]) == ("9", "12")
    assert float(meta["min_pair_distance_m"]) == pytest.approx(result.snapshot.min_pair_distance_m, abs=1e-3)
    assert meta["min_pair_distance_rule"].startswith("0.25 × diagonal")
    assert (meta["point_pairs"], meta["repeats"], meta["random_seed"]) == ("10", "1", "42")
    assert (meta["planned_runs"], meta["executed_runs"]) == ("20", "20")
    assert meta["started_at"] == result.snapshot.started_at.isoformat(timespec="seconds")
    assert meta["finished_at"] == result.finished_at.isoformat(timespec="seconds")
    assert meta["area_is_current_at_export"] == "yes"
    assert meta["data_source"] == "Map data © OpenStreetMap contributors (ODbL)"
    assert meta["length_tolerance"] == "rel=1e-09, abs=1e-06 m"


def test_rows_round_trip(tmp_path, result):
    path = tmp_path / "series.csv"
    write_csv(path, result, area_is_current=True)
    _, rows = read(path)

    assert tuple(rows[0]) == COLUMNS
    assert len(rows) - 1 == result.executed_runs
    for row, record in zip(rows[1:], result.records):
        values = dict(zip(COLUMNS, row))
        assert int(values["repeat"]) == record.repeat
        assert int(values["pair_index"]) == record.pair_index
        assert values["algorithm"] == str(record.algorithm)
        assert (int(values["start_node"]), int(values["end_node"])) == (record.start, record.end)
        assert values["found"] == "yes"
        assert float(values["route_length_m"]) == record.length_m
        assert int(values["visited_nodes"]) == record.visited_nodes
        assert int(values["explored_edges"]) == record.explored_edges
        assert int(values["execution_time_ns"]) == record.elapsed_ns
        assert float(values["execution_time_ms"]) == pytest.approx(record.elapsed_ns / 1e6)
    assert {row[2] for row in rows[1:]} == {"Dijkstra", "A*"}


def test_metadata_ignores_later_area_changes(tmp_path, result, grid_map):
    first, second = tmp_path / "first.csv", tmp_path / "second.csv"
    write_csv(first, result, area_is_current=True)
    # A later, smaller area must not leak into the metadata of a finished series (FR-32, AC-26).
    b = grid_map.bounds
    build_active_area(grid_map.graph, Bounds(b.min_x, b.min_y, b.min_x + 50, b.min_y + 50))
    write_csv(second, result, area_is_current=False)

    meta_first, rows_first = read(first)
    meta_second, rows_second = read(second)
    assert meta_second.pop("area_is_current_at_export") == "no"
    meta_first.pop("area_is_current_at_export")
    assert meta_first == meta_second
    assert rows_first == rows_second


def test_missing_route_is_an_empty_cell(tmp_path, result):
    records = (replace(result.records[0], found=False, length_m=None), *result.records[1:])
    write_csv(tmp_path / "x.csv", replace(result, records=records), area_is_current=True)
    _, rows = read(tmp_path / "x.csv")
    values = dict(zip(COLUMNS, rows[1]))
    assert (values["found"], values["route_length_m"]) == ("no", "")
