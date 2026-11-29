from PySide6.QtCore import QThread

from app.workers import running_task_count, start_task
from core.osm_loader import MapLoadError


class Recorder:
    def __init__(self):
        self.events = []
        self.callback_threads = set()

    def on(self, kind):
        def callback(payload):
            self.callback_threads.add(QThread.currentThread())
            self.events.append((kind, payload))

        return callback

    def start(self, fn):
        start_task(fn, self.on("success"), self.on("error"), self.on("progress"))

    def done(self):
        return any(kind in ("success", "error") for kind, _ in self.events)


def test_success_runs_off_the_gui_thread(wait_until):
    recorder = Recorder()
    worker_threads = []

    def fn(report):
        worker_threads.append(QThread.currentThread())
        return 42

    recorder.start(fn)
    wait_until(recorder.done)

    assert recorder.events == [("success", 42)]
    assert worker_threads[0] is not QThread.currentThread()
    assert recorder.callback_threads == {QThread.currentThread()}


def test_progress_arrives_in_order_before_success(wait_until):
    recorder = Recorder()

    def fn(report):
        for stage in ("a", "b", "c"):
            report(stage)
        return "done"

    recorder.start(fn)
    wait_until(recorder.done)

    assert recorder.events == [("progress", "a"), ("progress", "b"), ("progress", "c"), ("success", "done")]


def test_map_load_error_message_is_passed_as_is(wait_until):
    recorder = Recorder()

    def fn(report):
        raise MapLoadError("The file is empty.")

    recorder.start(fn)
    wait_until(recorder.done)

    assert recorder.events == [("error", "The file is empty.")]


def test_unexpected_error_is_described(wait_until):
    recorder = Recorder()

    def fn(report):
        raise ValueError("boom")

    recorder.start(fn)
    wait_until(recorder.done)

    assert recorder.events == [("error", "Unexpected error: ValueError: boom")]


def test_finished_tasks_are_not_counted_as_running(wait_until):
    recorder = Recorder()
    recorder.start(lambda report: None)
    wait_until(lambda: recorder.done() and running_task_count() == 0)
