import sys

__author__ = "github.com/casperdcl"
__all__ = ['tqdm_pandas']


def tqdm_pandas(tclass, **tqdm_kwargs):
    """Deprecated `tclass.pandas(**tqdm_kwargs)`; `tclass` is a tqdm class or instance."""
    from tqdm import TqdmDeprecationWarning

    is_class = isinstance(tclass, type) or getattr(tclass, '__name__', '').startswith('tqdm_')
    fp = tqdm_kwargs.get('file', None) if is_class else tclass.fp
    TqdmDeprecationWarning(
        "Please use `tqdm.pandas(...)` instead of `tqdm_pandas(%s)`."
        % ("tqdm, ..." if is_class else "tqdm(...)"),
        fp_write=getattr(fp, 'write', sys.stderr.write))
    if is_class:
        tclass.pandas(**tqdm_kwargs)
    else:
        type(tclass).pandas(deprecated_t=tclass)
