"""
`tqdm.contrib.discord` without a Discord server: bars created with
`disable=True` never talk to the HTTP API, so everything here runs offline.
"""
import pytest

from tqdm.auto import tqdm as tqdm_auto
from tqdm.contrib.discord import DiscordIO, tdrange, tqdm, tqdm_discord, trange
from tqdm.contrib.utils_worker import MonoWorker


def test_disabled_bar_yields_items_and_prints_nothing(capsys):
    bar = tqdm_discord(range(3), disable=True)
    assert isinstance(bar, tqdm_auto)
    assert len(bar) == 3
    assert list(bar) == [0, 1, 2]
    assert bar.close() is None
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


def test_disabled_bar_accepts_token_and_channel_id(capsys):
    bar = tqdm_discord("abc", token="not-a-token", channel_id=1234, disable=True)
    assert list(bar) == ["a", "b", "c"]
    assert bar.close() is None
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


def test_disabled_bar_truthy_disable_value():
    bar = tqdm_discord([7, 8], token="t", channel_id="5", disable=1)
    assert list(bar) == [7, 8]
    assert bar.close() is None


def test_disabled_bar_empty_iterable():
    bar = tqdm_discord([], disable=True)
    assert len(bar) == 0
    assert list(bar) == []
    assert bar.close() is None


def test_disabled_bar_clear_returns_none_and_prints_nothing(capsys):
    bar = tqdm_discord(range(2), disable=True)
    assert bar.clear() is None
    assert bar.clear(nolock=True) is None
    assert bar.close() is None
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


def test_disabled_bar_close_clear_and_iteration_repeat(capsys):
    bar = tqdm_discord(range(3), token="t", channel_id=1, disable=True)
    assert list(bar) == [0, 1, 2]
    assert bar.close() is None
    assert bar.close() is None
    assert bar.clear() is None
    # a closed disabled bar still wraps its iterable
    assert list(bar) == [0, 1, 2]
    assert len(bar) == 3
    assert bar.close() is None
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


def test_disabled_manual_bar_as_context_manager(capsys):
    with tqdm_discord(total=3, disable=True) as bar:
        assert isinstance(bar, tqdm_discord)
        assert len(bar) == 3
        assert bar.update(1) is None
        assert bar.clear() is None
    # `__exit__` closed it already; closing again is harmless
    assert bar.close() is None
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


def test_tdrange_disabled_wraps_range():
    bar = tdrange(3, disable=True)
    assert isinstance(bar, tqdm_discord)
    assert isinstance(bar, tqdm_auto)
    assert len(bar) == 3
    assert list(bar) == [0, 1, 2]
    assert bar.close() is None


@pytest.mark.parametrize("args, expected", [
    ((0,), []),
    ((1,), [0]),
    ((1, 4), [1, 2, 3]),
    ((0, 6, 2), [0, 2, 4]),
    ((3, 0, -1), [3, 2, 1]),
    ((2, 2), []),
])
def test_tdrange_disabled_range_arguments(args, expected):
    bar = tdrange(*args, token="t", channel_id=9, disable=True)
    assert len(bar) == len(expected)
    assert list(bar) == expected
    assert bar.close() is None


@pytest.mark.parametrize("args", [(), (1, 2, 3, 4), ("a",), (1.5,)])
def test_tdrange_rejects_what_range_rejects(args):
    with pytest.raises(TypeError):
        tdrange(*args, disable=True)


def test_tdrange_rejects_zero_step():
    with pytest.raises(ValueError):
        tdrange(0, 3, 0, disable=True)


def test_module_aliases_build_discord_bars():
    bar = tqdm(range(2), disable=True)
    assert isinstance(bar, tqdm_discord)
    assert list(bar) == [0, 1]
    assert bar.close() is None

    bar = trange(1, 3, disable=True)
    assert isinstance(bar, tqdm_discord)
    assert list(bar) == [1, 2]
    assert bar.close() is None


def test_class_hierarchy_of_bar_and_io():
    assert issubclass(tqdm_discord, tqdm_auto)
    assert issubclass(DiscordIO, MonoWorker)
    bar = tdrange(1, disable=True)
    assert isinstance(bar, tqdm_auto)
    assert list(bar) == [0]
    assert bar.close() is None
