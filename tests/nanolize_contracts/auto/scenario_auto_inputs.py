"""Inputs given to the automatic front end (`tqdm.auto`) outside a Jupyter kernel."""
import asyncio
from io import StringIO

from tqdm.auto import tqdm as auto_tqdm
from tqdm.auto import trange as auto_trange


def plain(**kwargs):
    res = {"bar_format": "{desc}{n_fmt}/{total_fmt}", "mininterval": 0, "miniters": 1}
    res.update(kwargs)
    return res


def run_sync(*args, **kwargs):
    out = StringIO()
    bar = auto_trange(*args, file=out, **plain(**kwargs))
    values = list(bar)
    return {"values": values, "n": bar.n, "total": bar.total, "output": out.getvalue()}


def run_async(*args, **kwargs):
    out = StringIO()

    async def main():
        bar = auto_trange(*args, file=out, **plain(**kwargs))
        values = [i async for i in bar]
        return {"values": values, "n": bar.n, "total": bar.total}

    res = asyncio.run(main())
    res["output"] = out.getvalue()
    return res


async def double(i):
    return i * 2


def scenario_trange_stop_only():
    return run_sync(3)


def scenario_trange_stop_zero():
    return run_sync(0)


def scenario_trange_stop_negative():
    return run_sync(-2)


def scenario_trange_start_stop():
    return run_sync(2, 5)


def scenario_trange_start_after_stop():
    return run_sync(5, 2)


def scenario_trange_start_stop_step():
    return run_sync(0, 10, 4)


def scenario_trange_negative_step():
    return run_sync(4, 0, -1)


def scenario_trange_no_positional_argument():
    return auto_trange(file=StringIO())


def scenario_trange_four_positional_arguments():
    return auto_trange(1, 2, 3, 4, file=StringIO())


def scenario_trange_zero_step():
    return auto_trange(0, 3, 0, file=StringIO())


def scenario_trange_float_stop():
    return auto_trange(2.5, file=StringIO())


def scenario_trange_string_stop():
    return auto_trange("3", file=StringIO())


def scenario_trange_none_stop():
    return auto_trange(None, file=StringIO())


def scenario_trange_bool_stop():
    return run_sync(True)


def scenario_trange_unknown_keyword():
    return auto_trange(3, file=StringIO(), nope=1)


def scenario_trange_desc_keyword():
    return run_sync(2, desc="load")


def scenario_trange_desc_as_second_bar_argument():
    out = StringIO()
    bar = auto_tqdm(range(2), "named", file=out, **plain())
    shortcut = auto_trange(2, desc="named", file=StringIO(), **plain())
    res = [bar.desc, shortcut.desc, list(bar), list(shortcut), out.getvalue()]
    return res


def scenario_trange_total_larger_than_range():
    return run_sync(2, total=5)


def scenario_trange_total_smaller_than_range():
    return run_sync(3, total=1)


def scenario_trange_initial_one():
    return run_sync(3, initial=1)


def scenario_trange_leave_false():
    return run_sync(3, leave=False)


def scenario_trange_disable_true():
    return run_sync(3, disable=True)


def scenario_trange_miniters_two():
    return run_sync(5, miniters=2)


def scenario_trange_unit_scale_and_postfix():
    out = StringIO()
    bar = auto_trange(1500, 1503, file=out, mininterval=0, miniters=1, unit="B",
                      postfix={"k": 1}, bar_format="{desc}{n_fmt}/{total_fmt} {unit}{postfix}",
                      desc="dl")
    return [list(bar), out.getvalue()]


def scenario_trange_ascii_bar_ncols_24():
    out = StringIO()
    bar = auto_trange(4, file=out, ncols=24, ascii=True, mininterval=0, miniters=1,
                      bar_format="{l_bar}{bar}|{n_fmt}/{total_fmt}")
    return [list(bar), out.getvalue()]


def scenario_trange_unicode_bar_ncols_20():
    out = StringIO()
    bar = auto_trange(3, file=out, ncols=20, ascii=False, mininterval=0, miniters=1,
                      bar_format="{l_bar}{bar}|{n_fmt}/{total_fmt}")
    return [list(bar), out.getvalue()]


def scenario_trange_default_stream():
    return list(auto_trange(2, **plain(desc="err ")))


def scenario_trange_str_before_during_after():
    out = StringIO()
    bar = auto_trange(3, file=out, **plain(desc="s "))
    shown = [str(bar)]
    for _ in bar:
        shown.append(str(bar))
    shown.append(str(bar))
    return shown


def scenario_trange_iterated_twice():
    out = StringIO()
    bar = auto_trange(2, file=out, **plain())
    first = list(bar)
    after_first = out.getvalue()
    second = list(bar)
    return [first, after_first, second, out.getvalue(), bar.n]


