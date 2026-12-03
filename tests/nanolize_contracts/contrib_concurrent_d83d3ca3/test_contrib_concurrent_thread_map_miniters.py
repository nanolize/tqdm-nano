"""`thread_map` with two workers: how often the bar is redrawn."""
from io import StringIO

from tqdm.contrib.concurrent import thread_map

COUNTS = '{n_fmt}/{total_fmt}'


def states(buf):
    """The texts a bar wrote one after the other, without the carriage returns."""
    text = buf.getvalue()
    assert text.startswith('\r')
    assert text.endswith('\n')
    return text[1:-1].split('\r')


def test_display_every_max_workers_items_when_more_items_than_workers():
    buf = StringIO()
    res = thread_map(abs, range(-6, 0), file=buf, bar_format=COUNTS, max_workers=2,
                     mininterval=0)
    assert res == [6, 5, 4, 3, 2, 1]
    assert states(buf) == ['0/6', '2/6', '4/6', '6/6', '6/6']


def test_display_every_item_when_no_more_items_than_workers():
    buf = StringIO()
    res = thread_map(abs, range(-2, 0), file=buf, bar_format=COUNTS, max_workers=2,
                     mininterval=0)
    assert res == [2, 1]
    assert states(buf) == ['0/2', '1/2', '2/2', '2/2']


def test_miniters_keyword_is_kept():
    buf = StringIO()
    res = thread_map(abs, range(-6, 0), file=buf, bar_format=COUNTS, max_workers=2,
                     mininterval=0, miniters=1)
    assert res == [6, 5, 4, 3, 2, 1]
    assert states(buf) == ['0/6', '1/6', '2/6', '3/6', '4/6', '5/6', '6/6', '6/6']
