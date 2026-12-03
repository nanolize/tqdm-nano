"""Closing, deprecated gui mode, redirected output, external writes, auto, delay."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from pytest import mark, raises

from tqdm import TMonitor, TqdmDeprecationWarning, auto, autonotebook, tqdm, trange
from tqdm.contrib import DummyTqdmFile


def read_err(capsys):
    out, err = capsys.readouterr()
    assert not out, f"Expected no stdout, got: {out}"
    return err


def test_close(capsys):
    monitor = TMonitor(tqdm, 10)  # counts the bars that exist
    try:
        # With `leave`
        progressbar = tqdm(total=3, miniters=10)
        progressbar.update(3)
        assert '| 3/3 ' not in read_err(capsys)  # Should be blank
        assert len(monitor.get_instances()) == 1
        progressbar.close()
        assert len(monitor.get_instances()) == 0
        assert '| 3/3 ' in read_err(capsys)

        # Without `leave`
        progressbar = tqdm(total=3, miniters=10, leave=False)
        progressbar.update(3)
        progressbar.close()
        assert '| 3/3 ' not in read_err(capsys)  # Should be blank

        # With all updates
        with tqdm(total=3, miniters=0, mininterval=0, leave=True) as progressbar:
            assert len(monitor.get_instances()) == 1
            progressbar.update(3)
            res = read_err(capsys)
            assert '| 3/3 ' in res  # Should be blank
            assert '\n' not in res
        # close() called
        assert len(monitor.get_instances()) == 0
    finally:
        monitor.exit()

    exres = res.rsplit(', ', 1)[0]
    res += read_err(capsys)
    assert res[-1] == '\n'
    assert res.startswith(exres)


@mark.parametrize("consume", [lambda t: t.update(1), list], ids=["update", "iter"])
def test_deprecated_gui(capsys, consume):
    """Test `gui=True` requires overriding `__iter__()` and `update()`"""
    t = tqdm(range(3), total=3, gui=True, miniters=1, mininterval=0)
    assert not hasattr(t, "sp")  # StatusPrinter iff gui is disabled
    try:
        with raises(TqdmDeprecationWarning):
            consume(t)
        assert ('Please use `tqdm.gui.tqdm(...)` instead of `tqdm(..., gui=True)`'
                in read_err(capsys))
    finally:
        t.close()


def test_file_redirection():
    # Redirect stdout/stderr to tqdm.write()
    tmp_file = StringIO()
    dummy = DummyTqdmFile(tmp_file)
    with redirect_stdout(dummy), redirect_stderr(dummy):
        with tqdm(total=3) as pbar:
            print("Such fun")
            pbar.update(1)
            print("Such", "fun")
            pbar.update(1)
            print("Such ", end="")
            print("fun")
            pbar.update(1)
    res = tmp_file.getvalue()
    assert res.count("Such fun\n") == 3
    assert "0/3" in res
    assert "3/3" in res


def test_external_write():
    # Redirect stdout to tqdm.write()
    tmp_file = StringIO()
    for _ in trange(3, file=tmp_file):
        with tqdm.external_write_mode(file=tmp_file):
            tmp_file.write("Such fun\n")
    res = tmp_file.getvalue()
    assert res.count("Such fun\n") == 3
    assert "0/3" in res
    assert "3/3" in res


@mark.parametrize("module", [auto, autonotebook], ids=['auto', 'autonotebook'])
def test_auto(module):
    with module.tqdm(total=10) as t:
        assert len(t) == 10
    with module.trange(1337) as t:
        assert len(t) == 1337


def test_delay(capsys):
    # nothing is shown before the delay has passed
    t = tqdm(total=2, leave=True, delay=3)
    t.update(1)
    assert not read_err(capsys)
    t.close()
    assert not read_err(capsys)

    # once the delay has passed, an update is shown
    t = tqdm(total=2, leave=True, delay=1e-9, mininterval=0)
    assert not read_err(capsys)
    t.update(1)
    t.update(1)
    assert '| 2/2 ' in read_err(capsys)
    t.close()
    assert '| 2/2 ' in read_err(capsys)
