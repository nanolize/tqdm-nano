"""The warnings of tqdm.tqdm_notebook and tqdm.tnrange name the caller's line, not tqdm's."""
import os
import warnings

import pytest

import tqdm


def make_notebook_bar():
    return tqdm.tqdm_notebook(range(2), disable=True)


def make_tnrange_bar():
    return tqdm.tnrange(2, disable=True)


def here():
    return os.path.normcase(os.path.abspath(__file__))


def test_tqdm_notebook_warning_points_at_the_calling_file():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = make_notebook_bar()
    assert list(bar) == [0, 1]
    assert len(record) == 1
    assert os.path.normcase(os.path.abspath(record[0].filename)) == here()
    assert record[0].lineno == make_notebook_bar.__code__.co_firstlineno + 1


def test_tnrange_warning_points_at_the_calling_file():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = make_tnrange_bar()
    assert list(bar) == [0, 1]
    assert len(record) == 1
    assert os.path.normcase(os.path.abspath(record[0].filename)) == here()
    assert record[0].lineno == make_tnrange_bar.__code__.co_firstlineno + 1


def test_warning_turned_into_an_error_stops_the_call():
    with warnings.catch_warnings():
        warnings.simplefilter("error", tqdm.TqdmDeprecationWarning)
        with pytest.raises(tqdm.TqdmDeprecationWarning) as caught:
            tqdm.tqdm_notebook(range(2), disable=True)
        assert str(caught.value) == (
            "This function will be removed in tqdm==5.0.0\n"
            "Please use `tqdm.notebook.tqdm` instead of `tqdm.tqdm_notebook`")
        with pytest.raises(tqdm.TqdmDeprecationWarning) as caught:
            tqdm.tnrange(2, disable=True)
        assert str(caught.value) == "Please use `tqdm.notebook.trange` instead of `tqdm.tnrange`"


def test_ignored_warning_leaves_the_bar_usable():
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("ignore", tqdm.TqdmDeprecationWarning)
        first = tqdm.tnrange(1, 4, disable=True)
        second = tqdm.tqdm_notebook("xy", disable=True)
    assert record == []
    assert list(first) == [1, 2, 3]
    assert list(second) == ["x", "y"]
