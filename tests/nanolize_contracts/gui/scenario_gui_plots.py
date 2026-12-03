"""Inputs to the matplotlib bar of tqdm.gui; each function shows the window it leaves."""
import io
import re
import warnings

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.colors import to_hex

from tqdm.gui import tgrange, tqdm_gui

# With miniters this large, update() and iteration never redraw by themselves.
QUIET = 1000


def masked(title):
    """The title with its elapsed time masked: that one follows the clock."""
    return re.sub(r"\[\d\d:\d\d<", "[MM:SS<", title)


def window(num):
    """Plain values of everything a window shows that does not depend on the clock."""
    fig = plt.figure(num)
    ax = fig.axes[0]
    legend = ax.get_legend()
    return {
        "size": [round(float(v), 6) for v in fig.get_size_inches()],
        "title": masked(ax.get_title()),
        "xlabel": ax.get_xlabel(),
        "ylabel": ax.get_ylabel(),
        "xlim": [round(float(v), 6) for v in ax.get_xlim()],
        "line_colours": [to_hex(line.get_color()) for line in ax.lines],
        "line_x": [[round(float(x), 6) for x in line.get_xdata()] for line in ax.lines],
        "figure_legend": [[t.get_text() for t in leg.get_texts()] for leg in fig.legends],
        "axes_legend": None if legend is None else [t.get_text() for t in legend.get_texts()],
        "span": [[to_hex(p.get_facecolor()), round(float(p.get_width()), 6)] for p in ax.patches],
        "offset_text_x": round(float(ax.yaxis.get_offset_text().get_position()[0]), 6),
    }


def state():
    return {
        "windows": [window(num) for num in plt.get_fignums()],
        "toolbar": matplotlib.rcParams["toolbar"],
        "interactive": plt.isinteractive(),
    }


def show(body):
    """Run body in a fixed headless setting; return what it returns and its warnings."""
    matplotlib.use("agg", force=True)
    plt.close("all")
    was_interactive = plt.isinteractive()
    plt.ioff()
    try:
        with matplotlib.rc_context({"toolbar": "toolbar2"}):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                shown = body()
            heard = [[w.category.__name__, str(w.message)] for w in caught
                     if "non-interactive" not in str(w.message)]
    finally:
        plt.close("all")
        plt.interactive(was_interactive)
    return {"shown": shown, "warnings": heard}


def scenario_total_ten_just_opened():
    def body():
        bar = tqdm_gui(total=10)
        opened = state()
        bar.close()
        return opened
    return show(body)


def scenario_no_total_just_opened():
    def body():
        bar = tqdm_gui()
        opened = state()
        bar.close()
        return opened
    return show(body)


def scenario_total_ten_displayed_at_zero():
    def body():
        bar = tqdm_gui(total=10, leave=False)
        returned = bar.display()
        shown = state()
        ylim = [round(float(v), 6) for v in plt.gcf().axes[0].get_ylim()]
        line_y = [[float(y) for y in line.get_ydata()] for line in plt.gcf().axes[0].lines]
        bar.close()
        return [returned, shown, ylim, line_y]
    return show(body)


def scenario_no_total_displayed_at_zero():
    def body():
        bar = tqdm_gui(leave=False)
        bar.display()
        shown = state()
        line_y = [[float(y) for y in line.get_ydata()] for line in plt.gcf().axes[0].lines]
        bar.close()
        return [shown, line_y]
    return show(body)


def scenario_total_zero_displayed():
    def body():
        bar = tqdm_gui(total=0, leave=False)
        bar.display()
        shown = state()
        bar.close()
        return shown
    return show(body)


def scenario_float_total_updated_by_half():
    def body():
        bar = tqdm_gui(total=2.5, leave=False, miniters=QUIET, bar_format="{n_fmt}/{total_fmt}")
        bar.update(0.5)
        bar.display()
        shown = state()
        bar.close()
        return shown
    return show(body)


def scenario_update_past_total_then_display():
    def body():
        bar = tqdm_gui(total=4, leave=False, miniters=QUIET, bar_format="{n_fmt}/{total_fmt}")
        bar.update(6)
        bar.display()
        shown = state()
        bar.close()
        return shown
    return show(body)


def scenario_three_displays_between_updates():
    def body():
        bar = tqdm_gui(total=4, leave=False, miniters=QUIET, bar_format="{n_fmt}/{total_fmt}")
        titles = []
        for step in (1, 0, 2):
            bar.update(step)
            bar.display()
            titles.append(masked(plt.gcf().axes[0].get_title()))
        shown = state()
        bar.close()
        return [titles, shown]
    return show(body)


def scenario_leave_true_closed_twice():
    def body():
        bar = tqdm_gui(total=2, miniters=QUIET, bar_format="{n_fmt}/{total_fmt}")
        bar.update(2)
        during = [matplotlib.rcParams["toolbar"], plt.isinteractive()]
        first = bar.close()
        after_first = state()
        second = bar.close()
        after_second = state()
        return [during, first, after_first, second, after_second]
    return show(body)


