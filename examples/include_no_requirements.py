# tqdm when it is installed, else a stand-in that returns its iterable
try:
    from tqdm.auto import tqdm
except ImportError:
    def tqdm(*args, **kwargs):
        if args:
            return args[0]
        return kwargs.get('iterable', None)

__all__ = ['tqdm']
