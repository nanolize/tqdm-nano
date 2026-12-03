"""`tgrange` and the aliases under which the matplotlib bar is reachable."""
import matplotlib
import matplotlib.pyplot as plt
import pytest

import tqdm
import tqdm.gui
from tqdm import TqdmExperimentalWarning
from tqdm.gui import tgrange, tqdm_gui


@pytest.fixture(autouse=True)
def headless_pyplot(monkeypatch):
    """Fix what the window depends on: backend, toolbar setting, interactive mode."""
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    matplotlib.use("agg", force=True)
    plt.close("all")
    was_interactive = plt.isinteractive()
    plt.ioff()
    with matplotlib.rc_context({"toolbar": "toolbar2"}):
        yield
    plt.close("all")
    plt.interactive(was_interactive)


# With miniters this large, iteration never redraws by itself: only close() plots.
QUIET = 1000
COUNTS = "{n_fmt}/{total_fmt}"


def warned(function, *args, **kwargs):
    with pytest.warns(TqdmExperimentalWarning, match="GUI is experimental/alpha"):
        return function(*args, **kwargs)


def only_axes():
    assert len(plt.get_fignums()) == 1
    fig = plt.figure(plt.get_fignums()[0])
    assert len(fig.axes) == 1
    return fig.axes[0]


def last_x(ax):
    assert len(ax.lines) == 2
    return [float(line.get_xdata()[-1]) for line in ax.lines]


def test_tgrange_stop_only():
    bar = warned(tgrange, 3, bar_format=COUNTS, miniters=QUIET)
    assert isinstance(bar, tqdm_gui)
    ax = only_axes()
    assert ax.get_xlabel() == "percent"
    assert len(bar) == 3
    assert list(bar) == [0, 1, 2]
    assert ax.get_title() == "3/3"
    assert last_x(ax) == [100.0, 100.0]


def test_tgrange_start_stop_step():
    bar = warned(tgrange, 1, 8, 3, bar_format=COUNTS, miniters=QUIET)
    ax = only_axes()
    assert len(bar) == 3
    assert list(bar) == [1, 4, 7]
    assert ax.get_title() == "3/3"


def test_tgrange_negative_step():
    bar = warned(tgrange, 3, 0, -1, bar_format=COUNTS, miniters=QUIET)
    ax = only_axes()
    assert list(bar) == [3, 2, 1]
    assert ax.get_title() == "3/3"


def test_tgrange_empty_range():
    bar = warned(tgrange, 0, bar_format=COUNTS, miniters=QUIET)
    ax = only_axes()
    # a total of 0 is a known total: percent axis with a progress span
    assert ax.get_xlabel() == "percent"
    assert len(ax.patches) == 1
    assert list(bar) == []
    assert ax.get_title() == "0/0"
    assert ax.patches[0].get_width() == 0


def test_tgrange_passes_keywords_on():
    bar = warned(tgrange, 2, desc="steps", unit="pkt", colour="r", leave=False,
                 bar_format="{desc}={n_fmt}", miniters=QUIET)
    ax = only_axes()
    assert ax.get_ylabel() == "pkt/s"
    assert tuple(ax.patches[0].get_facecolor()) == pytest.approx((1.0, 0.0, 0.0, 1.0))
    bar.display()
    assert ax.get_title() == "steps=0"
    assert list(bar) == [0, 1]
    # leave=False: the window is gone once the range is exhausted
    assert plt.get_fignums() == []


def test_tgrange_disabled_opens_no_window():
    bar = tgrange(4, disable=True)
    assert isinstance(bar, tqdm_gui)
    assert plt.get_fignums() == []
    assert list(bar) == [0, 1, 2, 3]
    assert plt.get_fignums() == []


def test_tgrange_without_arguments_is_rejected():
    with pytest.raises(TypeError):
        tgrange()
    assert plt.get_fignums() == []
    assert matplotlib.rcParams["toolbar"] == "toolbar2"


def test_tgrange_rejects_non_integer():
    with pytest.raises(TypeError):
        tgrange(1.5)
    assert plt.get_fignums() == []


@pytest.mark.parametrize("where", ["tqdm.gui.trange", "tqdm.tgrange"])
def test_range_aliases_behave_like_tgrange(where):
    function = {"tqdm.gui.trange": tqdm.gui.trange, "tqdm.tgrange": tqdm.tgrange}[where]
    bar = warned(function, 2, 6, 2, bar_format=COUNTS, miniters=QUIET)
    assert isinstance(bar, tqdm.gui.tqdm_gui)
    ax = only_axes()
    assert ax.get_xlabel() == "percent"
    assert list(bar) == [2, 4]
    assert ax.get_title() == "2/2"
    assert last_x(ax) == [100.0, 100.0]


@pytest.mark.parametrize("where", ["tqdm.gui.tqdm", "tqdm.tqdm_gui"])
def test_class_aliases_open_the_matplotlib_bar(where):
    cls = {"tqdm.gui.tqdm": tqdm.gui.tqdm, "tqdm.tqdm_gui": tqdm.tqdm_gui}[where]
    assert issubclass(cls, tqdm.tqdm)
    bar = warned(cls, "xyz", bar_format=COUNTS, miniters=QUIET)
    assert isinstance(bar, tqdm.gui.tqdm_gui)
    ax = only_axes()
    assert ax.get_xlabel() == "percent"
    assert ax.get_ylabel() == "it/s"
    assert matplotlib.rcParams["toolbar"] == "None"
    assert list(bar) == ["x", "y", "z"]
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
    assert ax.get_title() == "3/3"
