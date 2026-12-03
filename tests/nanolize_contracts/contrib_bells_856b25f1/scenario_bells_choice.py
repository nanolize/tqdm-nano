"""Which bar `tqdm.contrib.bells` holds after an import under given variables."""
import os
import sys

NAMES = (
    "TQDM_SLACK_TOKEN", "TQDM_SLACK_CHANNEL",
    "TQDM_TELEGRAM_TOKEN", "TQDM_TELEGRAM_CHAT_ID",
    "TQDM_DISCORD_TOKEN", "TQDM_DISCORD_CHANNEL_ID")


def chosen(**settings):
    """Names the bars that a fresh import of the module holds."""
    from tqdm import auto
    from tqdm.contrib import discord, slack, telegram
    saved = {name: os.environ.pop(name, None) for name in NAMES}
    try:
        os.environ.update(settings)
        sys.modules.pop("tqdm.contrib.bells", None)
        import tqdm.contrib.bells as bells
        kinds = (("slack", slack), ("telegram", telegram), ("discord", discord), ("auto", auto))
        return {
            "tqdm": [kind for kind, mod in kinds if bells.tqdm == mod.tqdm],
            "trange": [kind for kind, mod in kinds if bells.trange == mod.trange]}
    finally:
        sys.modules.pop("tqdm.contrib.bells", None)
        for name in NAMES:
            os.environ.pop(name, None)
        os.environ.update({name: value for name, value in saved.items() if value is not None})


def scenario_no_variable_set():
    return chosen()


def scenario_slack_token_and_channel():
    return chosen(TQDM_SLACK_TOKEN="xoxb-dummy", TQDM_SLACK_CHANNEL="C0DUMMY")


def scenario_slack_token_only():
    return chosen(TQDM_SLACK_TOKEN="xoxb-dummy")


def scenario_slack_channel_only():
    return chosen(TQDM_SLACK_CHANNEL="C0DUMMY")


def scenario_slack_token_of_spaces_and_channel():
    return chosen(TQDM_SLACK_TOKEN="  ", TQDM_SLACK_CHANNEL="C0DUMMY")


def scenario_slack_token_zero_and_channel_zero():
    return chosen(TQDM_SLACK_TOKEN="0", TQDM_SLACK_CHANNEL="0")


def scenario_telegram_token_and_chat_id():
    return chosen(TQDM_TELEGRAM_TOKEN="1234:dummy", TQDM_TELEGRAM_CHAT_ID="42")


def scenario_telegram_token_only():
    return chosen(TQDM_TELEGRAM_TOKEN="1234:dummy")


def scenario_telegram_token_and_slack_channel():
    return chosen(TQDM_TELEGRAM_TOKEN="1234:dummy", TQDM_SLACK_CHANNEL="C0DUMMY")


def scenario_discord_token_and_channel_id():
    return chosen(TQDM_DISCORD_TOKEN="dummy", TQDM_DISCORD_CHANNEL_ID="42")


def scenario_discord_token_only():
    return chosen(TQDM_DISCORD_TOKEN="dummy")


def scenario_discord_token_and_channel_without_id_suffix():
    return chosen(TQDM_DISCORD_TOKEN="dummy", TQDM_DISCORD_CHANNEL="42")


def scenario_all_six_variables():
    return chosen(
        TQDM_SLACK_TOKEN="xoxb-dummy", TQDM_SLACK_CHANNEL="C0DUMMY",
        TQDM_TELEGRAM_TOKEN="1234:dummy", TQDM_TELEGRAM_CHAT_ID="42",
        TQDM_DISCORD_TOKEN="dummy", TQDM_DISCORD_CHANNEL_ID="42")


def scenario_telegram_and_discord_complete_slack_token_empty():
    return chosen(
        TQDM_SLACK_TOKEN="", TQDM_SLACK_CHANNEL="C0DUMMY",
        TQDM_TELEGRAM_TOKEN="1234:dummy", TQDM_TELEGRAM_CHAT_ID="42",
        TQDM_DISCORD_TOKEN="dummy", TQDM_DISCORD_CHANNEL_ID="42")


def scenario_discord_complete_other_tokens_without_partner():
    return chosen(
        TQDM_SLACK_TOKEN="xoxb-dummy", TQDM_TELEGRAM_TOKEN="1234:dummy",
        TQDM_DISCORD_TOKEN="dummy", TQDM_DISCORD_CHANNEL_ID="42")


def scenario_slack_bar_disabled_iterates():
    from tqdm.contrib import slack
    saved = {name: os.environ.pop(name, None) for name in NAMES}
    try:
        os.environ.update({"TQDM_SLACK_TOKEN": "xoxb-dummy", "TQDM_SLACK_CHANNEL": "C0DUMMY"})
        sys.modules.pop("tqdm.contrib.bells", None)
        import tqdm.contrib.bells as bells
        with bells.trange(4, disable=True) as bar:
            return [isinstance(bar, slack.tqdm_slack), list(bar)]
    finally:
        sys.modules.pop("tqdm.contrib.bells", None)
        for name in NAMES:
            os.environ.pop(name, None)
        os.environ.update({name: value for name, value in saved.items() if value is not None})


def scenario_auto_bar_disabled_iterates():
    from tqdm import auto
    saved = {name: os.environ.pop(name, None) for name in NAMES}
    try:
        sys.modules.pop("tqdm.contrib.bells", None)
        import tqdm.contrib.bells as bells
        with bells.tqdm("xyz", disable=True) as bar:
            return [isinstance(bar, auto.tqdm), list(bar)]
    finally:
        sys.modules.pop("tqdm.contrib.bells", None)
        os.environ.update({name: value for name, value in saved.items() if value is not None})
