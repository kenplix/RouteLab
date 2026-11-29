from app.route_search_model import METRIC_NAMES, NO_VALUE, RouteSearchModel, RsState


def test_initial_state_is_no_map():
    model = RouteSearchModel()
    assert model.state is RsState.NO_MAP
    assert model.file_name is None
    assert (model.footer.status, model.footer.kind) == ("No map loaded", "info")
    assert model.open_enabled


def test_successful_load():
    model = RouteSearchModel()

    model.start_loading()
    assert model.state is RsState.LOADING
    assert (model.footer.status, model.footer.kind) == ("Loading map…", "busy")
    assert not model.open_enabled

    model.load_succeeded("map.osm")
    assert model.state is RsState.MAP_READY
    assert model.file_name == "map.osm"
    assert (model.footer.status, model.footer.kind) == ("Select start point", "info")
    assert model.open_enabled


def test_error_without_previous_map_returns_to_no_map():
    model = RouteSearchModel()
    model.start_loading()
    model.load_failed("The file is empty.")

    assert model.state is RsState.NO_MAP
    assert model.file_name is None
    assert model.footer.status == "Failed to load map: The file is empty."
    assert model.footer.kind == "error"
    assert model.open_enabled


def test_error_keeps_previous_map():
    model = RouteSearchModel()
    model.start_loading()
    model.load_succeeded("map.osm")
    model.start_loading()
    assert model.file_name == "map.osm"

    model.load_failed("The file is not well-formed XML.")

    assert model.state is RsState.MAP_READY
    assert model.file_name == "map.osm"
    assert model.footer.kind == "error"

    model.start_loading()
    assert model.footer.kind == "busy"


def test_footer_metrics_are_constant_placeholders_in_every_state():
    model = RouteSearchModel()
    footers = [model.footer]
    steps = [
        model.start_loading,
        lambda: model.load_failed("x"),
        model.start_loading,
        lambda: model.load_succeeded("map.osm"),
    ]
    for step in steps:
        step()
        footers.append(model.footer)
        assert not model.find_enabled and not model.clear_enabled

    for footer in footers:
        assert tuple(name for name, _ in footer.metrics) == METRIC_NAMES
        assert all(value == NO_VALUE for _, value in footer.metrics)
