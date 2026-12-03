"""`tqdm.contrib.concurrent.process_map` and `interpreter_map`."""
import sys
import warnings
from io import StringIO

from pytest import raises, warns

from tqdm import TqdmWarning, tqdm
from tqdm.contrib.concurrent import interpreter_map, process_map

COUNTS = '{n_fmt}/{total_fmt}'
MESSAGE = ("Iterable length %d > 1000 but `chunksize` is not set."
           " This may seriously degrade multiprocess performance."
           " Set `chunksize=1` or more.")


def states(buf):
    """The texts a bar wrote one after the other, without the carriage returns."""
    text = buf.getvalue()
    assert text.startswith('\r')
    assert text.endswith('\n')
    return text[1:-1].split('\r')


class NamedLock:
    """A lock that only tells which one it is."""
    def __init__(self, name, mp_lock=None, other=None):
        self.name = name
        if mp_lock is not None:
            self.mp_lock = mp_lock
        if other is not None:
            self.other = other

    def acquire(self, *args, **kwargs):
        return True

    def release(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class LockBar(tqdm):
    """A bar class with a lock of its own."""


class FailBar(tqdm):
    """A bar class for the maps that fail."""


class LockNames:
    """A stream that notes the name of `LockBar`'s lock whenever a bar writes to it."""
    def __init__(self):
        self.names = []

    def write(self, text):
        self.names.append(LockBar.get_lock().name)
        return len(text)

    def flush(self):
        return None


def test_returns_list_of_results_in_input_order_and_counts_them():
    buf = StringIO()
    res = process_map(abs, range(-5, 0), max_workers=2, file=buf, bar_format=COUNTS,
                      mininterval=0, miniters=1)
    assert isinstance(res, list)
    assert res == [5, 4, 3, 2, 1]
    shown = states(buf)
    assert shown[0] == '0/5'
    assert shown[-1] == '5/5'


def test_default_bar_shows_length_as_total():
    buf = StringIO()
    assert process_map(abs, range(9), max_workers=2, file=buf) == list(range(9))
    shown = states(buf)
    assert '| 0/9 [' in shown[0]
    assert '| 9/9 [' in shown[-1]


def test_several_iterables_stop_at_shortest():
    assert process_map(pow, [2, 3], [3, 2, 5], max_workers=2, disable=True) == [8, 9]


def test_empty_iterable_and_no_iterables():
    assert process_map(abs, [], max_workers=2, disable=True) == []
    assert process_map(abs, max_workers=2, disable=True) == []


def test_unknown_length_counts_items_without_total():
    buf = StringIO()
    res = process_map(abs, (i for i in range(-4, 0)), max_workers=2, file=buf, mininterval=0)
    assert res == [4, 3, 2, 1]
    shown = states(buf)
    assert shown[0].startswith('0it [')
    assert shown[-1].startswith('4it [')


def test_chunksize_keeps_results_and_order():
    res = process_map(abs, range(-9, 0), max_workers=2, chunksize=3, disable=True)
    assert res == [9, 8, 7, 6, 5, 4, 3, 2, 1]
    res = process_map(abs, range(-9, 0), max_workers=2, chunksize=100, disable=True)
    assert res == [9, 8, 7, 6, 5, 4, 3, 2, 1]


def test_long_iterable_without_chunksize_warns_and_still_maps():
    with warns(TqdmWarning) as caught:
        res = process_map(abs, range(-1001, 0), max_workers=2, disable=True)
    assert res == list(range(1001, 0, -1))
    assert [str(w.message) for w in caught] == [MESSAGE % 1001]


def test_warning_names_shortest_length():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with raises(TqdmWarning) as exc:
            process_map(abs, range(1500), range(1200), max_workers=2, disable=True)
    assert str(exc.value) == MESSAGE % 1200


def test_no_warning_at_length_1000():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        res = process_map(abs, range(1000), max_workers=2, disable=True)
    assert res == list(range(1000))
    assert [str(w.message) for w in caught] == []


def test_no_warning_when_chunksize_is_given():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        res = process_map(abs, range(1001), max_workers=2, chunksize=1, disable=True)
        res2 = process_map(abs, range(2000), max_workers=2, chunksize=500, disable=True)
    assert res == list(range(1001))
    assert res2 == list(range(2000))
    assert [str(w.message) for w in caught] == []


def test_no_warning_when_one_iterable_is_short_or_length_is_unknown():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        res = process_map(pow, range(1001), [2, 2, 2], max_workers=2, disable=True)
        res2 = process_map(abs, (i for i in range(1001)), max_workers=2, disable=True)
    assert res == [0, 1, 4]
    assert res2 == list(range(1001))
    assert [str(w.message) for w in caught] == []


def test_error_of_fn_propagates_and_next_map_works():
    buf = StringIO()
    with raises(ValueError):
        process_map(int, ['1', 'x'], max_workers=1, tqdm_class=FailBar, file=buf,
                    bar_format=COUNTS)
    assert states(buf)[0] == '0/2'
    buf = StringIO()
    res = process_map(int, ['1', '2'], max_workers=1, tqdm_class=FailBar, file=buf,
                      bar_format=COUNTS, mininterval=0)
    assert res == [1, 2]
    shown = states(buf)
    assert shown[0] == '0/2'
    assert shown[-1] == '2/2'


def test_lock_name_selects_member_of_class_lock_and_lock_is_restored():
    LockBar.set_lock(NamedLock('outer', mp_lock=NamedLock('mp'), other=NamedLock('other')))
    # default: the `mp_lock` member
    stream = LockNames()
    assert process_map(abs, [-1, -2], max_workers=1, tqdm_class=LockBar, file=stream) == [1, 2]
    assert len(stream.names) > 0
    assert set(stream.names) == {'mp'}
    assert LockBar.get_lock().name == 'outer'
    # another member, after the lock was restored
    stream = LockNames()
    assert process_map(abs, [-1, -2], max_workers=1, tqdm_class=LockBar, file=stream,
                       lock_name='other') == [1, 2]
    assert len(stream.names) > 0
    assert set(stream.names) == {'other'}
    assert LockBar.get_lock().name == 'outer'
    # no member: the class's lock itself
    stream = LockNames()
    assert process_map(abs, [-1, -2], max_workers=1, tqdm_class=LockBar, file=stream,
                       lock_name='') == [1, 2]
    assert len(stream.names) > 0
    assert set(stream.names) == {'outer'}
    assert LockBar.get_lock().name == 'outer'


def test_interpreter_map_needs_python_3_14():
    if sys.version_info >= (3, 14):
        buf = StringIO()
        res = interpreter_map(abs, range(-3, 0), max_workers=1, file=buf, bar_format=COUNTS)
        assert res == [3, 2, 1]
        assert states(buf)[0] == '0/3'
    else:
        with raises(ImportError):
            interpreter_map(abs, range(-3, 0), max_workers=1, disable=True)
