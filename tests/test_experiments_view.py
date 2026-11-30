from pathlib import Path

import pytest

from app.experiments_view import ExperimentsView
from app.state import AppState
from core.map_processor import load_map
from core.viewport import Bounds
from experiments.runner import POINT_PAIRS_OPTIONS, REPEATS_OPTIONS, SEED_OPTIONS

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def grid_map():
    return load_map(FIXTURES / "grid.osm")


@pytest.fixture
def view(qapp, grid_map):
    state = AppState()
    view = ExperimentsView(state)
    state.set_map(grid_map)
    state.set_view_bounds(grid_map.bounds)
    yield view
    view.stop()


def options(combo):
    return [combo.itemData(i) for i in range(combo.count())]


def select(combo, value):
    combo.setCurrentIndex(combo.findData(value))


def run(view, wait_until):
    select(view.pairs_combo, 10)
    select(view.repeats_combo, 1)
    view.run_button.click()
    wait_until(lambda: not view.state.experiment_running)


def test_combo_boxes_are_closed_lists_with_defaults(qapp):
    view = ExperimentsView(AppState())
    for combo, allowed, default in (
        (view.pairs_combo, POINT_PAIRS_OPTIONS, 50),
        (view.repeats_combo, REPEATS_OPTIONS, 5),
        (view.seed_combo, SEED_OPTIONS, 42),
    ):
        assert not combo.isEditable()
        assert options(combo) == list(allowed)
        assert combo.currentData() == default
    assert view.file_label.text() == view.nodes_value.text() == "—"
    assert not view.run_button.isEnabled() and not view.export_button.isEnabled()


def test_shared_map_and_area_info(view, grid_map):
    assert view.file_label.text() == "grid.osm"
    assert (view.nodes_value.text(), view.edges_value.text()) == ("9", "12")
    # 36 pairs: options above that are disabled, and the default 50 blocks Run (FR-35).
    items = view.pairs_combo.model()
    enabled = [opt for row, opt in enumerate(POINT_PAIRS_OPTIONS) if items.item(row).isEnabled()]
    assert enabled == [10, 20, 30]
    assert view.pairs_combo.currentData() == 50
    assert not view.run_button.isEnabled()
    select(view.pairs_combo, 30)
    assert view.run_button.isEnabled()


def test_run_fills_table_and_unlocks(view, wait_until):
    select(view.pairs_combo, 10)
    select(view.repeats_combo, 1)
    view.run_button.click()
    assert view.state.experiment_running
    assert not view.run_button.isEnabled() and not view.pairs_combo.isEnabled()
    wait_until(lambda: not view.state.experiment_running)

    assert view.results_model.rowCount() == 10
    assert view.footer.status_label.text() == "Experiment Completed"
    assert view.footer.progress_bar.isHidden()
    (name, value), = view.footer.metrics
    assert name == "Total Time" and value.endswith(("ms", " s"))
    assert view.export_button.isEnabled() and view.pairs_combo.isEnabled()


def test_export_writes_csv(view, wait_until, tmp_path):
    run(view, wait_until)
    path = tmp_path / "out.csv"
    view.export_csv(path)
    text = path.read_text(encoding="utf-8")
    assert "# map_file: grid.osm" in text
    assert "# area_is_current_at_export: yes" in text
    assert len([line for line in text.splitlines() if not line.startswith("#")]) == 1 + 20


def test_area_change_marks_stale_and_setting_change_clears(view, wait_until, grid_map, tmp_path):
    run(view, wait_until)
    b = grid_map.bounds
    view.state.set_view_bounds(Bounds(b.min_x, b.min_y, b.max_x, (b.min_y + b.max_y) / 2))

    assert view.footer.status_label.text().startswith("Results refer to the previous map area")
    assert view.results_model.rowCount() == 10
    assert view.nodes_value.text() != "9"
    view.export_csv(tmp_path / "stale.csv")
    text = (tmp_path / "stale.csv").read_text(encoding="utf-8")
    assert "# area_is_current_at_export: no" in text and "# active_nodes: 9" in text

    view.state.set_view_bounds(b)
    select(view.seed_combo, 7)
    assert view.results_model.rowCount() == 0
    assert view.footer.metrics == []
    assert not view.export_button.isEnabled()


def test_charts_follow_results(view, wait_until, grid_map):
    charts = view.charts
    assert all(card.pages.currentWidget() is card.empty_label for card in charts.cards)
    run(view, wait_until)
    assert all(card.pages.currentWidget() is not card.empty_label for card in charts.cards)
    assert len(charts.length_card.axes.patches) == 20  # 10 pairs x 2 algorithms

    # Stale results keep their charts (EX-06); a settings change clears them.
    b = grid_map.bounds
    view.state.set_view_bounds(Bounds(b.min_x, b.min_y, b.max_x, (b.min_y + b.max_y) / 2))
    assert charts.time_card.pages.currentWidget() is charts.time_card.canvas
    view.state.set_view_bounds(b)
    select(view.seed_combo, 7)
    assert all(card.pages.currentWidget() is card.empty_label for card in charts.cards)
