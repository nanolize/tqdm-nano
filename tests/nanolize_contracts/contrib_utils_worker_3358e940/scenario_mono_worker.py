"""Recorded cases for `tqdm.contrib.utils_worker.MonoWorker`."""
import threading

from tqdm.contrib.utils_worker import MonoWorker

WAIT = 10


def blocked_run(names, drain_between=()):
    """
    Submit a task that blocks, then one task per name while it is blocked.
    Returns what ran (in order) and which submissions were discarded.
    """
    log = []
    started = threading.Event()
    release = threading.Event()

    def blocker():
        log.append("first")
        started.set()
        release.wait(WAIT)
        return "first"

    def record(name):
        log.append(name)
        return name

    worker = MonoWorker()
    futures = [worker.submit(blocker)]
    flags = []
    try:
        started.wait(WAIT)
        for name in names:
            futures.append(worker.submit(record, name))
            flags.append([f.cancelled() for f in futures])
    finally:
        release.set()
    results = []
    for future in futures:
        if future.cancelled():
            results.append("discarded")
        else:
            results.append(future.result(WAIT))
    return {"ran": log, "results": results, "discarded_after_each": flags}


def scenario_single_task_with_args_and_kwargs():
    worker = MonoWorker()
    future = worker.submit(lambda *a, **k: [list(a), sorted(k.items())],
                           1, "two", three=3, four=4.0)
    return future.result(WAIT)


def scenario_task_returning_none():
    worker = MonoWorker()
    future = worker.submit(lambda: None)
    return [future.result(WAIT), future.done(), future.cancelled()]


def scenario_no_submission_while_first_blocked():
    return blocked_run([])


def scenario_one_submission_while_first_blocked():
    return blocked_run(["b"])


def scenario_two_submissions_while_first_blocked():
    return blocked_run(["b", "c"])


def scenario_five_submissions_while_first_blocked():
    return blocked_run(["b", "c", "d", "e", "f"])


def scenario_same_function_and_argument_submitted_three_times_while_blocked():
    return blocked_run(["same", "same", "same"])


def scenario_state_of_running_and_waiting_tasks():
    started = threading.Event()
    release = threading.Event()

    def blocker():
        started.set()
        release.wait(WAIT)
        return "done"

    worker = MonoWorker()
    running = worker.submit(blocker)
    try:
        started.wait(WAIT)
        waiting = worker.submit(len, "abc")
        before = {
            "running": [running.running(), running.done(),
                        running.cancelled()],
            "waiting": [waiting.running(), waiting.done(),
                        waiting.cancelled()]}
    finally:
        release.set()
    results = [running.result(WAIT), waiting.result(WAIT)]
    after = {
        "running": [running.running(), running.done(), running.cancelled()],
        "waiting": [waiting.running(), waiting.done(), waiting.cancelled()]}
    return {"before": before, "results": results, "after": after}


def scenario_six_submissions_each_after_previous_finished():
    log = []
    worker = MonoWorker()
    flags = []
    for i in range(6):
        future = worker.submit(log.append, i)
        future.result(WAIT)
        flags.append(future.cancelled())
    return {"ran": log, "discarded": flags}


def scenario_blocked_round_repeated_on_one_worker():
    log = []
    worker = MonoWorker()
    rounds = []
    for prefix in ("r1", "r2", "r3"):
        started = threading.Event()
        release = threading.Event()

        def blocker(prefix=prefix, started=started, release=release):
            log.append(f"{prefix}-first")
            started.set()
            release.wait(WAIT)

        futures = [worker.submit(blocker)]
        try:
            started.wait(WAIT)
            for n in range(3):
                futures.append(worker.submit(log.append, f"{prefix}-{n}"))
        finally:
            release.set()
        for future in futures:
            if not future.cancelled():
                future.result(WAIT)
        rounds.append([f.cancelled() for f in futures])
    return {"ran": log, "discarded": rounds}


def scenario_result_of_discarded_task():
    started = threading.Event()
    release = threading.Event()

    def blocker():
        started.set()
        release.wait(WAIT)

    worker = MonoWorker()
    worker.submit(blocker)
    try:
        started.wait(WAIT)
        discarded = worker.submit(len, "abc")
        kept = worker.submit(len, "abcd")
    finally:
        release.set()
    kept.result(WAIT)
    return discarded.result(WAIT)


def scenario_task_raises_value_error():
    def fail():
        raise ValueError("bad value", 3)

    worker = MonoWorker()
    return worker.submit(fail).result(WAIT)


def scenario_submission_after_a_task_raised():
    def fail():
        raise ZeroDivisionError("nope")

    worker = MonoWorker()
    failed = worker.submit(fail)
    error = failed.exception(WAIT)
    following = worker.submit(divmod, 17, 5)
    return {"error": [type(error).__name__, list(error.args)],
            "failed_discarded": failed.cancelled(),
            "following": list(following.result(WAIT))}


def scenario_non_callable_task():
    worker = MonoWorker()
    future = worker.submit(42)
    error = future.exception(WAIT)
    return [type(error).__name__, str(error), future.cancelled()]


def scenario_submit_without_a_function():
    return MonoWorker().submit()


def scenario_function_given_by_keyword_with_extra_keywords():
    worker = MonoWorker()
    future = worker.submit(func=lambda **k: sorted(k.items()), a=1, b=2)
    return future.result(WAIT)


def scenario_two_workers_one_blocked():
    started = threading.Event()
    release = threading.Event()
    log = []

    def blocker():
        started.set()
        release.wait(WAIT)
        log.append("one-first")

    one = MonoWorker()
    two = MonoWorker()
    first = one.submit(blocker)
    try:
        started.wait(WAIT)
        waiting = one.submit(log.append, "one-second")
        other = [two.submit(str.upper, s).result(WAIT) for s in ("x", "y", "z")]
        still = [first.done(), waiting.done(), waiting.cancelled()]
    finally:
        release.set()
    first.result(WAIT)
    waiting.result(WAIT)
    return {"other": other, "while_blocked": still, "ran": log}
