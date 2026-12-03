"""Options of the command line: how they are written, what they accept, --help and --version.

Every run gets its own stdin, stdout, stderr and progress stream. Where a bar is compared it
is printed with a `--bar_format` that holds no time or rate and with a `--mininterval` no run
reaches, so that it shows the start and the final count and nothing in between.
"""
import io
import sys
from collections import namedtuple

import pytest

import tqdm
from tqdm.cli import main

Run = namedtuple("Run", "out bar err raised rest")

COUNT = "--bar_format={desc}{n_fmt}/{total_fmt}{unit}"
QUIET = "--mininterval=1000"
USAGE = "Usage:\n  tqdm [--help | options]\n"
ERROR = "\nError:\n" + USAGE
HELP_HEAD = USAGE + """
Options:
  -h, --help     Print this help and exit.
  -v, --version  Print version and exit.
"""
OPTION_LINES = [
    "  --desc=<desc>  : str, optional",
    "  --total=<total>  : int or float, optional",
    "  --leave  : bool, optional",
    "  --ncols=<ncols>  : int, optional",
    "  --mininterval=<mininterval>  : float, optional",
    "  --maxinterval=<maxinterval>  : float, optional",
    "  --miniters=<miniters>  : int or float, optional",
    "  --ascii=<ascii>  : bool or str, optional",
    "  --disable  : bool, optional",
    "  --unit=<unit>  : str, optional",
    "  --unit-scale=<unit_scale>  : bool or int or float, optional",
    "  --dynamic-ncols  : bool, optional",
    "  --smoothing=<smoothing>  : float, optional",
    "  --bar-format=<bar_format>  : str, optional",
    "  --initial=<initial>  : int or float, optional",
    "  --position=<position>  : int, optional",
    "  --postfix=<postfix>  : dict or *, optional",
    "  --unit-divisor=<unit_divisor>  : float, optional",
    "  --write-bytes  : bool, optional",
    "  --lock-args=<lock_args>  : tuple, optional",
    "  --nrows=<nrows>  : int, optional",
    "  --colour=<colour>  : str, optional",
    "  --delay=<delay>  : float, optional",
    "  --delim=<delim>  : chr, optional",
    "  --buf-size=<buf_size>  : int, optional",
    "  --bytes  : bool, optional",
    "  --tee  : bool, optional",
    "  --update  : bool, optional",
    "  --update-to  : bool, optional",
    "  --null  : bool, optional",
    "  --manpath=<manpath>  : str, optional",
    "  --comppath=<comppath>  : str, optional",
    "  --log=<log>  : str, optional",
]


def text_stream(raw):
    return io.TextIOWrapper(raw, encoding="utf-8", newline="", write_through=True)


def run_cli(argv, data=b"", entry=main, plain=False):
    """Call `entry(fp, argv)` with `data` on stdin; what it wrote, raised and left unread."""
    out_raw, bar_raw, err_raw = io.BytesIO(), io.BytesIO(), io.BytesIO()
    stdin = text_stream(io.BytesIO(data))
    stdout, stderr = text_stream(out_raw), text_stream(err_raw)
    fp = text_stream(bar_raw)
    saved = sys.stdin, sys.stdout, sys.stderr
    sys.stdin, sys.stdout, sys.stderr = stdin, stdout, stderr
    raised = None
    try:
        try:
            entry(fp, list(argv) if plain else [COUNT, QUIET] + list(argv))
        except (Exception, SystemExit) as exc:
            raised = exc
        stdout.flush()
        stderr.flush()
        fp.flush()
        return Run(out_raw.getvalue(), bar_raw.getvalue().decode("utf-8"),
                   err_raw.getvalue().decode("utf-8"), raised, stdin.read())
    finally:
        sys.stdin, sys.stdout, sys.stderr = saved


@pytest.mark.parametrize("flag", ["-h", "--help"])
def test_help_prints_usage_and_every_option_then_exits(flag):
    res = run_cli([flag], b"a\nb\n", plain=True)
    assert isinstance(res.raised, SystemExit)
    assert res.raised.code == 0
    text = res.out.decode("utf-8")
    assert text.startswith(HELP_HEAD)
    assert [line for line in text.splitlines() if line.startswith("  --")] == OPTION_LINES
    assert res.bar == ""
    assert res.err == ""
    assert res.rest == "a\nb\n"


def test_help_through_the_package_level_main():
    res = run_cli(["--help"], entry=tqdm.main, plain=True)
    assert isinstance(res.raised, SystemExit)
    assert res.raised.code == 0
    text = res.out.decode("utf-8")
    assert text.startswith(HELP_HEAD)
    assert [line for line in text.splitlines() if line.startswith("  --")] == OPTION_LINES


