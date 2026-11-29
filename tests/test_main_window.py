from app.main_window import MainWindow


def test_main_window_has_two_tabs(qapp):
    window = MainWindow()

    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]

    assert window.windowTitle() == "RouteLab"
    assert titles == ["Route Search", "Experiments"]
