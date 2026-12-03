"""`tqdm.contrib.logging.logging_redirect_tqdm`: console logging goes through `tqdm.write()`."""
import logging
import sys
from io import StringIO

from pytest import fixture, mark, raises

from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm


def recording_tqdm():
    """A `tqdm` subclass whose `write()` records its messages, and the list they go to"""
    written = []

    class RecordingTqdm(tqdm):
        @classmethod
        def write(cls, s, file=None, end="\n", nolock=False):
            written.append(s)

    return RecordingTqdm, written


class ListHandler(logging.Handler):
    """Not a stream handler: keeps the messages of the records it handles"""
    def __init__(self):
        super().__init__()
        self.seen = []

    def emit(self, record):
        self.seen.append(record.getMessage())


@fixture
def logger():
    """Standalone (unregistered) logger"""
    return logging.Logger('test')


def test_record_is_written_between_clearing_and_redrawing_the_shown_bar(logger, capsys):
    with logging_redirect_tqdm(loggers=[logger]):
        with tqdm(total=3, file=sys.stderr, bar_format='{n_fmt}/{total_fmt}'):
            logger.info('hello')
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == '\r0/3\r   \rhello\n\r0/3\r0/3\n'


def test_redirect_holds_only_inside_the_context(logger, capsys):
    logger.addHandler(logging.StreamHandler(sys.stderr))
    with tqdm(total=3, file=sys.stderr, bar_format='{n_fmt}/{total_fmt}'):
        logger.info('before')
        with logging_redirect_tqdm(loggers=[logger]):
            logger.info('inside')
        logger.info('after')
    captured = capsys.readouterr()
    assert captured.out == ''
    # only `inside` has the bar blanked before it and drawn again after it
    assert captured.err == '\r0/3before\n\r   \rinside\n\r0/3after\n\r0/3\n'


def test_without_a_bar_the_message_is_a_line_on_stderr(logger, capsys):
    with logging_redirect_tqdm(loggers=[logger]):
        logger.info('plain')
        logger.warning('%s-%d', 'a', 1)
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'plain\na-1\n'


def test_stream_of_the_console_handler_is_kept(logger, capsys):
    logger.addHandler(logging.StreamHandler(sys.stdout))
    with logging_redirect_tqdm(loggers=[logger]):
        logger.info('to stdout')
    captured = capsys.readouterr()
    assert captured.out == 'to stdout\n'
    assert captured.err == ''


def test_first_console_handler_gives_format_and_stream_and_all_are_replaced(logger, capsys):
    first = logging.StreamHandler(sys.stderr)
    first.setFormatter(logging.Formatter('first:%(message)s'))
    second = logging.StreamHandler(sys.stdout)
    second.setFormatter(logging.Formatter('second:%(message)s'))
    logger.addHandler(first)
    logger.addHandler(second)
    with logging_redirect_tqdm(loggers=[logger]):
        assert len(logger.handlers) == 1
        assert logger.handlers[0] not in (first, second)
        logger.info('m')
        captured = capsys.readouterr()
        assert captured.err == 'first:m\n'
        assert captured.out == ''
    assert logger.handlers == [first, second]
    logger.info('n')
    captured = capsys.readouterr()
    assert captured.err == 'first:n\n'
    assert captured.out == 'second:n\n'


def test_other_handlers_stay_in_order_before_the_redirecting_one(logger):
    tqdm_class, written = recording_tqdm()
    stream = StringIO()
    file_like = logging.StreamHandler(stream)
    file_like.setFormatter(logging.Formatter('file:%(message)s'))
    listing = ListHandler()
    console = logging.StreamHandler(sys.stderr)
    logger.addHandler(file_like)
    logger.addHandler(console)
    logger.addHandler(listing)
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        assert len(logger.handlers) == 3
        assert logger.handlers[:2] == [file_like, listing]
        assert logger.handlers[2] not in (file_like, console, listing)
        logger.info('m')
    assert logger.handlers == [file_like, console, listing]
    # the kept handlers still get the record, and their format is not taken over
    assert stream.getvalue() == 'file:m\n'
    assert listing.seen == ['m']
    assert written == ['m']


