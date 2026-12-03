"""Console behaviour of the automatic front end (`tqdm.auto`, `tqdm.autonotebook`).

These tests run outside a Jupyter kernel, where the front end is the console bar
combined with the asyncio bar.
"""
from io import StringIO

import pytest

from tqdm import TqdmKeyError
from tqdm.asyncio import tqdm_asyncio
from tqdm.auto import tqdm as auto_tqdm
from tqdm.auto import trange as auto_trange
from tqdm.autonotebook import tqdm as autonotebook_tqdm
from tqdm.autonotebook import trange as autonotebook_trange
from tqdm.notebook import tqdm_notebook
from tqdm.std import tqdm as std_tqdm


def plain(**kwargs):
    """Keyword arguments that make every refresh deterministic (no timing fields)."""
    res = {"bar_format": "{desc}{n_fmt}/{total_fmt}", "mininterval": 0, "miniters": 1}
    res.update(kwargs)
    return res


def test_trange_draws_console_bar_in_given_file():
    out = StringIO()
    bar = auto_trange(3, file=out, ncols=30, ascii=True, mininterval=0, miniters=1,
                      bar_format="{l_bar}{bar}|{n_fmt}/{total_fmt}")
    assert len(bar) == 3
    assert bar.total == 3
    assert list(bar) == [0, 1, 2]
    assert out.getvalue() == (
        "\r  0%|                     |0/3"
        "\r 33%|#######              |1/3"
        "\r 67%|##############       |2/3"
        "\r100%|#####################|3/3"
        "\r100%|#####################|3/3\n")


@pytest.mark.parametrize("args", [
    (0,), (1,), (5,), (-3,), (2, 5), (5, 2), (1, 7, 2), (5, -1, -2), (0, 10, 100)])
def test_trange_positional_arguments_are_range_arguments(args):
    expected = list(range(*args))
    count = len(expected)
    out = StringIO()
    bar = auto_trange(*args, file=out, **plain())
    assert len(bar) == count
    assert bar.total == count
    assert out.getvalue() == f"\r0/{count}"
    assert list(bar) == expected
    assert bar.n == count
    steps = "".join(f"\r{i}/{count}" for i in range(count + 1))
    assert out.getvalue() == f"{steps}\r{count}/{count}\n"


def test_trange_is_shortcut_for_auto_tqdm_over_range():
    out_short, out_long = StringIO(), StringIO()
    short = auto_trange(1, 7, 2, file=out_short, **plain(desc="odd: "))
    assert len(short) == 3
    assert list(short) == [1, 3, 5]
    long = auto_tqdm(range(1, 7, 2), file=out_long, **plain(desc="odd: "))
    assert len(long) == 3
    assert list(long) == [1, 3, 5]
    assert out_short.getvalue() == "\rodd: 0/3\rodd: 1/3\rodd: 2/3\rodd: 3/3\rodd: 3/3\n"
    assert out_long.getvalue() == out_short.getvalue()


def test_trange_returns_console_bar_combined_with_asyncio_bar():
    out = StringIO()
    with auto_trange(2, file=out, **plain()) as bar:
        assert isinstance(bar, auto_tqdm)
        assert isinstance(bar, tqdm_asyncio)
        assert isinstance(bar, std_tqdm)
        assert not isinstance(bar, tqdm_notebook)
    assert issubclass(auto_tqdm, tqdm_asyncio)
    assert issubclass(auto_tqdm, std_tqdm)
    assert not issubclass(auto_tqdm, tqdm_notebook)
    # the console bar is plain text written to the stream it was given
    assert out.getvalue() == "\r0/2\r0/2\n"


def test_trange_writes_to_stderr_by_default(capsys):
    assert list(auto_trange(2, **plain())) == [0, 1]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "\r0/2\r1/2\r2/2\r2/2\n"


