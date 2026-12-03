"""`tqdm.contrib.concurrent.thread_map`: results, progress shown, keywords and lock handling."""
import threading
from io import StringIO

from pytest import raises

from tqdm import TqdmKeyError, tqdm
from tqdm.contrib.concurrent import thread_map

COUNTS = '{n_fmt}/{total_fmt}'


def states(buf):
    """The texts a bar wrote one after the other, without the carriage returns."""
    text = buf.getvalue()
    assert text.startswith('\r')
    assert text.endswith('\n')
    return text[1:-1].split('\r')


class NamedLock:
    """A lock that only tells which one it is."""
    def __init__(self, name, inner=None):
        self.name = name
        if inner is not None:
            self.inner = inner

    def acquire(self, *args, **kwargs):
        return True

    def release(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_returns_list_of_results_in_input_order():
    buf = StringIO()
    res = thread_map(abs, range(-3, 0), file=buf, max_workers=1)
    assert isinstance(res, list)
    assert res == [3, 2, 1]


def test_default_bar_counts_from_zero_to_length():
    buf = StringIO()
    assert thread_map(abs, range(9), file=buf, max_workers=1) == list(range(9))
    shown = states(buf)
    assert shown[0].startswith('  0%|')
    assert '| 0/9 [' in shown[0]
    assert shown[-1].startswith('100%|')
    assert '| 9/9 [' in shown[-1]


def test_several_iterables_stop_at_shortest():
    buf = StringIO()
    res = thread_map(pow, [2, 3, 4], [2, 2, 2, 9], file=buf, bar_format=COUNTS, max_workers=1)
    assert res == [4, 9, 16]
    shown = states(buf)
    assert shown[0] == '0/3'
    assert shown[-1] == '3/3'


def test_bar_advances_as_each_call_completes():
    buf = StringIO()
    seen = []

    def snapshot(x):
        seen.append(buf.getvalue().split('\r')[-1])
        return x * 10

    res = thread_map(snapshot, [1, 2, 3, 4], file=buf, bar_format=COUNTS, max_workers=1,
                     mininterval=0)
    assert res == [10, 20, 30, 40]
    assert seen == ['0/4', '1/4', '2/4', '3/4']
    assert states(buf)[-1] == '4/4'


def test_unknown_length_counts_items_without_total():
    buf = StringIO()
    res = thread_map(abs, (i for i in range(5)), file=buf, max_workers=1, mininterval=0)
    assert res == [0, 1, 2, 3, 4]
    shown = states(buf)
    assert shown[0].startswith('0it [')
    assert shown[-1].startswith('5it [')


def test_total_is_shortest_known_length_when_one_is_unknown():
    buf = StringIO()
    res = thread_map(pow, (i for i in range(9)), range(5), file=buf, bar_format=COUNTS,
                     max_workers=1, mininterval=0)
    assert res == [1, 1, 4, 27, 256]
    shown = states(buf)
    assert shown[0] == '0/5'
    assert shown[-1] == '5/5'


def test_total_keyword_overrides_length():
    buf = StringIO()
    res = thread_map(abs, [1, 2, 3], total=20, file=buf, bar_format=COUNTS, max_workers=1,
                     mininterval=0)
    assert res == [1, 2, 3]
    shown = states(buf)
    assert shown[0] == '0/20'
    assert shown[-1] == '3/20'


def test_empty_iterable_and_no_iterables_call_nothing():
    calls = []

    def record(*args):
        calls.append(args)
        return args

    buf = StringIO()
    assert thread_map(record, [], file=buf, bar_format=COUNTS, max_workers=1) == []
    assert states(buf)[0] == '0/0'
    buf = StringIO()
    assert thread_map(record, file=buf, bar_format=COUNTS, max_workers=1) == []
    assert states(buf)[0] == '0/0'
    assert thread_map(record, [1, 2], [], disable=True, max_workers=1) == []
    assert calls == []


def test_single_item():
    buf = StringIO()
    assert thread_map(abs, [-7], file=buf, bar_format=COUNTS, max_workers=1,
                      mininterval=0) == [7]
    assert states(buf) == ['0/1', '1/1', '1/1']


def test_calls_run_concurrently_and_results_keep_input_order():
    second_done = threading.Event()
    finished = []

    def work(i):
        if i == 0:
            second_done.wait(10)
        finished.append(i)
        if i == 1:
            second_done.set()
        return i * 2

    assert thread_map(work, [0, 1], max_workers=2, disable=True) == [0, 2]
    assert finished == [1, 0]


def test_thread_name_prefix_names_the_worker():
    def name(_):
        return threading.current_thread().name

    res = thread_map(name, range(3), max_workers=1, thread_name_prefix='nano', disable=True)
    assert res == ['nano_0'] * 3


def test_timeout_raises_timeout_error():
    def slow(_):
        threading.Event().wait(0.5)

    with raises(TimeoutError):
        thread_map(slow, [1], timeout=0.01, max_workers=1, disable=True)


def test_disable_writes_nothing():
    buf = StringIO()
    assert thread_map(abs, [-1, -2], file=buf, disable=True, max_workers=1) == [1, 2]
    assert buf.getvalue() == ''


def test_smoothing_keyword_is_accepted():
    buf = StringIO()
    res = thread_map(abs, [-1, -2], file=buf, bar_format=COUNTS, smoothing=0.5, max_workers=1)
    assert res == [1, 2]
    assert states(buf)[-1] == '2/2'


def test_unknown_keyword_is_refused_by_the_bar_before_any_call():
    calls = []
    with raises(TqdmKeyError) as exc:
        thread_map(calls.append, [1, 2], nonsense=1, max_workers=1)
    assert 'nonsense' in str(exc.value)
    assert calls == []


def test_error_of_fn_propagates_and_next_map_starts_afresh():
    buf = StringIO()
    with raises(ValueError):
        thread_map(int, ['1', 'x'], file=buf, bar_format=COUNTS, max_workers=1, mininterval=0)
    assert states(buf)[0] == '0/2'
    buf = StringIO()
    res = thread_map(int, ['1', '2'], file=buf, bar_format=COUNTS, max_workers=1, mininterval=0)
    assert res == [1, 2]
    assert states(buf) == ['0/2', '1/2', '2/2', '2/2']


def test_tqdm_class_makes_the_bar():
    class Tagged(tqdm):
        def __init__(self, *args, **kwargs):
            kwargs['desc'] = 'tagged'
            super().__init__(*args, **kwargs)

    buf = StringIO()
    assert thread_map(abs, [-1, -2], tqdm_class=Tagged, file=buf, max_workers=1) == [1, 2]
    shown = states(buf)
    assert shown[0].startswith('tagged:   0%|')
    assert shown[-1].startswith('tagged: 100%|')


def test_lock_name_selects_member_of_class_lock_and_lock_is_restored():
    class Bar(tqdm):
        pass

    Bar.set_lock(NamedLock('outer', inner=NamedLock('inner')))

    def lock_in_use(_):
        return Bar.get_lock().name

    buf = StringIO()
    res = thread_map(lock_in_use, range(3), tqdm_class=Bar, lock_name='inner', file=buf,
                     bar_format=COUNTS, max_workers=1)
    assert res == ['inner'] * 3
    assert states(buf)[-1] == '3/3'
    assert Bar.get_lock().name == 'outer'
    # a second map finds the restored lock and selects its member again
    res = thread_map(lock_in_use, range(2), tqdm_class=Bar, lock_name='inner', disable=True,
                     max_workers=1)
    assert res == ['inner'] * 2
    assert Bar.get_lock().name == 'outer'


def test_default_lock_name_keeps_class_lock():
    class Bar(tqdm):
        pass

    Bar.set_lock(NamedLock('outer', inner=NamedLock('inner')))

    def lock_in_use(_):
        return Bar.get_lock().name

    res = thread_map(lock_in_use, range(2), tqdm_class=Bar, disable=True, max_workers=1)
    assert res == ['outer'] * 2
    res = thread_map(lock_in_use, range(2), tqdm_class=Bar, lock_name='absent', disable=True,
                     max_workers=1)
    assert res == ['outer'] * 2
    assert Bar.get_lock().name == 'outer'
