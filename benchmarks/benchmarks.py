from functools import partial


class Comparison:
    """CPU seconds an empty loop of `length` items takes under each wrapper."""
    def __init__(self, length):
        try:
            from time import process_time
            self.time = process_time
        except ImportError:
            from time import clock
            self.time = clock
        self.iterable = range(1, 1 + int(length))

    def run(self, cls):
        pbar = cls(self.iterable)
        t0 = self.time()
        all(pbar)  # pylint: disable=pointless-statement
        return self.time() - t0

    def run_by_name(self, method):
        return getattr(self, method.replace("-", "_"))()

    def no_progress(self):
        return self.run(lambda x: x)

    def tqdm_optimised(self):
        from tqdm import tqdm
        return self.run(partial(tqdm, miniters=6e5, smoothing=0))

    def tqdm(self):
        from tqdm import tqdm
        return self.run(tqdm)

    def alive_progress(self):
        from alive_progress import alive_bar

        class wrapper:
            def __init__(self, iterable):
                self.iterable = iterable

            def __iter__(self):
                with alive_bar(len(self.iterable)) as bar:
                    for i in self.iterable:
                        yield i
                        bar()

        return self.run(wrapper)

    def progressbar2(self):
        from progressbar import progressbar
        return self.run(progressbar)

    def rich(self):
        from rich.progress import track
        return self.run(track)


def _track(comparison, name, params):
    def track(method):
        return comparison.run_by_name(method)
    track.params = params
    track.param_names = [name]
    track.unit = "Seconds (lower is better)"
    return track


slow = Comparison(6e6)
track_tqdm = _track(slow, "method", ["tqdm", "tqdm-optimised", "no-progress"])
fast = Comparison(1e5)
track_alternatives = _track(
    fast, "library", ["rich", "progressbar2", "alive-progress", "tqdm"])
