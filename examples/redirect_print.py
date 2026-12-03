import contextlib
import sys
from time import sleep

from tqdm import tqdm
from tqdm.contrib import DummyTqdmFile


@contextlib.contextmanager
def std_out_err_redirect_tqdm():
    """Sends stdout and stderr through `tqdm.write`; yields the original stdout for the bar."""
    orig_out_err = sys.stdout, sys.stderr
    try:
        sys.stdout, sys.stderr = map(DummyTqdmFile, orig_out_err)
        yield orig_out_err[0]
    finally:
        sys.stdout, sys.stderr = orig_out_err


def some_fun(i):
    print("Fee, fi, fo,".split()[i])


with std_out_err_redirect_tqdm() as orig_stdout:
    # dynamic_ncols: the console width is not found through the redirection
    for i in tqdm(range(3), file=orig_stdout, dynamic_ncols=True):
        some_fun(i)
        sleep(.5)

print("Done!")
