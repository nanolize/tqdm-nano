import sys
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from importlib import import_module
from numbers import Number
from time import time
from warnings import catch_warnings, simplefilter, warn
from weakref import WeakSet

from ._monitor import TMonitor
from .utils import (
    CallbackIOWrapper, Comparable, DisableOnWriteError, FormatReplace, SimpleTextIOWrapper,
    _is_ascii, _screen_shape_wrapper, _supports_unicode, _term_move_up, disp_len, disp_trim,
    envwrap)

__author__ = "https://github.com/tqdm/tqdm#contributions"
__all__ = ['tqdm', 'trange',
           'TqdmTypeError', 'TqdmKeyError', 'TqdmWarning',
           'TqdmExperimentalWarning', 'TqdmDeprecationWarning',
           'TqdmMonitorWarning']


class TqdmTypeError(TypeError):
    pass


class TqdmKeyError(KeyError):
    pass


class TqdmWarning(Warning):
    """With `fp_write`, the message is written there at once instead of being carried."""
    def __init__(self, msg, fp_write=None):  # noqa: B042
        if fp_write is None:
            super().__init__(msg)
        else:
            fp_write(f"\n{type(self).__name__}: {str(msg).rstrip()}\n")


class TqdmExperimentalWarning(TqdmWarning, FutureWarning):
    pass


class TqdmDeprecationWarning(TqdmWarning, DeprecationWarning):
    pass


class TqdmMonitorWarning(TqdmWarning, RuntimeWarning):
    pass


def TRLock(*args, **kwargs):
    try:
        from threading import RLock
        return RLock(*args, **kwargs)
    except (ImportError, OSError):  # pragma: no cover
        pass


class TqdmDefaultWriteLock:
    """Acquires a multiprocessing lock (where one can be made) and then the thread lock."""
    th_lock = TRLock()

    def __init__(self):
        cls = type(self)
        root_lock = cls.th_lock
        if root_lock is not None:
            root_lock.acquire()
        cls.create_mp_lock()
        self.locks = [lk for lk in (cls.mp_lock, cls.th_lock) if lk is not None]
        if root_lock is not None:
            root_lock.release()

    def acquire(self, *a, **k):
        for lock in self.locks:
            lock.acquire(*a, **k)

    def release(self):
        for lock in reversed(self.locks):
            lock.release()

    def __enter__(self):
        self.acquire()

    def __exit__(self, *exc):
        self.release()

    @classmethod
    def create_mp_lock(cls):
        # made lazily: creating it fixes the multiprocessing start method
        if not hasattr(cls, 'mp_lock'):
            try:
                from multiprocessing import RLock
                cls.mp_lock = RLock()
            except (ImportError, OSError):  # pragma: no cover
                cls.mp_lock = None

    @classmethod
    def create_th_lock(cls):
        assert hasattr(cls, 'th_lock')
        warn("create_th_lock not needed anymore", TqdmDeprecationWarning, stacklevel=2)


class Bar:
    """Formats as a bar filled to `frac`; spec `[width][type]`, type a(scii), u(nicode) or b(lank),
    a negative width is relative to `default_len`."""
    ASCII = " 123456789#"
    UTF = " " + ''.join(map(chr, range(0x258F, 0x2587, -1)))
    BLANK = "  "
    COLOUR_RESET = '\x1b[0m'
    COLOUR_RGB = '\x1b[38;2;%d;%d;%dm'
    COLOURS = {name: f'\x1b[3{i}m' for i, name in enumerate(
        ('BLACK', 'RED', 'GREEN', 'YELLOW', 'BLUE', 'MAGENTA', 'CYAN', 'WHITE'))}

    def __init__(self, frac, default_len=10, charset=UTF, colour=None):
        if not 0 <= frac <= 1:
            warn("clamping frac to range [0, 1]", TqdmWarning, stacklevel=2)
            frac = max(0, min(1, frac))
        assert default_len > 0
        self.frac = frac
        self.default_len = default_len
        self.charset = charset
        self.colour = colour

    @property
    def colour(self):
        return self._colour

    @colour.setter
    def colour(self, value):
        self._colour = None
        if not value:
            return
        try:
            if value.upper() in self.COLOURS:
                self._colour = self.COLOURS[value.upper()]
            elif value[0] == '#' and len(value) == 7:
                self._colour = self.COLOUR_RGB % tuple(
                    int(value[i:i + 2], 16) for i in (1, 3, 5))
            else:
                raise KeyError
        except (KeyError, AttributeError):
            warn(f"Unknown colour ({value}); valid choices:"
                 f" [hex (#00ff00), {', '.join(self.COLOURS)}]", TqdmWarning, stacklevel=2)

    def __format__(self, format_spec):
        charset, width = self.charset, self.default_len
        if format_spec:
            kind = {'a': self.ASCII, 'u': self.UTF, 'b': self.BLANK}.get(format_spec[-1].lower())
            if kind:
                charset, format_spec = kind, format_spec[:-1]
            if format_spec:
                width = int(format_spec)
                if width < 0:
                    width += self.default_len
        nsyms = len(charset) - 1
        full, part = divmod(int(self.frac * width * nsyms), nsyms)
        res = charset[-1] * full
        if full < width:
            res += charset[part] + charset[0] * (width - full - 1)
        return self.colour + res + self.COLOUR_RESET if self.colour else res


