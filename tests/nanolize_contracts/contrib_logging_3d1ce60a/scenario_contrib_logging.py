"""Inputs to `logging_redirect_tqdm` and `tqdm_logging_redirect`, one a function."""
import logging
import sys
from io import StringIO

from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm, tqdm_logging_redirect

BAR = '{desc}{n_fmt}/{total_fmt}'


def stream_name(stream):
    if stream == sys.stdout:
        return 'stdout'
    if stream == sys.stderr:
        return 'stderr'
    return 'other'


def recording_tqdm():
    """A `tqdm` subclass whose `write()` records [message, stream], and the list they go to"""
    written = []

    class RecordingTqdm(tqdm):
        @classmethod
        def write(cls, s, file=None, end="\n", nolock=False):
            written.append([s, stream_name(file)])

    return RecordingTqdm, written


def console(stream, fmt=None):
    handler = logging.StreamHandler(stream)
    if fmt is not None:
        handler.setFormatter(logging.Formatter(fmt))
    return handler


def scenario_no_console_handler_info_record():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('m')
    return written


def scenario_stdout_console_handler_info_record():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    logger.addHandler(console(sys.stdout))
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('m')
    return written


def scenario_stdout_console_handler_before_stderr_console_handler():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    logger.addHandler(console(sys.stdout, 'out:%(message)s'))
    logger.addHandler(console(sys.stderr, 'err:%(message)s'))
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        inside = len(logger.handlers)
        logger.info('m')
    return [inside, len(logger.handlers), written]


def scenario_console_handler_of_level_error_info_record():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    handler = console(sys.stderr)
    handler.setLevel(logging.ERROR)
    logger.addHandler(handler)
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('info')
        logger.error('error')
    return written


def scenario_logger_of_level_warning_info_and_warning_records():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test', logging.WARNING)
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('info')
        logger.warning('warning')
    return written


def scenario_formatter_with_name_and_level_fields():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    logger.addHandler(console(sys.stderr, '%(name)s:%(levelname)s:%(message)s'))
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.debug('d')
        logger.critical('%s and %d', 'c', 2)
    return written


def scenario_multiline_and_empty_messages():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('a\nb')
        logger.info('')
    return written


def scenario_console_handler_filter_rejecting_some_records():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    handler = console(sys.stderr)
    handler.addFilter(lambda record: record.levelno != logging.INFO)
    logger.addHandler(handler)
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.info('info')
        logger.warning('warning')
    return written


def scenario_loggers_given_as_tuple_of_two():
    tqdm_class, written = recording_tqdm()
    one = logging.Logger('one')
    two = logging.Logger('two')
    two.addHandler(console(sys.stdout, '2:%(message)s'))
    with logging_redirect_tqdm(loggers=(one, two), tqdm_class=tqdm_class):
        one.info('first')
        two.info('second')
    return [len(one.handlers), len(two.handlers), written]


def scenario_empty_loggers_list():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    with logging_redirect_tqdm(loggers=[], tqdm_class=tqdm_class):
        inside = len(logger.handlers)
    return [inside, written]


def scenario_same_logger_listed_twice():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    logger.addHandler(console(sys.stdout, 'f:%(message)s'))
    with logging_redirect_tqdm(loggers=[logger, logger], tqdm_class=tqdm_class):
        inside = len(logger.handlers)
        logger.info('m')
    return [inside, len(logger.handlers), written]


def scenario_nested_redirect_of_logger_with_formatted_console_handler():
    outer_class, outer_written = recording_tqdm()
    inner_class, inner_written = recording_tqdm()
    logger = logging.Logger('test')
    logger.addHandler(console(sys.stdout, 'f:%(message)s'))
    counts = []
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=outer_class):
        logger.info('outer')
        with logging_redirect_tqdm(loggers=[logger], tqdm_class=inner_class):
            counts.append(len(logger.handlers))
            logger.info('inner')
        counts.append(len(logger.handlers))
        logger.info('outer again')
    counts.append(len(logger.handlers))
    return [counts, outer_written, inner_written]


def scenario_handler_added_inside_the_context():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    stream = StringIO()
    with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
        logger.addHandler(logging.StreamHandler(stream))
        inside = len(logger.handlers)
        logger.info('inside')
    logger.info('after')
    return [inside, len(logger.handlers), stream.getvalue(), written]


def scenario_body_raises_value_error():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    logger.addHandler(console(sys.stderr))
    try:
        with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
            logger.info('inside')
            raise ValueError('boom')
    except ValueError as error:
        return [str(error), len(logger.handlers), written]


def scenario_child_of_redirected_registered_logger():
    tqdm_class, written = recording_tqdm()
    parent = logging.getLogger('nanolize_scenario_contrib_logging')
    child = parent.getChild('child')
    parent.propagate = False
    try:
        with logging_redirect_tqdm(loggers=[parent], tqdm_class=tqdm_class):
            child.error('from child')
    finally:
        parent.propagate = True
    return [len(parent.handlers), len(child.handlers), written]


def scenario_bar_on_stderr_and_info_record():
    logger = logging.Logger('test')
    with logging_redirect_tqdm(loggers=[logger]):
        with tqdm(total=2, file=sys.stderr, bar_format=BAR, desc='d: '):
            logger.info('hello')


def scenario_string_stream_handler_and_bar_on_the_same_stream():
    logger = logging.Logger('test')
    stream = StringIO()
    logger.addHandler(logging.StreamHandler(stream))
    tqdm_class, written = recording_tqdm()
    with tqdm(total=2, file=stream, bar_format=BAR):
        with logging_redirect_tqdm(loggers=[logger], tqdm_class=tqdm_class):
            logger.info('hello')
    return [stream.getvalue(), written]


def scenario_shortcut_iterable_and_description():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    stream = StringIO()
    with tqdm_logging_redirect(
            'abc', 'job: ', file=stream, bar_format=BAR, miniters=10,
            loggers=[logger], tqdm_class=tqdm_class) as pbar:
        items = list(pbar)
        logger.info('done')
    return [items, stream.getvalue(), len(logger.handlers), written]


def scenario_shortcut_total_and_stdout_console_handler():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    logger.addHandler(console(sys.stdout, 'f:%(message)s'))
    stream = StringIO()
    with tqdm_logging_redirect(
            total=2, file=stream, bar_format=BAR, loggers=[logger],
            tqdm_class=tqdm_class):
        logger.info('m')
    return [stream.getvalue(), len(logger.handlers), written]


def scenario_shortcut_disabled_bar():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    stream = StringIO()
    with tqdm_logging_redirect(
            total=2, file=stream, disable=True, loggers=[logger], tqdm_class=tqdm_class):
        logger.info('m')
    return [stream.getvalue(), len(logger.handlers), written]


def scenario_shortcut_default_bar_on_stderr_and_info_record():
    logger = logging.Logger('test')
    with tqdm_logging_redirect(total=2, bar_format=BAR, loggers=[logger]):
        logger.info('hello')


def scenario_shortcut_unknown_keyword():
    logger = logging.Logger('test')
    with tqdm_logging_redirect(total=1, file=StringIO(), bogus=1, loggers=[logger]):
        return 'entered'


def scenario_shortcut_body_raises_value_error():
    tqdm_class, written = recording_tqdm()
    logger = logging.Logger('test')
    stream = StringIO()
    try:
        with tqdm_logging_redirect(
                total=2, file=stream, bar_format=BAR, miniters=10, loggers=[logger],
                tqdm_class=tqdm_class):
            logger.info('inside')
            raise ValueError('boom')
    except ValueError as error:
        return [str(error), stream.getvalue(), len(logger.handlers), written]
