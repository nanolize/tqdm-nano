"""Inputs for examples/coroutine_pipe.py and examples.include_no_requirements.tqdm."""
import contextlib
import io
import os
import re
import runpy
import sys
from pathlib import Path

from examples.include_no_requirements import tqdm as optional_tqdm

FMT = "{desc}|{n_fmt}/{total_fmt}|{percentage:3.0f}%"


def run_program(name):
    """Run a program of examples/ as __main__; what it wrote to the error stream, without its timings."""
    root = Path(__file__).resolve().parents[3]
    path = root / "examples" / name
    if not path.exists():
        path = Path(os.getcwd()) / "examples" / name
    errors = io.StringIO()
    old_argv = sys.argv
    sys.argv = [str(path)]
    try:
        with contextlib.redirect_stderr(errors):
            runpy.run_path(str(path), run_name="__main__")
    finally:
        sys.argv = old_argv
    shown = [part for part in re.split(r"[\r\n]+", errors.getvalue()) if part.strip()]
    return [shown[0], shown[-1].split(" ")[0]]


def shown_by(stream):
    return [part for part in re.split(r"[\r\n]+", stream.getvalue()) if part.strip()]


def scenario_coroutine_pipe_run_as_main():
    return run_program("coroutine_pipe.py")


def scenario_coroutine_pipe_run_twice():
    return [run_program("coroutine_pipe.py"), run_program("coroutine_pipe.py")]


def scenario_optional_tqdm_three_items_fixed_format():
    stream = io.StringIO()
    got = list(optional_tqdm("abc", file=stream, desc="abc", bar_format=FMT, mininterval=0, miniters=1))
    return [got, stream.getvalue()]


def scenario_optional_tqdm_iterable_keyword_with_total():
    stream = io.StringIO()
    got = list(optional_tqdm(iterable=iter([1, 2]), total=2, file=stream, bar_format=FMT,
                             mininterval=0, miniters=1))
    return [got, shown_by(stream)]


def scenario_optional_tqdm_empty_list():
    stream = io.StringIO()
    got = list(optional_tqdm([], file=stream))
    return [got, stream.getvalue()]


def scenario_optional_tqdm_generator_without_length():
    stream = io.StringIO()
    got = list(optional_tqdm((i * i for i in range(3)), file=stream, bar_format="{n_fmt} {unit}",
                             unit="sq", mininterval=0, miniters=1))
    return [got, shown_by(stream)]


def scenario_optional_tqdm_disabled():
    stream = io.StringIO()
    got = list(optional_tqdm(range(3), file=stream, disable=True))
    return [got, stream.getvalue()]


def scenario_optional_tqdm_manual_updates_past_total():
    stream = io.StringIO()
    with optional_tqdm(total=2, file=stream, bar_format=FMT, mininterval=0, miniters=1) as bar:
        bar.update(1)
        bar.update(2)
    return shown_by(stream)


def scenario_optional_tqdm_closed_twice():
    stream = io.StringIO()
    bar = optional_tqdm(total=3, file=stream, bar_format=FMT, mininterval=0, miniters=1)
    bar.update(3)
    bar.close()
    bar.close()
    return shown_by(stream)


def scenario_optional_tqdm_unknown_option():
    return optional_tqdm(range(3), file=io.StringIO(), no_such_option=1)


def scenario_optional_tqdm_leave_false():
    stream = io.StringIO()
    got = list(optional_tqdm([1], file=stream, leave=False, bar_format=FMT, mininterval=0, miniters=1))
    return [got, stream.getvalue()]


def scenario_optional_tqdm_ascii_bar_fixed_width():
    stream = io.StringIO()
    got = list(optional_tqdm(range(4), file=stream, ascii=True, ncols=24, mininterval=0, miniters=1,
                             bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt}"))
    return [got, shown_by(stream)]
