import sys
from contextlib import contextmanager
from operator import length_hint
from queue import Empty
from threading import RLock, get_ident
from time import monotonic
from warnings import warn

from ..auto import tqdm as tqdm_auto
from ..std import TqdmWarning

__author__ = {"github.com/": ["casperdcl"]}
__all__ = ['thread_map', 'process_map', 'interpreter_map']


class _InterpreterLock:
    """Reentrant lock shared by interpreters: the holder owns the single token of `queue`."""
    def __init__(self, queue):
        self._queue = queue
        self._lock = RLock()
        self._owner = None
        self._depth = 0

    def acquire(self, blocking=True, timeout=-1):
        start = monotonic()
        if not (self._lock.acquire(blocking) if timeout == -1
                else self._lock.acquire(blocking, timeout)):
            return False
        if self._depth:
            self._depth += 1
            return True
        try:
            if not blocking:
                self._queue.get_nowait()
            elif timeout == -1:
                self._queue.get()
            else:
                self._queue.get(timeout=max(0, timeout - (monotonic() - start)))
        except Empty:
            self._lock.release()
            return False
        self._owner = get_ident()
        self._depth = 1
        return True

    def release(self):
        if self._owner != get_ident():
            raise RuntimeError("cannot release un-acquired lock")
        self._depth -= 1
        if not self._depth:
            self._owner = None
            self._queue.put(None)
        self._lock.release()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()


@contextmanager
def ensure_lock(tqdm_class, lock_name="", lock=None):
    """Sets `tqdm_class`'s lock (its own, created if needed, or `lock`; attribute `lock_name` of it
    when it has one) and restores the previous state afterwards."""
    old_lock = getattr(tqdm_class, '_lock', None)
    if lock is None:
        lock = old_lock or tqdm_class.get_lock()
    lock = getattr(lock, lock_name, lock)
    tqdm_class.set_lock(lock)
    yield lock
    if old_lock is None:
        del tqdm_class._lock
    else:
        tqdm_class.set_lock(old_lock)


def _get_interpreter_init(tqdm_class, lock_queue_id):
    """Initializer and its arguments for a worker interpreter: the parent's import path and lock."""
    code = (
        "import sys\n"
        f"sys.path[:] = {sys.path!r}\n"
        "from concurrent import interpreters\n"
        "from importlib import import_module\n"
        "from tqdm.contrib.concurrent import _InterpreterLock\n"
        f"tqdm_class = import_module({tqdm_class.__module__!r})\n"
        f"for name in {tqdm_class.__qualname__.split('.')!r}:\n"
        "    tqdm_class = getattr(tqdm_class, name)\n"
        "tqdm_class.monitor_interval = 0\n"
        f"tqdm_class.set_lock(_InterpreterLock(interpreters.Queue({lock_queue_id!r})))")
    return exec, (code,)


def _min_map_len(iterables):
    """Shortest known length (hint) of `iterables`, 0 when none is known."""
    return min((n for it in iterables if (n := length_hint(it, -1)) >= 0), default=0)


def _executor_map(
    PoolExecutor, fn, *iterables, max_workers=None, timeout=None, chunksize=1, lock_name="",
    tqdm_class=tqdm_auto, smoothing=0.0, _lock=None, _initializer=None, _initargs=None,
    **tqdm_kwargs
):
    kwargs = tqdm_kwargs.copy()
    if 'total' not in kwargs:
        kwargs['total'] = _min_map_len(iterables)
    map_kwargs = {k: kwargs.pop(k) for k in ('buffersize',) if k in kwargs}
    pool_kwargs = {k: kwargs.pop(k)
                   for k in ('thread_name_prefix', 'max_tasks_per_child', 'mp_context')
                   if k in kwargs}
    # start with miniters at the number of workers, which finish in bursts
    dynamic_miniters = False
    if kwargs['total'] and 'miniters' not in kwargs:
        try:
            from os import process_cpu_count as cpu_count
        except ImportError:
            from os import cpu_count
        rough_max = max_workers or min(32, (cpu_count() or 1) + 4)
        if kwargs['total'] > rough_max:
            kwargs['miniters'] = rough_max
            dynamic_miniters = True
    with ensure_lock(tqdm_class, lock_name=lock_name, lock=_lock) as lk:
        if _initializer is None:
            _initializer = tqdm_class.set_lock
            _initargs = (lk,)
        with PoolExecutor(max_workers=max_workers, initializer=_initializer, initargs=_initargs,
                          **pool_kwargs) as ex:
            with tqdm_class(smoothing=smoothing, **kwargs) as pbar:
                if dynamic_miniters:
                    pbar.dynamic_miniters = True
                submit = ex.submit

                def counting_submit(*args, **kwargs):
                    fut = submit(*args, **kwargs)
                    fut.add_done_callback(lambda _: pbar.update())
                    return fut

                ex.submit = counting_submit
                return list(ex.map(
                    fn, *iterables, timeout=timeout, chunksize=chunksize, **map_kwargs))


def thread_map(fn, *iterables, **tqdm_kwargs):
    from concurrent.futures import ThreadPoolExecutor
    return _executor_map(ThreadPoolExecutor, fn, *iterables, **tqdm_kwargs)


def interpreter_map(fn, *iterables, **tqdm_kwargs):
    from concurrent import interpreters
    from concurrent.futures import InterpreterPoolExecutor
    lock_queue = interpreters.create_queue()
    lock_queue.put(None)
    initializer, initargs = _get_interpreter_init(
        tqdm_kwargs.get("tqdm_class", tqdm_auto), lock_queue.id)
    return _executor_map(
        InterpreterPoolExecutor, fn, *iterables, _lock=_InterpreterLock(lock_queue),
        _initializer=initializer, _initargs=initargs, **tqdm_kwargs)


def process_map(fn, *iterables, lock_name="mp_lock", **tqdm_kwargs):
    from concurrent.futures import ProcessPoolExecutor
    if iterables and 'chunksize' not in tqdm_kwargs:
        shortest = _min_map_len(iterables)
        if shortest > 1000:
            warn("Iterable length %d > 1000 but `chunksize` is not set."
                 " This may seriously degrade multiprocess performance."
                 " Set `chunksize=1` or more." % shortest,
                 TqdmWarning, stacklevel=2)
    return _executor_map(ProcessPoolExecutor, fn, *iterables, lock_name=lock_name, **tqdm_kwargs)
