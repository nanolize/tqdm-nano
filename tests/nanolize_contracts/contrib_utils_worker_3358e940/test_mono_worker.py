"""Behaviour of `tqdm.contrib.utils_worker.MonoWorker`.

One task runs at a time; of the tasks submitted while one is running,
only the newest is kept waiting and the older waiting ones never run.
"""
import threading
from concurrent.futures import CancelledError

import pytest

from tqdm.contrib.utils_worker import MonoWorker

WAIT = 10  # seconds: upper bound for anything that must happen


class Gate:
    """A task that records its start and blocks until released."""
    def __init__(self, name, log):
        self.name = name
        self.log = log
        self.started = threading.Event()
        self.release = threading.Event()

    def __call__(self):
        self.log.append(self.name)
        self.started.set()
        if not self.release.wait(WAIT):
            raise RuntimeError(f"gate {self.name} was never released")
        return self.name


def make_recorder(log):
    def record(name):
        log.append(name)
        return name
    return record


def test_submit_runs_func_with_positional_and_keyword_arguments():
    seen = []

    def func(*args, **kwargs):
        seen.append((args, kwargs))
        return sum(args) + sum(kwargs.values())

    worker = MonoWorker()
    future = worker.submit(func, 1, 2, x=10, y=20)
    assert future.result(WAIT) == 33
    assert seen == [((1, 2), {"x": 10, "y": 20})]
    assert future.done() is True
    assert future.cancelled() is False


def test_submit_without_extra_arguments_calls_func_with_none():
    seen = []

    def func(*args, **kwargs):
        seen.append((args, kwargs))

    worker = MonoWorker()
    future = worker.submit(func)
    assert future.result(WAIT) is None
    assert seen == [((), {})]


def test_submit_returns_while_the_task_is_still_running():
    log = []
    gate = Gate("a", log)
    worker = MonoWorker()
    future = worker.submit(gate)
    try:
        assert gate.started.wait(WAIT)
        # the task is in progress in the background, the caller goes on
        assert future.done() is False
        assert future.running() is True
        assert future.cancelled() is False
    finally:
        gate.release.set()
    assert future.result(WAIT) == "a"
    assert future.done() is True
    assert log == ["a"]


def test_second_task_waits_until_the_running_one_finishes():
    log = []
    gate = Gate("a", log)
    record = make_recorder(log)
    worker = MonoWorker()
    first = worker.submit(gate)
    try:
        assert gate.started.wait(WAIT)
        second = worker.submit(record, "b")
        # nothing was waiting before: the second task is kept, not discarded
        assert second.cancelled() is False
        assert second.done() is False
        assert second.running() is False
        assert log == ["a"]
    finally:
        gate.release.set()
    assert first.result(WAIT) == "a"
    assert second.result(WAIT) == "b"
    assert log == ["a", "b"]


def test_only_one_task_runs_at_a_time():
    state = {"active": 0, "peak": 0}
    lock = threading.Lock()
    first_started = threading.Event()
    release = threading.Event()

    def task(name):
        with lock:
            state["active"] += 1
            state["peak"] = max(state["peak"], state["active"])
        first_started.set()
        release.wait(WAIT)
        with lock:
            state["active"] -= 1
        return name

    worker = MonoWorker()
    first = worker.submit(task, "a")
    try:
        assert first_started.wait(WAIT)
        second = worker.submit(task, "b")
        with lock:
            assert state["active"] == 1
        assert second.running() is False
    finally:
        release.set()
    assert first.result(WAIT) == "a"
    assert second.result(WAIT) == "b"
    assert state == {"active": 0, "peak": 1}


def test_newer_submission_replaces_the_waiting_task():
    log = []
    gate = Gate("a", log)
    record = make_recorder(log)
    worker = MonoWorker()
    first = worker.submit(gate)
    try:
        assert gate.started.wait(WAIT)
        second = worker.submit(record, "b")
        third = worker.submit(record, "c")
        # the older waiting task is discarded at once, the newest is kept
        assert second.cancelled() is True
        assert second.done() is True
        assert third.cancelled() is False
        assert third.done() is False
        # the running task is left alone
        assert first.cancelled() is False
        assert first.done() is False
    finally:
        gate.release.set()
    assert first.result(WAIT) == "a"
    assert third.result(WAIT) == "c"
    assert log == ["a", "c"]
    assert second.cancelled() is True


def test_discarded_task_never_runs_and_its_result_is_cancelled():
    log = []
    gate = Gate("a", log)
    record = make_recorder(log)
    worker = MonoWorker()
    worker.submit(gate)
    try:
        assert gate.started.wait(WAIT)
        discarded = worker.submit(record, "b")
        kept = worker.submit(record, "c")
    finally:
        gate.release.set()
    assert kept.result(WAIT) == "c"
    with pytest.raises(CancelledError):
        discarded.result(WAIT)
    assert "b" not in log
    assert log == ["a", "c"]


def test_only_first_and_last_of_many_submissions_run():
    log = []
    gate = Gate(0, log)
    record = make_recorder(log)
    worker = MonoWorker()
    futures = [worker.submit(gate)]
    try:
        assert gate.started.wait(WAIT)
        for i in range(1, 8):
            futures.append(worker.submit(record, i))
            # after every submission exactly the newest one is still waiting
            assert [f.cancelled() for f in futures] == (
                [False] + [True] * (i - 1) + [False])
    finally:
        gate.release.set()
    assert futures[0].result(WAIT) == 0
    assert futures[-1].result(WAIT) == 7
    assert log == [0, 7]
    assert [f.cancelled() for f in futures] == [False] + [True] * 6 + [False]
    assert all(f.done() for f in futures)


