"""`tqdm.contrib.logging.tqdm_logging_redirect`: a bar and the redirection in one context."""
import logging
import sys
from io import StringIO

from pytest import fixture, raises

from tqdm import TqdmKeyError
from tqdm.contrib.logging import tqdm_logging_redirect
from tqdm.std import tqdm as std_tqdm

BAR = '{desc}{n_fmt}/{total_fmt}'


def recording_tqdm():
    """A `tqdm` subclass whose `write()` records its messages, and the list they go to"""
    written = []

    class RecordingTqdm(std_tqdm):
        @classmethod
        def write(cls, s, file=None, end="\n", nolock=False):
            written.append(s)

    return RecordingTqdm, written


@fixture
def logger():
    """Standalone (unregistered) logger"""
    return logging.Logger('test')


def test_record_is_written_around_the_bar_of_the_context(logger, capsys):
    with tqdm_logging_redirect(total=3, bar_format=BAR, loggers=[logger]) as pbar:
        assert isinstance(pbar, std_tqdm)
        assert len(logger.handlers) == 1
        logger.info('hello')
    assert logger.handlers == []
    captured = capsys.readouterr()
    assert captured.out == ''
    # bar, bar blanked, message line, bar again, and the bar's last line as it is closed
    assert captured.err == '\r0/3\r   \rhello\n\r0/3\r0/3\n'


def test_positional_and_keyword_arguments_go_to_the_bar(logger, capsys):
    stream = StringIO()
    with tqdm_logging_redirect(
            range(3), 'job: ', file=stream, bar_format=BAR, miniters=10,
            loggers=[logger]) as pbar:
        assert list(pbar) == [0, 1, 2]
        logger.info('done')
    assert stream.getvalue() == '\rjob: 0/3\rjob: 3/3\n'
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'done\n'


def test_tqdm_class_makes_the_bar_and_gets_the_records(logger):
    tqdm_class, written = recording_tqdm()
    stream = StringIO()
    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(logging.Formatter('%(levelname)s|%(message)s'))
    logger.addHandler(console)
    with tqdm_logging_redirect(
            total=2, file=stream, bar_format=BAR, loggers=[logger],
            tqdm_class=tqdm_class) as pbar:
        assert isinstance(pbar, tqdm_class)
        assert len(logger.handlers) == 1
        assert logger.handlers[0] != console
        logger.warning('x')
        assert written == ['WARNING|x']
    assert logger.handlers == [console]
    assert stream.getvalue() == '\r0/2\r0/2\n'


def test_disabled_bar_still_redirects(logger, capsys):
    with tqdm_logging_redirect(total=3, disable=True, loggers=[logger]) as pbar:
        assert isinstance(pbar, std_tqdm)
        assert len(logger.handlers) == 1
        logger.info('quiet')
    assert logger.handlers == []
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'quiet\n'


def test_unknown_keyword_is_refused_by_the_bar_and_nothing_is_redirected(logger):
    original_handlers = list(logging.root.handlers)
    with raises(TqdmKeyError):
        with tqdm_logging_redirect(total=1, file=StringIO(), bogus=1, loggers=[logger]):
            pass
    assert logger.handlers == []
    assert logging.root.handlers == original_handlers


def test_bar_is_closed_and_handlers_restored_when_the_body_raises(logger):
    tqdm_class, written = recording_tqdm()
    stream = StringIO()
    kept = logging.StreamHandler(StringIO())
    logger.addHandler(kept)
    with raises(ValueError, match='boom'):
        with tqdm_logging_redirect(
                total=3, file=stream, bar_format=BAR, loggers=[logger],
                tqdm_class=tqdm_class) as pbar:
            pbar.update(2)
            logger.info('inside')
            raise ValueError('boom')
    assert logger.handlers == [kept]
    logger.info('after')
    assert written == ['inside']
    assert kept.stream.getvalue() == 'inside\nafter\n'
    # closing drew the bar's last state and ended its line
    assert stream.getvalue().endswith('\r2/3\n')


def test_used_twice_in_a_row(logger, capsys):
    for text in ('one', 'two'):
        with tqdm_logging_redirect(total=1, bar_format=BAR, loggers=[logger]):
            logger.info(text)
        assert logger.handlers == []
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == (
        '\r0/1\r   \rone\n\r0/1\r0/1\n'
        '\r0/1\r   \rtwo\n\r0/1\r0/1\n')