def test_trange_forwards_keyword_arguments_to_the_bar():
    out = StringIO()
    bar = auto_trange(2, 5, file=out, **plain(desc="ab "))
    assert bar.desc == "ab "
    assert str(bar) == "ab 0/3"
    assert list(bar) == [2, 3, 4]
    assert out.getvalue() == "\rab 0/3\rab 1/3\rab 2/3\rab 3/3\rab 3/3\n"

    out = StringIO()
    bar = auto_trange(3, file=out, **plain(total=10))
    assert bar.total == 10
    assert len(bar) == 3
    assert list(bar) == [0, 1, 2]
    assert out.getvalue() == "\r0/10\r1/10\r2/10\r3/10\r3/10\n"

    out = StringIO()
    assert list(auto_trange(3, file=out, **plain(leave=False))) == [0, 1, 2]
    assert out.getvalue() == "\r0/3\r1/3\r2/3\r3/3\r   \r"


def test_trange_disabled_yields_values_without_output():
    out = StringIO()
    bar = auto_trange(3, file=out, **plain(disable=True))
    assert len(bar) == 3
    assert list(bar) == [0, 1, 2]
    assert bar.n == 0
    assert out.getvalue() == ""


def test_trange_unknown_keyword_is_rejected():
    out = StringIO()
    with pytest.raises(TqdmKeyError) as excinfo:
        auto_trange(3, file=out, nope=1)
    assert "nope" in str(excinfo.value)
    assert out.getvalue() == ""
    # a valid call still works afterwards
    assert list(auto_trange(1, file=out, **plain())) == [0]
    assert out.getvalue() == "\r0/1\r1/1\r1/1\n"


def test_trange_rejects_what_range_rejects():
    out = StringIO()
    with pytest.raises(TypeError):
        auto_trange(file=out)
    with pytest.raises(TypeError):
        auto_trange(1, 2, 3, 4, file=out)
    with pytest.raises(TypeError):
        auto_trange(1.5, file=out)
    with pytest.raises(ValueError):
        auto_trange(0, 3, 0, file=out)
    assert out.getvalue() == ""


def test_trange_iterated_again_after_exhaustion_draws_nothing_new():
    out = StringIO()
    bar = auto_trange(3, file=out, **plain())
    assert list(bar) == [0, 1, 2]
    first = out.getvalue()
    assert first == "\r0/3\r1/3\r2/3\r3/3\r3/3\n"
    # second pass: the bar is closed, values still come through
    assert list(bar) == [0, 1, 2]
    assert bar.n == 3
    assert out.getvalue() == first
    bar.close()
    bar.close()
    assert out.getvalue() == first
    assert str(bar) == "3/3"


def test_trange_partial_iteration_then_close():
    out = StringIO()
    bar = auto_trange(4, file=out, **plain())
    iterator = iter(bar)
    assert next(iterator) == 0
    assert next(iterator) == 1
    assert bar.n == 1
    assert out.getvalue() == "\r0/4\r1/4"
    bar.close()
    assert bar.n == 1
    assert out.getvalue() == "\r0/4\r1/4\r1/4\n"
    bar.close()
    assert out.getvalue() == "\r0/4\r1/4\r1/4\n"


def test_trange_as_context_manager_with_manual_updates():
    out = StringIO()
    with auto_trange(4, file=out, **plain()) as bar:
        assert bar.n == 0
        bar.update(2)
        assert bar.n == 2
        assert out.getvalue() == "\r0/4\r2/4"
        bar.update()
        assert bar.n == 3
    assert out.getvalue() == "\r0/4\r2/4\r3/4\r3/4\n"


def test_autonotebook_is_console_bar_outside_a_kernel():
    out = StringIO()
    bar = autonotebook_trange(1, 4, file=out, **plain())
    assert isinstance(bar, autonotebook_tqdm)
    assert isinstance(bar, std_tqdm)
    assert not isinstance(bar, tqdm_notebook)
    assert not issubclass(autonotebook_tqdm, tqdm_notebook)
    assert len(bar) == 3
    assert list(bar) == [1, 2, 3]
    assert out.getvalue() == "\r0/3\r1/3\r2/3\r3/3\r3/3\n"

    # the auto front end is built on the same choice and draws the same bar
    out_auto = StringIO()
    auto_bar = auto_trange(1, 4, file=out_auto, **plain())
    assert isinstance(auto_bar, autonotebook_tqdm)
    assert list(auto_bar) == [1, 2, 3]
    assert out_auto.getvalue() == out.getvalue()

    out = StringIO()
    with autonotebook_tqdm(total=3, file=out, **plain()) as manual:
        manual.update(2)
    assert out.getvalue() == "\r0/3\r2/3\r2/3\n"
