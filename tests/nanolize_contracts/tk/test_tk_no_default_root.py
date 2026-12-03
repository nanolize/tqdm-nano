"""tqdm.tk after ``tkinter.NoDefaultRoot()``: a parent window must be named."""
import gc
import tkinter

import pytest

from tqdm.tk import tqdm_tk, ttkrange

MESSAGE = "`tk_parent` required when using `tkinter.NoDefaultRoot()`"


@pytest.fixture
def no_default_root():
    saved = {key: value for key, value in vars(tkinter).items()
             if key in ("_support_default_root", "_default_root")}
    tkinter.NoDefaultRoot()
    yield
    vars(tkinter).update(saved)
    gc.collect()


def creation_error(make):
    """Message of the AttributeError `make` ends with, or None."""
    try:
        make()
    except AttributeError as err:
        return str(err)
    return None


@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")
def test_bar_without_parent_is_refused(no_default_root):
    message = creation_error(lambda: tqdm_tk(total=3))
    gc.collect()
    assert message == MESSAGE


@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")
def test_explicit_none_parent_and_ttkrange_are_refused(no_default_root):
    message = creation_error(lambda: tqdm_tk(total=3, tk_parent=None))
    gc.collect()
    assert message == MESSAGE
    message = creation_error(lambda: ttkrange(3, cancel_callback=print))
    gc.collect()
    assert message == MESSAGE


def test_disabled_bar_needs_no_parent(no_default_root):
    bar = tqdm_tk(range(3), disable=True)
    assert list(bar) == [0, 1, 2]
    assert bar.close() is None
