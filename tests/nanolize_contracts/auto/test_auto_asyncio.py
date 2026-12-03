"""Asynchronous use of the automatic front end (`tqdm.auto`).

Outside a Jupyter kernel the bar is the console bar combined with the asyncio bar,
so it can be driven with `async for` and offers the asyncio helpers.
"""
import asyncio
from io import StringIO

import pytest

from tqdm.auto import tqdm as auto_tqdm
from tqdm.auto import trange as auto_trange


def plain(**kwargs):
    """Keyword arguments that make every refresh deterministic (no timing fields)."""
    res = {"bar_format": "{desc}{n_fmt}/{total_fmt}", "mininterval": 0, "miniters": 1}
    res.update(kwargs)
    return res


async def double(i):
    return i * 2


async def fail_on_one(i):
    if i == 1:
        raise ValueError("one")
    return i * 2


async def letters():
    for char in "abc":
        yield char


def counter():
    i = 0
    while True:
        sent = yield i
        i = i + 1 if sent is None else sent


def test_trange_async_for_yields_range_and_draws_bar():
    out = StringIO()

    async def main():
        return [i async for i in auto_trange(4, file=out, **plain())]

    assert asyncio.run(main()) == [0, 1, 2, 3]
    assert out.getvalue() == "\r0/4\r1/4\r2/4\r3/4\r4/4\r4/4\n"


@pytest.mark.parametrize("args", [(0,), (1,), (2, 5), (5, -1, -2)])
def test_trange_async_and_sync_iteration_agree(args):
    out_sync, out_async = StringIO(), StringIO()
    expected = list(range(*args))
    count = len(expected)

    async def main():
        return [i async for i in auto_trange(*args, file=out_async, **plain())]

    assert list(auto_trange(*args, file=out_sync, **plain())) == expected
    assert asyncio.run(main()) == expected
    steps = "".join(f"\r{i}/{count}" for i in range(count + 1))
    assert out_sync.getvalue() == f"{steps}\r{count}/{count}\n"
    assert out_async.getvalue() == out_sync.getvalue()


def test_trange_async_break_then_close():
    out = StringIO()

    async def main():
        seen = []
        bar = auto_trange(5, file=out, **plain())
        async for i in bar:
            seen.append(i)
            if i == 1:
                break
        before = (bar.n, out.getvalue())
        bar.close()
        after = (bar.n, out.getvalue())
        bar.close()
        return seen, before, after, out.getvalue()

    seen, before, after, final = asyncio.run(main())
    assert seen == [0, 1]
    assert before == (2, "\r0/5\r1/5\r2/5")
    assert after == (2, "\r0/5\r1/5\r2/5\r2/5\n")
    assert final == "\r0/5\r1/5\r2/5\r2/5\n"


def test_trange_async_iteration_after_exhaustion_stops_at_once():
    out = StringIO()

    async def main():
        bar = auto_trange(2, file=out, **plain())
        first = [i async for i in bar]
        shown = out.getvalue()
        second = [i async for i in bar]
        return first, shown, second

    first, shown, second = asyncio.run(main())
    assert first == [0, 1]
    assert shown == "\r0/2\r1/2\r2/2\r2/2\n"
    assert second == []
    assert out.getvalue() == shown


def test_auto_tqdm_wraps_async_generator():
    out, out_range = StringIO(), StringIO()

    async def main():
        seen = []
        source = letters()
        try:
            with auto_tqdm(source, file=out, **plain()) as bar:
                async for char in bar:
                    seen.append(char)
        finally:
            await source.aclose()
        ranged = [i async for i in auto_trange(3, file=out_range, **plain())]
        return seen, bar.n, bar.total, ranged

    assert asyncio.run(main()) == (["a", "b", "c"], 3, None, [0, 1, 2])
    assert out.getvalue() == "\r0/?\r1/?\r2/?\r3/?\r3/?\n"
    # same steps as the range shortcut, which knows its total
    assert out_range.getvalue() == "\r0/3\r1/3\r2/3\r3/3\r3/3\n"


def test_auto_tqdm_send_reaches_wrapped_generator():
    out = StringIO()

    async def main():
        seen = []
        with auto_tqdm(counter(), file=out, **plain()) as bar:
            async for i in bar:
                seen.append(i)
                if i == 2:
                    assert bar.send(-10) == -10
                elif i < 0:
                    break
        return seen

    assert asyncio.run(main()) == [0, 1, 2, -9]
    assert out.getvalue() == "\r0/?\r1/?\r2/?\r3/?\r4/?\r4/?\n"
    assert list(auto_trange(1, file=StringIO(), **plain())) == [0]


def test_auto_tqdm_gather_keeps_argument_order():
    out, out_range = StringIO(), StringIO()

    async def main():
        res = await auto_tqdm.gather(*map(double, range(3)), file=out, **plain())
        ranged = [i async for i in auto_trange(3, file=out_range, **plain())]
        return res, ranged

    assert asyncio.run(main()) == ([0, 2, 4], [0, 1, 2])
    assert out.getvalue() == "\r0/3\r1/3\r2/3\r3/3\r3/3\n"
    assert out_range.getvalue() == out.getvalue()


def test_auto_tqdm_gather_without_awaitables():
    out = StringIO()

    async def main():
        res = await auto_tqdm.gather(file=out, **plain())
        ranged = [i async for i in auto_trange(0, file=out, **plain())]
        return res, ranged

    assert asyncio.run(main()) == ([], [])
    assert out.getvalue() == "\r0/0\r0/0\n" * 2


def test_auto_tqdm_gather_exceptions():
    out = StringIO()

    async def collect():
        return await auto_tqdm.gather(*map(fail_on_one, range(3)), file=out,
                                      return_exceptions=True, **plain())

    res = asyncio.run(collect())
    assert res[0] == 0
    assert isinstance(res[1], ValueError)
    assert str(res[1]) == "one"
    assert res[2] == 4
    assert len(res) == 3
    assert out.getvalue() == "\r0/3\r1/3\r2/3\r3/3\r3/3\n"
    assert list(auto_trange(2, file=StringIO(), **plain())) == [0, 1]


def test_auto_tqdm_as_completed_counts_every_awaitable():
    out = StringIO()

    async def main():
        res = []
        for future in auto_tqdm.as_completed([double(i) for i in range(3)],
                                             file=out, **plain()):
            res.append(await future)
        ranged = [i async for i in auto_trange(3, file=StringIO(), **plain())]
        return sorted(res), ranged

    assert asyncio.run(main()) == ([0, 2, 4], [0, 1, 2])
    assert out.getvalue() == "\r0/3\r1/3\r2/3\r3/3\r3/3\n"
