import sys

from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget, QWidget


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("RouteLab")
        self.resize(1200, 800)
        self.setMinimumSize(960, 640)

        self.tabs = QTabWidget()
        self.tabs.addTab(QWidget(), "Route Search")
        self.tabs.addTab(QWidget(), "Experiments")
        self.setCentralWidget(self.tabs)


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("RouteLab")
    window = MainWindow()
    window.show()
    return app.exec()
