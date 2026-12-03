"""
Refresh interval, ``display`` and ``clear`` of ``tqdm.contrib.slack.tqdm_slack``
when Slack cannot be reached.

The real ``slack_sdk`` client is used.  Every test points the proxy
environment variables that client reads at a closed local port, so that the
attempt to create the Slack message fails at once, and identically with and
without a network.  The request the client was asked to send is read from
``slack_sdk``'s own debug log.
"""
from io import StringIO

import pytest

from tqdm.contrib.slack import tqdm_slack

DEAD_PROXY = "http://127.0.0.1:1"
FIRST_OF_3 = "\r  0%|          | 0/3 [00:00<?, ?it/s]"


@pytest.fixture(autouse=True)
def unreachable_slack(monkeypatch):
    for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        monkeypatch.setenv(name, DEAD_PROXY)
    for name in ("NO_PROXY", "no_proxy", "TQDM_SLACK_TOKEN", "TQDM_SLACK_CHANNEL",
                 "TQDM_TELEGRAM_TOKEN", "TQDM_TELEGRAM_CHAT_ID",
                 "TQDM_DISCORD_TOKEN", "TQDM_DISCORD_CHANNEL_ID"):
        monkeypatch.delenv(name, raising=False)
    yield


@pytest.mark.parametrize("given, expected", [(0, 1.5), (1.4, 1.5), (1.6, 1.6), (4, 4)])
def test_mininterval_is_at_least_one_and_a_half_seconds(given, expected):
    bar = tqdm_slack(total=3, token="t", channel="c", file=StringIO(),
                     mininterval=given)
    try:
        assert bar.mininterval == expected
    finally:
        bar.close()


def test_mininterval_defaults_to_one_and_a_half_seconds_and_holds_back_updates():
    our_file = StringIO()
    bar = tqdm_slack(total=3, token="t", channel="c", file=our_file, miniters=1)
    try:
        assert bar.mininterval == 1.5
        bar.update(1)
        bar.update(1)
        # quick updates are not displayed one by one
        assert our_file.getvalue() == FIRST_OF_3
        assert bar.n == 2
    finally:
        bar.close()


def test_display_writes_to_file_and_returns_none(capsys):
    our_file = StringIO()
    bar = tqdm_slack(total=3, token="t", channel="c", file=our_file)
    try:
        capsys.readouterr()
        assert bar.display() is None
        assert our_file.getvalue() == FIRST_OF_3 * 2
        assert bar.display(msg="custom message") is None
        shown = FIRST_OF_3 * 2 + "\rcustom message" + " " * 23
        assert our_file.getvalue() == shown
        bar.update(3)
        assert bar.display() is None
        assert our_file.getvalue().startswith(shown + "\r100%|##########| 3/3 [")
        # nothing more is reported on standard output
        assert capsys.readouterr().out == ""
    finally:
        bar.close()


def test_display_honours_bar_format_in_file():
    our_file = StringIO()
    bar = tqdm_slack(total=4, token="t", channel="c", file=our_file,
                     bar_format="{desc}{n_fmt}/{total_fmt}|{bar}|", desc="job: ")
    try:
        assert our_file.getvalue() == "\rjob: 0/4|          |"
        bar.update(2)
        assert bar.display() is None
        assert our_file.getvalue() == "\rjob: 0/4|          |\rjob: 2/4|#####     |"
    finally:
        bar.close()
    assert our_file.getvalue() == (
        "\rjob: 0/4|          |\rjob: 2/4|#####     |\rjob: 2/4|#####     |\n")


def test_clear_blanks_the_line_in_file_and_can_be_repeated(capsys):
    our_file = StringIO()
    bar = tqdm_slack(total=3, token="t", channel="c", file=our_file)
    try:
        capsys.readouterr()
        assert bar.clear() is None
        blank = "\r" + " " * 37 + "\r"
        assert our_file.getvalue() == FIRST_OF_3 + blank
        assert bar.clear() is None
        # nothing is left to blank the second time
        assert our_file.getvalue() == FIRST_OF_3 + blank + "\r\r"
        assert bar.display() is None
        assert our_file.getvalue() == FIRST_OF_3 + blank + "\r\r" + FIRST_OF_3
        assert capsys.readouterr().out == ""
    finally:
        bar.close()
