import asyncio

from tqdm.asyncio import tqdm, trange


def count(start=0, step=1):
    """Counts on from the value it is sent."""
    i = start
    while True:
        new_start = yield i
        i = i + step if new_start is None else new_start


async def main():
    N = int(1e6)
    async for row in tqdm(trange(N, desc="inner"), desc="outer"):
        if row >= N:
            break
    with tqdm(count(), desc="coroutine", total=N + 2) as pbar:
        async for row in pbar:
            if row == N:
                pbar.send(-10)
            elif row < 0:
                assert row == -9
                break
    # the sleeps overlap: about 1s in all
    for i in tqdm.as_completed([asyncio.sleep(0.01 * i)
                                for i in range(100, 0, -1)], desc="as_completed"):
        await i


if __name__ == "__main__":
    asyncio.run(main())