class EMA:
    """Exponential moving average, corrected for the bias of its zero start; call without `x` to read."""
    def __init__(self, smoothing=0.3):
        self.alpha = smoothing
        self.last = 0
        self.calls = 0

    def __call__(self, x=None):
        beta = 1 - self.alpha
        if x is not None:
            self.last = self.alpha * x + beta * self.last
            self.calls += 1
        return self.last / (1 - beta ** self.calls) if self.calls else self.last


def _find(name, *modules):
    for module in modules:
        try:
            return getattr(import_module(module), name)
        except (ImportError, AttributeError):
            pass


class tqdm(Comparable):
    """
    Decorate an iterable object, returning an iterator which acts exactly
    like the original iterable, but prints a dynamically updating
    progress bar every time a value is requested.

    Parameters
    ----------
    iterable  : iterable, optional
        Iterable to decorate with a progress bar.
        Leave blank to manually manage the updates.
    desc  : str, optional
        Prefix for the progress bar.
    total  : int or float, optional
        The number of expected iterations. If unspecified,
        len(iterable) is used if possible. If float("inf") or as a last
        resort, only basic progress statistics are displayed
        (no ETA, no progress bar).
        If `gui` is True and this parameter needs subsequent updating,
        specify an initial arbitrary large positive number,
        e.g. 9e9.
    leave  : bool, optional
        If [default: True], keeps all traces of the progress bar
        upon termination of iteration.
        If `None`, will leave only if `position` is `0`.
    file  : `io.TextIOWrapper` or `io.StringIO`, optional
        Specifies where to output the progress messages
        (default: sys.stderr). Uses `file.write(str)` and `file.flush()`
        methods.  For encoding, see `write_bytes`.
    ncols  : int, optional
        The width of the entire output message. If specified,
        dynamically resizes the progress bar to stay within this bound.
        If unspecified, attempts to use environment width. The
        fallback is a meter width of 10 and no limit for the counter and
        statistics. If 0, will not print any meter (only stats).
    mininterval  : float, optional
        Minimum progress display update interval [default: 0.1] seconds.
    maxinterval  : float, optional
        Maximum progress display update interval [default: 10] seconds.
        Automatically adjusts `miniters` to correspond to `mininterval`
        after long display update lag. Only works if `dynamic_miniters`
        or monitor thread is enabled.
    miniters  : int or float, optional
        Minimum progress display update interval, in iterations.
        If 0 and `dynamic_miniters`, will automatically adjust to equal
        `mininterval` (more CPU efficient, good for tight loops).
        If > 0, will skip display of specified number of iterations.
        Tweak this and `mininterval` to get very efficient loops.
        If your progress is erratic with both fast and slow iterations
        (network, skipping items, etc) you should set miniters=1.
    ascii  : bool or str, optional
        If unspecified or False, use unicode (smooth blocks) to fill
        the meter. The fallback is to use ASCII characters " 123456789#".
    disable  : bool, optional
        Whether to disable the entire progress bar wrapper
        [default: False]. If set to None, disable on non-TTY.
    unit  : str, optional
        String that will be used to define the unit of each iteration
        [default: it].
    unit_scale  : bool or int or float, optional
        If 1 or True, the number of iterations will be reduced/scaled
        automatically and a metric prefix following the
        International System of Units standard will be added
        (kilo, mega, etc.) [default: False]. If any other non-zero
        number, will scale `total` and `n`.
    dynamic_ncols  : bool, optional
        If set, constantly alters `ncols` and `nrows` to the
        environment (allowing for window resizes) [default: False].
    smoothing  : float, optional
        Exponential moving average smoothing factor for speed estimates
        (ignored in GUI mode). Ranges from 0 (average speed) to 1
        (current/instantaneous speed) [default: 0.3].
    bar_format  : str, optional
        Specify a custom bar string formatting. May impact performance.
        [default: '{l_bar}{bar}{r_bar}'], where
        l_bar='{desc}: {percentage:3.0f}%|' and
        r_bar='| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, '
            '{rate_fmt}{postfix}]'
        Possible vars: l_bar, bar, r_bar, n, n_fmt, total, total_fmt,
            percentage, elapsed, elapsed_s, ncols, nrows, desc, unit,
            rate, rate_fmt, rate_noinv, rate_noinv_fmt,
            rate_inv, rate_inv_fmt, postfix, unit_divisor,
            remaining, remaining_s, eta.
        Note that a trailing ": " is automatically removed after {desc}
        if the latter is empty.
    initial  : int or float, optional
        The initial counter value. Useful when restarting a progress
        bar [default: 0]. If using float, consider specifying `{n:.3f}`
        or similar in `bar_format`, or specifying `unit_scale`.
    position  : int, optional
        Specify the line offset to print this bar (starting from 0)
        Automatic if unspecified.
        Useful to manage multiple bars at once (eg, from threads).
    postfix  : dict or *, optional
        Specify additional stats to display at the end of the bar.
        Calls `set_postfix(**postfix)` if possible (dict).
    unit_divisor  : float, optional
        [default: 1000], ignored unless `unit_scale` is True.
    write_bytes  : bool, optional
        Whether to write bytes. If (default: False) will write unicode.
    lock_args  : tuple, optional
        Passed to `refresh` for intermediate output
        (initialisation, iterating, and updating).
    nrows  : int, optional
        The screen height. If specified, hides nested bars outside this
        bound. If unspecified, attempts to use environment height.
        The fallback is 20.
    colour  : str, optional
        Bar colour (e.g. 'green', '#00ff00').
    delay  : float, optional
        Don't display until [default: 0] seconds have elapsed.
    gui  : bool, optional
        WARNING: internal parameter - do not use.
        Use tqdm.gui.tqdm(...) instead. If set, will attempt to use
        matplotlib animations for a graphical output [default: False].

    Returns
    -------
    out  : decorated iterator.
    """

    monitor_interval = 10  # seconds; 0 disables the monitor thread
    monitor = None
    _instances = WeakSet()

    @staticmethod
    def format_sizeof(num, suffix='', divisor=1000):
        for unit in ('', 'k', 'M', 'G', 'T', 'P', 'E', 'Z'):
            size = abs(num)
            if size < 999.5:
                digits = 2 if size < 9.995 else 1 if size < 99.95 else 0
                return f'{num:{3 - digits}.{digits}f}{unit}{suffix}'
            num /= divisor
        return f'{num:3.1f}Y{suffix}'

    @staticmethod
    def format_interval(t):
        mins, s = divmod(abs(int(t)), 60)
        h, m = divmod(mins, 60)
        return ('-' if t < 0 else '') + (f'{h:d}:{m:02d}:{s:02d}' if h else f'{m:02d}:{s:02d}')

    @staticmethod
    def format_num(n):
        f = f'{n:.3g}'.replace('e+0', 'e+').replace('e-0', 'e-')
        n = str(n)
        return f if len(f) < len(n) else n

    @staticmethod
    def status_printer(file):
        fp_flush = getattr(file, 'flush', lambda: None)  # pragma: no cover
        if file in (sys.stderr, sys.stdout):
            for std in (sys.stderr, sys.stdout):
                getattr(std, 'flush', lambda: None)()
        last_len = 0

        def print_status(s):
            nonlocal last_len
            len_s = disp_len(s)
            file.write(str('\r' + s + ' ' * max(last_len - len_s, 0)))
            fp_flush()
            last_len = len_s
        return print_status

    @staticmethod
    def format_meter(n, total, elapsed, ncols=None, prefix='',
                     ascii=False,  # pylint: disable=redefined-builtin
                     unit='it', unit_scale=False, rate=None, bar_format=None, postfix=None,
                     unit_divisor=1000, initial=0, colour=None, **extra_kwargs):
        # float imprecision may leave n a little above total
        if total and (n >= total + 0.5 or total == float("inf")):
            total = None

        if unit_scale and unit_scale not in (True, 1):
            if total:
                total *= unit_scale
            n *= unit_scale
            if rate:
                rate *= unit_scale
            unit_scale = False

        elapsed_str = tqdm.format_interval(elapsed)
        if rate is None and elapsed:
            rate = (n - initial) / elapsed
        inv_rate = 1 / rate if rate else None

        def fmt(num, divisor=1000, plain=str):
            return '?' if num is None else (
                tqdm.format_sizeof(num, divisor=divisor) if unit_scale else plain(num))

        rate_noinv_fmt = fmt(rate or None, plain='{:5.2f}'.format) + unit + '/s'
        rate_inv_fmt = fmt(inv_rate or None, plain='{:5.2f}'.format) + 's/' + unit
        slow = inv_rate and inv_rate > 1
        rate_fmt = rate_inv_fmt if slow else rate_noinv_fmt
        n_fmt = fmt(n, unit_divisor)
        total_fmt = fmt(total, unit_divisor)

        try:
            postfix = ', ' + postfix if postfix else ''
        except TypeError:
            pass

        remaining = (total - n) / rate if rate and total else 0
        remaining_str = tqdm.format_interval(remaining) if rate else '?'
        try:
            eta_dt = (datetime.now() + timedelta(seconds=remaining)
                      if rate and total else datetime.fromtimestamp(0, timezone.utc))
        except OverflowError:
            eta_dt = datetime.max

        l_bar = (prefix if prefix[-2:] == ": " else prefix + ": ") if prefix else ''
        r_bar = f'| {n_fmt}/{total_fmt} [{elapsed_str}<{remaining_str}, {rate_fmt}{postfix}]'

        def trim(s):
            return disp_trim(s, ncols) if ncols else s

        if total:
            frac = n / total
            l_bar += f'{frac * 100:3.0f}%|'
            if ncols == 0:
                return l_bar[:-1] + r_bar[1:]
            if not bar_format:
                bar_format = "{l_bar}{bar}{r_bar}"
            elif not prefix:
                bar_format = bar_format.replace("{desc}: ", '')
            charset = Bar.ASCII if ascii is True else ascii or Bar.UTF
        elif bar_format:
            frac = 0
            l_bar += '|'
            charset = Bar.BLANK
        else:
            return trim(f'{prefix + ": " if prefix else ""}'
                        f'{n_fmt}{unit} [{elapsed_str}, {rate_fmt}{postfix}]')

        format_dict = {
            'n': n, 'n_fmt': n_fmt, 'total': total, 'total_fmt': total_fmt,
            'elapsed': elapsed_str, 'elapsed_s': elapsed,
            'ncols': ncols, 'desc': prefix or '', 'unit': unit,
            'rate': inv_rate if slow else rate,
            'rate_fmt': rate_fmt, 'rate_noinv': rate,
            'rate_noinv_fmt': rate_noinv_fmt, 'rate_inv': inv_rate,
            'rate_inv_fmt': rate_inv_fmt,
            'postfix': postfix, 'unit_divisor': unit_divisor, 'colour': colour,
            'remaining': remaining_str, 'remaining_s': remaining,
            'r_bar': r_bar, 'eta': eta_dt, **extra_kwargs,
            'l_bar': l_bar, 'percentage': frac * 100}

        # first pass with an empty bar measures the room left for the real one
        probe = FormatReplace()
        nobar = bar_format.format(bar=probe, **format_dict)
        if not probe.format_called:
            return trim(nobar)
        full_bar = Bar(frac, max(1, ncols - disp_len(nobar)) if ncols else 10,
                       charset=charset, colour=colour)
        return trim(bar_format.format(bar=full_bar, **format_dict))

    def __new__(cls, *_, **__):
        instance = object.__new__(cls)
        with cls.get_lock():
            cls._instances.add(instance)
            if cls.monitor_interval and (cls.monitor is None or not cls.monitor.report()):
                try:
                    cls.monitor = TMonitor(cls, cls.monitor_interval)
                except Exception as e:  # pragma: nocover
                    warn("tqdm:disabling monitor support"
                         " (monitor_interval = 0) due to:\n" + str(e),
                         TqdmMonitorWarning, stacklevel=2)
                    cls.monitor_interval = 0
        return instance

    @classmethod
    def _get_free_pos(cls, instance=None):
        positions = {abs(inst.pos) for inst in cls._instances
                     if inst is not instance and hasattr(inst, "pos")}
        return min(set(range(len(positions) + 1)) - positions)

    @classmethod
    def _decr_instances(cls, instance):
        with cls._lock:
            cls._instances.discard(instance)
            if not instance.gui:
                # the first bar hidden below the last row takes the freed position
                last = (instance.nrows or 20) - 1
                hidden = [i for i in cls._instances if hasattr(i, "pos") and last <= i.pos]
                if hidden:
                    inst = min(hidden, key=lambda i: i.pos)
                    inst.clear(nolock=True)
                    inst.pos = abs(instance.pos)

    @classmethod
    def write(cls, s, file=None, end="\n", nolock=False):
        fp = file if file is not None else sys.stdout
        if fp is None:
            return
        with cls.external_write_mode(file=file, nolock=nolock):
            fp.write(s)
            fp.write(end)

    @classmethod
    @contextmanager
    def external_write_mode(cls, file=None, nolock=False):
        fp = file if file is not None else sys.stdout
        if fp is None:
            yield
            return
        try:
            if not nolock:
                cls.get_lock().acquire()
            # bars on the same file, or on the terminal when both go to stdout or stderr
            cleared = [
                inst for inst in getattr(cls, '_instances', [])
                if hasattr(inst, "start_t") and (inst.fp == fp or all(
                    f in (sys.stdout, sys.stderr) for f in (fp, inst.fp)))]
            for inst in cleared:
                inst.clear(nolock=True)
            yield
            for inst in cleared:
                inst.refresh(nolock=True)
        finally:
            if not nolock:
                cls._lock.release()

    @classmethod
    def set_lock(cls, lock):
        cls._lock = lock

    @classmethod
    def get_lock(cls):
        if not hasattr(cls, '_lock'):
            cls._lock = TqdmDefaultWriteLock()
        return cls._lock

    @classmethod
    def pandas(cls, **tqdm_kwargs):
        """Registers `progress_apply` and the other `progress_*` methods on the pandas classes;
        `tqdm_kwargs` are those of the bars they create."""
        from pandas.core.frame import DataFrame
        from pandas.core.series import Series

        with catch_warnings():
            simplefilter("ignore", category=FutureWarning)
            Panel = _find('Panel', 'pandas')
        window = 'pandas.core.window'
        groupby = ('pandas.core.groupby.groupby', 'pandas.core.groupby')
        windows = _find('_Rolling_and_Expanding', window + '.rolling', window)
        if windows:
            windows = (windows,)
        else:  # pandas>=1.2.0
            windows = (_find('Rolling', window + '.rolling'),
                       _find('Expanding', window + '.expanding'))
            if None in windows:
                windows = ()
        generic = 'pandas.core.groupby.generic'
        SeriesGroupBy = _find('SeriesGroupBy', generic, *groupby)
        DataFrameGroupBy = _find('DataFrameGroupBy', generic, *groupby)
        GroupBy = _find('GroupBy', *groupby)
        PanelGroupBy = _find('PanelGroupBy', *groupby)

        tqdm_kwargs = tqdm_kwargs.copy()
        deprecated_t = [tqdm_kwargs.pop('deprecated_t', None)]

        def inner_generator(df_function='apply'):
            def inner(df, func, *args, **kwargs):
                total = tqdm_kwargs.pop("total", getattr(df, 'ngroups', None))
                if total is None:
                    if df_function == 'applymap':
                        total = df.size
                    elif isinstance(df, Series):
                        total = len(df)
                    elif not isinstance(df, windows):
                        axis = kwargs.get('axis', 0)
                        axis = {'index': 0, 'columns': 1}.get(axis, axis)
                        total = df.size // df.shape[axis]

                t, deprecated_t[0] = deprecated_t[0], None
                if t is None:
                    t = cls(total=total, **tqdm_kwargs)

                if args:
                    TqdmDeprecationWarning(
                        "Except func, normal arguments are intentionally"
                        " not supported by"
                        " `(DataFrame|Series|GroupBy).progress_apply`."
                        " Use keyword arguments instead.",
                        fp_write=getattr(t.fp, 'write', sys.stderr.write))

                try:  # pandas>=1.3.0,<3.0
                    from pandas.core.common import is_builtin_func
                except ImportError:
                    is_builtin_func = getattr(df, '_is_builtin_func', lambda f: f)
                try:
                    func = is_builtin_func(func)
                except TypeError:
                    pass

                def wrapper(*args, **kwargs):
                    # pandas may call func once more than there are rows: stop at the total
                    t.update(n=1 if not t.total or t.n < t.total else 0)
                    return func(*args, **kwargs)

                try:
                    return getattr(df, df_function)(wrapper, **kwargs)
                finally:
                    t.close()
            return inner

        for klass, functions in (
                (Series, ('apply', 'map')), (SeriesGroupBy, ('apply', 'map')),
                (DataFrame, ('apply', 'applymap', 'map')), (DataFrameGroupBy, ('apply', 'map')),
                (Panel, ('apply',)), (PanelGroupBy, ('apply',)),
                (GroupBy, ('apply', 'aggregate', 'transform')),
                *((klass, ('apply',)) for klass in windows)):
            if klass is not None:
                for function in functions:
                    setattr(klass, 'progress_' + function, inner_generator(function))

    @envwrap("tqdm", is_method=True, types={'total': float, 'ncols': int, 'miniters': float,
                                            'position': int, 'nrows': int})
    def __init__(self, iterable=None, desc=None, total=None, leave=True, file=None,
                 ncols=None, mininterval=0.1, maxinterval=10.0, miniters=None,
                 ascii=None,  # pylint: disable=redefined-builtin
                 disable=False, unit='it', unit_scale=False, dynamic_ncols=False, smoothing=0.3,
                 bar_format=None, initial=0, position=None, postfix=None, unit_divisor=1000,
                 write_bytes=False, lock_args=None, nrows=None, colour=None, delay=0.0, gui=False,
                 **kwargs):
        if file is None:
            file = sys.stderr
        if write_bytes:
            file = SimpleTextIOWrapper(
                file, encoding=getattr(file, 'encoding', None) or 'utf-8')
        file = DisableOnWriteError(file, tqdm_instance=self)

        if disable is None and hasattr(file, "isatty") and not file.isatty():
            disable = True

        if total is None and iterable is not None:
            try:
                total = len(iterable)
            except (TypeError, AttributeError):
                total = None
        if total == float("inf"):
            total = None

        self.iterable = iterable
        self.total = total
        self.leave = leave
        self.n = initial
        if disable or kwargs:
            self.disable = disable or True
            with self._lock:
                self.pos = self._get_free_pos(self)
                self._instances.remove(self)
            if disable:
                return
            raise (
                TqdmDeprecationWarning(
                    "`nested` is deprecated and automated.\n"
                    "Use `position` instead for manual control.\n",
                    fp_write=getattr(file, 'write', sys.stderr.write))
                if "nested" in kwargs else
                TqdmKeyError("Unknown argument(s): " + str(kwargs)))

        if dynamic_ncols or (
                (ncols is None or nrows is None) and file in (sys.stderr, sys.stdout)
        ):  # pragma: no cover
            shape = _screen_shape_wrapper()
            if shape:
                cols, rows = shape(file)
                if dynamic_ncols:
                    dynamic_ncols, ncols, nrows = shape, cols, rows
                else:
                    ncols = cols if ncols is None else ncols
                    nrows = rows if nrows is None else nrows

        if ascii is None:
            ascii = not _supports_unicode(file)

        self.desc = desc or ''
        self.fp = file
        self.ncols = ncols
        self.nrows = nrows
        self.mininterval = mininterval or 0
        self.maxinterval = maxinterval or 0
        self.miniters = miniters or 0
        self.dynamic_miniters = miniters is None
        self.ascii = ascii
        self.disable = disable
        self.unit = unit
        self.unit_scale = unit_scale
        self.unit_divisor = unit_divisor
        self.initial = initial
        self.lock_args = lock_args
        self.delay = delay
        self.gui = gui
        self.dynamic_ncols = dynamic_ncols
        self.smoothing = smoothing or 0
        self._reset_ema()
        self.bar_format = bar_format
        self.postfix = None
        self.colour = colour
        self._time = time
        if postfix:
            try:
                self.set_postfix(refresh=False, **postfix)
            except TypeError:
                self.postfix = postfix

        self.last_print_n = initial
        with self._lock:
            # a fixed position is kept negative
            self.pos = self._get_free_pos(self) if position is None else -position

        if not gui:
            self.sp = self.status_printer(self.fp)
            if delay <= 0:
                self.refresh(lock_args=self.lock_args)

        self.last_print_t = self._time()
        # start_t comes last: other threads take a bar that has it for a complete one
        self.start_t = self.last_print_t

    def _reset_ema(self):
        self._ema_dn = EMA(self.smoothing)
        self._ema_dt = EMA(self.smoothing)
        self._ema_miniters = EMA(self.smoothing)

    def __bool__(self):
        if self.total is not None:
            return self.total > 0
        if self.iterable is None:
            raise TypeError('bool() undefined when iterable == total == None')
        return bool(self.iterable)

    def __len__(self):
        it = self.iterable
        return (
            self.total if it is None
            else it.shape[0] if hasattr(it, "shape")
            else len(it) if hasattr(it, "__len__")
            else it.__length_hint__() if hasattr(it, "__length_hint__")
            else getattr(self, "total", None))

    def __reversed__(self):
        try:
            orig = self.iterable
        except AttributeError:
            raise TypeError("'tqdm' object is not reversible")
        try:
            self.iterable = reversed(orig)
            return self.__iter__()
        finally:
            self.iterable = orig

    def __contains__(self, item):
        contains = getattr(self.iterable, '__contains__', None)
        return contains(item) if contains is not None else item in self.__iter__()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            self.close()
        except AttributeError:
            # threads may already be cleaned up when an error is on its way out
            if (exc_type, exc_value, traceback) == (None, None, None):
                raise
            warn("AttributeError ignored", TqdmWarning, stacklevel=2)

    def __del__(self):
        self.close()

    def __str__(self):
        return self.format_meter(**self.format_dict)

    @property
    def _comparable(self):
        return abs(getattr(self, "pos", 1 << 31))

    def __hash__(self):
        return id(self)

    def __iter__(self):
        iterable = self.iterable
        if self.disable:
            yield from iterable
            return

        # locals, and no update() call per item: this loop is the overhead of every wrapped iteration
        mininterval = self.mininterval
        last_print_t = self.last_print_t
        last_print_n = self.last_print_n
        min_start_t = self.start_t + self.delay
        n = self.n
        time = self._time

        try:
            for obj in iterable:
                yield obj
                n += 1
                if n - last_print_n >= self.miniters:
                    cur_t = time()
                    if cur_t - last_print_t >= mininterval and cur_t >= min_start_t:
                        self.update(n - last_print_n)
                        last_print_n = self.last_print_n
                        last_print_t = self.last_print_t
        finally:
            self.n = n
            self.close()

    def update(self, n=1):
        """Returns True when the display was refreshed, else None."""
        if self.disable:
            return
        if n < 0:
            self.last_print_n += n
        self.n += n

        if self.n - self.last_print_n >= self.miniters:
            cur_t = self._time()
            dt = cur_t - self.last_print_t
            if dt >= self.mininterval and cur_t >= self.start_t + self.delay:
                cur_t = self._time()
                dn = self.n - self.last_print_n
                if self.smoothing and dt and dn:
                    self._ema_dn(dn)
                    self._ema_dt(dt)
                self.refresh(lock_args=self.lock_args)
                if self.dynamic_miniters:
                    # aim at one refresh per mininterval at the rate seen
                    if self.maxinterval and dt >= self.maxinterval:
                        self.miniters = dn * (self.mininterval or self.maxinterval) / dt
                    elif self.smoothing:
                        self.miniters = self._ema_miniters(
                            dn * (self.mininterval / dt if self.mininterval and dt else 1))
                    else:
                        self.miniters = max(self.miniters, dn)
                self.last_print_n = self.n
                self.last_print_t = cur_t
                return True

    def close(self):
        if getattr(self, 'disable', True):
            return
        self.disable = True

        pos = abs(self.pos)
        self._decr_instances(self)

        # never displayed (unfinished init or still in its delay), or a GUI bar
        if (not hasattr(self, 'last_print_t') or self.last_print_t < self.start_t + self.delay
                or getattr(self, 'sp', None) is None):
            return

        def fp_write(s):
            self.fp.write(str(s))

        try:
            fp_write('')
        except ValueError as e:
            if 'closed' in str(e):
                return
            raise  # pragma: no cover

        leave = pos == 0 if self.leave is None else self.leave
        with self._lock:
            if leave:
                # the final line shows the overall rate
                self._ema_dt = lambda: None
                self.display(pos=0)
                fp_write('\n')
            elif self.display(msg='', pos=pos) and not pos:
                fp_write('\r')

    def clear(self, nolock=False):
        if self.disable:
            return
        if not nolock:
            self._lock.acquire()
        pos = abs(self.pos)
        if pos < (self.nrows or 20):
            self.moveto(pos)
            self.sp('')
            self.fp.write('\r')
            self.moveto(-pos)
        if not nolock:
            self._lock.release()

    def refresh(self, nolock=False, lock_args=None):
        """`lock_args` go to the lock's acquire; returns False when that fails, None when disabled."""
        if self.disable:
            return
        if not nolock and not self._lock.acquire(*lock_args or ()) and lock_args:
            return False
        self.display()
        if not nolock:
            self._lock.release()
        return True

    def unpause(self):
        if self.disable:
            return
        cur_t = self._time()
        self.start_t += cur_t - self.last_print_t
        self.last_print_t = cur_t

    def reset(self, total=None):
        self.n = 0
        if total is not None:
            self.total = None if total == float("inf") else total
        if self.disable:
            return
        self.last_print_n = 0
        self.last_print_t = self.start_t = self._time()
        self._reset_ema()
        self.refresh()

    def set_description(self, desc=None, refresh=True):
        self.desc = desc + ': ' if desc else ''
        if refresh:
            self.refresh()

    def set_description_str(self, desc=None, refresh=True):
        self.desc = desc or ''
        if refresh:
            self.refresh()

    def set_postfix(self, ordered_dict=None, refresh=True, **kwargs):
        postfix = dict(ordered_dict or [], **dict(sorted(kwargs.items())))
        self.postfix = ', '.join(
            f"{key}={(self.format_num(val) if isinstance(val, Number) else str(val)).strip()}"
            for key, val in postfix.items())
        if refresh:
            self.refresh()

    def set_postfix_str(self, s='', refresh=True):
        self.postfix = str(s)
        if refresh:
            self.refresh()

    def moveto(self, n):
        self.fp.write('\n' * n + _term_move_up() * -n)
        getattr(self.fp, 'flush', lambda: None)()

    @property
    def format_dict(self):
        if self.disable and not hasattr(self, 'unit'):
            return defaultdict(lambda: None, {
                'n': self.n, 'total': self.total, 'elapsed': 0, 'unit': 'it'})
        if self.dynamic_ncols:
            self.ncols, self.nrows = self.dynamic_ncols(self.fp)
        return {
            'n': self.n, 'total': self.total,
            'elapsed': self._time() - self.start_t if hasattr(self, 'start_t') else 0,
            'ncols': self.ncols, 'nrows': self.nrows, 'prefix': self.desc,
            'ascii': self.ascii, 'unit': self.unit, 'unit_scale': self.unit_scale,
            'rate': self._ema_dn() / self._ema_dt() if self._ema_dt() else None,
            'bar_format': self.bar_format, 'postfix': self.postfix,
            'unit_divisor': self.unit_divisor, 'initial': self.initial,
            'colour': self.colour}

    def display(self, msg=None, pos=None):
        """Returns False when `pos` is below the last row and nothing was written."""
        if pos is None:
            pos = abs(self.pos)

        nrows = self.nrows or 20
        if pos >= nrows:
            return False
        if pos == nrows - 1 and (msg or msg is None):
            msg = " ... (more hidden) ..."

        if not hasattr(self, "sp"):
            raise TqdmDeprecationWarning(
                "Please use `tqdm.gui.tqdm(...)`"
                " instead of `tqdm(..., gui=True)`\n",
                fp_write=getattr(self.fp, 'write', sys.stderr.write))

        if pos:
            self.moveto(pos)
        self.sp(self.__str__() if msg is None else msg)
        if pos:
            self.moveto(-pos)
        return True

    @classmethod
    @contextmanager
    def wrapattr(cls, stream, method, total=None, bytes=True,  # pylint: disable=redefined-builtin
                 **tqdm_kwargs):
        with cls(total=total, **tqdm_kwargs) as t:
            if bytes:
                t.unit = "B"
                t.unit_scale = True
                t.unit_divisor = 1024
            yield CallbackIOWrapper(t.update, stream, method)


def trange(*args, **kwargs):
    return tqdm(range(*args), **kwargs)
