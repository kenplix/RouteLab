import xml.etree.ElementTree as ET
from pathlib import Path

import networkx as nx
import osmnx as ox

_EXTRA_WAY_TAGS = ("motor_vehicle", "motorcar")
MAX_FILE_SIZE = 1024**3  # 1 GB; the whole graph is held in memory (spec 8.1)


class MapLoadError(Exception):
    """Error with a message that can be shown to the user as-is."""


def validate_osm_file(path: Path) -> None:
    if not path.is_file():
        raise MapLoadError(f"The file {path.name!r} does not exist.")
    if path.suffix.lower() != ".osm":
        raise MapLoadError("Only OpenStreetMap XML files with the .osm extension are supported.")
    size = path.stat().st_size
    if size == 0:
        raise MapLoadError(f"The file {path.name!r} is empty.")
    if size > MAX_FILE_SIZE:
        raise MapLoadError(
            f"The file {path.name!r} is {size / 1024**3:.1f} GB, "
            f"which exceeds the {MAX_FILE_SIZE // 1024**3} GB limit. Use a smaller area."
        )
    try:
        with path.open("rb") as file:
            _, root = next(ET.iterparse(file, events=("start",)))
    except PermissionError as error:
        raise MapLoadError(f"The file {path.name!r} cannot be read. Check its permissions.") from error
    except (ET.ParseError, LookupError, ValueError) as error:
        raise MapLoadError("The file is not well-formed XML.") from error
    if root.tag != "osm":
        raise MapLoadError("The file is not an OpenStreetMap XML file (missing <osm> root element).")


def read_osm_graph(path: Path) -> nx.MultiDiGraph:
    """Reads every way and node of the file without simplification; no network access."""
    ox.settings.log_console = False
    ox.settings.use_cache = False
    missing = [tag for tag in _EXTRA_WAY_TAGS if tag not in ox.settings.useful_tags_way]
    ox.settings.useful_tags_way = [*ox.settings.useful_tags_way, *missing]
    try:
        return ox.graph_from_xml(path, simplify=False, retain_all=True)
    except Exception as error:
        raise MapLoadError("The file could not be parsed as OpenStreetMap XML.") from error