def test_rejecting_filter_of_the_console_handler_still_rejects(logger):
    tqdm_class, written = recording_tqdm()
    console = logging.StreamHandler(sys.stderr)
    console.addFilter(lambda record: 'secret' not in record.getMessage())
    logger.addHandler(console)
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('a secret')
        logger.info('public')
    assert written == ['public']


def test_root_logger_is_redirected_by_default():
    tqdm_class, written = recording_tqdm()
    other = logging.Logger('other')
    original_handlers = list(logging.root.handlers)
    with logging_redirect_tqdm(tqdm_class=tqdm_class):
        assert logging.root.handlers[-1] not in original_handlers
        assert other.handlers == []
        logging.root.warning('root message')
        assert written == ['root message']
    assert logging.root.handlers == original_handlers
    logging.root.warning('later')
    assert written == ['root message']


def test_empty_list_of_loggers_redirects_nothing(logger):
    tqdm_class, written = recording_tqdm()
    original_handlers = list(logging.root.handlers)
    with logging_redirect_tqdm(loggers=[], tqdm_class=tqdm_class):
        assert logging.root.handlers == original_handlers
        assert logger.handlers == []
        logging.root.warning('root message')
    assert written == []
    assert logging.root.handlers == original_handlers


def test_each_listed_logger_is_redirected_and_restored():
    tqdm_class, written = recording_tqdm()
    one = logging.Logger('one')
    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(logging.Formatter('A:%(message)s'))
    one.addHandler(console)
    two = logging.Logger('two')
    unlisted = logging.Logger('unlisted')
    with logging_redirect_tqdm(loggers=[one, two], tqdm_class=tqdm_class):
        assert len(one.handlers) == 1
        assert len(two.handlers) == 1
        assert one.handlers[0] != console
        assert unlisted.handlers == []
        one.info('first')
        two.info('second')
    assert written == ['A:first', 'second']
    assert one.handlers == [console]
    assert two.handlers == []


def test_handlers_are_restored_when_the_body_raises(logger):
    tqdm_class, written = recording_tqdm()
    listing = ListHandler()
    logger.addHandler(listing)
    with raises(ValueError, match='boom'):
        with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
            logger.info('inside')
            raise ValueError('boom')
    assert logger.handlers == [listing]
    logger.info('after')
    assert written == ['inside']
    assert listing.seen == ['inside', 'after']


def test_nested_and_repeated_redirects_write_each_record_once(logger):
    outer_class, outer_written = recording_tqdm()
    inner_class, inner_written = recording_tqdm()
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=outer_class):
        logger.info('outer')
        with logging_redirect_tqdm(loggers=[logger], tqdm_class=inner_class):
            assert len(logger.handlers) == 1
            logger.info('inner')
        assert len(logger.handlers) == 1
        logger.info('outer again')
    assert logger.handlers == []
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=outer_class):
        logger.info('second use')
    assert logger.handlers == []
    assert outer_written == ['outer', 'outer again', 'second use']
    assert inner_written == ['inner']


def test_error_in_write_is_reported_by_logging_and_not_raised(logger, capsys):
    attempts = []

    class FailingTqdm(tqdm):
        @classmethod
        def write(cls, s, file=None, end="\n", nolock=False):
            attempts.append(s)
            raise RuntimeError('fail fast')

    with logging_redirect_tqdm(loggers=[logger], tqdm_class=FailingTqdm):
        logger.info('test')
        logger.info('again')
    assert attempts == ['test', 'again']
    assert logger.handlers == []
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err.count('RuntimeError: fail fast') == 2


@mark.parametrize('exception_class', [KeyboardInterrupt, SystemExit])
def test_interrupt_and_exit_in_write_are_not_swallowed(logger, exception_class):
    attempts = []

    class StoppingTqdm(tqdm):
        @classmethod
        def write(cls, s, file=None, end="\n", nolock=False):
            attempts.append(s)
            raise exception_class('stop')

    with raises(exception_class, match='stop'):
        with logging_redirect_tqdm(loggers=[logger], tqdm_class=StoppingTqdm):
            logger.info('test')
    assert attempts == ['test']
    assert logger.handlers == []
