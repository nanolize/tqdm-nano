"""`tqdm.contrib.bells` registers its bar with pandas when it is imported."""
import sys

from pytest import fixture, importorskip

NAMES = (
    "TQDM_SLACK_TOKEN", "TQDM_SLACK_CHANNEL",
    "TQDM_TELEGRAM_TOKEN", "TQDM_TELEGRAM_CHAT_ID",
    "TQDM_DISCORD_TOKEN", "TQDM_DISCORD_CHANNEL_ID")


@fixture
def bells(monkeypatch):
    """`tqdm.contrib.bells`, imported anew with no token set."""
    for name in NAMES:
        monkeypatch.delenv(name, raising=False)
    sys.modules.pop("tqdm.contrib.bells", None)
    import tqdm.contrib.bells
    yield tqdm.contrib.bells
    sys.modules.pop("tqdm.contrib.bells", None)


def test_import_registers_progress_apply_on_series(bells, capsys):
    pandas = importorskip("pandas")
    series = pandas.Series([1, 2, 3])
    res = series.progress_apply(lambda x: x * 2)
    assert res.tolist() == [2, 4, 6]
    out, err = capsys.readouterr()
    assert out == ""
    assert "3/3" in err
    assert "100%" in err


def test_import_registers_progress_apply_on_dataframe(bells, capsys):
    pandas = importorskip("pandas")
    frame = pandas.DataFrame({"a": [1, 2], "b": [3, 4]})
    res = frame.progress_apply(lambda col: col.sum())
    assert res.to_dict() == {"a": 3, "b": 7}
    out, err = capsys.readouterr()
    assert out == ""
    assert "2/2" in err
