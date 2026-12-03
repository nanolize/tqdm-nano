"""The program examples/coroutine_pipe.py and the callable examples.include_no_requirements.tqdm."""
import os
import re
import runpy
import sys
from io import StringIO
from pathlib import Path

import pytest

from examples.include_no_requirements import tqdm as optional_tqdm
from tqdm import TqdmKeyError

FMT = "{n_fmt}/{total_fmt}"


def program_path(name):
    root = Path(__file__).resolve().parents[3]
    path = root / "examples" / name
    if not path.exists():
        path = Path(os.getcwd()) / "examples" / name
    return str(path)


def run_program(name):
    path = program_path(name)
    old_argv = sys.argv
    sys.argv = [path]
    try:
        runpy.run_path(path, run_name="__main__")
    finally:
        sys.argv = old_argv


def renderings(text):
    """What a stream showed, one entry for each time a line was (re)written."""
    return [part for part in re.split(r"[\r\n]+", text) if part.strip()]


# --- examples/coroutine_pipe.py ---------------------------------------------------------------

def test_coroutine_pipe_writes_only_the_lines_that_hold_the_pattern(capsys):
    run_program("coroutine_pipe.py")
    out, err = capsys.readouterr()
    # of foo, bar, baz, pythonista, python, py only two hold 'python', in the order sent
    assert out == "pythonista\npython\n"


def test_coroutine_pipe_bar_counts_every_item_sent_through_the_pipe(capsys):
    run_program("coroutine_pipe.py")
    out, err = capsys.readouterr()
    shown = renderings(err)
    # the bar has no total: it starts at nothing counted and nothing measured
    assert shown[0] == "0it [00:00, ?it/s]"
    # all six items went through the pipe, also the four that grep dropped
    assert re.fullmatch(r"6it \[\d\d:\d\d, +\S+it/s\]", shown[-1])
    # the bar is closed when the source closes the pipe: its last state stays on a line of its own
    assert re.search(r"\r6it \[[^\r\n]*\] *\n\Z", err)
    counts = [int(re.match(r"(\d+)it \[", part).group(1)) for part in shown]
    assert counts == sorted(counts)
    assert counts[0] == 0 and counts[-1] == 6
    assert "pythonista" not in err


def test_coroutine_pipe_run_again_starts_from_nothing(capsys):
    run_program("coroutine_pipe.py")
    first_out, first_err = capsys.readouterr()
    run_program("coroutine_pipe.py")
    second_out, second_err = capsys.readouterr()
    assert first_out == "pythonista\npython\n"
    assert second_out == first_out
    # the second run's bar counts its own six items, not twelve
    assert renderings(second_err)[0] == "0it [00:00, ?it/s]"
    assert renderings(second_err)[-1].startswith("6it [")
    assert "12it" not in second_err


def test_coroutine_pipe_leaves_argv_and_streams_alone(capsys):
    before = list(sys.argv)
    run_program("coroutine_pipe.py")
    out, err = capsys.readouterr()
    assert sys.argv == before
    assert out.count("\n") == 2
    assert out.splitlines() == ["pythonista", "python"]


# --- examples.include_no_requirements.tqdm ----------------------------------------------------

def test_optional_tqdm_wraps_a_positional_iterable_and_shows_progress():
    stream = StringIO()
    got = list(optional_tqdm([10, 20, 30], file=stream, bar_format=FMT, mininterval=0, miniters=1))
    assert got == [10, 20, 30]
    assert renderings(stream.getvalue()) == ["0/3", "1/3", "2/3", "3/3", "3/3"]
    assert stream.getvalue().endswith("3/3\n")


def test_optional_tqdm_takes_the_iterable_by_keyword():
    stream = StringIO()
    bar = optional_tqdm(iterable="ab", file=stream, desc="letters", bar_format="{desc}> " + FMT,
                        mininterval=0, miniters=1)
    assert len(bar) == 2
    assert list(bar) == ["a", "b"]
    shown = renderings(stream.getvalue())
    assert shown[0] == "letters> 0/2"
    assert shown[-1] == "letters> 2/2"


def test_optional_tqdm_empty_iterable():
    stream = StringIO()
    assert list(optional_tqdm([], file=stream)) == []
    assert stream.getvalue() == "\r0it [00:00, ?it/s]\r0it [00:00, ?it/s]\n"


def test_optional_tqdm_single_item_default_format():
    stream = StringIO()
    assert list(optional_tqdm(["only"], file=stream, ascii=True, ncols=60)) == ["only"]
    shown = renderings(stream.getvalue())
    assert shown[0].startswith("  0%|")
    assert " 0/1 [00:00<?, ?it/s]" in shown[0]
    assert shown[-1].startswith("100%|#")
    assert " 1/1 [" in shown[-1]


def test_optional_tqdm_disabled_shows_nothing_and_still_iterates():
    stream = StringIO()
    assert list(optional_tqdm(range(4), file=stream, disable=True)) == [0, 1, 2, 3]
    assert stream.getvalue() == ""


def test_optional_tqdm_without_iterable_is_updated_by_hand():
    stream = StringIO()
    with optional_tqdm(total=4, file=stream, bar_format=FMT, mininterval=0, miniters=1) as bar:
        bar.update(1)
        bar.update(3)
    assert renderings(stream.getvalue()) == ["0/4", "1/4", "4/4", "4/4"]
    # closing a second time shows nothing more
    before = stream.getvalue()
    bar.close()
    assert stream.getvalue() == before


def test_optional_tqdm_rejects_an_unknown_option():
    stream = StringIO()
    with pytest.raises(TqdmKeyError) as caught:
        optional_tqdm(range(3), file=stream, no_such_option=1)
    assert "Unknown argument(s)" in str(caught.value)
    assert "no_such_option" in str(caught.value)
    # a bar made after the refusal works as usual
    assert list(optional_tqdm(range(2), file=stream, bar_format=FMT, mininterval=0, miniters=1)) == [0, 1]
    assert renderings(stream.getvalue())[-1] == "2/2"
