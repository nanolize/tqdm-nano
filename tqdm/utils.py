import os
import re
import sys
from functools import partial, partialmethod, wraps
from inspect import signature
from unicodedata import east_asian_width
from warnings import warn
from weakref import proxy

_range, _unich, _unicode, _basestring = range, chr, str, str
CUR_OS = sys.platform
IS_WIN = CUR_OS.startswith(('win32', 'cygwin'))
IS_NIX = CUR_OS.startswith(('aix', 'linux', 'darwin', 'freebsd'))
RE_ANSI = re.compile(r"\x1b\[[;\d]*[A-Za-z]")

colorama = None
if IS_WIN:
    try:
        import colorama
    except ImportError:
        pass
    else:
        try:
            colorama.init(strip=False)
        except TypeError:
            colorama.init()


def envwrap(name, app="", types=None, is_method=False):
    """Decorator: environment variables `{NAME}_{APP}_{PARAM}` override the defaults of `func`."""
    if types is None:
        types = {}
    if name[-1] == "_":
        name = name[:-1]
        warn("Trailing underscore in `name` is automatic", DeprecationWarning, stacklevel=2)
    env = {}
    for prefix in (name, f"{name}_{app}") if app else (name,):
        prefix = prefix.upper() + "_"
        env.update((k[len(prefix):].lower(), v)
                   for k, v in os.environ.items() if k.startswith(prefix))

    def wrap(func):
        params = signature(func).parameters
        overrides = {}
        for key, val in env.items():
            if key not in params:
                continue
            param = params[key]
            if param.annotation is not param.empty:
                for typ in getattr(param.annotation, '__args__', (param.annotation,)):
                    try:
                        val = typ(val)
                        break
                    except Exception:  # nosec B110
                        pass
            elif param.default is not None:
                val = type(param.default)(val)
            else:
                try:  # indexing, so that a defaultdict supplies its converter
                    val = types[key](val)
                except KeyError:
                    pass
            overrides[key] = val
        return (partialmethod if is_method else partial)(func, **overrides)
    return wrap


try:
    from envwrap import envwrap  # noqa: F401, F811
except ModuleNotFoundError:
    pass


class FormatReplace:
    """Formats to `replace` whatever the spec, counting the uses in `format_called`."""
    def __init__(self, replace=''):
        self.replace = replace
        self.format_called = 0

    def __format__(self, _):
        self.format_called += 1
        return self.replace


class Comparable:
    """Orders by the subclass's `_comparable`."""
    def __lt__(self, other):
        return self._comparable < other._comparable

    def __le__(self, other):
        return self < other or self == other

    def __eq__(self, other):
        return self._comparable == other._comparable

    def __ne__(self, other):
        return not self == other

    def __gt__(self, other):
        return not self <= other

    def __ge__(self, other):
        return not self < other


class ObjectWrapper:
    def __init__(self, wrapped):
        self.wrapper_setattr('_wrapped', wrapped)

    def __getattr__(self, name):
        return getattr(self._wrapped, name)

    def __setattr__(self, name, value):
        return setattr(self._wrapped, name, value)

    def wrapper_getattr(self, name):
        return getattr(self, name)

    def wrapper_setattr(self, name, value):
        return object.__setattr__(self, name, value)


class _EqWrapped(ObjectWrapper):
    def __eq__(self, other):
        return self._wrapped == getattr(other, '_wrapped', other)


class SimpleTextIOWrapper(_EqWrapped):
    def __init__(self, wrapped, encoding):
        super().__init__(wrapped)
        self.wrapper_setattr('encoding', encoding)

    def write(self, s):
        return self._wrapped.write(s.encode(self.wrapper_getattr('encoding')))


class DisableOnWriteError(_EqWrapped):
    """Stream whose write/flush stop the bar (miniters = inf) once the stream is closed or fails with EIO."""
    @staticmethod
    def disable_on_exception(tqdm_instance, func):
        tqdm_instance = proxy(tqdm_instance)

        def inner(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except (OSError, ValueError) as e:
                if e.errno != 5 if isinstance(e, OSError) else 'closed' not in str(e):
                    raise
                try:
                    tqdm_instance.miniters = float('inf')
                except ReferenceError:
                    pass
        return inner

    def __init__(self, wrapped, tqdm_instance):  # noqa: B042
        super().__init__(wrapped)
        for name in ('write', 'flush'):
            if hasattr(wrapped, name):
                self.wrapper_setattr(
                    name, self.disable_on_exception(tqdm_instance, getattr(wrapped, name)))


class CallbackIOWrapper(ObjectWrapper):
    """`stream` whose `method` (read or write) reports each chunk's length to `callback`."""
    def __init__(self, callback, stream, method="read"):
        super().__init__(stream)
        func = getattr(stream, method)
        if method == "write":
            @wraps(func)
            def inner(data, *args, **kwargs):
                res = func(data, *args, **kwargs)
                callback(len(data))
                return res
        elif method == "read":
            @wraps(func)
            def inner(*args, **kwargs):
                data = func(*args, **kwargs)
                callback(len(data))
                return data
        else:
            raise KeyError("Can only wrap read/write methods")
        self.wrapper_setattr(method, inner)


def _is_utf(encoding):
    try:
        '█▉'.encode(encoding)
    except UnicodeEncodeError:
        return False
    except Exception:
        try:
            return encoding.lower().startswith('utf-') or 'U8' == encoding
        except Exception:
            return False
    return True


def _supports_unicode(fp):
    try:
        return _is_utf(fp.encoding)
    except AttributeError:
        return False


def _is_ascii(s):
    if isinstance(s, str):
        return all(ord(c) <= 255 for c in s)
    return _supports_unicode(s)


def _screen_shape_wrapper():  # pragma: no cover
    """Returns a function `fp -> (ncols, nrows)` of the terminal, each None when unknown."""
    def inner(fp):
        try:
            cols, lines = os.get_terminal_size(getattr(fp, 'fileno', lambda: None)())
            return cols - 1, lines - 1
        except Exception:
            return None, None
    return inner


def _environ_cols_wrapper():  # pragma: no cover
    warn("Use `_screen_shape_wrapper()(file)[0]` instead of"
         " `_environ_cols_wrapper()(file)`", DeprecationWarning, stacklevel=2)
    shape = _screen_shape_wrapper()
    if not shape:
        return None

    @wraps(shape)
    def inner(fp):
        return shape(fp)[0]
    return inner


def _term_move_up():  # pragma: no cover
    return '' if os.name == 'nt' and colorama is None else '\x1b[A'


def _text_width(s):
    return sum(2 if east_asian_width(ch) in 'FW' else 1 for ch in str(s))


def disp_len(data):
    """Width on screen: wide characters count 2, ANSI control codes 0."""
    return _text_width(RE_ANSI.sub('', data))


def disp_trim(data, length):
    """Cuts `data` to `length` screen columns, ending colours it leaves open."""
    if len(data) == disp_len(data):
        return data[:length]
    ansi_present = bool(RE_ANSI.search(data))
    while disp_len(data) > length:
        data = data[:-1]
    if ansi_present and RE_ANSI.search(data) and not data.endswith("\033[0m"):
        data += "\033[0m"
    return data
