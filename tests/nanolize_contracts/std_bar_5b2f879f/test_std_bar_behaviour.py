"""Formatting helpers and the life cycle of a bar, through `tqdm.tqdm`."""
from io import StringIO

from pytest import raises

from tqdm import TqdmDeprecationWarning, TqdmKeyError, TqdmWarning, tqdm, trange


def test_format_interval_edges():
    assert tqdm.format_interval(0) == '00:00'
    assert tqdm.format_interval(59.9) == '00:59'
    assert tqdm.format_interval(3599) == '59:59'
    assert tqdm.format_interval(3600) == '1:00:00'
    assert tqdm.format_interval(-61) == '-01:01'


def test_format_sizeof_branches():
    assert tqdm.format_sizeof(0) == '0.00'
    assert tqdm.format_sizeof(9.994) == '9.99'
    assert tqdm.format_sizeof(9.996) == '10.0'
    assert tqdm.format_sizeof(99.96) == '100'
    assert tqdm.format_sizeof(999.4) == '999'
    assert tqdm.format_sizeof(999.6) == '1.00k'
    assert tqdm.format_sizeof(1024, suffix='B', divisor=1024) == '1.00kB'
    assert tqdm.format_sizeof(-2500000) == '-2.50M'


def test_format_num_keeps_shorter_form():
    assert tqdm.format_num(7) == '7'
    assert tqdm.format_num(1337) == '1337'
    assert tqdm.format_num(123456789) == '1.23e+8'
    assert tqdm.format_num(0.000012345) == '1.23e-5'
    assert tqdm.format_num(0.5) == '0.5'


def test_format_meter_with_and_without_total():
    assert tqdm.format_meter(0, 1000, 13) == \
        "  0%|          | 0/1000 [00:13<?, ?it/s]"
    assert tqdm.format_meter(5, 10, 10, ascii=True, prefix='x') == \
        "x:  50%|#####     | 5/10 [00:10<00:10,  2.00s/it]"
    assert tqdm.format_meter(231, None, 392) == "231it [06:32,  1.70s/it]"
    # more than the total: the total is dropped
    assert tqdm.format_meter(20, 10, 4, rate=5) == "20it [00:04,  5.00it/s]"
    # no meter with ncols=0
    assert tqdm.format_meter(5, 10, 0, ncols=0, postfix='k=1') == \
        " 50% 5/10 [00:00<?, ?it/s, k=1]"
    assert tqdm.format_meter(3, 4, 1, ascii=True, bar_format='{n_fmt}/{total_fmt}|{bar:4}|') == \
        "3/4|### |"


def test_status_printer_pads_shorter_text():
    out = StringIO()
    printer = tqdm.status_printer(out)
    printer('hello')
    printer('hi')
    printer('')
    assert out.getvalue() == '\rhello\rhi   \r  '


def test_warning_with_and_without_writer():
    written = []
    warning = TqdmWarning('careful  \n', fp_write=written.append)
    assert written == ['\nTqdmWarning: careful\n']
    assert isinstance(warning, Warning)
    written.clear()
    TqdmDeprecationWarning('old', fp_write=written.append)
    assert written == ['\nTqdmDeprecationWarning: old\n']
    assert str(TqdmWarning('plain')) == 'plain'


def test_manual_update_close_and_repeated_close():
    out = StringIO()
    t = tqdm(total=3, file=out, ascii=True, mininterval=0, miniters=1,
             bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt}')
    assert out.getvalue() == '\r  0%|          | 0/3'
    assert t.update() is True
    assert t.update(2) is True
    assert t.n == 3
    assert out.getvalue().endswith('\r100%|##########| 3/3')
    t.close()
    closed = out.getvalue()
    assert closed == ('\r  0%|          | 0/3\r 33%|###3      | 1/3'
                      '\r100%|##########| 3/3\r100%|##########| 3/3\n')
    # closing again and updating a closed bar show nothing
    t.close()
    assert t.update() is None
    assert t.n == 3
    assert out.getvalue() == closed


def test_iteration_yields_items_and_leave_false_clears():
    out = StringIO()
    bar = trange(3, file=out, ascii=True, mininterval=0, miniters=1, leave=False,
                 bar_format='{desc}{n_fmt}/{total_fmt}')
    assert len(bar) == 3
    assert list(bar) == [0, 1, 2]
    assert out.getvalue() == '\r0/3\r1/3\r2/3\r3/3\r   \r'
    # empty iterable
    out = StringIO()
    assert list(tqdm([], file=out, bar_format='{n_fmt}/{total_fmt}')) == []
    assert out.getvalue() == '\r0/0\r0/0\n'


def test_reset_description_and_postfix_sequence():
    out = StringIO()
    with tqdm(total=4, file=out, ascii=True, mininterval=0, miniters=1,
              bar_format='{desc}{n_fmt}/{total_fmt}{postfix}') as t:
        t.update(4)
        t.reset(total=2)
        assert (t.n, t.total) == (0, 2)
        assert out.getvalue().endswith('\r0/2')
        t.set_description('step')
        assert out.getvalue().endswith('\rstep: 0/2')
        t.set_description_str('raw', refresh=False)
        assert out.getvalue().endswith('\rstep: 0/2')
        t.set_postfix(z=1, a='x ', loss=0.123456)
        assert out.getvalue().endswith('\rraw0/2, a=x, loss=0.123, z=1')
        t.set_postfix_str('done')
        assert out.getvalue().endswith('\rraw0/2, done' + ' ' * 16)
        t.set_description()
        assert t.desc == ''
        t.reset(total=float('inf'))
        assert t.total is None
    assert out.getvalue().endswith('\n')


