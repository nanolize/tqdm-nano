"""
Tests of `tests/tests_contrib_logging.py` that named the private handler class.

What they asserted with `isinstance(handler, _TqdmLoggingHandler)` is asserted
here by what such a handler does: a record it handles while a bar is shown is
written through `tqdm.write()`, i.e. the bar is cleared, the message gets a
line of its own and the bar is drawn again.
"""
import logging
import re
import sys
from io import StringIO

from pytest import fixture

from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm, tqdm_logging_redirect

LOGGER = logging.getLogger(__name__)

# a default bar of `total=1` before its first update, as `tqdm.write()` leaves it:
# blanked out, then the message line, then the bar again
CLEARED_THEN = r'\r +\r%s\n\r  0%%\|          \| 0/1 \['


def probe_record(text):
    return logging.LogRecord('probe', logging.INFO, 'probe.py', 1, text, None, None)


def writes_through_tqdm(handler, capsys):
    """Whether `handler` shows a record the way `tqdm.write()` does around a shown bar"""
    capsys.readouterr()
    with tqdm(total=3, file=sys.stderr, bar_format='{n_fmt}/{total_fmt}'):
        handler.handle(probe_record('probe'))
    captured = capsys.readouterr()
    return (captured.out, captured.err) == ('', '\r0/3\r   \rprobe\n\r0/3\r0/3\n')


@fixture
def logger():
    """Standalone (unregistered) logger"""
    return logging.Logger('test')


class TestRedirectLoggingToTqdm:
    def test_should_add_and_remove_tqdm_handler(self, logger, capsys):
        with logging_redirect_tqdm(loggers=[logger]):
            assert len(logger.handlers) == 1
            assert isinstance(logger.handlers[0], logging.Handler)
            assert writes_through_tqdm(logger.handlers[0], capsys)
        assert not logger.handlers

    def test_should_remove_and_restore_console_handlers(self, logger, capsys):
        stderr_console_handler = logging.StreamHandler(sys.stderr)
        stdout_console_handler = logging.StreamHandler(sys.stderr)
        logger.handlers = [stderr_console_handler, stdout_console_handler]
        with logging_redirect_tqdm(loggers=[logger]):
            assert len(logger.handlers) == 1
            assert logger.handlers[0] not in (stderr_console_handler, stdout_console_handler)
            assert isinstance(logger.handlers[0], logging.Handler)
            assert writes_through_tqdm(logger.handlers[0], capsys)
        assert logger.handlers == [stderr_console_handler, stdout_console_handler]

    def test_should_not_remove_stream_handlers_not_for_stdout_or_stderr(self, logger, capsys):
        stream_handler = logging.StreamHandler(StringIO())
        logger.addHandler(stream_handler)
        with logging_redirect_tqdm(loggers=[logger]):
            assert len(logger.handlers) == 2
            assert logger.handlers[0] == stream_handler
            assert logger.handlers[1] != stream_handler
            assert isinstance(logger.handlers[1], logging.Handler)
            assert writes_through_tqdm(logger.handlers[1], capsys)
        assert logger.handlers == [stream_handler]


class TestTqdmWithLoggingRedirect:
    def test_should_add_and_remove_handler_from_root_logger_by_default(self, capsys):
        original_handlers = list(logging.root.handlers)
        with tqdm_logging_redirect(total=1) as pbar:
            assert logging.root.handlers[-1] not in original_handlers
            assert isinstance(logging.root.handlers[-1], logging.Handler)
            LOGGER.info('test')
            capsys.readouterr()
            logging.root.handlers[-1].handle(probe_record('probe'))
            captured = capsys.readouterr()
            assert captured.out == ''
            assert re.match(CLEARED_THEN % 'probe', captured.err)
            pbar.update(1)
        assert logging.root.handlers == original_handlers

    def test_should_add_and_remove_handler_from_custom_logger(self, logger, capsys):
        with tqdm_logging_redirect(total=1, loggers=[logger]) as pbar:
            assert len(logger.handlers) == 1
            assert isinstance(logger.handlers[0], logging.Handler)
            capsys.readouterr()
            logger.info('test')
            captured = capsys.readouterr()
            assert captured.out == ''
            assert re.match(CLEARED_THEN % 'test', captured.err)
            pbar.update(1)
        assert not logger.handlers
