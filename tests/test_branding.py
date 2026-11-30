from app.branding import APP_NAME, set_macos_app_name
from app.main_window import MainWindow


def test_app_name():
    assert APP_NAME == "RouteLab"


def test_set_macos_app_name_is_safe_to_call(qapp):
    set_macos_app_name()  # no-op outside macOS; must not raise on macOS either
    assert MainWindow().windowTitle() == "RouteLab"
