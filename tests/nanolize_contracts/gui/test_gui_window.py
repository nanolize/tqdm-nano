"""The matplotlib window that `tqdm.gui.tqdm_gui` opens when it is constructed."""
import io
import warnings

import matplotlib
import matplotlib.pyplot as plt
import pytest
from matplotlib.colors import to_rgba

from tqdm import TqdmExperimentalWarning, TqdmKeyError
from tqdm.gui import tqdm_gui
from tqdm.std import tqdm as std_tqdm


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


def open_bar(*args, **kwargs):
    with pytest.warns(TqdmExperimentalWarning, match="GUI is experimental/alpha"):
        return tqdm_gui(*args, **kwargs)


def only_axes():
    """The axes of the single window that is open."""
    assert len(plt.get_fignums()) == 1
    fig = plt.figure(plt.get_fignums()[0])
    assert len(fig.axes) == 1
    return fig, fig.axes[0]


def legend_texts(legend):
    return [text.get_text() for text in legend.get_texts()]


def test_is_a_tqdm_subclass():
    assert issubclass(tqdm_gui, std_tqdm)
    bar = open_bar(total=3)
    try:
        assert isinstance(bar, tqdm_gui)
        assert isinstance(bar, std_tqdm)
    finally:
        bar.close()


def test_construction_warns_experimental_once():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        bar = tqdm_gui(total=3)
    try:
        ours = [w for w in caught if issubclass(w.category, TqdmExperimentalWarning)]
        assert len(ours) == 1
        assert str(ours[0].message) == "GUI is experimental/alpha"
    finally:
        bar.close()


def test_known_total_opens_percent_window():
    assert plt.get_fignums() == []
    bar = open_bar(total=10)
    try:
        fig, ax = only_axes()
        assert tuple(fig.get_size_inches()) == pytest.approx((9.0, 2.2))
        assert ax.get_xlabel() == "percent"
        assert ax.get_ylabel() == "it/s"
        assert tuple(ax.get_xlim()) == (0.0, 100.0)
        assert not ax.xaxis_inverted()
        assert tuple(ax.get_ylim()) == pytest.approx((0.0, 0.001))
        assert ax.get_title() == ""
        # two empty curves: current rate in blue, estimated (overall) rate in black
        assert len(ax.lines) == 2
        assert [to_rgba(line.get_color()) for line in ax.lines] == [to_rgba("b"), to_rgba("k")]
        assert [list(line.get_xdata()) for line in ax.lines] == [[], []]
        assert [list(line.get_ydata()) for line in ax.lines] == [[], []]
        # the legend belongs to the figure, not to the axes
        assert len(fig.legends) == 1
        assert legend_texts(fig.legends[0]) == ["cur", "est"]
        assert ax.get_legend() is None
        # the progress bar: a green span of zero width over the full y range
        assert len(ax.patches) == 1
        span = ax.patches[0]
        assert to_rgba(span.get_facecolor()) == to_rgba("g")
        assert span.get_width() == 0
        assert span.get_height() == pytest.approx(0.001)
        assert tuple(span.get_xy()) == (0, 0)
        assert all(line.get_visible() for line in ax.xaxis.get_gridlines())
        assert all(line.get_visible() for line in ax.yaxis.get_gridlines())
    finally:
        bar.close()


def test_iterable_with_length_counts_as_known_total():
    bar = open_bar([7, 8, 9])
    try:
        fig, ax = only_axes()
        assert ax.get_xlabel() == "percent"
        assert tuple(ax.get_xlim()) == (0.0, 100.0)
        assert len(ax.patches) == 1
        assert len(fig.legends) == 1
    finally:
        bar.close()


def test_unknown_total_opens_seconds_window():
    bar = open_bar()
    try:
        fig, ax = only_axes()
        assert tuple(fig.get_size_inches()) == pytest.approx((9.0, 2.2))
        assert ax.get_xlabel() == "seconds"
        assert ax.get_ylabel() == "it/s"
        # the last 60 seconds, most recent on the right
        assert tuple(ax.get_xlim()) == (60.0, 0.0)
        assert ax.xaxis_inverted()
        assert tuple(ax.get_ylim()) == pytest.approx((0.0, 0.001))
        assert len(ax.lines) == 2
        assert [to_rgba(line.get_color()) for line in ax.lines] == [to_rgba("b"), to_rgba("k")]
        assert [list(line.get_xdata()) for line in ax.lines] == [[], []]
        # legend on the axes, none on the figure, and no progress span
        assert fig.legends == []
        assert legend_texts(ax.get_legend()) == ["cur", "est"]
        assert len(ax.patches) == 0
        assert all(line.get_visible() for line in ax.xaxis.get_gridlines())
    finally:
        bar.close()


