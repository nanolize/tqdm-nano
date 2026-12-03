"""Stands for tests/tests_concurrent.py::test_chunksize_warning, through `process_map` alone."""
import warnings

from pytest import mark, warns

from tqdm import TqdmWarning
from tqdm.contrib.concurrent import process_map


def dummy_func(*args):
    return args


@mark.parametrize("iterables,should_warn", [([], False), (['x'], False), ([()], False),
                                            (['x', ()], False), (['x' * 1001], True),
                                            (['x' * 100, ('x',) * 1001], False),
                                            (['x' * 1001, ('x',) * 100], False),
                                            (['x' * 1001, ('x',) * 1001], True)])
def test_chunksize_warning(iterables, should_warn):
    if should_warn:
        with warns(TqdmWarning):
            process_map(dummy_func, *iterables)
    else:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            process_map(dummy_func, *iterables)
        assert [str(w.message) for w in caught] == []
