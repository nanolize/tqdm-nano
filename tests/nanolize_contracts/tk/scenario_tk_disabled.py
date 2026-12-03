"""Inputs for tqdm.tk that need no window: disabled bars and refused keywords."""
from tqdm.tk import tqdm, tqdm_tk, trange, ttkrange


def scenario_disabled_ttkrange_two_to_eleven_step_three():
    bar = ttkrange(2, 11, 3, disable=True)
    return [len(bar), list(bar)]


def scenario_disabled_ttkrange_negative_stop():
    bar = ttkrange(-2, disable=True)
    return [len(bar), list(bar)]


def scenario_disabled_trange_alias_with_float_argument():
    return list(trange(2.5, disable=True))


def scenario_disabled_ttkrange_without_arguments():
    return list(ttkrange(disable=True))


def scenario_disabled_tqdm_alias_over_string():
    bar = tqdm("tk!", disable=True)
    return [type(bar).__name__, len(bar), list(bar)]


def scenario_disabled_bar_over_generator_of_squares():
    bar = tqdm_tk((i * i for i in range(4)), disable=True)
    return [list(bar), bar.total, bar.n]


def scenario_disabled_bar_total_overrides_iterable_length():
    bar = tqdm_tk([1, 2, 3], total=10, disable=True)
    return [len(bar), bar.total, list(bar), bar.n]


def scenario_disabled_bar_infinite_total():
    bar = tqdm_tk(total=float("inf"), disable=True)
    return [bar.total, bar.n]


def scenario_disabled_flag_given_as_list():
    bar = tqdm_tk(total=1, disable=[0])
    return repr(bar.disable)


def scenario_disabled_set_description_number():
    bar = tqdm_tk(total=1, disable=True)
    result = bar.set_description(42)
    return [result, bar.desc]


def scenario_disabled_set_description_str_then_set_description_default():
    bar = tqdm_tk(total=1, disable=True)
    seen = []
    bar.set_description_str("first: ")
    seen.append(bar.desc)
    bar.set_description()
    seen.append(bar.desc)
    bar.set_description("last", refresh=False)
    seen.append(bar.desc)
    return seen


def scenario_disabled_update_then_reset_with_total():
    bar = tqdm_tk(total=4, initial=1, disable=True)
    seen = [[bar.n, bar.total]]
    bar.update(2)
    seen.append([bar.n, bar.total])
    bar.reset(total=6)
    seen.append([bar.n, bar.total])
    bar.reset()
    seen.append([bar.n, bar.total])
    return seen


def scenario_disabled_reset_total_given_positionally_as_string():
    bar = tqdm_tk(total=4, disable=True)
    bar.reset("many")
    return [bar.n, bar.total]


def scenario_disabled_cancel_three_times_then_close():
    calls = []
    bar = tqdm_tk(total=2, disable=True, cancel_callback=lambda: calls.append("x"))
    results = [bar.cancel(), bar.cancel(), bar.cancel(), bar.close()]
    return [results, calls, bar.disable]


def scenario_disabled_cancel_callback_raises_key_error():
    def refuse():
        raise KeyError("no cancel")

    bar = tqdm_tk(total=2, disable=True, cancel_callback=refuse)
    return bar.cancel()


def scenario_disabled_clear_with_arguments_after_close():
    bar = tqdm_tk(total=2, disable=True)
    bar.close()
    return [bar.clear(), bar.clear(1, 2, nolock=False), bar.close()]


def scenario_disabled_context_manager_yields_bar_and_closes():
    with tqdm_tk(["p", "q"], disable=True) as bar:
        items = list(bar)
    return [items, bar.disable, bar.close()]


def scenario_unknown_keyword_named_colour_typo():
    return tqdm_tk(total=3, color="red")


def scenario_unknown_keywords_beside_grab_and_cancel_callback():
    return tqdm_tk(range(2), grab=True, cancel_callback=print, tk_parent=None,
                   alpha=1, beta=[2])


def scenario_unknown_keyword_with_disable_none():
    return tqdm_tk(total=3, disable=None, window="main")


def scenario_unknown_keyword_with_disable_empty_string():
    return ttkrange(3, disable="", window="main")


def scenario_unknown_keyword_with_gui_false():
    return tqdm_tk(total=3, gui=False, widget=None)


def scenario_ttkrange_zero_step():
    return ttkrange(0, 5, 0, disable=True)


def scenario_ttkrange_four_range_arguments():
    return ttkrange(0, 5, 1, 2, disable=True)