def test_disabled_bar_shows_nothing_but_iterates():
    out = StringIO()
    t = tqdm([4, 5], file=out, disable=True)
    assert t.update(5) is None
    assert t.refresh() is None
    assert t.n == 0
    assert list(t) == [4, 5]
    assert len(t) == 2
    assert 5 in t
    assert 6 not in t
    t.reset(total=7)
    assert t.total == 7
    t.close()
    assert out.getvalue() == ''


def test_bool_len_contains():
    out = StringIO()
    with tqdm(total=0, file=out) as t:
        assert not t
        assert len(t) == 0
    with tqdm([], file=out) as t:
        assert not t
    with tqdm(total=2, file=out) as t:
        assert t
    with tqdm(file=out) as t:
        with raises(TypeError) as excinfo:
            bool(t)
        assert str(excinfo.value) == 'bool() undefined when iterable == total == None'
    with tqdm([1, 2, 3], file=out) as t:
        assert 2 in t
        assert 9 not in t
    with tqdm(iter([1, 2, 3]), file=out) as t:
        assert 2 in t


def test_unknown_argument_and_nested_are_refused():
    out = StringIO()
    with raises(TqdmKeyError) as excinfo:
        tqdm(total=1, file=out, spam=1)
    assert "Unknown argument(s): {'spam': 1}" in str(excinfo.value)
    assert isinstance(excinfo.value, KeyError)
    with raises(TqdmDeprecationWarning):
        tqdm(total=1, file=out, nested=True)
    assert out.getvalue() == ('\nTqdmDeprecationWarning: `nested` is deprecated and automated.\n'
                              'Use `position` instead for manual control.\n')


def test_write_clears_and_redraws_bar_of_same_file():
    out = StringIO()
    other = StringIO()
    with tqdm(total=2, file=out, ascii=True, bar_format='{n_fmt}/{total_fmt}') as t:
        tqdm.write('note', file=out)
        assert out.getvalue() == '\r0/2\r   \rnote\n\r0/2'
        tqdm.write('a', file=other, end='!')
        assert other.getvalue() == 'a!'
        assert out.getvalue() == '\r0/2\r   \rnote\n\r0/2'
        t.clear()
        assert out.getvalue().endswith('\r0/2\r   \r')
        assert t.refresh() is True
        assert out.getvalue().endswith('\r   \r\r0/2')


def test_wrapattr_counts_bytes_written():
    out = StringIO()
    sink = StringIO()
    with tqdm.wrapattr(sink, 'write', total=2048, file=out, ascii=True, mininterval=0,
                       miniters=1) as wrapped:
        wrapped.write('x' * 1024)
        assert '1.00k/2.00k' in out.getvalue()
        wrapped.write('y' * 1024)
    assert sink.getvalue() == 'x' * 1024 + 'y' * 1024
    assert '100%|##########| 2.00k/2.00k' in out.getvalue()
    with tqdm.wrapattr(StringIO('abcdef'), 'read', bytes=False, file=out, mininterval=0,
                       miniters=1) as wrapped:
        assert wrapped.read(4) == 'abcd'
        assert '4it [' in out.getvalue()


def test_format_dict_and_str_of_bar():
    out = StringIO()
    with tqdm(total=8, file=out, desc='d', ascii=True, unit='B', initial=2, ncols=40,
              postfix='p') as t:
        fmt = t.format_dict
        assert fmt['n'] == 2
        assert fmt['total'] == 8
        assert fmt['prefix'] == 'd'
        assert fmt['unit'] == 'B'
        assert fmt['initial'] == 2
        assert fmt['ncols'] == 40
        assert fmt['postfix'] == 'p'
        assert fmt['rate'] is None
        assert fmt['ascii'] is True
        assert str(t).startswith('d:  25%|##')
        assert len(str(t)) == 40
        assert ', ?B/s, p]' in str(t)


def test_set_lock_replaces_lock_used_for_display():
    calls = []

    class CountingLock:
        def acquire(self, *args):
            calls.append('acquire')
            return True

        def release(self):
            calls.append('release')

        def __enter__(self):
            self.acquire()

        def __exit__(self, *exc):
            self.release()

    default_lock = tqdm.get_lock()
    lock = CountingLock()
    out = StringIO()
    try:
        tqdm.set_lock(lock)
        assert tqdm.get_lock() == lock
        with tqdm(total=1, file=out) as t:
            calls.clear()
            t.refresh()
            assert calls == ['acquire', 'release']
            calls.clear()
            t.refresh(nolock=True)
            assert calls == []
    finally:
        tqdm.set_lock(default_lock)
    assert tqdm.get_lock() == default_lock