@pytest.mark.parametrize("argv", [
    ["-v"],
    ["--version"],
    ["--total", "3", "-v"],
    ["--help", "--version"],
    ["--version", "--help"],
    ["--no_such_option", "--version"],
])
def test_version_prints_the_version_and_exits(argv):
    res = run_cli(argv, b"a\nb\n", plain=True)
    assert isinstance(res.raised, SystemExit)
    assert res.raised.code == 0
    assert res.out == (tqdm.__version__ + "\n").encode("utf-8")
    assert res.bar == ""
    assert res.rest == "a\nb\n"


def test_version_through_the_package_level_main():
    res = run_cli(["--version"], entry=tqdm.main, plain=True)
    assert isinstance(res.raised, SystemExit)
    assert res.raised.code == 0
    assert res.out == (tqdm.__version__ + "\n").encode("utf-8")


def test_help_wins_over_other_options():
    res = run_cli(["--total", "not_a_number", "--help"], b"a\n", plain=True)
    assert isinstance(res.raised, SystemExit)
    assert res.raised.code == 0
    assert res.out.decode("utf-8").startswith(HELP_HEAD)


@pytest.mark.parametrize("argv, bar", [
    (["--total", "3"], "\r0/3it\r2/3it\n"),
    (["--total=3"], "\r0/3it\r2/3it\n"),
    (["-total", "3"], "\r0/3it\r2/3it\n"),
    (["--total", "1e1"], "\r0/10.0it\r2/10.0it\n"),
    (["--desc", "D"], "\rD0/?it\rD2/?it\n"),
    (["--desc", "two words"], "\rtwo words0/?it\rtwo words2/?it\n"),
    (["--desc=two words", "--total", "2"], "\rtwo words0/2it\rtwo words2/2it\n"),
    (["--unit", "ln"], "\r0/?ln\r2/?ln\n"),
    (["--initial", "5"], "\r5/?it\r7/?it\n"),
    (["--initial", "2.5"], "\r2.5/?it\r4.5/?it\n"),
    (["--initial=-5"], "\r-5/?it\r-3/?it\n"),
    (["--position", "0"], "\r0/?it\r2/?it\n"),
    (["--colour", "green"], "\r0/?it\r2/?it\n"),
])
def test_valued_options_reach_the_bar(argv, bar):
    res = run_cli(argv, b"a\nb\n")
    assert res.raised is None
    assert res.out == b"a\nb\n"
    assert res.bar == bar
    assert res.err == ""


@pytest.mark.parametrize("argv", [
    ["--unit_scale"],
    ["--unit-scale"],
    ["--unit_scale", "True"],
    ["--unit-scale=True"],
])
def test_underscore_and_dash_spell_the_same_option(argv):
    data = b"a\n" * 1500
    res = run_cli(argv, data)
    assert res.raised is None
    assert res.out == data
    assert res.bar == "\r0.00/?it\r1.50k/?it\n"


def test_unit_scale_false_and_number():
    data = b"a\n" * 1500
    assert run_cli(["--unit_scale", "False"], data).bar == "\r0/?it\r1500/?it\n"
    assert run_cli(["--unit_scale", "2"], b"a\n" * 3).bar == "\r0/?it\r6/?it\n"


@pytest.mark.parametrize("argv, bar", [
    (["--leave"], "\r0/?it\r2/?it\n"),
    (["--leave", "True"], "\r0/?it\r2/?it\n"),
    (["--leave=True"], "\r0/?it\r2/?it\n"),
    (["--leave", "False"], "\r0/?it\r     \r"),
    (["--leave=False"], "\r0/?it\r     \r"),
    (["--disable"], ""),
    (["--disable", "True"], ""),
    (["--disable=False"], "\r0/?it\r2/?it\n"),
])
def test_bool_options_take_nothing_true_or_false(argv, bar):
    res = run_cli(argv, b"a\nb\n")
    assert res.raised is None
    assert res.out == b"a\nb\n"
    assert res.bar == bar


@pytest.mark.parametrize("argv, bar", [
    (["--ascii"], "\r           |\r#####5     |\n"),
    (["--ascii", "True"], "\r           |\r#####5     |\n"),
    (["--ascii", "xy"], "\rxxxxxxxxxxx|\ryyyyyxxxxxx|\n"),
])
def test_ascii_is_a_bool_or_the_characters_of_the_bar(argv, bar):
    fixed = [QUIET, "--ncols", "12", "--total", "4", "--bar_format", "{bar}|"]
    res = run_cli(fixed + argv, b"a\nb\n", plain=True)
    assert res.raised is None
    assert res.bar == bar


def test_percentage_follows_total():
    res = run_cli([QUIET, "--total", "10", "--bar_format={percentage:.0f}%"], b"a\n" * 5,
                  plain=True)
    assert res.bar == "\r0%\r50%\n"


@pytest.mark.parametrize("argv", [["--log", "INFO"], ["--log=ERROR"], ["--log", "WARNING"]])
def test_log_level_is_accepted_and_is_no_option_of_the_bar(argv):
    res = run_cli(argv, b"a\nb\n")
    assert res.raised is None
    assert res.out == b"a\nb\n"
    assert res.bar == "\r0/?it\r2/?it\n"


