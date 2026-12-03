"""tqdm.tk bars created with ``disable=True``: no window is needed or made.

Only calls, iteration, ``len`` and callbacks are observed here.
"""
import warnings

import pytest

import tqdm.tk as tk_module
from tqdm.std import tqdm as std_tqdm
from tqdm.tk import tqdm_tk, ttkrange


def test_disabled_bar_is_a_std_tqdm_and_iterates_its_iterable():
    bar = tqdm_tk(["a", "b", "c"], disable=True)
    assert isinstance(bar, tqdm_tk)
    assert isinstance(bar, std_tqdm)
    assert len(bar) == 3
    assert list(bar) == ["a", "b", "c"]
    assert bar.close() is None


def test_disabled_bar_emits_no_warning_on_creation_or_close():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        bar = tqdm_tk(total=2, disable=True, leave=True)
        bar.close()
        bar.close()
    assert [str(w.message) for w in caught] == []


def test_disabled_bar_accepts_window_options_without_a_window():
    calls = []
    bar = tqdm_tk(range(2), disable=True, grab=True, tk_parent=object(),
                  cancel_callback=lambda: calls.append("cancel"))
    assert list(bar) == [0, 1]
    assert calls == []
    bar.close()
    assert calls == []


def test_disabled_bar_with_empty_iterable():
    bar = tqdm_tk([], disable=True)
    assert len(bar) == 0
    assert list(bar) == []
    bar.close()


def test_ttkrange_single_argument():
    bar = ttkrange(3, disable=True)
    assert isinstance(bar, tqdm_tk)
    assert len(bar) == 3
    assert list(bar) == [0, 1, 2]
    bar.close()


def test_ttkrange_start_stop_step():
    bar = ttkrange(1, 7, 2, disable=True)
    assert len(bar) == 3
    assert list(bar) == [1, 3, 5]
    bar.close()


def test_ttkrange_empty_and_negative_step():
    empty = ttkrange(0, disable=True)
    assert len(empty) == 0
    assert list(empty) == []
    down = ttkrange(3, 0, -1, disable=True)
    assert list(down) == [3, 2, 1]


def test_ttkrange_rejects_zero_step():
    with pytest.raises(ValueError):
        ttkrange(0, 3, 0, disable=True)


def test_module_aliases_build_tk_bars():
    bar = tk_module.tqdm(["x", "y"], disable=True)
    assert isinstance(bar, tqdm_tk)
    assert list(bar) == ["x", "y"]
    ranged = tk_module.trange(2, 5, disable=True)
    assert isinstance(ranged, tqdm_tk)
    assert list(ranged) == [2, 3, 4]


def test_cancel_calls_callback_each_time_then_close_stays_quiet():
    calls = []
    bar = tqdm_tk(total=3, disable=True,
                  cancel_callback=lambda: calls.append(len(calls)))
    assert bar.cancel() is None
    assert calls == [0]
    assert bar.cancel() is None
    assert calls == [0, 1]
    assert bar.close() is None
    assert calls == [0, 1]


def test_cancel_without_callback_returns_none():
    bar = tqdm_tk(total=3, disable=True)
    assert bar.cancel() is None
    explicit = tqdm_tk(total=3, disable=True, cancel_callback=None)
    assert explicit.cancel() is None
    assert explicit.cancel() is None


def test_cancel_propagates_callback_error():
    def refuse():
        raise ValueError("stop here")

    bar = tqdm_tk(total=3, disable=True, cancel_callback=refuse)
    with pytest.raises(ValueError) as excinfo:
        bar.cancel()
    assert str(excinfo.value) == "stop here"


def test_clear_ignores_any_arguments():
    bar = tqdm_tk(total=3, disable=True)
    assert bar.clear() is None
    assert bar.clear(1, "two", nolock=True, anything=None) is None
    bar.close()
    assert bar.clear(False) is None


def test_close_twice_then_iteration_still_yields_items():
    bar = tqdm_tk("ab", disable=True)
    assert bar.close() is None
    assert bar.close() is None
    assert list(bar) == ["a", "b"]


def test_reset_changes_length_of_disabled_bar():
    bar = tqdm_tk(total=5, disable=True)
    assert len(bar) == 5
    assert bar.reset(total=7) is None
    assert len(bar) == 7
    assert bar.reset() is None
    assert len(bar) == 7
    assert bar.reset(total=0) is None
    assert len(bar) == 0
    assert bool(bar) is False
