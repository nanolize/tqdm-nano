"""The program examples/parallel_bars.py, run as a user runs it."""
import os
import re
import runpy
import sys
import warnings
from pathlib import Path

import pytest

from tqdm import tqdm


def run_program(name):
    root = Path(__file__).resolve().parents[3]
    path = root / "examples" / name
    if not path.exists():
        path = Path(os.getcwd()) / "examples" / name
    old_argv = sys.argv
    sys.argv = [str(path)]
    try:
        runpy.run_path(str(path), run_name="__main__")
    finally:
        sys.argv = old_argv


@pytest.mark.timeout(58)
def test_parallel_bars_sections_messages_and_bars(capsys):
    lock = tqdm.get_lock()
    try:
        with warnings.catch_warnings():
            # the program never closes its process pool
            warnings.simplefilter("ignore", ResourceWarning)
            run_program("parallel_bars.py")
    finally:
        tqdm.set_lock(lock)
    out, err = capsys.readouterr()

    # the five sections in order; "n == 6 completed" only where the workers are told to write
    assert out == ("Simple thread mapping\n"
                   "n == 6 completed\n"
                   "Simple process mapping\n"
                   "Manual nesting\n"
                   "Multi-processing\n"
                   "Multi-threading\n"
                   "n == 6 completed\n")

    # thread_map and process_map each show one bar over the nine jobs, and leave it when done
    maps = list(re.finditer(r"\r100%\|.{10}\| 9/9 \[[^\r\n\x1b]*\] *\n", err))
    assert len(maps) == 2
    assert err.startswith("\r  0%|          | 0/9 [00:00<?, ?it/s]")

    # manual nesting: the outer bar finishes its sixteen steps once
    outer = list(re.finditer(r"\r1: 100%\|.{10}\| 16/16 \[[^\r\n\x1b]*\] *\n", err))
    assert len(outer) == 1
    assert "\r1:   0%|          | 0/16 [00:00<?, ?it/s]" in err
    # an inner bar is left behind when its outer step is odd, and cleared when it is even
    left = []
    for i in range(16):
        assert "2 @ %d:   0%%|          | 0/16 [00:00<?, ?it/s]" % i in err
        if re.search(r"\r2 @ %d: 100%%\|.{10}\| 16/16 \[[^\r\n\x1b]*\] *\n" % i, err):
            left.append(i)
        if i % 2 == 0:
            assert not re.search(r"2 @ %d: [^\r\n\x1b]*\n" % i, err)
    assert left == [1, 3, 5, 7, 9, 11, 13, 15]
    assert "2 @ 16:" not in err

    # multi-threading: the workers' own bars are named after the job and its estimated time
    named = re.findall(r"#(\d+), est\. ([^:\r\n]*):", err)
    assert named
    assert {int(n) for n, _ in named} <= set(range(9))
    for _, estimate in named:
        assert re.fullmatch(r"[0-9.e+-]{4,}s", estimate)
    # each of the nine is left on a line of its own when its five thousand steps are done
    finished = re.findall(r"\r#(\d), est\. [0-9.e+-]{4,}s: 100%\|.{10}\| 5000/5000 \[[^\r\n\x1b]*\] *\n", err)
    assert sorted(set(finished)) == ["0", "1", "2", "3", "4", "5", "6", "7", "8"]

    # what the sections write to the error stream follows the order of the sections
    assert maps[0].end() <= maps[1].start()
    assert maps[1].end() <= err.index("\r1:   0%|")
    assert outer[0].end() <= err.index("#")
    assert err.index("2 @ 0:") < err.index("2 @ 15:") < outer[0].start()
