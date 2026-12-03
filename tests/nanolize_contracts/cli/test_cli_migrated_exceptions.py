"""Stands for tests/tests_main.py::test_exceptions, with the errors taken from `tqdm`."""
import sys
from os import linesep

from pytest import raises

from tqdm import TqdmKeyError, TqdmTypeError
from tqdm.cli import main


def norm(bytestr):
    """Normalise line endings."""
    return bytestr if linesep == "\n" else bytestr.replace(linesep.encode(), b"\n")


def test_exceptions(capsysbinary):
    N = 123
    saved_stdin = sys.stdin
    sys.stdin = [str(i) + '\n' for i in range(N)]
    try:
        IN_DATA = ''.join(sys.stdin).encode()

        with raises(TqdmKeyError, match="bad_arg_u_ment"):
            main(sys.stderr, argv=['-ascii', '-unit_scale', '--bad_arg_u_ment', 'foo'])
        out, _ = capsysbinary.readouterr()
        assert norm(out) == IN_DATA

        with raises(TqdmTypeError, match="invalid_bool_value"):
            main(sys.stderr, argv=['-ascii', '-unit_scale', 'invalid_bool_value'])
        out, _ = capsysbinary.readouterr()
        assert norm(out) == IN_DATA

        with raises(TqdmTypeError, match="invalid_int_value"):
            main(sys.stderr, argv=['-ascii', '--total', 'invalid_int_value'])
        out, _ = capsysbinary.readouterr()
        assert norm(out) == IN_DATA

        with raises(TqdmKeyError, match="Can only have one of --"):
            main(sys.stderr, argv=['--update', '--update_to'])
        out, _ = capsysbinary.readouterr()
        assert norm(out) == IN_DATA

        # test SystemExits
        for i in ('-h', '--help', '-v', '--version'):
            with raises(SystemExit):
                main(argv=[i])
    finally:
        sys.stdin = saved_stdin