def test_iterable_without_length_has_unknown_total():
    bar = open_bar(i for i in range(3))
    try:
        fig, ax = only_axes()
        assert ax.get_xlabel() == "seconds"
        assert tuple(ax.get_xlim()) == (60.0, 0.0)
        assert len(ax.patches) == 0
        assert fig.legends == []
    finally:
        bar.close()


def test_total_zero_is_still_a_known_total():
    bar = open_bar(total=0)
    try:
        fig, ax = only_axes()
        assert ax.get_xlabel() == "percent"
        assert tuple(ax.get_xlim()) == (0.0, 100.0)
        assert len(ax.patches) == 1
        assert legend_texts(fig.legends[0]) == ["cur", "est"]
    finally:
        bar.close()


@pytest.mark.parametrize("kwargs, ylabel", [
    ({}, "it/s"),
    ({"unit": "B"}, "B/s"),
    ({"unit": "pkt"}, "pkt/s"),
    ({"unit": ""}, "it/s"),
])
def test_y_label_is_unit_per_second(kwargs, ylabel):
    bar = open_bar(total=5, **kwargs)
    try:
        assert only_axes()[1].get_ylabel() == ylabel
    finally:
        bar.close()


def test_unit_scale_moves_offset_text():
    plain = open_bar(total=5)
    try:
        assert only_axes()[1].yaxis.get_offset_text().get_position()[0] == 0
    finally:
        plain.close()
    plt.close("all")
    scaled = open_bar(total=5, unit="B", unit_scale=True)
    try:
        ax = only_axes()[1]
        assert ax.get_ylabel() == "B/s"
        assert ax.yaxis.get_offset_text().get_position()[0] == pytest.approx(-0.15)
    finally:
        scaled.close()


@pytest.mark.parametrize("colour", ["r", "#0000ff", "orange"])
def test_colour_paints_the_progress_span(colour):
    bar = open_bar(total=5, colour=colour)
    try:
        ax = only_axes()[1]
        assert to_rgba(ax.patches[0].get_facecolor()) == to_rgba(colour)
        # the curves keep their own colours
        assert [to_rgba(line.get_color()) for line in ax.lines] == [to_rgba("b"), to_rgba("k")]
    finally:
        bar.close()


def test_colour_is_accepted_without_total():
    bar = open_bar(colour="r")
    try:
        assert len(only_axes()[1].patches) == 0
    finally:
        bar.close()


def test_toolbar_hidden_while_open_and_restored_on_close():
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
    bar = open_bar(total=3)
    try:
        assert matplotlib.rcParams["toolbar"] == "None"
    finally:
        bar.close()
    assert matplotlib.rcParams["toolbar"] == "toolbar2"


def test_interactive_mode_switched_on_and_back_off():
    assert plt.isinteractive() is False
    bar = open_bar(total=3)
    try:
        assert plt.isinteractive() is True
    finally:
        bar.close()
    assert plt.isinteractive() is False


def test_interactive_mode_left_on_when_it_was_on():
    plt.ion()
    bar = open_bar(total=3)
    try:
        assert plt.isinteractive() is True
    finally:
        bar.close()
    assert plt.isinteractive() is True


def test_each_bar_gets_its_own_window():
    first = open_bar(total=3, leave=False)
    try:
        assert len(plt.get_fignums()) == 1
        first_num = plt.get_fignums()[0]
        second = open_bar(leave=False)
        try:
            nums = plt.get_fignums()
            assert len(nums) == 2
            second_num = [num for num in nums if num != first_num][0]
            assert plt.figure(first_num).axes[0].get_xlabel() == "percent"
            assert plt.figure(second_num).axes[0].get_xlabel() == "seconds"
        finally:
            second.close()
        # closing the second bar (leave=False) removes its window only
        assert plt.get_fignums() == [first_num]
    finally:
        first.close()
    assert plt.get_fignums() == []


def test_disabled_bar_opens_nothing_and_does_not_warn():
    sink = io.StringIO()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        bar = tqdm_gui([4, 5, 6], disable=True, file=sink)
    assert [w for w in caught if issubclass(w.category, TqdmExperimentalWarning)] == []
    assert plt.get_fignums() == []
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
    assert plt.isinteractive() is False
    assert list(bar) == [4, 5, 6]
    assert bar.clear() is None
    assert bar.close() is None
    assert bar.close() is None
    assert plt.get_fignums() == []
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
    assert sink.getvalue() == ""


def test_nothing_is_written_to_the_stream(capsys):
    sink = io.StringIO()
    bar = open_bar(total=2, file=sink)
    bar.update(1)
    bar.display()
    bar.close()
    assert sink.getvalue() == ""
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_unknown_keyword_is_rejected_without_a_window():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pytest.raises(TqdmKeyError) as excinfo:
            tqdm_gui(total=3, no_such_option=1)
    assert "no_such_option" in str(excinfo.value)
    assert plt.get_fignums() == []
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
