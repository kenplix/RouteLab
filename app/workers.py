from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal, Slot

from core.osm_loader import MapLoadError

Report = Callable[[object], None]

_relays: list["_Relay"] = []


class BackgroundTask(QObject):
    """Runs `fn(report)` in a worker thread; `report(payload)` emits `progress`."""

    progress = Signal(object)
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, fn: Callable[[Report], Any]) -> None:
        super().__init__()
        self._fn = fn

    @Slot()
    def run(self) -> None:
        try:
            result = self._fn(self.progress.emit)
        except MapLoadError as error:
            self.failed.emit(str(error))
        except Exception as error:
            self.failed.emit(f"Unexpected error: {type(error).__name__}: {error}")
        else:
            self.succeeded.emit(result)
        finally:
            self.finished.emit()


class _Relay(QObject):
    """Lives in the caller's thread, so callbacks run there even when they are plain functions or
    lambdas (PySide calls those in the emitting thread). Keeps the task alive until its thread ends."""

    def __init__(self, thread: QThread, task: BackgroundTask, on_success, on_error, on_progress) -> None:
        super().__init__()
        self._thread = thread
        self.task = task
        self._on_success = on_success
        self._on_error = on_error
        self._on_progress = on_progress
        self.done = False
        task.succeeded.connect(self._succeeded)
        task.failed.connect(self._failed)
        task.progress.connect(self._progress)
        thread.finished.connect(self._finished)

    @Slot(object)
    def _succeeded(self, result: object) -> None:
        self._on_success(result)

    @Slot(str)
    def _failed(self, message: str) -> None:
        self._on_error(message)

    @Slot(object)
    def _progress(self, payload: object) -> None:
        if self._on_progress is not None:
            self._on_progress(payload)

    @Slot()
    def _finished(self) -> None:
        # Queued after the result callbacks, so nothing is pending for this relay any more.
        self.done = True

    def wait(self, timeout_ms: int) -> bool:
        self._thread.quit()
        return self._thread.wait(timeout_ms)


def start_task(
    fn: Callable[[Report], Any],
    on_success: Callable[[Any], None],
    on_error: Callable[[str], None],
    on_progress: Callable[[Any], None] | None = None,
) -> BackgroundTask:
    """Starts `fn` in a new thread; callbacks run in the calling (GUI) thread."""
    # Finished relays are dropped here rather than from their own slot.
    _relays[:] = [relay for relay in _relays if not (relay.done and relay.wait(0))]
    thread = QThread()
    task = BackgroundTask(fn)
    task.moveToThread(thread)
    _relays.append(_Relay(thread, task, on_success, on_error, on_progress))
    thread.started.connect(task.run)
    task.finished.connect(thread.quit)
    thread.start()
    return task


def running_task_count() -> int:
    return sum(not relay.done for relay in _relays)


def wait_for_tasks(timeout_ms: int = 3000) -> None:
    """Asks running threads to quit after their current task and waits for them."""
    for relay in _relays:
        relay.wait(timeout_ms)
