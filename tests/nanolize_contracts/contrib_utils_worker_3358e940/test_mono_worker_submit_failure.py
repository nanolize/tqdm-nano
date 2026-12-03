"""`MonoWorker.submit` when the task cannot be handed to the worker's pool."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from tqdm.contrib.utils_worker import MonoWorker

WAIT = 10


def shutdown_message():
    """What the standard library says when a shut down pool is given work."""
    pool = ThreadPoolExecutor(max_workers=1)
    pool.shutdown()
    with pytest.raises(RuntimeError) as excinfo:
        pool.submit(len, "")
    return str(excinfo.value)


def test_submit_after_pool_shutdown_writes_the_error_and_returns_none(capsys):
    calls = []
    worker = MonoWorker()
    assert worker.submit(calls.append, "before").result(WAIT) is None
    capsys.readouterr()

    worker.pool.shutdown()
    # the error is not raised: it is written like `tqdm.write` does
    assert worker.submit(calls.append, "after") is None
    out, err = capsys.readouterr()
    assert out == shutdown_message() + "\n"
    assert err == ""
    assert calls == ["before"]

    # and again: every refused submission is reported, none of them runs
    assert worker.submit(calls.append, "again") is None
    out, err = capsys.readouterr()
    assert out == shutdown_message() + "\n"
    assert err == ""
    assert calls == ["before"]