def test_nothing_is_discarded_when_each_task_finishes_before_the_next():
    log = []
    record = make_recorder(log)
    worker = MonoWorker()
    futures = []
    for i in range(6):
        future = worker.submit(record, i)
        assert future.result(WAIT) == i
        futures.append(future)
    assert log == [0, 1, 2, 3, 4, 5]
    assert [f.cancelled() for f in futures] == [False] * 6


def test_slot_is_reused_after_the_running_task_finishes():
    log = []
    record = make_recorder(log)
    gate_b = Gate("b", log)
    gate_e = Gate("e", log)
    worker = MonoWorker()
    try:
        # a finished task does not count as running
        fut_a = worker.submit(record, "a")
        assert fut_a.result(WAIT) == "a"

        fut_b = worker.submit(gate_b)
        assert gate_b.started.wait(WAIT)
        fut_c = worker.submit(record, "c")
        assert fut_c.cancelled() is False
        fut_d = worker.submit(record, "d")
        assert fut_c.cancelled() is True
        assert fut_d.cancelled() is False
        assert fut_b.cancelled() is False

        gate_b.release.set()
        assert fut_b.result(WAIT) == "b"
        assert fut_d.result(WAIT) == "d"
        assert log == ["a", "b", "d"]

        # everything drained: the same replacement happens all over again
        fut_e = worker.submit(gate_e)
        assert gate_e.started.wait(WAIT)
        fut_f = worker.submit(record, "f")
        fut_g = worker.submit(record, "g")
        fut_h = worker.submit(record, "h")
        assert [f.cancelled() for f in (fut_e, fut_f, fut_g, fut_h)] == [
            False, True, True, False]
        gate_e.release.set()
        assert fut_e.result(WAIT) == "e"
        assert fut_h.result(WAIT) == "h"
    finally:
        gate_b.release.set()
        gate_e.release.set()
    assert log == ["a", "b", "d", "e", "h"]
    assert fut_a.cancelled() is False
    assert fut_d.cancelled() is False


def test_waiting_task_that_started_running_is_not_discarded():
    log = []
    gate_a = Gate("a", log)
    gate_b = Gate("b", log)
    record = make_recorder(log)
    worker = MonoWorker()
    try:
        fut_a = worker.submit(gate_a)
        assert gate_a.started.wait(WAIT)
        fut_b = worker.submit(gate_b)  # waits behind a
        gate_a.release.set()
        assert fut_a.result(WAIT) == "a"
        assert gate_b.started.wait(WAIT)  # b is the running task now

        fut_c = worker.submit(record, "c")
        assert fut_b.cancelled() is False
        assert fut_c.cancelled() is False
        fut_d = worker.submit(record, "d")
        assert fut_b.cancelled() is False
        assert fut_c.cancelled() is True
        assert fut_d.cancelled() is False
    finally:
        gate_a.release.set()
        gate_b.release.set()
    assert fut_b.result(WAIT) == "b"
    assert fut_d.result(WAIT) == "d"
    assert log == ["a", "b", "d"]


def test_failing_task_keeps_its_error_and_the_worker_goes_on():
    def fail(msg):
        raise ValueError(msg)

    worker = MonoWorker()
    failed = worker.submit(fail, "boom")
    with pytest.raises(ValueError, match="^boom$"):
        failed.result(WAIT)
    error = failed.exception(WAIT)
    assert isinstance(error, ValueError)
    assert error.args == ("boom",)
    assert failed.cancelled() is False

    following = worker.submit(pow, 2, 5)
    assert following.result(WAIT) == 32


def test_failing_running_task_does_not_discard_the_waiting_one():
    log = []
    started = threading.Event()
    release = threading.Event()

    def fail():
        log.append("a")
        started.set()
        release.wait(WAIT)
        raise KeyError("lost")

    record = make_recorder(log)
    worker = MonoWorker()
    failed = worker.submit(fail)
    try:
        assert started.wait(WAIT)
        waiting = worker.submit(record, "b")
    finally:
        release.set()
    with pytest.raises(KeyError):
        failed.result(WAIT)
    assert waiting.result(WAIT) == "b"
    assert waiting.cancelled() is False
    assert log == ["a", "b"]


def test_workers_do_not_share_their_slot():
    log_one = []
    log_two = []
    gate = Gate("a", log_one)
    record_one = make_recorder(log_one)
    record_two = make_recorder(log_two)
    one = MonoWorker()
    two = MonoWorker()
    blocked = one.submit(gate)
    try:
        assert gate.started.wait(WAIT)
        waiting = one.submit(record_one, "b")
        # the second worker is free although the first one is busy
        assert two.submit(record_two, "x").result(WAIT) == "x"
        assert two.submit(record_two, "y").result(WAIT) == "y"
        # and its submissions did not push out the first worker's waiting task
        assert waiting.cancelled() is False
        assert blocked.done() is False
    finally:
        gate.release.set()
    assert blocked.result(WAIT) == "a"
    assert waiting.result(WAIT) == "b"
    assert log_one == ["a", "b"]
    assert log_two == ["x", "y"]
