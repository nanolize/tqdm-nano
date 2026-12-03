"""Stands for tests/tests_main.py::test_main_import: `python -m tqdm` run as a program."""
import runpy
import sys
import warnings


def test_main_import(capsysbinary):
    N = 123
    lines = [str(i).encode() for i in range(N)]
    saved_stdin, saved_argv = sys.stdin, sys.argv
    sys.stdin = lines
    sys.argv = ['', '--desc', 'Test CLI import', '--ascii', 'True', '--unit_scale', 'True']
    try:
        with warnings.catch_warnings():
            # runpy's own note when another test has imported the program as a module before
            warnings.filterwarnings(
                "ignore", message=".*found in sys.modules.*", category=RuntimeWarning)
            runpy.run_module("tqdm", run_name="__main__")
    finally:
        sys.stdin, sys.argv = saved_stdin, saved_argv
    out, _ = capsysbinary.readouterr()
    assert out == b"".join(lines)
