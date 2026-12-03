from functools import wraps

from tqdm.auto import tqdm


def autonext(func):
    """Starts the generator `func` returns, so that it can be sent to at once."""
    @wraps(func)
    def inner(*args, **kwargs):
        res = func(*args, **kwargs)
        next(res)
        return res
    return inner


@autonext
def tqdm_pipe(target, **tqdm_kwargs):
    """Passes on to `target` what it is sent, counting it on a bar."""
    with tqdm(**tqdm_kwargs) as pbar:
        while True:
            target.send((yield))
            pbar.update()


def source(target):
    for i in ["foo", "bar", "baz", "pythonista", "python", "py"]:
        target.send(i)
    target.close()


@autonext
def grep(pattern, target):
    while True:
        line = (yield)
        if pattern in line:
            target.send(line)


@autonext
def sink():
    while True:
        tqdm.write((yield))


if __name__ == "__main__":
    source(
        tqdm_pipe(
            grep('python',
                 sink())))
