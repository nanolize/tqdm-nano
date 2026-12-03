import logging
import re
import sys
from ast import literal_eval
from textwrap import indent

from .std import TqdmKeyError, TqdmTypeError, tqdm
from .version import __version__

__all__ = ["main"]
log = logging.getLogger(__name__)


def cast(val, typ):
    """Converts option text `val` to the type the documentation names (`typ`, alternatives joined by ' or ')."""
    log.debug((val, typ))
    error = TqdmTypeError(f"{val} : {typ}")
    if " or " in typ:
        for t in typ.split(" or "):
            try:
                return cast(val, t)
            except TqdmTypeError:
                pass
    elif typ == 'bool':
        if val in ('True', 'False', ''):
            return val != 'False'
    elif typ == 'chr':
        if len(val) == 1:
            return val.encode()
        if re.match(r"^\\\w+$", val):
            return literal_eval(f'"{val}"').encode()
    elif typ == 'str':
        return val
    elif typ in ('int', 'float'):
        try:
            return (int if typ == 'int' else float)(val)
        except ValueError as exc:
            raise error from exc
    raise error


def posix_pipe(fin, fout, delim=b'\\n', buf_size=256,
               callback=lambda float: None, callback_len=True):
    """Copies `fin` to `fout`; `callback` gets each chunk's length when `delim` is empty, else per
    delimited item 1 (`callback_len`) or the item's bytes."""
    fp_write = fout.write
    buf = b''
    while True:
        tmp = fin.read(buf_size)
        if not tmp:
            if buf:
                fp_write(buf)
                if callback_len:
                    callback(1 + buf.count(delim))
                else:
                    for item in buf.split(delim):
                        callback(item)
            getattr(fout, 'flush', lambda: None)()
            return
        if not delim:
            fp_write(tmp)
            callback(len(tmp))
            continue
        # a delimiter is only looked for inside one chunk
        while (i := tmp.find(delim)) >= 0:
            fp_write(buf + tmp[:i + len(delim)])
            callback(1 if callback_len else buf + tmp[:i])
            buf = b''
            tmp = tmp[i + len(delim):]
        buf += tmp


RE_OPTS = re.compile(r'\n {4}(\S+)\s{2,}:\s*([^,]+)')
RE_SHLEX = re.compile(r'\s*(?<!\S)--?([^\s=]+)(\s+|=|$)')
UNSUPPORTED_OPTS = ('iterable', 'gui', 'out', 'file')
CLI_EXTRA_DOC = r"""
    Extra CLI Options
    -----------------
    name  : type, optional
        TODO: find out why this is needed.
    delim  : chr, optional
        Delimiting character [default: '\n']. Use '\0' for null.
        N.B.: on Windows systems, Python converts '\n' to '\r\n'.
    buf_size  : int, optional
        String buffer size in bytes [default: 256]
        used when `delim` is specified.
    bytes  : bool, optional
        If true, will count bytes, ignore `delim`, and default
        `unit_scale` to True, `unit_divisor` to 1024, and `unit` to 'B'.
    tee  : bool, optional
        If true, passes `stdin` to both `stderr` and `stdout`.
    update  : bool, optional
        If true, will treat input as newly elapsed iterations,
        i.e. numbers to pass to `update()`. Note that this is slow
        (~2e5 it/s) since every input must be decoded as a number.
    update_to  : bool, optional
        If true, will treat input as total elapsed iterations,
        i.e. numbers to assign to `self.n`. Note that this is slow
        (~2e5 it/s) since every input must be decoded as a number.
    null  : bool, optional
        If true, will discard input (no stdout).
    manpath  : str, optional
        Directory in which to install tqdm man pages.
    comppath  : str, optional
        Directory in which to place tqdm completion.
    log  : str, optional
        CRITICAL|FATAL|ERROR|WARN(ING)|[default: 'INFO']|DEBUG|NOTSET.
"""


class _NullOut:
    @staticmethod
    def write(_):
        pass


