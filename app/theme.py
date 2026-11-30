from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

# Map colors (spec 7.2).
ROAD = "#80868b"
NODE_FILL = "#ffffff"
NODE_BORDER = "#3c4043"
VISITED = "#34a853"
ROUTE = "#e53935"
START = "#1a73e8"
END = "#fb8c00"

# UI palette.
ACCENT = "#1a73e8"
ACCENT_HOVER = "#1765cc"
ACCENT_DISABLED = "#a8c7fa"
BACKGROUND = "#f5f6f8"
SURFACE = "#ffffff"
FIELD = "#f1f3f4"
BORDER = "#d0d5dd"
TEXT = "#202124"
MUTED = "#5f6368"
DISABLED_TEXT = "#9aa0a6"
SUCCESS = "#34a853"
WARNING = "#f9ab00"
ERROR = "#d93025"

APP_STYLESHEET = f"""
QMainWindow, QTabWidget > QWidget {{
    background: {BACKGROUND};
}}
QLabel {{
    color: {TEXT};
}}
QTabWidget::pane {{
    border: none;
    border-top: 1px solid {BORDER};
}}
QTabWidget::tab-bar {{
    left: 12px;
}}
QTabBar::tab {{
    background: {FIELD};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 6px 16px;
    margin-right: 2px;
}}
QTabBar::tab:selected {{
    background: {ACCENT};
    border-color: {ACCENT};
    color: white;
}}
QFrame#workspace, QFrame#footer {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QFrame#emptyState {{
    border: 2px dashed {BORDER};
    border-radius: 8px;
}}
QFrame#overlayCard {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QLabel#emptyTitle {{
    font-size: 16px;
    font-weight: 600;
}}
QLabel#sectionTitle, QLabel#workspaceTitle {{
    font-weight: 600;
}}
QLabel#workspaceTitle {{
    font-size: 15px;
}}
QFrame#chartCard {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QLabel#cardTitle {{
    font-size: 13px;
    font-weight: 600;
}}
QPlainTextEdit#summaryText {{
    background: transparent;
}}
QPushButton#cardButton {{
    padding: 2px 8px;
    font-size: 11px;
}}
QLabel#statusText {{
    font-weight: 600;
}}
QLabel#muted, QLabel#attribution {{
    color: {MUTED};
}}
QLabel#attribution {{
    font-size: 11px;
}}
QLabel#fileName {{
    background: {FIELD};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
}}
QFrame#pointRow {{
    border: 1px solid transparent;
    border-radius: 6px;
}}
QFrame#pointRow[active="true"] {{
    background: {FIELD};
    border-color: {BORDER};
}}
QLabel#startDot, QLabel#endDot {{
    border-radius: 5px;
}}
QLabel#startDot {{
    background: {START};
}}
QLabel#endDot {{
    background: {END};
}}
QPushButton {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 12px;
}}
QPushButton:hover {{
    background: {FIELD};
}}
QPushButton:disabled {{
    background: {FIELD};
    color: {DISABLED_TEXT};
}}
QPushButton#primaryButton {{
    background: {ACCENT};
    border-color: {ACCENT};
    color: white;
}}
QPushButton#primaryButton:hover {{
    background: {ACCENT_HOVER};
}}
QPushButton#primaryButton:disabled {{
    background: {ACCENT_DISABLED};
    border-color: {ACCENT_DISABLED};
}}
QFrame#mapTools {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
}}
QFrame#mapTools QToolButton {{
    color: {TEXT};
    border: none;
    border-radius: 4px;
    min-width: 26px;
    min-height: 26px;
    font-size: 16px;
}}
QFrame#mapTools QToolButton:hover {{
    background: {FIELD};
}}
QFrame#mapTools QToolButton:disabled {{
    color: {DISABLED_TEXT};
}}
QComboBox {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 4px 8px;
}}
QComboBox:disabled {{
    background: {FIELD};
    color: {DISABLED_TEXT};
}}
QProgressBar {{
    background: {FIELD};
    border: none;
    border-radius: 4px;
    max-height: 8px;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}
"""


def apply_theme(app: QApplication) -> None:
    """Light theme regardless of the OS appearance (dark mode would make unstyled text unreadable)."""
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    palette = app.style().standardPalette()
    for role, color in (
        (QPalette.ColorRole.Window, BACKGROUND),
        (QPalette.ColorRole.WindowText, TEXT),
        (QPalette.ColorRole.Text, TEXT),
        (QPalette.ColorRole.Highlight, ACCENT),
        (QPalette.ColorRole.Link, ACCENT),
    ):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(APP_STYLESHEET)
