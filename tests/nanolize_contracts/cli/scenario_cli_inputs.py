"""One input each for the command line; every case runs with its own stdin, stdout and stderr.

The bar is printed without times or rates and never between its first and last state.
"""
import io
import sys

import tqdm
from tqdm.cli import main

FIXED = ["--bar_format={desc}{n_fmt}/{total_fmt}{unit}", "--mininterval=1000"]


def text_stream(raw):
    return io.TextIOWrapper(raw, encoding="utf-8", newline="", write_through=True)


def show(argv, data, entry=main, whole=False):
    out_raw, bar_raw, err_raw = io.BytesIO(), io.BytesIO(), io.BytesIO()
    stdin = text_stream(io.BytesIO(data))
    stdout, stderr = text_stream(out_raw), text_stream(err_raw)
    fp = text_stream(bar_raw)
    saved = sys.stdin, sys.stdout, sys.stderr
    sys.stdin, sys.stdout, sys.stderr = stdin, stdout, stderr
    raised = None
    try:
        try:
            entry(fp, FIXED + argv)
        except (Exception, SystemExit) as exc:
            raised = [type(exc).__name__, [str(arg) for arg in exc.args]]
        stdout.flush()
        stderr.flush()
        fp.flush()
        out = out_raw.getvalue()
        if out == (tqdm.__version__ + "\n").encode("utf-8"):
            out = "the version and a newline"
        elif len(out) > 200 and not whole:
            out = [len(out), out[:20], out == data]
        return {"stdout": out, "progress": bar_raw.getvalue().decode("utf-8"),
                "stderr": err_raw.getvalue().decode("utf-8"), "raised": raised,
                "unread": stdin.read()}
    finally:
        sys.stdin, sys.stdout, sys.stderr = saved


def scenario_three_lines_no_options():
    return show([], b'a\nb\nc\n')


def scenario_last_line_without_newline():
    return show([], b'a\nb')


def scenario_empty_stdin_no_options():
    return show([], b'')


def scenario_crlf_lines():
    return show([], b'a\r\nb\r\n')


def scenario_delim_comma_with_trailing_delimiter():
    return show(['--delim', ','], b'a,b,c,')


def scenario_delim_comma_absent_from_input():
    return show(['--delim', ','], b'abc')


def scenario_delim_comma_only_delimiters():
    return show(['--delim', ','], b',,,')


def scenario_delim_escaped_nul_buf_size_1():
    return show(['--delim', '\\0', '--buf_size', '1'], b'a\x00b\x00c')


def scenario_delim_two_characters():
    return show(['--delim', 'ab'], b'1ab2')


def scenario_delim_double_backslash():
    return show(['--delim', '\\\\'], b'1\\2')


def scenario_delim_without_value():
    return show(['--delim'], b'1\n2\n')


def scenario_buf_size_zero_with_delim():
    return show(['--delim', ',', '--buf_size', '0'], b'a,b')


def scenario_bytes_1023_bytes():
    return show(['--bytes'], b'a' * 1023)


def scenario_bytes_one_mebibyte_total():
    return show(['--bytes', '--total', '1048576'], b'a' * 2048)


def scenario_bytes_with_unit_scale_false():
    return show(['--bytes', '--unit_scale=False'], b'a' * 1500)


def scenario_bytes_empty_stdin():
    return show(['--bytes'], b'')


def scenario_null_with_update():
    return show(['--null', '--update'], b'2\n3\n')


def scenario_update_with_blank_separated_floats():
    return show(['--update', '--delim', '\\t'], b'0.5\t0.25\t1')


def scenario_update_to_going_down():
    return show(['--update_to'], b'9\n4\n')


def scenario_update_to_with_initial():
    return show(['--update_to', '--initial', '3'], b'5\n8\n')


def scenario_update_and_update_to_together():
    return show(['--update', '--update_to'], b'1\n2\n')


def scenario_bytes_and_update_together():
    return show(['--bytes', '--update'], b'1\n2\n')


def scenario_unknown_option_with_value():
    return show(['--frobnicate', '7'], b'a\n')


def scenario_unsupported_option_file():
    return show(['--file', 'x'], b'a\n')


def scenario_total_not_a_number():
    return show(['--total', 'many'], b'a\n')


def scenario_ncols_given_a_float():
    return show(['--ncols', '1.5'], b'a\n')


def scenario_leave_given_lowercase_true():
    return show(['--leave', 'true'], b'a\n')


def scenario_leave_false():
    return show(['--leave', 'False'], b'a\nb\n')


def scenario_disable_flag():
    return show(['--disable'], b'a\nb\n')


def scenario_stray_word_after_an_option_value():
    return show(['word', '--total', '4'], b'a\nb\n')


def scenario_initial_negative_after_space():
    return show(['--initial', '-5'], b'a\n')


def scenario_initial_negative_after_equals():
    return show(['--initial=-5'], b'a\n')


def scenario_desc_with_spaces_and_unit():
    return show(['--desc', 'my label', '--unit', 'rows'], b'a\nb\n')


def scenario_option_given_twice_last_wins():
    return show(['--total', '3', '--total', '9'], b'a\n')


def scenario_total_smaller_than_input():
    return show(['--total', '1'], b'a\nb\nc\n')


def scenario_unit_scale_with_dash_spelling():
    return show(['--unit-scale'], b'a\n' * 2500)


def scenario_version_and_help_together():
    return show(['--help', '-v'], b'a\n')


def scenario_package_level_main_with_tee():
    return show(["--tee", "--delim", ";"], b"x;y", entry=tqdm.main)


def scenario_help_option_lines_only():
    res = show(["--help"], b"", whole=True)
    lines = res["stdout"].decode("utf-8").splitlines()
    return [res["raised"], res["progress"], res["stderr"],
            [line for line in lines if line.startswith("  -")]]


def scenario_same_input_three_times():
    return [show(["--delim", ","], b"a,b") for attempt in range(3)]


def scenario_valid_run_after_failed_run():
    return [show(["--total", "x"], b"a\n"), show(["--total", "2"], b"a\n")]
