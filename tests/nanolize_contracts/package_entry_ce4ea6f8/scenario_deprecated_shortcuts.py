"""Inputs to tqdm.tqdm_notebook and tqdm.tnrange: result, output, warnings or error."""
import tqdm

FORMAT = "{l_bar}{bar}|{n_fmt}/{total_fmt}"


def scenario_tnrange_three_disabled():
    return list(tqdm.tnrange(3, disable=True))


def scenario_tnrange_start_stop_negative_step_disabled():
    return list(tqdm.tnrange(10, 0, -3, disable=True))


def scenario_tnrange_zero_disabled():
    bar = tqdm.tnrange(0, disable=True)
    return [len(bar), list(bar), str(bar)]


def scenario_tnrange_disabled_text_before_and_after_iterating():
    bar = tqdm.tnrange(2, disable=True)
    before = str(bar)
    items = list(bar)
    return [before, items, str(bar), bar.format_dict["n"]]


def scenario_tnrange_called_twice_disabled():
    first = tqdm.tnrange(2, disable=True)
    second = tqdm.tnrange(2, 4, disable=True)
    return [list(first), list(second)]


def scenario_tnrange_unknown_keyword():
    return tqdm.tnrange(3, foo=1)


def scenario_tnrange_live_bar_with_fixed_format():
    bar = tqdm.tnrange(4, desc="steps", ascii=True, bar_format=FORMAT)
    start = str(bar)
    items = list(bar)
    end = str(bar)
    bar.close()
    return [start, items, end]


def scenario_tnrange_live_bar_left_unfinished():
    bar = tqdm.tnrange(4, ascii=True, bar_format=FORMAT)
    walker = iter(bar)
    taken = [next(walker), next(walker)]
    walker.close()
    text = str(bar)
    bar.close()
    return [taken, text, bar.format_dict["n"]]


def scenario_tqdm_notebook_string_iterable_disabled():
    return list(tqdm.tqdm_notebook("abc", disable=True))


def scenario_tqdm_notebook_no_arguments_disabled():
    bar = tqdm.tqdm_notebook(disable=True)
    return [str(bar), bar.format_dict["n"], bar.format_dict["total"]]


def scenario_tqdm_notebook_disabled_update_and_close_twice():
    bar = tqdm.tqdm_notebook(total=4, disable=True)
    bar.update(3)
    bar.close()
    bar.close()
    return [bar.format_dict["n"], bar.format_dict["total"], str(bar)]


def scenario_tqdm_notebook_disable_none():
    bar = tqdm.tqdm_notebook(range(2), disable=None, ascii=True, bar_format=FORMAT)
    items = list(bar)
    text = str(bar)
    bar.close()
    return [items, text]


def scenario_tqdm_notebook_unknown_keyword():
    return tqdm.tqdm_notebook(range(3), foo=1)


def scenario_tqdm_notebook_two_unknown_keywords():
    return tqdm.tqdm_notebook(range(3), foo=1, bar="x")


def scenario_tqdm_notebook_nested_keyword():
    return tqdm.tqdm_notebook(range(3), nested=True)


def scenario_tqdm_notebook_live_bar_with_description():
    bar = tqdm.tqdm_notebook(["a", "b"], desc="load", ascii=True, bar_format=FORMAT)
    start = str(bar)
    items = list(bar)
    end = str(bar)
    bar.close()
    return [start, items, end]


def scenario_tqdm_notebook_live_manual_updates_past_total():
    bar = tqdm.tqdm_notebook(total=2, bar_format="{n_fmt}/{total_fmt}")
    texts = [str(bar)]
    bar.update(1)
    texts.append(str(bar))
    bar.update(3)
    texts.append(str(bar))
    bar.close()
    return texts


def scenario_tqdm_notebook_live_reset_then_reuse():
    bar = tqdm.tqdm_notebook(total=3, bar_format="{n_fmt}/{total_fmt}")
    bar.update(3)
    first = str(bar)
    bar.reset(total=2)
    second = str(bar)
    bar.update(1)
    third = str(bar)
    bar.close()
    return [first, second, third]


def scenario_tqdm_notebook_live_colour_keyword():
    bar = tqdm.tqdm_notebook(range(1), colour="#00ff00", ascii=True, bar_format=FORMAT)
    colour = bar.colour
    bar.close()
    return colour
