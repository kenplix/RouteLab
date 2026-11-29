import pytest
from PySide6.QtWidgets import QLabel

from app.main_window import MainWindow
from app.widgets import FOOTER_HEIGHT, SIDEBAR_WIDTH, Footer


@pytest.fixture
def window(qapp):
    return MainWindow()


def views(window):
    return [window.route_search, window.experiments]


def test_main_window_has_two_tabs(window):
    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]

    assert window.windowTitle() == "RouteLab"
    assert titles == ["Route Search", "Experiments"]
    assert [window.tabs.widget(i) for i in range(2)] == views(window)


def test_tabs_share_one_app_state(window):
    assert window.route_search.state is window.state
    assert window.experiments.state is window.state


def test_attribution_is_present_in_both_tabs(window):
    for view in views(window):
        texts = [label.text() for label in view.findChildren(QLabel)]
        assert any("OpenStreetMap" in text and "contributors" in text for text in texts)


def test_footers_and_sidebars_have_the_same_fixed_size(window):
    for view in views(window):
        assert view.footer.minimumHeight() == view.footer.maximumHeight() == FOOTER_HEIGHT
        assert view.sidebar.minimumWidth() == view.sidebar.maximumWidth() == SIDEBAR_WIDTH


def test_initial_controls(window):
    rs, ex = window.route_search, window.experiments
    assert rs.dijkstra_radio.isChecked() and not rs.astar_radio.isChecked()
    assert rs.algorithm_group.exclusive()
    assert not rs.find_button.isEnabled() and not rs.clear_button.isEnabled()
    assert not ex.run_button.isEnabled() and not ex.export_button.isEnabled()
    assert ex.nodes_value.text() == ex.edges_value.text() == "—"
    for view in views(window):
        assert view.footer.status_label.text() == "No map loaded"


def test_footer_api(qapp):
    footer = Footer()

    footer.set_metrics([("Algorithm", "Dijkstra"), ("Visited Nodes", "84")])
    footer.set_metrics([("Algorithm", "A*")])
    footer.set_status("Running experiment", "busy")
    footer.set_progress(62)

    assert footer.metrics == [("Algorithm", "A*")]
    assert [label.text() for label in footer.findChildren(QLabel) if "Algorithm" in label.text()] == [
        "Algorithm: <b>A*</b>"
    ]
    assert footer.status_label.text() == "Running experiment"
    assert not footer.progress_bar.isHidden()
    assert footer.progress_bar.value() == 62
    assert footer.progress_label.text() == "62%"

    footer.set_progress(None)
    assert footer.progress_bar.isHidden() and footer.progress_label.isHidden()
    with pytest.raises(KeyError):
        footer.set_status("x", "unknown")
