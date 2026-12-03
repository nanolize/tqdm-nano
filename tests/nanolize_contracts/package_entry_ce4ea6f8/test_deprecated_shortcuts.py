"""The deprecated notebook shortcuts of the top-level package: tqdm.tqdm_notebook and tqdm.tnrange.

Every bar here is made with disable=True (or fails before a bar exists), so nothing is drawn.
"""
import pytest

import tqdm
import tqdm.notebook

NOTEBOOK_MESSAGE = ("This function will be removed in tqdm==5.0.0\n"
                    "Please use `tqdm.notebook.tqdm` instead of `tqdm.tqdm_notebook`")
TNRANGE_MESSAGE = "Please use `tqdm.notebook.trange` instead of `tqdm.tnrange`"


def messages(record):
    return [str(warning.message) for warning in record]


def test_tqdm_notebook_warns_and_wraps_the_iterable():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = tqdm.tqdm_notebook(["a", "b", "c"], disable=True)
    assert messages(record) == [NOTEBOOK_MESSAGE]
    assert isinstance(bar, tqdm.notebook.tqdm_notebook)
    assert isinstance(bar, tqdm.tqdm)
    assert len(bar) == 3
    assert bar.format_dict["total"] == 3
    assert list(bar) == ["a", "b", "c"]


def test_tqdm_notebook_empty_iterable():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = tqdm.tqdm_notebook([], disable=True)
    assert messages(record) == [NOTEBOOK_MESSAGE]
    assert len(bar) == 0
    assert list(bar) == []


def test_tqdm_notebook_without_iterable_forwards_keywords():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = tqdm.tqdm_notebook(total=5, disable=True)
    assert messages(record) == [NOTEBOOK_MESSAGE]
    assert isinstance(bar, tqdm.notebook.tqdm_notebook)
    assert bar.format_dict["total"] == 5
    assert bar.format_dict["n"] == 0
    assert len(bar) == 5
    with pytest.warns(tqdm.TqdmDeprecationWarning):
        bare = tqdm.tqdm_notebook(disable=True)
    assert bare.format_dict["total"] is None
    assert str(bare) == "0it [00:00, ?it/s]"


def test_tqdm_notebook_as_context_manager_when_disabled():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        with tqdm.tqdm_notebook(range(2), disable=True) as bar:
            bar.set_description("description")
            seen = list(bar)
    assert messages(record) == [NOTEBOOK_MESSAGE]
    assert seen == [0, 1]


def test_tnrange_warns_and_counts_like_range():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = tqdm.tnrange(3, disable=True)
    assert messages(record) == [TNRANGE_MESSAGE]
    assert isinstance(bar, tqdm.notebook.tqdm_notebook)
    assert isinstance(bar, tqdm.tqdm)
    assert len(bar) == 3
    assert bar.format_dict["total"] == 3
    assert list(bar) == [0, 1, 2]


@pytest.mark.parametrize("args, expected", [
    ((0,), []),
    ((1,), [0]),
    ((2, 5), [2, 3, 4]),
    ((1, 7, 2), [1, 3, 5]),
    ((5, 0, -2), [5, 3, 1]),
    ((3, 3), []),
])
def test_tnrange_takes_the_arguments_of_range(args, expected):
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = tqdm.tnrange(*args, disable=True)
    assert messages(record) == [TNRANGE_MESSAGE]
    assert len(bar) == len(expected)
    assert list(bar) == expected


def test_tnrange_without_arguments_warns_then_fails_like_range():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        with pytest.raises(TypeError):
            tqdm.tnrange()
    assert messages(record) == [TNRANGE_MESSAGE]


def test_tnrange_rejects_a_non_integer_after_warning():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        with pytest.raises(TypeError):
            tqdm.tnrange("3", disable=True)
    assert messages(record) == [TNRANGE_MESSAGE]


def test_tqdm_notebook_unknown_keyword_warns_then_raises_key_error():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        with pytest.raises(tqdm.TqdmKeyError) as caught:
            tqdm.tqdm_notebook(range(3), foo=1)
    assert messages(record) == [NOTEBOOK_MESSAGE]
    assert isinstance(caught.value, KeyError)
    assert caught.value.args == ("Unknown argument(s): {'foo': 1}",)


def test_tnrange_unknown_keyword_warns_then_raises_key_error():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        with pytest.raises(tqdm.TqdmKeyError) as caught:
            tqdm.tnrange(3, foo=1)
    assert messages(record) == [TNRANGE_MESSAGE]
    assert caught.value.args == ("Unknown argument(s): {'foo': 1}",)


def test_every_call_warns_again_in_call_order():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        first = tqdm.tnrange(2, disable=True)
        second = tqdm.tqdm_notebook(range(4), disable=True)
        third = tqdm.tnrange(1, disable=True)
        fourth = tqdm.tqdm_notebook(range(4), disable=True)
    assert messages(record) == [
        TNRANGE_MESSAGE, NOTEBOOK_MESSAGE, TNRANGE_MESSAGE, NOTEBOOK_MESSAGE]
    assert [list(first), list(second), list(third), list(fourth)] == [
        [0, 1], [0, 1, 2, 3], [0], [0, 1, 2, 3]]
    # a disabled bar can be walked a second time: tnrange wraps a range, not a one-shot iterator
    assert list(first) == [0, 1]


def test_warning_category_is_a_tqdm_deprecation_warning():
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        tqdm.tnrange(1, disable=True)
        tqdm.tqdm_notebook(disable=True)
    assert len(record) == 2
    for warning in record:
        assert issubclass(warning.category, tqdm.TqdmDeprecationWarning)
        assert issubclass(warning.category, tqdm.TqdmWarning)
        assert issubclass(warning.category, DeprecationWarning)
