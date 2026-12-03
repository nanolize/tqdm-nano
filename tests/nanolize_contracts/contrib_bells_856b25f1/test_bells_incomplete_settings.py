"""`tqdm.contrib.bells`: a service is chosen only with both of its variables."""
import sys

from pytest import fixture, mark

NAMES = (
    "TQDM_SLACK_TOKEN", "TQDM_SLACK_CHANNEL",
    "TQDM_TELEGRAM_TOKEN", "TQDM_TELEGRAM_CHAT_ID",
    "TQDM_DISCORD_TOKEN", "TQDM_DISCORD_CHANNEL_ID")
TELEGRAM = {"TQDM_TELEGRAM_TOKEN": "1234:dummy", "TQDM_TELEGRAM_CHAT_ID": "42"}
DISCORD = {"TQDM_DISCORD_TOKEN": "dummy", "TQDM_DISCORD_CHANNEL_ID": "42"}


@fixture
def import_bells(monkeypatch):
    """Imports `tqdm.contrib.bells` anew with only the given variables set."""
    def inner(**settings):
        for name in NAMES:
            monkeypatch.delenv(name, raising=False)
        for name, value in settings.items():
            monkeypatch.setenv(name, value)
        sys.modules.pop("tqdm.contrib.bells", None)
        import tqdm.contrib.bells
        return tqdm.contrib.bells

    yield inner
    sys.modules.pop("tqdm.contrib.bells", None)


@mark.parametrize("name", NAMES)
def test_one_variable_alone_gives_auto(import_bells, name):
    from tqdm import auto
    bells = import_bells(**{name: "dummy"})
    assert bells.tqdm == auto.tqdm
    assert bells.trange == auto.trange


@mark.parametrize("token, other", [
    ("TQDM_SLACK_TOKEN", "TQDM_SLACK_CHANNEL"),
    ("TQDM_TELEGRAM_TOKEN", "TQDM_TELEGRAM_CHAT_ID"),
    ("TQDM_DISCORD_TOKEN", "TQDM_DISCORD_CHANNEL_ID")])
def test_empty_value_counts_as_not_set(import_bells, token, other):
    from tqdm import auto
    bells = import_bells(**{token: "", other: "42"})
    assert bells.tqdm == auto.tqdm
    assert bells.trange == auto.trange
    bells = import_bells(**{token: "dummy", other: ""})
    assert bells.tqdm == auto.tqdm
    assert bells.trange == auto.trange


def test_all_three_tokens_alone_give_auto(import_bells):
    from tqdm import auto
    bells = import_bells(
        TQDM_SLACK_TOKEN="a", TQDM_TELEGRAM_TOKEN="b", TQDM_DISCORD_TOKEN="c")
    assert bells.tqdm == auto.tqdm
    assert bells.trange == auto.trange


def test_slack_token_without_channel_falls_through_to_telegram(import_bells):
    from tqdm.contrib import slack, telegram
    bells = import_bells(TQDM_SLACK_TOKEN="xoxb-dummy", **TELEGRAM)
    assert bells.tqdm == telegram.tqdm
    assert bells.trange == telegram.trange
    assert bells.tqdm != slack.tqdm


def test_slack_and_telegram_tokens_alone_fall_through_to_discord(import_bells):
    from tqdm.contrib import discord, slack, telegram
    bells = import_bells(
        TQDM_SLACK_TOKEN="xoxb-dummy", TQDM_TELEGRAM_TOKEN="1234:dummy", **DISCORD)
    assert bells.tqdm == discord.tqdm
    assert bells.trange == discord.trange
    assert bells.tqdm != slack.tqdm
    assert bells.tqdm != telegram.tqdm


def test_channels_without_tokens_fall_through_to_discord(import_bells):
    from tqdm.contrib import discord
    bells = import_bells(
        TQDM_SLACK_CHANNEL="C0DUMMY", TQDM_TELEGRAM_CHAT_ID="42", **DISCORD)
    assert bells.tqdm == discord.tqdm
    assert bells.trange == discord.trange
