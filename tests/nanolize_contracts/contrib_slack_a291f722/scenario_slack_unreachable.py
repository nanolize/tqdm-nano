"""
Inputs for ``tqdm.contrib.slack`` when Slack cannot be reached.

The real ``slack_sdk`` client is used with its proxy environment variables
pointed at a closed local port, so the creation of the Slack message fails at
once.  What the failure prints is worded by the operating system, so only the
number of printed lines is returned.
"""
import contextlib
import logging
import os
from io import StringIO

from tqdm.contrib.slack import SlackIO, tqdm_slack, tsrange

PROXY_NAMES = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy")
UNSET_NAMES = ("NO_PROXY", "no_proxy")
BAR_FORMAT = "{desc}{percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}"


@contextlib.contextmanager
def unreachable_slack():
    before = {name: os.environ.get(name) for name in PROXY_NAMES + UNSET_NAMES}
    for name in PROXY_NAMES:
        os.environ[name] = "http://127.0.0.1:1"
    for name in UNSET_NAMES:
        os.environ.pop(name, None)
    logging.disable(logging.CRITICAL)
    out, err = StringIO(), StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            yield out
    finally:
        logging.disable(logging.NOTSET)
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def lines(out):
    return len(out.getvalue().splitlines())


def scenario_slackio_write_text_empty_and_repeated():
    with unreachable_slack() as out:
        sio = SlackIO("xoxb-not-a-token", "C0123456789")
        results = [sio.write("\r 1/3 "), sio.write("\r 1/3 "), sio.write(""),
                   sio.write("..."), sio.write("SlackIO")]
    return {"results": results, "stdout_lines": lines(out)}


def scenario_slackio_token_and_channel_none():
    with unreachable_slack() as out:
        sio = SlackIO(None, None)
        result = sio.write("text")
    return {"result": result, "stdout_lines": lines(out)}


def scenario_bar_format_iterated_to_the_end():
    our_file = StringIO()
    with unreachable_slack() as out:
        bar = tqdm_slack(range(4), token="t", channel="c", file=our_file,
                         bar_format=BAR_FORMAT, desc="work: ")
        try:
            items = list(bar)
        finally:
            bar.close()
    return {"items": items, "file": our_file.getvalue(),
            "mininterval": bar.mininterval, "stdout_lines": lines(out)}


def scenario_display_clear_display_then_close_twice():
    our_file = StringIO()
    with unreachable_slack() as out:
        bar = tqdm_slack(total=5, token="t", channel="c", file=our_file,
                         bar_format=BAR_FORMAT)
        try:
            bar.update(2)
            results = [bar.display(), bar.clear(), bar.clear(),
                       bar.display(msg="half way"), bar.display()]
        finally:
            bar.close()
            bar.close()
    return {"results": results, "file": our_file.getvalue(),
            "stdout_lines": lines(out)}


def scenario_bar_without_total_display_and_clear():
    our_file = StringIO()
    with unreachable_slack() as out:
        bar = tqdm_slack(token="t", channel="c", file=our_file,
                         bar_format="{n_fmt}{unit}", unit="files")
        try:
            bar.update(7)
            results = [bar.display(), bar.clear()]
        finally:
            bar.close()
    return {"results": results, "file": our_file.getvalue(),
            "stdout_lines": lines(out)}


def scenario_disabled_bar_iterated_and_cleared():
    our_file = StringIO()
    with unreachable_slack() as out:
        bar = tqdm_slack(range(3), token="t", channel="c", file=our_file,
                         disable=True, mininterval=0)
        try:
            items = list(bar)
            cleared = bar.clear()
        finally:
            bar.close()
    return {"items": items, "cleared": cleared, "file": our_file.getvalue(),
            "stdout_lines": lines(out)}


def scenario_tsrange_start_stop_step_with_mininterval_three():
    our_file = StringIO()
    with unreachable_slack() as out:
        bar = tsrange(2, 11, 4, token="t", channel="c", file=our_file,
                      bar_format=BAR_FORMAT, mininterval=3)
        try:
            items = list(bar)
        finally:
            bar.close()
    return {"items": items, "total": bar.total, "mininterval": bar.mininterval,
            "file": our_file.getvalue(), "stdout_lines": lines(out)}


def scenario_tsrange_without_arguments():
    with unreachable_slack() as out:
        tsrange(token="t", channel="c", file=StringIO())
    return lines(out)
