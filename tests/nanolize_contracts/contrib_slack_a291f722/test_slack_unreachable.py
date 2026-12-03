"""
``tqdm.contrib.slack.SlackIO`` and the bar when Slack cannot be reached.

The real ``slack_sdk`` client is used.  Every test points the proxy
environment variables that client reads at a closed local port, so that the
attempt to create the Slack message fails at once, and identically with and
without a network.  The request the client was asked to send is read from
``slack_sdk``'s own debug log.
"""
import logging
from io import StringIO

import pytest

import tqdm.auto
from tqdm.contrib.slack import SlackIO, tqdm_slack, tsrange
from tqdm.contrib.utils_worker import MonoWorker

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


def slack_requests(caplog):
    """Messages of the requests `slack_sdk` was asked to send."""
    return [rec.getMessage() for rec in caplog.records
            if rec.name.startswith("slack_sdk") and "Sending a request" in rec.getMessage()]


def test_slackio_reports_unreachable_slack_on_stdout_and_asks_for_one_message(
        capsys, caplog):
    caplog.set_level(logging.DEBUG)
    sio = SlackIO("xoxb-not-a-token", "C0123456789")
    assert isinstance(sio, SlackIO)
    assert isinstance(sio, MonoWorker)
    out = capsys.readouterr().out
    # the reason of the failure is written as one line to standard output
    assert out.endswith("\n")
    assert out.strip()
    assert len(out.strip().splitlines()) == 1
    sent = slack_requests(caplog)
    assert len(sent) == 1
    assert "chat.postMessage" in sent[0]
    assert "'channel': 'C0123456789'" in sent[0]
    assert "'text': 'SlackIO'" in sent[0]
    # the token is handed to the client and is no part of the message
    assert "xoxb-not-a-token" not in sent[0]


def test_slackio_write_without_created_message_sends_nothing(capsys, caplog):
    caplog.set_level(logging.DEBUG)
    sio = SlackIO("xoxb-not-a-token", "C0123456789")
    capsys.readouterr()
    assert len(slack_requests(caplog)) == 1
    assert sio.write("  3/10 \r") is None
    assert sio.write("  3/10 \r") is None  # same text again
    assert sio.write("") is None  # empty text
    assert sio.write("SlackIO") is None  # the text of the first message
    # no update of a message that was never created, and no further report
    assert len(slack_requests(caplog)) == 1
    assert capsys.readouterr().out == ""


def test_bar_still_prints_to_file_when_slack_is_unreachable(capsys, caplog):
    caplog.set_level(logging.DEBUG)
    our_file = StringIO()
    bar = tqdm_slack(range(3), token="xoxb-not-a-token", channel="C0123456789",
                     file=our_file)
    try:
        assert isinstance(bar, tqdm.auto.tqdm)
        assert our_file.getvalue() == FIRST_OF_3
        assert list(bar) == [0, 1, 2]
    finally:
        bar.close()
    out = our_file.getvalue()
    assert out.startswith(FIRST_OF_3 + "\r100%|##########| 3/3 [")
    assert out.endswith("it/s]\n")
    # the one failed creation is reported once; later refreshes are silent
    assert len(capsys.readouterr().out.strip().splitlines()) == 1
    sent = slack_requests(caplog)
    assert len(sent) == 1
    assert "chat.postMessage" in sent[0]
    assert "'channel': 'C0123456789'" in sent[0]
    assert "'text': 'SlackIO'" in sent[0]


def test_token_and_channel_are_optional(capsys, caplog):
    caplog.set_level(logging.DEBUG)
    our_file = StringIO()
    bar = tqdm_slack(total=3, file=our_file)
    try:
        assert bar.total == 3
        assert our_file.getvalue() == FIRST_OF_3
    finally:
        bar.close()
    assert len(capsys.readouterr().out.strip().splitlines()) == 1
    sent = slack_requests(caplog)
    assert len(sent) == 1
    assert "chat.postMessage" in sent[0]
    assert "'text': 'SlackIO'" in sent[0]
    assert "'channel'" not in sent[0]


def test_disabled_bar_never_contacts_slack(capsys, caplog):
    caplog.set_level(logging.DEBUG)
    our_file = StringIO()
    bar = tqdm_slack(range(3), token="xoxb-not-a-token", channel="C0123456789",
                     file=our_file, disable=True)
    try:
        assert list(bar) == [0, 1, 2]
        assert bar.clear() is None
    finally:
        bar.close()
    assert our_file.getvalue() == ""
    assert slack_requests(caplog) == []
    assert capsys.readouterr().out == ""


def test_tsrange_of_nothing(capsys):
    our_file = StringIO()
    bar = tsrange(0, token="t", channel="c", file=our_file)
    try:
        assert isinstance(bar, tqdm_slack)
        assert bar.total == 0
        assert our_file.getvalue() == "\r0it [00:00, ?it/s]"
        assert list(bar) == []
    finally:
        bar.close()
    assert our_file.getvalue() == "\r0it [00:00, ?it/s]" * 2 + "\n"