def scenario_trange_closed_before_iteration():
    out = StringIO()
    bar = auto_trange(2, file=out, **plain())
    bar.close()
    after_close = out.getvalue()
    return [after_close, list(bar), out.getvalue(), bar.n]


def scenario_trange_closed_twice_midway():
    out = StringIO()
    bar = auto_trange(4, file=out, **plain())
    iterator = iter(bar)
    taken = [next(iterator), next(iterator)]
    bar.close()
    once = out.getvalue()
    bar.close()
    return [taken, bar.n, once, out.getvalue()]


def scenario_trange_reset_after_iteration():
    out = StringIO()
    bar = auto_trange(2, file=out, **plain(leave=True))
    first = list(bar)
    bar.reset(total=4)
    return [first, bar.n, bar.total, out.getvalue()]


def scenario_trange_manual_update_in_with_block():
    out = StringIO()
    with auto_trange(5, file=out, **plain()) as bar:
        bar.update(2)
        bar.update(0)
        bar.update()
        counted = bar.n
    return [counted, out.getvalue()]


def scenario_trange_set_description_midway():
    out = StringIO()
    bar = auto_trange(2, file=out, **plain())
    for i in bar:
        bar.set_description(f"step{i}")
    return [bar.desc, out.getvalue()]


def scenario_trange_len_and_membership():
    out = StringIO()
    with auto_trange(1, 6, 2, file=out, **plain()) as bar:
        res = [len(bar), 3 in bar, 2 in bar, bool(bar)]
    return res


def scenario_trange_bool_of_empty_range():
    out = StringIO()
    with auto_trange(0, file=out, **plain()) as bar:
        res = [len(bar), bool(bar)]
    return res


def scenario_trange_nested_bars():
    outer_out, inner_out = StringIO(), StringIO()
    pairs = []
    for i in auto_trange(2, file=outer_out, **plain(desc="outer ")):
        for j in auto_trange(2, file=inner_out, **plain(desc="inner ", leave=False)):
            pairs.append([i, j])
    return [pairs, outer_out.getvalue(), inner_out.getvalue()]


def scenario_async_for_stop_only():
    return run_async(3)


def scenario_async_for_stop_zero():
    return run_async(0)


def scenario_async_for_negative_step():
    return run_async(4, 0, -2)


def scenario_async_for_disable_true():
    return run_async(3, disable=True)


def scenario_async_for_break_then_close():
    out = StringIO()

    async def main():
        bar = auto_trange(5, file=out, **plain())
        seen = []
        async for i in bar:
            seen.append(i)
            if i == 2:
                break
        before = out.getvalue()
        bar.close()
        return [seen, bar.n, before, out.getvalue()]

    return asyncio.run(main())


def scenario_async_for_twice_over_one_bar():
    out = StringIO()

    async def main():
        bar = auto_trange(2, file=out, **plain())
        first = [i async for i in bar]
        second = [i async for i in bar]
        return [first, second, bar.n, out.getvalue()]

    return asyncio.run(main())


def scenario_async_then_sync_over_one_bar():
    out = StringIO()

    async def main():
        bar = auto_trange(2, file=out, **plain())
        first = [i async for i in bar]
        return [first, list(bar), bar.n, out.getvalue()]

    return asyncio.run(main())


def scenario_async_nested_trange_in_tqdm():
    outer_out, inner_out = StringIO(), StringIO()

    async def main():
        inner = auto_trange(3, file=inner_out, **plain(desc="inner "))
        outer = auto_tqdm(inner, file=outer_out, **plain(desc="outer "))
        return [i async for i in outer]

    return [asyncio.run(main()), outer_out.getvalue(), inner_out.getvalue()]


def scenario_gather_three_coroutines():
    out = StringIO()

    async def main():
        res = await auto_tqdm.gather(*map(double, range(3)), file=out, **plain())
        ranged = [i async for i in auto_trange(3, file=out, **plain(desc="r "))]
        return [res, ranged]

    return [asyncio.run(main()), out.getvalue()]


def scenario_gather_total_given():
    out = StringIO()

    async def main():
        res = await auto_tqdm.gather(double(1), double(2), total=5, file=out, **plain())
        ranged = list(auto_trange(1, file=out, **plain(desc="r ")))
        return [res, ranged]

    return [asyncio.run(main()), out.getvalue()]


def scenario_as_completed_two_coroutines():
    out = StringIO()

    async def main():
        res = []
        for future in auto_tqdm.as_completed([double(1), double(2)], file=out, **plain()):
            res.append(await future)
        ranged = list(auto_trange(1, file=out, **plain(desc="r ")))
        return [sorted(res), ranged]

    return [asyncio.run(main()), out.getvalue()]
