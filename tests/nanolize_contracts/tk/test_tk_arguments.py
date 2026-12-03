"""Keyword handling of tqdm.tk bars, observed before any window is made."""
import pytest

from tqdm import TqdmKeyError
from tqdm.tk import tqdm_tk, ttkrange


def test_unknown_keyword_is_rejected():
    with pytest.raises(TqdmKeyError) as excinfo:
        tqdm_tk(total=3, foo=1)
    assert excinfo.value.args == ("Unknown argument(s): {'foo': 1}",)


def test_window_keywords_are_not_reported_as_unknown():
    with pytest.raises(TqdmKeyError) as excinfo:
        tqdm_tk(total=3, grab=True, tk_parent=None, cancel_callback=print,
                foo=1, bar=2)
    assert excinfo.value.args == ("Unknown argument(s): {'foo': 1, 'bar': 2}",)


def test_gui_keyword_is_accepted_and_overridden():
    with pytest.raises(TqdmKeyError) as excinfo:
        tqdm_tk(total=3, gui=False, foo=1)
    assert excinfo.value.args == ("Unknown argument(s): {'foo': 1}",)


def test_disable_none_counts_as_enabled():
    # ``disable=None`` is turned into False, so the bar is not silently
    # switched off for a non-terminal stream and the bad keyword is seen.
    with pytest.raises(TqdmKeyError) as excinfo:
        tqdm_tk(total=3, disable=None, foo=1)
    assert excinfo.value.args == ("Unknown argument(s): {'foo': 1}",)


def test_disable_false_and_zero_count_as_enabled():
    for flag in (False, 0, ""):
        with pytest.raises(TqdmKeyError) as excinfo:
            tqdm_tk(total=3, disable=flag, nope="x")
        assert excinfo.value.args == ("Unknown argument(s): {'nope': 'x'}",)


def test_disabled_bar_ignores_unknown_keyword():
    bar = tqdm_tk(range(2), disable=True, foo=1)
    assert list(bar) == [0, 1]


def test_ttkrange_passes_keywords_on():
    with pytest.raises(TqdmKeyError) as excinfo:
        ttkrange(3, grab=False, foo=1)
    assert excinfo.value.args == ("Unknown argument(s): {'foo': 1}",)


def test_rejected_bar_leaves_later_bars_usable():
    with pytest.raises(TqdmKeyError):
        tqdm_tk(total=3, foo=1)
    bar = tqdm_tk(range(3), disable=True)
    assert list(bar) == [0, 1, 2]
    with pytest.raises(TqdmKeyError) as excinfo:
        tqdm_tk(total=3, other=None)
    assert excinfo.value.args == ("Unknown argument(s): {'other': None}",)
