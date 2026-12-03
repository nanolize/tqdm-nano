"""What `tqdm.gui.tqdm_gui` plots on display(), clear() and close(), in sequence."""
import re
import time

import matplotlib
import matplotlib.pyplot as plt
import pytest

from tqdm import TqdmExperimentalWarning
from tqdm.gui import tqdm_gui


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


# With miniters this large, update() and iteration never redraw by themselves,
# however long the machine takes: only display() and close() plot.
QUIET = 1000


def open_bar(*args, **kwargs):
    with pytest.warns(TqdmExperimentalWarning, match="GUI is experimental/alpha"):
        return tqdm_gui(*args, **kwargs)


def masked(title):
    """The title with its elapsed time masked: that one follows the clock."""
    return re.sub(r"\[\d\d:\d\d<", "[MM:SS<", title)


def only_axes():
    assert len(plt.get_fignums()) == 1
    fig = plt.figure(plt.get_fignums()[0])
    assert len(fig.axes) == 1
    return fig.axes[0]


def curves(ax):
    """(x, y) of the 'cur' curve and of the 'est' curve, as lists of floats."""
    assert len(ax.lines) == 2
    return [([float(x) for x in line.get_xdata()], [float(y) for y in line.get_ydata()])
            for line in ax.lines]


def test_display_at_zero_plots_origin_and_titles_the_meter():
    bar = open_bar(total=10)
    try:
        ax = only_axes()
        assert bar.display() is None
        cur, est = curves(ax)
        assert cur == ([0.0], [0.0])
        assert est == ([0.0], [0.0])
        # a zero rate does not grow the y range, nor the progress span
        assert tuple(ax.get_ylim()) == pytest.approx((0.0, 0.001))
        assert ax.patches[0].get_width() == 0
        assert ax.patches[0].get_height() == pytest.approx(0.001)
        # the text meter without its bar
        assert masked(ax.get_title()) == "  0% 0/10 [MM:SS<?, ?it/s]"
        assert ax.title.get_fontsize() == 11
        assert ax.title.get_fontname() == "DejaVu Sans Mono"
    finally:
        bar.close()


def test_display_after_update_plots_percent_and_rates():
    bar = open_bar(total=10, miniters=QUIET)
    try:
        ax = only_axes()
        bar.update(3)
        bar.display()
        cur, est = curves(ax)
        assert cur[0] == [30.0]
        assert est[0] == [30.0]
        # nothing was displayed before, so current and overall rate coincide
        assert len(cur[1]) == 1
        rate = cur[1][0]
        assert rate > 0
        assert est[1] == pytest.approx([rate])
        # the y range grows to 10% above the current rate
        ymin, ymax = ax.get_ylim()
        assert ymin == 0
        assert ymax == pytest.approx(1.1 * rate)
        # the progress span covers 3/10 of the width and the full height
        span = ax.patches[0]
        assert span.get_width() == pytest.approx(0.3)
        assert span.get_height() == pytest.approx(1.1 * rate)
        assert tuple(span.get_xy()) == pytest.approx((0.0, 0.0))
        assert re.fullmatch(r" 30% 3/10 \[\d\d:\d\d<\d\d:\d\d, +[0-9.]+(it/s|s/it)\]",
                            ax.get_title())
    finally:
        bar.close()


def test_repeated_display_accumulates_points_and_keeps_y_range():
    bar = open_bar(total=4, miniters=QUIET)
    try:
        ax = only_axes()
        bar.display()
        bar.update(1)
        bar.display()
        first_top = ax.get_ylim()[1]
        assert first_top > 0.001
        bar.display()
        bar.update(2)
        bar.display()
        cur, est = curves(ax)
        assert cur[0] == [0.0, 25.0, 25.0, 75.0]
        assert est[0] == [0.0, 25.0, 25.0, 75.0]
        assert len(cur[1]) == 4
        assert len(est[1]) == 4
        assert cur[1][0] == 0.0
        assert est[1][0] == 0.0
        assert all(y > 0 for y in cur[1][1:])
        assert all(z > 0 for z in est[1][1:])
        # the same count shown later is a lower rate: the range does not shrink
        assert cur[1][2] <= cur[1][1]
        assert ax.get_ylim()[1] >= first_top
        assert ax.patches[0].get_width() == pytest.approx(0.75)
    finally:
        bar.close()


