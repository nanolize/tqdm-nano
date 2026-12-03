"""
``tsrange``, the ``tqdm`` and ``trange`` names of ``tqdm.contrib.slack``, and
``tqdm.contrib.bells`` with the Slack environment variables, when Slack cannot
be reached.

The real ``slack_sdk`` client is used.  Every test points the proxy
environment variables that client reads at a closed local port, so that the
attempt to create the Slack message fails at once, and identically with and
without a network.  The request the client was asked to send is read from
``slack_sdk``'s own debug log.
"""
import logging
import runpy
from io import StringIO

import pytest

import tqdm.auto
import tqdm.contrib.slack as slack
from tqdm.contrib.slack import tqdm_slack, tsrange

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


@pytest.mark.parametrize("args, expected", [
    ((3,), [0, 1, 2]),
    ((1, 4), [1, 2, 3]),
    ((10, 0, -3), [10, 7, 4, 1]),
])
def test_tsrange_wraps_a_range(args, expected):
    our_file = StringIO()
    bar = tsrange(*args, token="t", channel="c", file=our_file)
    try:
        assert isinstance(bar, tqdm_slack)
        assert bar.total == len(expected)
        assert our_file.getvalue() == (
            "\r  0%|          | 0/" + str(len(expected)) + " [00:00<?, ?it/s]")
        assert list(bar) == expected
    finally:
        bar.close()
    assert our_file.getvalue().endswith("it/s]\n")


def test_tsrange_passes_keywords_to_the_bar():
    our_file = StringIO()
    bar = tsrange(3, token="t", channel="c", file=our_file, desc="steps",
                  mininterval=7)
    try:
        assert bar.mininterval == 7
        assert our_file.getvalue() == "\rsteps:   0%|          | 0/3 [00:00<?, ?it/s]"
    finally:
        bar.close()


def test_tqdm_and_trange_are_the_slack_bar_and_range():
    assert issubclass(tqdm_slack, tqdm.auto.tqdm)
    assert issubclass(slack.tqdm, tqdm_slack)
    assert slack.tqdm.__name__ == "tqdm_slack"
    our_file = StringIO()
    bar = slack.tqdm("ab", token="t", channel="c", file=our_file)
    try:
        assert isinstance(bar, tqdm_slack)
        assert bar.mininterval == 1.5
        assert list(bar) == ["a", "b"]
    finally:
        bar.close()
    bar = slack.trange(2, 5, token="t", channel="c", file=our_file)
    try:
        assert isinstance(bar, tqdm_slack)
        assert bar.total == 3
        assert list(bar) == [2, 3, 4]
    finally:
        bar.close()


def run_bells():
    # `tqdm.contrib.bells` chooses its bar from the environment while it is
    # loaded, so it is executed anew for the environment of each test.
    return runpy.run_module("tqdm.contrib.bells")


def test_bells_gives_the_slack_bar_when_token_and_channel_are_set(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("TQDM_SLACK_TOKEN", "xoxb-not-a-token")
    monkeypatch.setenv("TQDM_SLACK_CHANNEL", "C0123456789")
    bells = run_bells()
    assert issubclass(bells["tqdm"], tqdm_slack)
    assert bells["tqdm"].__name__ == "tqdm_slack"
    our_file = StringIO()
    bar = bells["trange"](3, token="t", channel="C0123456789", file=our_file)
    try:
        assert isinstance(bar, tqdm_slack)
        assert bar.mininterval == 1.5
        assert our_file.getvalue() == FIRST_OF_3
        assert list(bar) == [0, 1, 2]
    finally:
        bar.close()
    sent = slack_requests(caplog)
    assert len(sent) == 1
    assert "chat.postMessage" in sent[0]
    assert "'channel': 'C0123456789'" in sent[0]


@pytest.mark.parametrize("name", ["TQDM_SLACK_TOKEN", "TQDM_SLACK_CHANNEL"])
def test_bells_needs_both_slack_variables(monkeypatch, caplog, capsys, name):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv(name, "C0123456789")
    bells = run_bells()
    assert not issubclass(bells["tqdm"], tqdm_slack)
    assert issubclass(bells["tqdm"], tqdm.auto.tqdm)
    our_file = StringIO()
    bar = bells["trange"](3, file=our_file)
    try:
        assert not isinstance(bar, tqdm_slack)
        assert list(bar) == [0, 1, 2]
    finally:
        bar.close()
    assert slack_requests(caplog) == []
    assert capsys.readouterr().out == ""


def test_slack_bar_is_unchanged_after_bells_ran_without_slack_variables(caplog):
    caplog.set_level(logging.DEBUG)
    run_bells()
    bar = tsrange(3, token="t", channel="C0123456789", file=StringIO())
    try:
        assert isinstance(bar, tqdm_slack)
        assert list(bar) == [0, 1, 2]
    finally:
        bar.close()
    assert len(slack_requests(caplog)) == 1