def main(fp=sys.stderr, argv=None):
    """Pipes stdin to stdout with a bar on `fp`; `argv` defaults to the command line's arguments."""
    if argv is None:
        argv = sys.argv[1:]
    if '--log' in argv:
        log_level = argv[argv.index('--log') + 1]
    else:
        log_level = next((i[6:] for i in argv if i.startswith('--log=')), 'INFO')
    logging.basicConfig(level=getattr(logging, log_level),
                        format="%(levelname)s:%(module)s:%(lineno)d:%(message)s")

    # the compiler strips docstring indentation from Python 3.13 on
    doc = (tqdm.__doc__ if sys.version_info < (3, 13)
           else indent(tqdm.__doc__, "    ")) + CLI_EXTRA_DOC
    opt_types = dict(RE_OPTS.findall(doc))
    for o in UNSUPPORTED_OPTS:
        opt_types.pop(o)
    log.debug(sorted(opt_types.items()))

    split = RE_OPTS.split(doc)
    options = ''.join(
        f"\n  --{name.replace('_', '-')}{'' if typ == 'bool' else f'=<{name}>'}  : {typ}{desc}"
        for name, typ, desc in zip(split[1::3], split[2::3], split[3::3])
        if name not in UNSUPPORTED_OPTS)
    help_short = "Usage:\n  tqdm [--help | options]\n"
    if '-v' in argv or '--version' in argv:
        sys.stdout.write(__version__ + '\n')
        sys.exit(0)
    elif '-h' in argv or '--help' in argv:
        sys.stdout.write(help_short + """
Options:
  -h, --help     Print this help and exit.
  -v, --version  Print version and exit.
""" + options.strip('\n') + '\n\n')
        sys.exit(0)
    elif argv and argv[0][:2] != '--':
        sys.stderr.write(f"Error:Unknown argument:{argv[0]}\n{help_short}")

    argv = RE_SHLEX.split(' '.join(["tqdm"] + argv))
    opts = dict(zip(argv[1::3], argv[3::3]))
    log.debug(opts)
    opts.pop('log', True)

    tqdm_args = {'file': fp}
    try:
        for o, v in opts.items():
            o = o.replace('-', '_')
            try:
                tqdm_args[o] = cast(v, opt_types[o])
            except KeyError as e:
                raise TqdmKeyError(str(e))
        log.debug('args:' + str(tqdm_args))

        delim_per_char = tqdm_args.pop('bytes', False)
        update = tqdm_args.pop('update', False)
        update_to = tqdm_args.pop('update_to', False)
        if sum((delim_per_char, update, update_to)) > 1:
            raise TqdmKeyError("Can only have one of --bytes --update --update_to")
    except Exception:
        fp.write("\nError:\n" + help_short)
        for line in sys.stdin:
            sys.stdout.write(line)
        raise

    buf_size = tqdm_args.pop('buf_size', 256)
    delim = tqdm_args.pop('delim', b'\\n')
    tee = tqdm_args.pop('tee', False)
    manpath = tqdm_args.pop('manpath', None)
    comppath = tqdm_args.pop('comppath', None)
    if tqdm_args.pop('null', False):
        stdout = _NullOut
    else:
        stdout = getattr(sys.stdout, 'buffer', sys.stdout)
    stdin = getattr(sys.stdin, 'buffer', sys.stdin)

    if manpath or comppath:
        try:  # py<3.9
            import importlib_resources as resources
        except ImportError:
            from importlib import resources
        from pathlib import Path

        for dirname, name, target in ((manpath, 'tqdm.1', 'tqdm.1'),
                                      (comppath, 'completion.sh', 'tqdm_completion.sh')):
            if dirname is not None:
                dst = Path(dirname) / target
                dst.write_bytes((resources.files('tqdm') / name).read_bytes())
                log.info("written:%s", dst)
        sys.exit(0)

    if tee:
        stdout_write = stdout.write
        fp_write = getattr(fp, 'buffer', fp).write

        class stdout:  # pylint: disable=function-redefined
            @staticmethod
            def write(x):
                with tqdm.external_write_mode(file=fp):
                    fp_write(x)
                stdout_write(x)

    by_line = delim == b'\\n'  # the default: stdin is read line by line
    numeric = update or update_to
    if delim_per_char:
        tqdm_args.setdefault('unit', 'B')
        tqdm_args.setdefault('unit_scale', True)
        tqdm_args.setdefault('unit_divisor', 1024)
        by_line, delim = False, ''
    log.debug(tqdm_args)
    if by_line and not numeric:
        for line in tqdm(stdin, **tqdm_args):
            stdout.write(line)
        return
    with tqdm(**tqdm_args) as t:
        if numeric:
            def callback(item):
                num = literal_eval(item.decode())
                t.update(num - t.n if update_to else num)
        else:
            callback = t.update
        if by_line:
            for line in stdin:
                stdout.write(line)
                callback(line)
        else:
            posix_pipe(stdin, stdout, delim, buf_size, callback, not numeric)