def test_clear_does_nothing():
    bar = open_bar(total=10)
    try:
        ax = only_axes()
        assert bar.clear() is None
        assert curves(ax) == [([], []), ([], [])]
        assert ax.get_title() == ""
        bar.display()
        assert bar.clear() is None
        assert bar.clear(True, nolock=True) is None
        assert curves(ax) == [([0.0], [0.0]), ([0.0], [0.0])]
        assert masked(ax.get_title()) == "  0% 0/10 [MM:SS<?, ?it/s]"
        assert plt.get_fignums() != []
    finally:
        bar.close()


def test_display_ignores_arguments():
    bar = open_bar(total=10, bar_format="{n_fmt}/{total_fmt}")
    try:
        ax = only_axes()
        assert bar.display("some message", 3, pos=2) is None
        assert ax.get_title() == "0/10"
        assert curves(ax) == [([0.0], [0.0]), ([0.0], [0.0])]
    finally:
        bar.close()


def test_unknown_total_plots_seconds_ago():
    bar = open_bar(desc="d", unit="B", unit_scale=True, miniters=QUIET)
    try:
        ax = only_axes()
        bar.display()
        assert curves(ax) == [([0.0], [0.0]), ([0.0], [0.0])]
        assert masked(ax.get_title()) == "d:  0.00/? [MM:SS<?, ?B/s]"
        assert tuple(ax.get_ylim()) == pytest.approx((0.0, 0.001))
        time.sleep(0.02)
        bar.update(5)
        bar.display()
        cur, est = curves(ax)
        # x is the age of each point: the newest is 0 s old, the first one older
        assert len(cur[0]) == 2
        assert cur[0][1] == 0.0
        assert cur[0][0] > 0
        assert est[0] == cur[0]
        assert cur[1][0] == 0.0
        assert cur[1][1] > 0
        assert est[1] == pytest.approx(cur[1])
        assert ax.get_ylim()[1] == pytest.approx(1.1 * cur[1][1])
        assert re.fullmatch(r"d:  5\.00/\? \[\d\d:\d\d<\d\d:\d\d, +[0-9.]+k?(B/s|s/B)\]",
                            ax.get_title())
        # the axis itself stays the last minute
        assert tuple(ax.get_xlim()) == (60.0, 0.0)
    finally:
        bar.close()


def test_total_zero_plots_like_unknown_total():
    bar = open_bar(total=0)
    try:
        ax = only_axes()
        bar.display()
        assert curves(ax) == [([0.0], [0.0]), ([0.0], [0.0])]
        assert masked(ax.get_title()) == " 0/0 [MM:SS<?, ?it/s]"
        assert ax.patches[0].get_width() == 0
    finally:
        bar.close()


@pytest.mark.parametrize("bar_format, title", [
    (None, "job:   0% 0/4 [MM:SS<?, ?it/s]"),
    ("{l_bar}{bar}{r_bar}", "job:   0% 0/4 [MM:SS<?, ?it/s]"),
    ("{desc}: {n_fmt}/{total_fmt} {bar} done", "job: 0/4  done"),
    ("{n_fmt}|{bar}|{total_fmt}", "04"),
    ("{n_fmt}|{bar}{total_fmt}", "04"),
    ("{n_fmt}{bar}|{total_fmt}", "04"),
    ("{n_fmt}/{total_fmt}", "0/4"),
    ("{bar}{n}{bar}", "0<bar/>"),
    ("{bar}", ""),
])
def test_title_is_the_meter_without_its_bar(bar_format, title):
    bar = open_bar(total=4, desc="job", bar_format=bar_format, leave=False)
    try:
        ax = only_axes()
        bar.display()
        assert masked(ax.get_title()) == title
    finally:
        bar.close()


