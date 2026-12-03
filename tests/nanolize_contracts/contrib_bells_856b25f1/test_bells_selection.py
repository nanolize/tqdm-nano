"""`tqdm.contrib.bells` picks its `tqdm` and `trange` when it is imported."""
import sys
from io import StringIO

from pytest import fixture

NAMES = (
    "TQDM_SLACK_TOKEN", "TQDM_SLACK_CHANNEL",
    "TQDM_TELEGRAM_TOKEN", "TQDM_TELEGRAM_CHAT_ID",
    "TQDM_DISCORD_TOKEN", "TQDM_DISCORD_CHANNEL_ID")
SLACK = {"TQDM_SLACK_TOKEN": "xoxb-dummy", "TQDM_SLACK_CHANNEL": "C0DUMMY"}
TELEGRAM = {"TQDM_TELEGRAM_TOKEN": "1234:dummy", "TQDM_TELEGRAM_CHAT_ID": "42"}
DISCORD = {"TQDM_DISCORD_TOKEN": "dummy", "TQDM_DISCORD_CHANNEL_ID": "42"}


@fixture
def import_bells(monkeypatch):
    """Imports `tqdm.contrib.bells` anew with only the given variables set."""
    def inner(*settings):
        for name in NAMES:
            monkeypatch.delenv(name, raising=False)
        for setting in settings:
            for name, value in setting.items():
                monkeypatch.setenv(name, value)
        sys.modules.pop("tqdm.contrib.bells", None)
        import tqdm.contrib.bells
        return tqdm.contrib.bells

    yield inner
    sys.modules.pop("tqdm.contrib.bells", None)


def test_no_token_gives_auto(import_bells):
    from tqdm import auto
    bells = import_bells()
    assert bells.tqdm == auto.tqdm
    assert bells.trange == auto.trange


def test_slack_token_gives_slack_bar(import_bells):
    from tqdm import auto
    from tqdm.contrib import slack
    bells = import_bells(SLACK)
    assert bells.tqdm == slack.tqdm
    assert bells.tqdm == slack.tqdm_slack
    assert bells.trange == slack.trange
    assert bells.tqdm != auto.tqdm
    assert bells.trange != auto.trange


def test_telegram_token_gives_telegram_bar(import_bells):
    from tqdm import auto
    from tqdm.contrib import telegram
    bells = import_bells(TELEGRAM)
    assert bells.tqdm == telegram.tqdm
    assert bells.tqdm == telegram.tqdm_telegram
    assert bells.trange == telegram.trange
    assert bells.tqdm != auto.tqdm
    assert bells.trange != auto.trange


def test_discord_token_gives_discord_bar(import_bells):
    from tqdm import auto
    from tqdm.contrib import discord
    bells = import_bells(DISCORD)
    assert bells.tqdm == discord.tqdm
    assert bells.tqdm == discord.tqdm_discord
    assert bells.trange == discord.trange
    assert bells.tqdm != auto.tqdm
    assert bells.trange != auto.trange


def test_slack_wins_over_telegram_and_discord(import_bells):
    from tqdm.contrib import discord, slack, telegram
    bells = import_bells(DISCORD, TELEGRAM, SLACK)
    assert bells.tqdm == slack.tqdm
    assert bells.trange == slack.trange
    assert bells.tqdm != telegram.tqdm
    assert bells.tqdm != discord.tqdm


def test_slack_wins_over_telegram(import_bells):
    from tqdm.contrib import slack
    bells = import_bells(TELEGRAM, SLACK)
    assert bells.tqdm == slack.tqdm
    assert bells.trange == slack.trange


def test_slack_wins_over_discord(import_bells):
    from tqdm.contrib import slack
    bells = import_bells(DISCORD, SLACK)
    assert bells.tqdm == slack.tqdm
    assert bells.trange == slack.trange


def test_telegram_wins_over_discord(import_bells):
    from tqdm.contrib import discord, telegram
    bells = import_bells(DISCORD, TELEGRAM)
    assert bells.tqdm == telegram.tqdm
    assert bells.trange == telegram.trange
    assert bells.tqdm != discord.tqdm


def test_choice_is_made_at_import_and_again_at_the_next_import(import_bells, monkeypatch):
    from tqdm import auto
    from tqdm.contrib import discord, slack
    bells = import_bells()
    assert bells.tqdm == auto.tqdm
    # setting a token after the import changes nothing of what was imported
    for name, value in SLACK.items():
        monkeypatch.setenv(name, value)
    assert bells.tqdm == auto.tqdm
    assert bells.trange == auto.trange
    import tqdm.contrib.bells as same
    assert same.tqdm == auto.tqdm
    # a new import sees the variables as they are then
    again = import_bells(SLACK)
    assert again.tqdm == slack.tqdm
    assert again.trange == slack.trange
    # the module of the first import keeps its choice
    assert bells.tqdm == auto.tqdm
    # and so does the second one once the token is gone
    for name in SLACK:
        monkeypatch.delenv(name)
    assert again.tqdm == slack.tqdm
    third = import_bells(DISCORD)
    assert third.tqdm == discord.tqdm
    assert third.trange == discord.trange
    assert import_bells().tqdm == auto.tqdm


def test_auto_choice_tqdm_wraps_an_iterable(import_bells):
    from tqdm import auto
    bells = import_bells()
    with StringIO() as out:
        with bells.tqdm("abc", file=out, desc="bells") as bar:
            assert isinstance(bar, auto.tqdm)
            assert bar.total == 3
            assert list(bar) == ["a", "b", "c"]
            assert bar.n == 3
        shown = out.getvalue()
    assert "bells: " in shown
    assert "0/3" in shown
    assert "3/3" in shown


def test_auto_choice_trange(import_bells):
    from tqdm import auto
    bells = import_bells()
    with StringIO() as out:
        with bells.trange(1, 8, 3, file=out) as bar:
            assert isinstance(bar, auto.tqdm)
            assert bar.total == 3
            assert list(bar) == [1, 4, 7]
        assert "3/3" in out.getvalue()
        with bells.trange(0, file=out) as bar:
            assert bar.total == 0
            assert list(bar) == []


def test_slack_choice_makes_disabled_slack_bars(import_bells):
    from tqdm.contrib import slack
    bells = import_bells(SLACK)
    with bells.trange(3, disable=True) as bar:
        assert isinstance(bar, slack.tqdm_slack)
        assert list(bar) == [0, 1, 2]
    with bells.tqdm("ab", disable=True) as bar:
        assert isinstance(bar, slack.tqdm_slack)
        assert list(bar) == ["a", "b"]


def test_telegram_choice_makes_disabled_telegram_bars(import_bells):
    from tqdm.contrib import telegram
    bells = import_bells(TELEGRAM)
    with bells.trange(3, disable=True) as bar:
        assert isinstance(bar, telegram.tqdm_telegram)
        assert list(bar) == [0, 1, 2]
    with bells.tqdm("ab", disable=True) as bar:
        assert isinstance(bar, telegram.tqdm_telegram)
        assert list(bar) == ["a", "b"]


def test_discord_choice_makes_disabled_discord_bars(import_bells):
    from tqdm.contrib import discord
    bells = import_bells(DISCORD)
    with bells.trange(3, disable=True) as bar:
        assert isinstance(bar, discord.tqdm_discord)
        assert list(bar) == [0, 1, 2]
    with bells.tqdm("ab", disable=True) as bar:
        assert isinstance(bar, discord.tqdm_discord)
        assert list(bar) == ["a", "b"]