def scenario_leave_false_closed_twice():
    def body():
        bar = tqdm_gui(total=2, leave=False, miniters=QUIET)
        bar.update(1)
        first = bar.close()
        after_first = state()
        second = bar.close()
        return [first, after_first, second, state()]
    return show(body)


def scenario_leave_none_closed():
    def body():
        bar = tqdm_gui(total=2, leave=None, miniters=QUIET, bar_format="{n_fmt}/{total_fmt}")
        bar.update(1)
        bar.close()
        return state()
    return show(body)


def scenario_interactive_mode_on_before_bar():
    def body():
        plt.ion()
        bar = tqdm_gui(total=2, leave=False)
        during = plt.isinteractive()
        bar.close()
        return [during, plt.isinteractive()]
    return show(body)


def scenario_clear_before_and_after_display():
    def body():
        bar = tqdm_gui(total=3, leave=False)
        before = [bar.clear(), state()]
        bar.display()
        after = [bar.clear(1, nolock=True), state()]
        bar.close()
        return [before, after]
    return show(body)


def scenario_unit_bytes_with_unit_scale():
    def body():
        bar = tqdm_gui(total=2048, unit="B", unit_scale=True, unit_divisor=1024, leave=False)
        bar.display()
        shown = state()
        bar.close()
        return shown
    return show(body)


def scenario_empty_unit():
    def body():
        bar = tqdm_gui(total=3, unit="", leave=False)
        bar.display()
        shown = state()
        bar.close()
        return shown
    return show(body)


def scenario_colour_hex_blue():
    def body():
        bar = tqdm_gui(total=3, colour="#0000ff", leave=False)
        shown = state()
        bar.close()
        return shown
    return show(body)


def scenario_desc_and_postfix_default_format():
    def body():
        bar = tqdm_gui(total=5, desc="load", postfix="x=1", leave=False)
        bar.display()
        title = masked(plt.gcf().axes[0].get_title())
        bar.close()
        return title
    return show(body)


def scenario_bar_format_sized_bar_field():
    def body():
        bar = tqdm_gui(total=4, desc="job", bar_format="{l_bar}{bar:10}{r_bar}", leave=False)
        bar.display()
        title = masked(plt.gcf().axes[0].get_title())
        bar.close()
        return title
    return show(body)


def scenario_bar_format_bar_at_both_ends():
    def body():
        bar = tqdm_gui(total=4, bar_format="{bar}|{n}|{bar}", leave=False)
        bar.display()
        title = masked(plt.gcf().axes[0].get_title())
        bar.close()
        return title
    return show(body)


def scenario_bar_format_pipes_away_from_bar():
    def body():
        bar = tqdm_gui(total=4, bar_format="|{n}| {bar} |{total}|", leave=False)
        bar.display()
        title = masked(plt.gcf().axes[0].get_title())
        bar.close()
        return title
    return show(body)


def scenario_disabled_bar_all_methods():
    def body():
        sink = io.StringIO()
        bar = tqdm_gui(range(3), disable=True, file=sink)
        items = list(bar)
        returned = [bar.clear(), bar.close(), bar.close()]
        return [items, returned, state(), sink.getvalue()]
    return show(body)


def scenario_iterating_generator_to_the_end():
    def body():
        bar = tqdm_gui((c for c in "abc"), miniters=QUIET, bar_format="{n_fmt}/{total_fmt}")
        items = list(bar)
        shown = state()
        return [items, shown["toolbar"], shown["interactive"],
                [[w["title"], w["xlabel"], w["xlim"], len(w["line_x"][0])]
                 for w in shown["windows"]]]
    return show(body)


def scenario_two_bars_closed_in_opening_order():
    def body():
        first = tqdm_gui(total=1, leave=False)
        second = tqdm_gui(leave=False)
        counts = [len(plt.get_fignums())]
        first.close()
        counts.append([w["xlabel"] for w in state()["windows"]])
        counts.append(matplotlib.rcParams["toolbar"])
        second.close()
        counts.append(len(plt.get_fignums()))
        counts.append(matplotlib.rcParams["toolbar"])
        return counts
    return show(body)


def scenario_tgrange_start_stop_step_consumed():
    def body():
        bar = tgrange(10, 0, -4, miniters=QUIET, bar_format="{n_fmt}/{total_fmt}")
        items = list(bar)
        shown = state()
        return [items, shown]
    return show(body)


def scenario_tgrange_empty_range_consumed():
    def body():
        bar = tgrange(5, 5, miniters=QUIET, bar_format="{n_fmt}/{total_fmt}")
        items = list(bar)
        return [items, state()]
    return show(body)


def scenario_tgrange_without_arguments():
    return show(tgrange)


def scenario_tgrange_four_positional_arguments():
    def body():
        return tgrange(1, 2, 3, 4)
    return show(body)


def scenario_unknown_keyword_argument():
    def body():
        return tqdm_gui(total=3, no_such_option=1)
    return show(body)


def scenario_file_stream_stays_empty():
    def body():
        sink = io.StringIO()
        bar = tqdm_gui(total=2, file=sink, miniters=QUIET)
        bar.update(1)
        bar.display()
        bar.close()
        return sink.getvalue()
    return show(body)
