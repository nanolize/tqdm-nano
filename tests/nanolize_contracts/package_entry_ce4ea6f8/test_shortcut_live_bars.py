"""tqdm.tqdm_notebook and tqdm.tnrange with a bar that is not disabled (drawn with ipywidgets)."""
import pytest

import tqdm
import tqdm.notebook


def test_tqdm_notebook_live_bar_counts_while_iterating(capsys):
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = tqdm.tqdm_notebook(range(3), desc="d", ascii=True,
                                bar_format="{l_bar}{bar}|{n_fmt}/{total_fmt}")
    assert [str(warning.message) for warning in record] == [
        "This function will be removed in tqdm==5.0.0\n"
        "Please use `tqdm.notebook.tqdm` instead of `tqdm.tqdm_notebook`"]
    assert isinstance(bar, tqdm.notebook.tqdm_notebook)
    assert len(bar) == 3
    assert str(bar) == "d:   0%|          |0/3"
    assert list(bar) == [0, 1, 2]
    assert bar.format_dict["n"] == 3
    assert str(bar) == "d: 100%|##########|3/3"
    bar.close()
    capsys.readouterr()


def test_tqdm_notebook_manual_updates(capsys):
    with pytest.warns(tqdm.TqdmDeprecationWarning):
        bar = tqdm.tqdm_notebook(total=5, bar_format="{n_fmt}/{total_fmt}")
    assert str(bar) == "0/5"
    bar.update(2)
    assert str(bar) == "2/5"
    assert bar.format_dict["n"] == 2
    bar.update(3)
    assert str(bar) == "5/5"
    bar.close()
    assert bar.format_dict["n"] == 5
    capsys.readouterr()


def test_tnrange_live_bar_keeps_keywords(capsys):
    with pytest.warns(tqdm.TqdmDeprecationWarning) as record:
        bar = tqdm.tnrange(1, 9, 2, colour="green", leave=False, unit="step",
                           bar_format="{n_fmt}/{total_fmt} {unit}")
    assert [str(warning.message) for warning in record] == [
        "Please use `tqdm.notebook.trange` instead of `tqdm.tnrange`"]
    assert isinstance(bar, tqdm.notebook.tqdm_notebook)
    assert bar.colour == "green"
    assert bar.format_dict["unit"] == "step"
    assert len(bar) == 4
    assert str(bar) == "0/4 step"
    assert list(bar) == [1, 3, 5, 7]
    assert str(bar) == "4/4 step"
    bar.close()
    capsys.readouterr()


def test_tnrange_live_bar_of_nothing(capsys):
    with pytest.warns(tqdm.TqdmDeprecationWarning):
        bar = tqdm.tnrange(0, bar_format="{n_fmt}/{total_fmt}")
    assert len(bar) == 0
    assert list(bar) == []
    assert str(bar) == "0/0"
    bar.close()
    capsys.readouterr()
