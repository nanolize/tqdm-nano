"""Pipe mode of the command line: stdin to stdout, progress on the file given as `fp`.

Every run gets its own stdin, stdout and progress stream. The bar is printed with a
`--bar_format` that holds no time or rate and with a `--mininterval` no run reaches, so that
it shows the start and the final count and nothing in between.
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


def test_lines_are_passed_through_and_counted():
    res = run_cli([], b"a\nb\nc\n")
    assert res.raised is None
    assert res.out == b"a\nb\nc\n"
    assert res.bar == "\r0/?it\r3/?it\n"
    assert res.err == ""
    assert res.rest == ""


def test_last_line_without_newline_counts_as_a_line():
    res = run_cli([], b"a\nb\nc")
    assert res.out == b"a\nb\nc"
    assert res.bar == "\r0/?it\r3/?it\n"


def test_single_line():
    res = run_cli([], b"only\n")
    assert res.out == b"only\n"
    assert res.bar == "\r0/?it\r1/?it\n"


def test_empty_stdin_writes_nothing_and_counts_zero():
    res = run_cli([], b"")
    assert res.raised is None
    assert res.out == b""
    assert res.bar == "\r0/?it\r0/?it\n"


def test_binary_input_is_passed_through_unchanged():
    data = b"\xff\xfe\x00\n\x80\r\n\n"
    res = run_cli([], data)
    assert res.out == data
    assert res.bar == "\r0/?it\r3/?it\n"


def test_every_line_is_shown_without_minimum_interval():
    res = run_cli([COUNT, "--mininterval", "0", "--miniters", "1"], b"a\nb\nc\n", plain=True)
    assert res.out == b"a\nb\nc\n"
    assert res.bar == "\r0/?it\r1/?it\r2/?it\r3/?it\r3/?it\n"


def test_default_bar_reports_count_and_rate():
    res = run_cli(["--total", "2", "--ascii"], b"a\nb\n", plain=True)
    assert res.out == b"a\nb\n"
    last = res.bar.split("\r")[-1]
    assert last.startswith("100%|##########| 2/2 [")
    assert last.endswith("it/s]\n")


@pytest.mark.parametrize("data, count", [
    (b"a,b,c", 3),
    (b"a,b,c,", 3),
    (b"abc", 1),
    (b",", 1),
    (b",,", 2),
    (b"a\nb\n,c\n", 2),
    (b"", 0),
])
def test_delim_counts_delimited_items(data, count):
    res = run_cli(["--delim", ","], data)
    assert res.raised is None
    assert res.out == data
    assert res.bar == "\r0/?it\r%d/?it\n" % count


@pytest.mark.parametrize("delim, data", [
    (r"\0", b"a\x00b\x00c"),
    (r"\t", b"a\tb\tc"),
    (r"\x41", b"1A2A3"),
    (r"\n", b"1\n2\n3"),
    ("D", b"1D2D3D"),
])
def test_delim_takes_a_character_or_an_escape(delim, data):
    res = run_cli(["--delim", delim], data)
    assert res.raised is None
    assert res.out == data
    assert res.bar == "\r0/?it\r3/?it\n"


@pytest.mark.parametrize("buf_size", ["1", "2", "3", "64", "256"])
def test_buf_size_does_not_change_the_result(buf_size):
    data = b"ab,cd,,ef,g"
    res = run_cli(["--delim", ",", "--buf_size", buf_size], data)
    assert res.out == data
    assert res.bar == "\r0/?it\r5/?it\n"


def test_buf_size_with_equals_sign_and_dash():
    data = b"x;y;z;"
    res = run_cli(["--delim=;", "--buf-size=2"], data)
    assert res.out == data
    assert res.bar == "\r0/?it\r3/?it\n"


def test_input_longer_than_the_buffer_with_delim():
    data = b",".join(b"%d" % i for i in range(500))
    res = run_cli(["--delim", ",", "--buf_size", "7"], data)
    assert res.out == data
    assert res.bar == "\r0/?it\r500/?it\n"


@pytest.mark.parametrize("size, shown", [
    (0, "0.00"),
    (5, "5.00"),
    (1000, "0.98k"),
    (1024, "1.00k"),
    (2560, "2.50k"),
])
def test_bytes_counts_bytes_scaled_by_1024_with_unit_b(size, shown):
    data = b"a" * size
    res = run_cli(["--bytes"], data)
    assert res.raised is None
    assert res.out == data
    assert res.bar == "\r0.00/?B\r%s/?B\n" % shown


def test_bytes_ignores_lines_and_delim():
    data = b"a,b\nc,d\n"
    res = run_cli(["--bytes", "--delim", ","], data)
    assert res.out == data
    assert res.bar == "\r0.00/?B\r8.00/?B\n"


def test_bytes_defaults_give_way_to_given_options():
    data = b"a" * 1000
    assert run_cli(["--bytes", "--unit_scale", "False"], data).bar == "\r0/?B\r1000/?B\n"
    assert run_cli(["--bytes", "--unit_divisor", "1000"], data).bar == "\r0.00/?B\r1.00k/?B\n"
    assert run_cli(["--bytes", "--unit", "c"], data).bar == "\r0.00/?c\r0.98k/?c\n"


def test_bytes_with_total_and_small_buffer():
    data = b"a" * 1024
    res = run_cli(["--bytes=True", "--total", "2048", "--buf_size", "100"], data)
    assert res.out == data
    assert res.bar == "\r0.00/2.00kB\r1.00k/2.00kB\n"


def test_bytes_false_counts_lines():
    res = run_cli(["--bytes=False"], b"ab\ncd\n")
    assert res.out == b"ab\ncd\n"
    assert res.bar == "\r0/?it\r2/?it\n"


def test_null_discards_the_input_and_still_counts():
    res = run_cli(["--null"], b"a\nb\n")
    assert res.raised is None
    assert res.out == b""
    assert res.bar == "\r0/?it\r2/?it\n"
    assert res.rest == ""


def test_null_with_delim_and_with_bytes():
    res = run_cli(["--null", "--delim", ","], b"a,b,c")
    assert res.out == b""
    assert res.bar == "\r0/?it\r3/?it\n"
    res = run_cli(["--null", "--bytes"], b"a,b,c")
    assert res.out == b""
    assert res.bar == "\r0.00/?B\r5.00/?B\n"


def test_null_false_keeps_the_output():
    res = run_cli(["--null", "False"], b"a\nb\n")
    assert res.out == b"a\nb\n"


def test_tee_writes_the_input_to_the_progress_stream_too():
    res = run_cli(["--tee"], b"a\nb\n")
    assert res.raised is None
    assert res.out == b"a\nb\n"
    assert res.bar == "\r0/?it\r     \ra\n\r0/?it\r     \rb\n\r0/?it\r2/?it\n"


def test_tee_with_delim_and_with_bytes():
    res = run_cli(["--tee", "--delim", ","], b"a,b")
    assert res.out == b"a,b"
    assert res.bar == "\r0/?it\r     \ra,\r0/?it\r     \rb\r1/?it\r2/?it\n"
    res = run_cli(["--tee", "--bytes"], b"a,b")
    assert res.out == b"a,b"
    assert res.bar == "\r0.00/?B\r       \ra,b\r0.00/?B\r3.00/?B\n"


def test_tee_with_null_shows_the_input_on_the_progress_stream_only():
    res = run_cli(["--tee", "--null"], b"a\nb\n")
    assert res.out == b""
    assert res.bar == "\r0/?it\r     \ra\n\r0/?it\r     \rb\n\r0/?it\r2/?it\n"


def test_without_tee_the_progress_stream_holds_no_input():
    res = run_cli([], b"payload\n")
    assert "payload" not in res.bar


@pytest.mark.parametrize("data, shown", [
    (b"1\n2\n3\n", "6"),
    (b"10\n", "10"),
    (b"1\n-1\n2.5\n", "2.5"),
    (b"0.5\n0.25", "0.75"),
    (b"", "0"),
])
def test_update_adds_each_number_read(data, shown):
    res = run_cli(["--update"], data)
    assert res.raised is None
    assert res.out == data
    assert res.bar == "\r0/?it\r%s/?it\n" % shown


@pytest.mark.parametrize("data, shown", [
    (b"1\n5\n7\n", "7"),
    (b"4\n2\n", "2"),
    (b"1.5\n3.5\n", "3.5"),
    (b"", "0"),
])
def test_update_to_sets_the_count_to_each_number_read(data, shown):
    res = run_cli(["--update_to"], data)
    assert res.raised is None
    assert res.out == data
    assert res.bar == "\r0/?it\r%s/?it\n" % shown


def test_update_to_is_also_spelled_with_a_dash_and_takes_total():
    res = run_cli(["--update-to", "--total", "10"], b"1\n5\n7\n")
    assert res.out == b"1\n5\n7\n"
    assert res.bar == "\r0/10it\r7/10it\n"


def test_update_and_update_to_with_delim():
    res = run_cli(["--update", "--delim", ","], b"1,2,3.5")
    assert res.out == b"1,2,3.5"
    assert res.bar == "\r0/?it\r6.5/?it\n"
    res = run_cli(["--update", "--delim", ","], b"1,2,3,")
    assert res.out == b"1,2,3,"
    assert res.bar == "\r0/?it\r6/?it\n"
    res = run_cli(["--update_to", "--delim", ","], b"1,2,9,")
    assert res.out == b"1,2,9,"
    assert res.bar == "\r0/?it\r9/?it\n"
    res = run_cli(["--update_to", "--delim", ",", "--buf_size", "1"], b"12,3")
    assert res.out == b"12,3"
    assert res.bar == "\r0/?it\r3/?it\n"


def test_update_false_counts_lines():
    res = run_cli(["--update=False"], b"4\n2\n")
    assert res.out == b"4\n2\n"
    assert res.bar == "\r0/?it\r2/?it\n"


@pytest.mark.parametrize("argv", [
    ["--update", "--update_to"],
    ["--bytes", "--update"],
    ["--bytes", "--update_to"],
    ["--bytes", "--update", "--update-to"],
])
def test_only_one_of_bytes_update_and_update_to(argv):
    res = run_cli(argv, b"4\n2\n")
    assert isinstance(res.raised, tqdm.TqdmKeyError)
    assert res.raised.args == ("Can only have one of --bytes --update --update_to",)
    assert res.bar == "\nError:\nUsage:\n  tqdm [--help | options]\n"
    assert res.out == b"4\n2\n"
    assert res.rest == ""


def test_one_of_the_three_switched_off_is_no_conflict():
    res = run_cli(["--bytes=False", "--update", "--update_to=False"], b"4\n2\n")
    assert res.raised is None
    assert res.bar == "\r0/?it\r6/?it\n"


def test_runs_do_not_depend_on_each_other():
    first = run_cli(["--delim", ","], b"a,b,c")
    failed = run_cli(["--update", "--update_to"], b"1\n")
    second = run_cli(["--delim", ","], b"a,b,c")
    lines = run_cli([], b"a,b,c\n")
    assert isinstance(failed.raised, tqdm.TqdmKeyError)
    assert first.raised is None and second.raised is None
    assert (first.out, first.bar) == (b"a,b,c", "\r0/?it\r3/?it\n")
    assert (second.out, second.bar) == (b"a,b,c", "\r0/?it\r3/?it\n")
    assert (lines.out, lines.bar) == (b"a,b,c\n", "\r0/?it\r1/?it\n")


def test_package_level_main_is_the_same_command_line():
    res = run_cli(["--delim", ",", "--total", "4"], b"a,b,c", entry=tqdm.main)
    assert res.raised is None
    assert res.out == b"a,b,c"
    assert res.bar == "\r0/4it\r3/4it\n"
    res = run_cli(["--bytes", "--null"], b"abc", entry=tqdm.main)
    assert res.out == b""
    assert res.bar == "\r0.00/?B\r3.00/?B\n"
