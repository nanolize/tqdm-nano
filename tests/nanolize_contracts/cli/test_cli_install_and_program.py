"""--manpath and --comppath, and the program `python -m tqdm` (tqdm/__main__.py)."""
import io
import pkgutil
import re
import runpy
import sys
import warnings

import pytest

import tqdm
from tqdm.cli import main

COMPLETED = {"--help", "--desc", "--total", "--leave", "--ncols", "--ascii", "--dynamic_ncols",
             "--position", "--bytes", "--nrows", "--delim", "--manpath", "--comppath"}


def text_stream(raw):
    return io.TextIOWrapper(raw, encoding="utf-8", newline="", write_through=True)


def call(entry, data=b"", argv=None):
    """Run `entry()` with `data` on stdin and `argv` as the process arguments."""
    out_raw = io.BytesIO()
    stdin, stdout = text_stream(io.BytesIO(data)), text_stream(out_raw)
    saved = sys.stdin, sys.stdout, sys.argv
    sys.stdin, sys.stdout = stdin, stdout
    if argv is not None:
        sys.argv = argv
    raised = None
    try:
        try:
            entry()
        except (Exception, SystemExit) as exc:
            raised = exc
        stdout.flush()
        return out_raw.getvalue(), raised, stdin.read()
    finally:
        sys.stdin, sys.stdout, sys.argv = saved


def program():
    with warnings.catch_warnings():
        # runpy's own note when the program was imported as a module before
        warnings.filterwarnings(
            "ignore", message=".*found in sys.modules.*", category=RuntimeWarning)
        runpy.run_module("tqdm", run_name="__main__")


@pytest.mark.parametrize("entry", [main, tqdm.main])
def test_manpath_copies_the_man_page_and_exits(tmp_path, entry):
    out, raised, rest = call(lambda: entry(argv=["--manpath", str(tmp_path)]), b"a\nb\n")
    assert isinstance(raised, SystemExit)
    assert raised.code == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["tqdm.1"]
    page = (tmp_path / "tqdm.1").read_bytes()
    assert page == pkgutil.get_data("tqdm", "tqdm.1")
    assert page.startswith(b'.TH "TQDM" "1"')
    assert out == b""
    assert rest == "a\nb\n"


def test_comppath_copies_the_completion_script_and_exits(tmp_path):
    out, raised, rest = call(lambda: main(argv=["--comppath=" + str(tmp_path)]), b"a\nb\n")
    assert isinstance(raised, SystemExit)
    assert raised.code == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["tqdm_completion.sh"]
    script = (tmp_path / "tqdm_completion.sh").read_bytes()
    assert script == pkgutil.get_data("tqdm", "completion.sh")
    words = set(re.split(r"[\s'|)(]+", script.decode("utf-8")))
    assert COMPLETED <= words
    assert out == b""
    assert rest == "a\nb\n"


def test_both_paths_at_once_and_existing_files_are_replaced(tmp_path):
    man, comp = tmp_path / "man", tmp_path / "comp"
    man.mkdir()
    comp.mkdir()
    (man / "tqdm.1").write_bytes(b"stale")
    (comp / "tqdm_completion.sh").write_bytes(b"stale")
    argv = ["--comppath", str(comp), "--manpath", str(man), "--total", "3"]
    for attempt in range(2):
        out, raised, rest = call(lambda: main(io.StringIO(), argv), b"a\n")
        assert isinstance(raised, SystemExit)
        assert raised.code == 0
        assert (out, rest) == (b"", "a\n")
        assert (man / "tqdm.1").read_bytes() == pkgutil.get_data("tqdm", "tqdm.1")
        assert (comp / "tqdm_completion.sh").read_bytes() == pkgutil.get_data(
            "tqdm", "completion.sh")
    assert sorted(p.name for p in man.iterdir()) == ["tqdm.1"]
    assert sorted(p.name for p in comp.iterdir()) == ["tqdm_completion.sh"]


def test_nothing_is_copied_when_an_option_is_wrong_or_version_is_asked(tmp_path):
    fp = io.StringIO()
    out, raised, rest = call(lambda: main(fp, ["--manpath", str(tmp_path), "--nope"]), b"a\n")
    assert isinstance(raised, tqdm.TqdmKeyError)
    assert fp.getvalue() == "\nError:\nUsage:\n  tqdm [--help | options]\n"
    assert out == b"a\n"
    out, raised, rest = call(lambda: main(fp, ["--comppath", str(tmp_path), "-v"]), b"a\n")
    assert isinstance(raised, SystemExit)
    assert out == (tqdm.__version__ + "\n").encode("utf-8")
    assert list(tmp_path.iterdir()) == []


def test_program_pipes_stdin_to_stdout():
    data = b"a\nb\nc\n"
    out, raised, rest = call(program, data, ["tqdm", "--desc", "prog", "--ascii"])
    assert raised is None
    assert out == data
    assert rest == ""


def test_program_reads_its_options_after_the_program_name():
    out, raised, rest = call(program, b"a,b,c", ["--version", "--delim", ",", "--null"])
    assert raised is None
    assert out == b""
    assert rest == ""
    out, raised, rest = call(program, b"a,b,c", ["--null", "--bytes"])
    assert raised is None
    assert out == b"a,b,c"


@pytest.mark.parametrize("flag", ["-v", "--version"])
def test_program_prints_the_version(flag):
    out, raised, rest = call(program, b"a\n", ["tqdm", flag])
    assert isinstance(raised, SystemExit)
    assert raised.code == 0
    assert out == (tqdm.__version__ + "\n").encode("utf-8")
    assert rest == "a\n"


def test_program_prints_help():
    out, raised, rest = call(program, b"a\n", ["tqdm", "--help"])
    assert isinstance(raised, SystemExit)
    assert raised.code == 0
    text = out.decode("utf-8")
    assert text.startswith(
        "Usage:\n  tqdm [--help | options]\n\nOptions:\n"
        "  -h, --help     Print this help and exit.\n"
        "  -v, --version  Print version and exit.\n")
    assert "\n  --delim=<delim>  : chr, optional\n" in text
    assert "\n  --update-to  : bool, optional\n" in text


def test_program_fails_on_an_unknown_option_after_passing_stdin_through():
    out, raised, rest = call(program, b"a\nb\n", ["tqdm", "--no_such_option", "1"])
    assert isinstance(raised, tqdm.TqdmKeyError)
    assert raised.args == ("'no_such_option'",)
    assert out == b"a\nb\n"


def test_program_installs_the_man_page(tmp_path):
    out, raised, rest = call(program, b"a\n", ["tqdm", "--manpath", str(tmp_path)])
    assert isinstance(raised, SystemExit)
    assert raised.code == 0
    assert (tmp_path / "tqdm.1").read_bytes() == pkgutil.get_data("tqdm", "tqdm.1")
    assert (out, rest) == (b"", "a\n")
