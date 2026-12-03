import atexit
from threading import Event, Thread, current_thread
from time import time
from warnings import warn

__all__ = ["TMonitor", "TqdmSynchronisationWarning"]


class TqdmSynchronisationWarning(RuntimeWarning):
    pass


class TMonitor(Thread):
    """Daemon thread that every `sleep_interval` seconds refreshes the bars not printed for `maxinterval`."""
    _test = {}  # tests replace "time" and "Event" here

    def __init__(self, tqdm_cls, sleep_interval):
        super().__init__(name="tqdm_monitor")
        self.daemon = True
        self.woken = 0
        self.tqdm_cls = tqdm_cls
        self.sleep_interval = sleep_interval
        self._time = self._test.get("time", time)
        self.was_killed = self._test.get("Event", Event)()
        atexit.register(self._atexit_signal)
        self.start()

    def _atexit_signal(self):
        self.was_killed.set()

    def exit(self):
        self.was_killed.set()
        if self is not current_thread():
            self.join()
        return self.report()

    def get_instances(self):
        return [i for i in self.tqdm_cls._instances.copy() if hasattr(i, 'start_t')]

    def run(self):
        cur_t = self._time()
        while True:
            self.woken = cur_t
            self.was_killed.wait(self.sleep_interval)
            if self.was_killed.is_set():
                return
            with self.tqdm_cls.get_lock():
                cur_t = self._time()
                instances = self.get_instances()
                for instance in instances:
                    if self.was_killed.is_set():
                        return
                    if (instance.miniters > 1
                            and cur_t - instance.last_print_t >= instance.maxinterval):
                        instance.miniters = 1
                        instance.refresh(nolock=True)
                    del instance  # keep no reference that would delay the bar's __del__
                if instances != self.get_instances():  # pragma: nocover
                    warn("Set changed size during iteration"
                         " (see https://github.com/tqdm/tqdm/issues/481)",
                         TqdmSynchronisationWarning, stacklevel=2)
                del instances

    def report(self):
        return not self.was_killed.is_set()
