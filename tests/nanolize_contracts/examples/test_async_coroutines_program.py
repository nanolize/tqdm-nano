"""The program examples/async_coroutines.py, run as a user runs it."""
import os
import re
import runpy
import sys
from pathlib import Path

import pytest


def run_program(name):
    root = Path(__file__).resolve().parents[3]
    path = root / "examples" / name
    if not path.exists():
        path = Path(os.getcwd()) / "examples" / name
    old_argv = sys.argv
    sys.argv = [str(path)]
    try:
        runpy.run_path(str(path), run_name="__main__")
    finally:
        sys.argv = old_argv


def renderings(text):
    return [part.rstrip() for part in re.split(r"[\r\n]+|\x1b\[A", text) if part.strip()]


def last_of(shown, desc):
    return [part for part in shown if part.startswith(desc + ":")][-1]


@pytest.mark.timeout(55)
def test_async_coroutines_bars_reach_their_ends(capsys):
    run_program("async_coroutines.py")
    out, err = capsys.readouterr()
    assert out == ""
    shown = renderings(err)
    # nested asynchronous iteration: both bars count the million rows of the inner range
    assert re.match(r"inner: 100%\|.{10}\| 1000000/1000000 \[", last_of(shown, "inner"))
    assert re.match(r"outer: 100%\|.{10}\| 1000000/1000000 \[", last_of(shown, "outer"))
    # the counting generator yields 0..N, is sent -10 at N and yields -9 next: N + 2 rows of N + 2
    assert re.match(r"coroutine: 100%\|.{10}\| 1000002/1000002 \[", last_of(shown, "coroutine"))
    # all hundred sleeps are awaited as they complete
    assert re.match(r"as_completed: 100%\|.{10}\| 100/100 \[", last_of(shown, "as_completed"))
    # the last thing written is the finished as_completed bar on its own line
    assert re.search(r"\ras_completed: 100%\|.{10}\| 100/100 \[[^\r\n]*\] *\n\Z", err)


@pytest.mark.timeout(55)
def test_async_coroutines_stages_start_empty_and_follow_each_other(capsys):
    run_program("async_coroutines.py")
    out, err = capsys.readouterr()
    shown = renderings(err)
    assert "inner:   0%|          | 0/1000000 [00:00<?, ?it/s]" in shown
    assert "outer:   0%|          | 0/1000000 [00:00<?, ?it/s]" in shown
    assert "coroutine:   0%|          | 0/1000002 [00:00<?, ?it/s]" in shown
    assert "as_completed:   0%|          | 0/100 [00:00<?, ?it/s]" in shown
    # every line written is one of the four bars
    names = [part.split(":")[0] for part in shown]
    assert set(names) == {"inner", "outer", "coroutine", "as_completed"}
    # the three stages run one after the other
    first = {name: names.index(name) for name in set(names)}
    last = {name: len(names) - 1 - names[::-1].index(name) for name in set(names)}
    assert first["inner"] < first["outer"]
    assert max(last["inner"], last["outer"]) < first["coroutine"]
    assert last["coroutine"] < first["as_completed"]
    assert last["as_completed"] == len(names) - 1
    # counts of the as_completed bar never go back and never pass its total
    done = [int(re.search(r"\| (\d+)/100 \[", part).group(1))
            for part in shown if part.startswith("as_completed:")]
    assert done == sorted(done)
    assert done[0] == 0 and done[-1] == 100