def test_title_shows_postfix_and_follows_progress():
    bar = open_bar(total=8, bar_format="{desc}{n_fmt} of {total_fmt}{postfix}", leave=False,
                   miniters=QUIET)
    try:
        ax = only_axes()
        bar.display()
        assert ax.get_title() == "0 of 8"
        bar.set_description("work", refresh=False)
        bar.set_postfix_str("x=1", refresh=False)
        bar.update(8)
        bar.display()
        assert ax.get_title() == "work: 8 of 8, x=1"
        assert [xs for xs, ys in curves(ax)] == [[0.0, 100.0], [0.0, 100.0]]
        assert ax.patches[0].get_width() == pytest.approx(1.0)
    finally:
        bar.close()


def test_update_after_half_a_second_redraws_by_itself():
    bar = open_bar(total=10, bar_format="{n_fmt}/{total_fmt}", leave=False)
    try:
        ax = only_axes()
        time.sleep(0.6)
        bar.update(2)
        cur, est = curves(ax)
        assert cur[0] == [20.0]
        assert est[0] == [20.0]
        # 2 iterations took at least 0.6 s
        assert 0 < cur[1][0] <= 2 / 0.6
        assert 0 < est[1][0] <= 2 / 0.6
        assert ax.get_title() == "2/10"
    finally:
        bar.close()


def test_close_leaves_window_with_final_display():
    bar = open_bar(total=10, miniters=QUIET)
    ax = only_axes()
    bar.update(10)
    assert curves(ax) == [([], []), ([], [])]
    assert bar.close() is None
    # the window stays, showing the last state
    assert len(plt.get_fignums()) == 1
    cur, est = curves(ax)
    assert cur[0] == [100.0]
    assert est[0] == [100.0]
    assert cur[1][0] > 0
    assert ax.patches[0].get_width() == pytest.approx(1.0)
    assert re.fullmatch(r"100% 10/10 \[\d\d:\d\d<00:00, +[0-9.]+(it/s|s/it)\]", ax.get_title())
    title = ax.get_title()
    # a second close changes nothing
    assert bar.close() is None
    assert [len(xs) for xs, ys in curves(ax)] == [1, 1]
    assert ax.get_title() == title
    assert len(plt.get_fignums()) == 1
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
    assert plt.isinteractive() is False


def test_close_without_leave_removes_the_window():
    bar = open_bar(total=10, leave=False, miniters=QUIET)
    ax = only_axes()
    bar.update(4)
    assert len(plt.get_fignums()) == 1
    assert bar.close() is None
    assert plt.get_fignums() == []
    # no final display happened
    assert curves(ax) == [([], []), ([], [])]
    assert ax.get_title() == ""
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
    assert plt.isinteractive() is False
    assert bar.close() is None
    assert plt.get_fignums() == []


def test_context_manager_closes_on_exit():
    with open_bar(total=2, bar_format="{n_fmt}/{total_fmt}", miniters=QUIET) as bar:
        ax = only_axes()
        bar.update(1)
        assert matplotlib.rcParams["toolbar"] == "None"
        assert plt.isinteractive() is True
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
    assert plt.isinteractive() is False
    assert ax.get_title() == "1/2"
    assert [xs for xs, ys in curves(ax)] == [[50.0], [50.0]]
    assert len(plt.get_fignums()) == 1


def test_iteration_yields_items_and_closes_at_the_end():
    bar = open_bar(["a", "b", "c"], bar_format="{n_fmt}/{total_fmt}", miniters=QUIET)
    ax = only_axes()
    assert list(bar) == ["a", "b", "c"]
    assert matplotlib.rcParams["toolbar"] == "toolbar2"
    assert ax.get_title() == "3/3"
    assert [xs for xs, ys in curves(ax)] == [[100.0], [100.0]]
    assert ax.patches[0].get_width() == pytest.approx(1.0)
    assert len(plt.get_fignums()) == 1


def test_iteration_without_leave_closes_the_window():
    bar = open_bar((i * i for i in range(4)), leave=False)
    assert only_axes().get_xlabel() == "seconds"
    assert list(bar) == [0, 1, 4, 9]
    assert plt.get_fignums() == []
