"""
Console logging redirected to `tqdm.write()` of a given tqdm class.

The original tests gave the logging handler a tqdm class whose `write()` only
recorded, or only raised. Here the given class passes the message on to
`tqdm.write()` itself, so each test also shows what `tqdm.write()` does with it:
it writes the message and the line end to the file it is given, and lets an
error of that file through to its caller.
"""
import logging

from pytest import mark, raises

from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm


def recording_tqdm():
    """A tqdm class recording each message that `tqdm.write()` has written"""
    messages = []

    class CustomTqdm(tqdm):
        @classmethod
        def write(cls, s, **kwargs):  # pylint: disable=arguments-differ
            super().write(s, **kwargs)
            messages.append(s)

    return CustomTqdm, messages


class FailingFile:
    """Output file which notes what it is asked to write and then fails"""
    def __init__(self, exception_class):
        self.exception_class = exception_class
        self.attempts = []

    def write(self, s):
        self.attempts.append(s)
        raise self.exception_class('fail fast')

    def flush(self):
        pass


def error_raising_tqdm(exception_class):
    """A tqdm class whose `write()` fails in the file `tqdm.write()` writes to"""
    file = FailingFile(exception_class)

    class ErrorRaisingTqdm(tqdm):
        @classmethod
        def write(cls, s, **kwargs):  # pylint: disable=arguments-differ
            super().write(s, file=file)

    return ErrorRaisingTqdm, file


def test_should_call_tqdm_write(capsys):
    logger = logging.Logger('test')
    tqdm_class, messages = recording_tqdm()
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('test')
    assert messages == ['test']
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ('', 'test\n')


def test_should_call_handle_error_if_exception_was_thrown(capsys):
    logger = logging.Logger('test')
    tqdm_class, file = error_raising_tqdm(RuntimeError)
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('test')  # the handler handles the error: nothing is raised here
    assert file.attempts == ['test']
    captured = capsys.readouterr()
    assert captured.out == ''
    assert '--- Logging error ---' in captured.err
    assert 'RuntimeError: fail fast' in captured.err


@mark.parametrize('exception_class', [KeyboardInterrupt, SystemExit])
def test_should_not_swallow_certain_exceptions(exception_class, capsys):
    logger = logging.Logger('test')
    tqdm_class, file = error_raising_tqdm(exception_class)
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        with raises(exception_class, match='^fail fast$'):
            logger.info('test')
    assert file.attempts == ['test']
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ('', '')
