"""Offline inputs for `tqdm.contrib.discord`: bars made with `disable=True`."""
from tqdm.contrib.discord import tdrange, tqdm, tqdm_discord, trange


def scenario_tdrange_three_disabled_listed():
    return list(tdrange(3, disable=True))


def scenario_tdrange_zero_disabled_listed():
    return list(tdrange(0, disable=True))


def scenario_tdrange_start_stop_step_disabled_listed():
    return list(tdrange(10, 0, -3, disable=True))


def scenario_tdrange_disabled_length():
    return len(tdrange(2, 11, 4, disable=True))


def scenario_tdrange_no_arguments_disabled():
    return list(tdrange(disable=True))


def scenario_tdrange_four_arguments_disabled():
    return list(tdrange(1, 2, 3, 4, disable=True))


def scenario_tdrange_string_argument_disabled():
    return list(tdrange("3", disable=True))


def scenario_tdrange_zero_step_disabled():
    return list(tdrange(0, 3, 0, disable=True))


def scenario_trange_alias_two_disabled_listed():
    return list(trange(2, disable=True))


def scenario_tqdm_alias_disabled_string_iterable():
    return list(tqdm("ab", disable=True))


def scenario_disabled_bar_with_token_and_channel_id_listed():
    bar = tqdm_discord([1, 2], token="not-a-token", channel_id=42, disable=True)
    return list(bar)


def scenario_disabled_bar_close_called_twice():
    bar = tqdm_discord(range(2), disable=True)
    return [bar.close(), bar.close()]


def scenario_disabled_bar_clear_called_twice_then_close():
    bar = tqdm_discord(range(2), disable=True)
    return [bar.clear(), bar.clear(), bar.close()]


def scenario_disabled_bar_iterated_after_close():
    bar = tqdm_discord(range(3), disable=True)
    first = list(bar)
    bar.close()
    return [first, list(bar), bar.clear()]


def scenario_disabled_manual_bar_updated_in_with_block():
    with tqdm_discord(total=4, disable=True) as bar:
        results = [bar.update(1), bar.update(2), bar.clear()]
    results.append(bar.close())
    return [results, len(bar)]


def scenario_disabled_bar_truthy_disable_one():
    bar = tqdm_discord(range(2), disable=1)
    return [list(bar), bar.close()]


def scenario_disabled_bar_empty_list():
    bar = tqdm_discord([], disable=True)
    return [len(bar), list(bar), bar.close()]