@pytest.mark.parametrize("name", ["no_such_option", "iterable", "gui", "out", "file", "name"])
def test_unknown_and_unsupported_options_are_key_errors(name):
    res = run_cli(["--" + name, "1"], b"a\nb\n")
    assert isinstance(res.raised, tqdm.TqdmKeyError)
    assert res.raised.args == (repr(name),)
    assert res.bar == ERROR
    assert res.out == b"a\nb\n"
    assert res.rest == ""


@pytest.mark.parametrize("argv, message", [
    (["--total", "x"], "x : int or float"),
    (["--ncols", "1.5"], "1.5 : int"),
    (["--position", "x"], "x : int"),
    (["--buf_size", "x"], "x : int"),
    (["--mininterval", "x"], "x : float"),
    (["--leave", "maybe"], "maybe : bool"),
    (["--null", "yes"], "yes : bool"),
    (["--initial", "-5"], " : int or float"),
    (["--postfix", "x"], "x : dict or *"),
    (["--delim", "ab"], "ab : chr"),
    (["--delim", r"\r\n"], r"\r\n : chr"),
    (["--delim"], " : chr"),
])
def test_values_of_the_wrong_type_are_type_errors(argv, message):
    res = run_cli(argv, b"a\nb\n", plain=True)
    assert isinstance(res.raised, tqdm.TqdmTypeError)
    assert res.raised.args == (message,)
    assert res.bar == ERROR
    assert res.out == b"a\nb\n"
    assert res.err == ""
    assert res.rest == ""


def test_error_passes_an_empty_stdin_through():
    res = run_cli(["--total", "x"], b"")
    assert isinstance(res.raised, tqdm.TqdmTypeError)
    assert res.out == b""
    assert res.bar == ERROR


@pytest.mark.parametrize("argv, bar", [
    (["foo"], "\r0/?it\r1/?it\n"),
    (["foo", "bar"], "\r0/?it\r1/?it\n"),
    (["foo", "--total", "2"], "\r0/2it\r1/2it\n"),
])
def test_leading_word_is_reported_and_the_pipe_still_runs(argv, bar):
    res = run_cli(argv + [COUNT, QUIET], b"a\n", plain=True)
    assert res.raised is None
    assert res.err == "Error:Unknown argument:foo\n" + USAGE
    assert res.out == b"a\n"
    assert res.bar == bar


def test_leading_single_dash_option_is_reported_and_still_used():
    res = run_cli(["-total", "2", COUNT, QUIET], b"a\n", plain=True)
    assert res.raised is None
    assert res.err == "Error:Unknown argument:-total\n" + USAGE
    assert res.out == b"a\n"
    assert res.bar == "\r0/2it\r1/2it\n"


def test_no_report_when_the_first_argument_is_an_option():
    res = run_cli(["--total", "2", COUNT, QUIET], b"a\n", plain=True)
    assert res.err == ""
    assert res.bar == "\r0/2it\r1/2it\n"


def test_argv_defaults_to_the_arguments_of_the_process():
    saved = sys.argv
    sys.argv = ["--version", COUNT, QUIET, "--total", "5", "--desc", "argv"]
    try:
        positional = run_cli([], b"a\nb\n", entry=lambda fp, argv: main(fp), plain=True)
        keyword = run_cli([], b"a\nb\n", entry=lambda fp, argv: tqdm.main(fp=fp, argv=None),
                          plain=True)
        given = run_cli([], b"a\nb\n", entry=lambda fp, argv: main(fp=fp, argv=[COUNT, QUIET]),
                        plain=True)
    finally:
        sys.argv = saved
    assert positional.raised is None and keyword.raised is None and given.raised is None
    assert positional.out == keyword.out == given.out == b"a\nb\n"
    assert positional.bar == "\rargv0/5it\rargv2/5it\n"
    assert keyword.bar == "\rargv0/5it\rargv2/5it\n"
    assert given.bar == "\r0/?it\r2/?it\n"


def test_a_run_after_an_error_and_after_help_is_not_affected():
    before = run_cli(["--total", "3"], b"a\nb\n")
    failed = run_cli(["--total", "x"], b"a\nb\n")
    helped = run_cli(["--help"], b"a\nb\n", plain=True)
    after = run_cli(["--total", "3"], b"a\nb\n")
    again = run_cli(["--total", "x"], b"c\n")
    assert before.raised is None and after.raised is None
    assert isinstance(failed.raised, tqdm.TqdmTypeError)
    assert isinstance(helped.raised, SystemExit)
    assert isinstance(again.raised, tqdm.TqdmTypeError)
    assert (before.out, before.bar) == (b"a\nb\n", "\r0/3it\r2/3it\n")
    assert (after.out, after.bar) == (b"a\nb\n", "\r0/3it\r2/3it\n")
    assert (failed.out, failed.bar) == (b"a\nb\n", ERROR)
    assert (again.out, again.bar) == (b"c\n", ERROR)
