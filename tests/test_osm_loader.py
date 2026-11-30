import os
import shutil
import sys
from pathlib import Path

import pytest

from core.osm_loader import MAX_FILE_SIZE, MapLoadError, read_osm_graph, validate_osm_file

FIXTURES = Path(__file__).parent / "fixtures"


def load(path: Path) -> None:
    validate_osm_file(path)
    read_osm_graph(path)


@pytest.mark.parametrize("name", ["empty.osm", "corrupt.osm", "not_osm.osm"])
def test_invalid_fixture_raises_map_load_error(name):
    with pytest.raises(MapLoadError, match=r"\S"):
        load(FIXTURES / name)


def test_missing_file():
    with pytest.raises(MapLoadError, match="does not exist"):
        validate_osm_file(FIXTURES / "missing.osm")


def test_directory_is_not_a_file(tmp_path):
    folder = tmp_path / "folder.osm"
    folder.mkdir()
    with pytest.raises(MapLoadError, match="does not exist"):
        validate_osm_file(folder)


def test_wrong_extension(tmp_path):
    path = tmp_path / "grid.txt"
    shutil.copy(FIXTURES / "grid.osm", path)
    with pytest.raises(MapLoadError, match=r"\.osm"):
        validate_osm_file(path)


def test_extension_is_case_insensitive(tmp_path):
    path = tmp_path / "grid.OSM"
    shutil.copy(FIXTURES / "grid.osm", path)
    validate_osm_file(path)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
def test_unreadable_file(tmp_path):
    path = tmp_path / "grid.osm"
    shutil.copy(FIXTURES / "grid.osm", path)
    path.chmod(0)
    try:
        if os.access(path, os.R_OK):
            pytest.skip("running with privileges that ignore file permissions")
        with pytest.raises(MapLoadError, match="cannot be read"):
            validate_osm_file(path)
    finally:
        path.chmod(0o644)


def test_file_over_the_size_limit_is_rejected(monkeypatch):
    path = FIXTURES / "grid.osm"
    monkeypatch.setattr("core.osm_loader.MAX_FILE_SIZE", path.stat().st_size - 1)
    with pytest.raises(MapLoadError, match="exceeds the 0 GB limit"):
        validate_osm_file(path)
    monkeypatch.setattr("core.osm_loader.MAX_FILE_SIZE", path.stat().st_size)
    validate_osm_file(path)  # exactly at the limit is accepted


def test_size_limit_is_one_gigabyte():
    assert MAX_FILE_SIZE == 1024**3


def test_messages_for_each_invalid_case():
    with pytest.raises(MapLoadError, match="empty"):
        validate_osm_file(FIXTURES / "empty.osm")
    with pytest.raises(MapLoadError, match="<osm>"):
        validate_osm_file(FIXTURES / "not_osm.osm")
    with pytest.raises(MapLoadError, match="could not be parsed") as info:
        load(FIXTURES / "corrupt.osm")
    assert info.value.__cause__ is not None


def test_valid_file_is_read_without_filtering():
    path = FIXTURES / "grid.osm"
    validate_osm_file(path)
    G = read_osm_graph(path)
    # Buildings and footways are still present; the drive filter runs later.
    assert {30, 20}.issubset(G.nodes)
