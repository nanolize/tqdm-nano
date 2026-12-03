"""Inputs of `tqdm.write()` and `tqdm.external_write_mode()` around bars and failing files."""
from io import StringIO

from tqdm import tqdm

BAR = '{desc}{n_fmt}/{total_fmt}'
EVERY = {'mininterval': 0, 'miniters': 1}  # each update is shown at once


class FailingFile:
    """Output file which notes what it is asked to write and then fails"""
    def __init__(self):
        self.attempts = []

    def write(self, s):
        self.attempts.append(s)
        raise ValueError('no room')

    def flush(self):
        pass


def scenario_write_without_file_prints_to_stdout():
    return tqdm.write('to stdout')


def scenario_write_empty_message_and_empty_end():
    out = StringIO()
    tqdm.write('', file=out, end='')
    return out.getvalue()


def scenario_write_multiline_message_custom_end():
    out = StringIO()
    tqdm.write('one\ntwo', file=out, end=' <\n')
    return out.getvalue()


def scenario_write_nolock_with_shown_bar():
    out = StringIO()
    with tqdm(total=4, file=out, bar_format=BAR, desc='job', **EVERY) as bar:
        bar.update(1)
        tqdm.write('note', file=out, nolock=True)
    return out.getvalue()


def scenario_write_with_two_bars_in_one_file():
    out = StringIO()
    with tqdm(total=2, file=out, bar_format=BAR, desc='a', **EVERY) as first:
        with tqdm(total=3, file=out, bar_format=BAR, desc='b', **EVERY) as second:
            first.update(1)
            second.update(1)
            tqdm.write('between', file=out)
    return out.getvalue()


def scenario_write_to_other_file_leaves_bar_alone():
    out = StringIO()
    other = StringIO()
    with tqdm(total=2, file=out, bar_format=BAR):
        before = out.getvalue()
        tqdm.write('elsewhere', file=other)
        after = out.getvalue()
    return [before, after, other.getvalue()]


def scenario_write_twice_with_shown_bar():
    out = StringIO()
    with tqdm(total=2, file=out, bar_format=BAR):
        tqdm.write('first', file=out)
        tqdm.write('second', file=out)
    return out.getvalue()


def scenario_write_with_disabled_bar():
    out = StringIO()
    with tqdm(total=2, file=out, bar_format=BAR, disable=True):
        tqdm.write('quiet bar', file=out)
    return out.getvalue()


def scenario_write_after_bar_closed():
    out = StringIO()
    bar = tqdm(total=1, file=out, bar_format=BAR, **EVERY)
    bar.update(1)
    bar.close()
    tqdm.write('done', file=out)
    return out.getvalue()


def scenario_write_to_failing_file_then_to_good_file():
    bad = FailingFile()
    good = StringIO()
    try:
        tqdm.write('lost', file=bad)
    except ValueError as err:
        failure = str(err)
    else:
        failure = None
    tqdm.write('kept', file=good)
    return [failure, bad.attempts, good.getvalue()]


def scenario_write_to_failing_file_raises():
    tqdm.write('lost', file=FailingFile())


def scenario_external_write_mode_around_direct_write():
    out = StringIO()
    with tqdm(total=5, file=out, bar_format=BAR, desc='x', **EVERY) as bar:
        bar.update(2)
        with tqdm.external_write_mode(file=out):
            out.write('direct\n')
    return out.getvalue()


def scenario_external_write_mode_body_fails_then_write():
    out = StringIO()
    with tqdm(total=5, file=out, bar_format=BAR):
        try:
            with tqdm.external_write_mode(file=out):
                raise KeyError('inside')
        except KeyError as err:
            failure = str(err)
        tqdm.write('after', file=out)
    return [failure, out.getvalue()]


def scenario_external_write_mode_nolock_other_file():
    out = StringIO()
    other = StringIO()
    with tqdm(total=5, file=out, bar_format=BAR):
        with tqdm.external_write_mode(file=other, nolock=True) as entered:
            other.write('free')
    return [entered, out.getvalue(), other.getvalue()]
