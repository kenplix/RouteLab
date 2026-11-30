from typing import Literal

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from app import theme
from app.branding import AUTHOR

SIDEBAR_WIDTH = 240
FOOTER_HEIGHT = 56
OSM_COPYRIGHT_URL = "https://www.openstreetmap.org/copyright"

StatusKind = Literal["info", "busy", "success", "error", "warning"]

_STATUS_ICONS: dict[str, tuple[str, str]] = {
    "info": (theme.MUTED, "i"),
    "busy": (theme.ACCENT, "…"),
    "success": (theme.SUCCESS, "✓"),
    "error": (theme.ERROR, "✕"),
    "warning": (theme.WARNING, "!"),
}


def status_pixmap(kind: StatusKind, size: int = 20) -> QPixmap:
    color, glyph = _STATUS_ICONS[kind]
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(QRectF(0, 0, size, size))
    font = QFont()
    font.setBold(True)
    font.setPixelSize(size * 6 // 10)
    painter.setFont(font)
    painter.setPen(QColor("white"))
    painter.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, glyph)
    painter.end()
    return pixmap


class AttributionLabel(QLabel):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            f'Map data © <a href="{OSM_COPYRIGHT_URL}">OpenStreetMap</a> contributors<br>Author: {AUTHOR}',
            parent,
            objectName="attribution",
            openExternalLinks=True,
            wordWrap=True,
        )


class SidebarSection(QWidget):
    """Optional bold title followed by a content column."""

    def __init__(self, title: str = "", subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        if title:
            header = QHBoxLayout()
            header.setSpacing(4)
            header.addWidget(QLabel(title, objectName="sectionTitle"))
            if subtitle:
                header.addWidget(QLabel(subtitle, objectName="muted"))
            header.addStretch(1)
            layout.addLayout(header)

        self.content = QVBoxLayout()
        self.content.setSpacing(6)
        layout.addLayout(self.content)


class Footer(QFrame):
    """Full-width status bar with a constant height in every state."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="footer")
        self.setFixedHeight(FOOTER_HEIGHT)

        self.status_icon = QLabel()
        self.status_label = QLabel(objectName="statusText")
        self.progress_bar = QProgressBar(textVisible=False)
        self.progress_bar.setFixedWidth(200)
        self.progress_label = QLabel(objectName="muted")
        self._metrics_layout = QHBoxLayout()
        self._metrics_layout.setSpacing(24)
        self._metrics: list[tuple[str, str]] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(10)
        layout.addWidget(self.status_icon)
        layout.addWidget(self.status_label)
        layout.addSpacing(12)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.progress_label)
        layout.addStretch(1)
        layout.addLayout(self._metrics_layout)

        self.set_progress(None)
        self.set_status("", "info")

    @property
    def metrics(self) -> list[tuple[str, str]]:
        return list(self._metrics)

    def set_status(self, text: str, kind: StatusKind) -> None:
        self.status_icon.setPixmap(status_pixmap(kind))
        self.status_label.setText(text)

    def set_metrics(self, metrics: list[tuple[str, str]]) -> None:
        while (item := self._metrics_layout.takeAt(0)) is not None:
            item.widget().setParent(None)
        for name, value in metrics:
            self._metrics_layout.addWidget(QLabel(f"{name}: <b>{value}</b>"))
        self._metrics = list(metrics)

    def set_progress(self, value: int | None) -> None:
        """Percentage 0-100, or None to hide the progress bar."""
        visible = value is not None
        self.progress_bar.setVisible(visible)
        self.progress_label.setVisible(visible)
        if visible:
            self.progress_bar.setValue(value)
            self.progress_label.setText(f"{value}%")


class TabLayout(QWidget):
    """Fixed-width sidebar on the left, stretching workspace on the right, footer at the bottom."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.sidebar = QFrame(objectName="sidebar")
        self.sidebar.setFixedWidth(SIDEBAR_WIDTH)
        self._sidebar_layout = QVBoxLayout(self.sidebar)
        self._sidebar_layout.setContentsMargins(0, 0, 0, 0)
        self._sidebar_layout.setSpacing(16)
        self._sidebar_layout.addStretch(1)
        self._sidebar_layout.addWidget(AttributionLabel())

        self.workspace = QFrame(objectName="workspace")
        self.workspace_layout = QVBoxLayout(self.workspace)
        self.workspace_layout.setContentsMargins(16, 16, 16, 16)

        self.footer = Footer()

        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(self.sidebar)
        body.addWidget(self.workspace, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        layout.addLayout(body, 1)
        layout.addWidget(self.footer)

    def add_sidebar_widget(self, widget: QWidget) -> None:
        """Adds a widget above the stretch and the attribution."""
        self._sidebar_layout.insertWidget(self._sidebar_layout.count() - 2, widget)
