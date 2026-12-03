import itertools
import math

from ..auto import tqdm as tqdm_auto

__author__ = {"github.com/": ["casperdcl"]}
__all__ = [
    'chain', 'product', 'permutations', 'combinations', 'combinations_with_replacement', 'batched']


def _len(iterable):
    try:
        return len(iterable)
    except (TypeError, AttributeError):
        pass


def chain(*iterables, total=None, tqdm_class=tqdm_auto, **kwargs):
    if total is None:
        lens = list(map(_len, iterables))
        if None not in lens:
            total = sum(lens)
    return tqdm_class(itertools.chain(*iterables), total=total, **kwargs)


def product(*iterables, repeat=1, total=None, tqdm_class=tqdm_auto, **kwargs):
    if total is None:
        lens = list(map(_len, iterables))
        if None not in lens:
            total = math.prod(lens) ** repeat
    yield from tqdm_class(itertools.product(*iterables, repeat=repeat), total=total, **kwargs)


def permutations(iterable, r=None, total=None, tqdm_class=tqdm_auto, **kwargs):
    n = _len(iterable) if total is None else None
    if n is not None:
        r = n if r is None else r
        total = math.perm(n, r)
    return tqdm_class(itertools.permutations(iterable, r), total=total, **kwargs)


def combinations(iterable, r, total=None, tqdm_class=tqdm_auto, **kwargs):
    n = _len(iterable) if total is None else None
    if n is not None:
        total = math.comb(n, r)
    return tqdm_class(itertools.combinations(iterable, r), total=total, **kwargs)


def combinations_with_replacement(iterable, r, total=None, tqdm_class=tqdm_auto, **kwargs):
    n = _len(iterable) if total is None else None
    if n is not None:
        total = 1
        for i in range(n + r - 1, n - 1, -1):
            total *= i
        total //= math.factorial(r)
    return tqdm_class(itertools.combinations_with_replacement(iterable, r), total=total, **kwargs)


def batched(iterable, n, total=None, tqdm_class=tqdm_auto, **kwargs):
    """The bar counts items (`unit_scale=n`), `total` is the number of items."""
    if total is None:
        total = _len(iterable)
    return tqdm_class(itertools.batched(iterable, n), unit_scale=n,
                      total=(total + n - 1) // n if total is not None else None,
                      **kwargs)
