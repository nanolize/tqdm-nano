"""Monitor thread and stalled bars, with real (short) monitor intervals."""
import threading
from io import StringIO
from time import sleep

from tqdm import TMonitor, tqdm


class SignalIO(StringIO):
    """Text stream that tells when something was written to it"""
    def __init__(self):
        super().__init__()
        self.written = threading.Event()

    def write(self, s):
        res = super().write(s)
        self.written.set()
        return res


def stop_running_monitor():
    """Stop the monitor thread the class holds, if any"""
    monitor = tqdm.monitor
    if monitor is not None:
        monitor.exit()


def test_monitor_thread():
    monitor = TMonitor(tqdm, 10)
    # Test if alive, then killed
    try:
        assert monitor.report()
    finally:
        monitor.exit()
    assert not monitor.report()
    assert not monitor.is_alive()


def test_monitoring_and_cleanup():
    """Test for stalled tqdm instance and monitor deletion"""
    assert tqdm.monitor_interval == 10
    maxinterval = 0.05
    total = 1000
    out = SignalIO()
    stop_running_monitor()
    # the bar's own monitor wakes at once instead of every 10 s
    tqdm.monitor_interval = maxinterval / 5
    try:
        with tqdm(total=total, miniters=500, mininterval=0.1, maxinterval=maxinterval,
                  file=out) as t:
            monitor = t.monitor  # the one the bar started
            # Do a lot of iterations in a small timeframe
            # (smaller than monitor interval)
            t.update(500)
            # check that our fixed miniters is still there
            assert t.miniters <= 500
            # Then do 1 it and stall, so that monitor kicks in
            out.written.clear()
            t.update(1)
            # the monitor refreshes the bar it corrected
            assert out.written.wait(20)
            with tqdm.get_lock():  # monitor finished its round
                assert t.miniters == 1  # check that monitor corrected miniters

            # Try again but already at miniters = 1 so nothing will be done
            t.update(2)
            sleep(maxinterval * 2)
            with tqdm.get_lock():
                assert t.miniters == 1
        assert monitor.report()
        assert monitor.get_instances() == []
        monitor.exit()
        assert not monitor.report()
    finally:
        tqdm.monitor_interval = 10
        stop_running_monitor()


def test_monitoring_multi():
    """Test on multiple bars, one not needing miniters adjustment"""
    assert tqdm.monitor_interval == 10
    maxinterval = 0.05
    total = 1000
    out1 = SignalIO()
    out2 = SignalIO()
    stop_running_monitor()
    # the bars' own monitor wakes at once instead of every 10 s
    tqdm.monitor_interval = maxinterval / 5
    try:
        with tqdm(total=total, miniters=500, mininterval=0.1, maxinterval=maxinterval,
                  file=out1) as t1:
            # Set high maxinterval for t2 so monitor does not need to adjust it
            with tqdm(total=total, miniters=500, mininterval=0.1, maxinterval=1E5,
                      file=out2) as t2:
                # Do a lot of iterations in a small timeframe
                t1.update(500)
                t2.update(500)
                assert t1.miniters <= 500
                assert t2.miniters == 500
                # Then do 1 it and stall, so that monitor kicks in
                out1.written.clear()
                t1.update(1)
                t2.update(1)
                # Wait for the monitor to get out of sleep and update tqdm
                assert out1.written.wait(20)
                with tqdm.get_lock():  # monitor finished its round over both bars
                    assert t1.miniters == 1  # check that monitor corrected miniters
                    assert t2.miniters == 500  # check that t2 was not adjusted
    finally:
        tqdm.monitor_interval = 10
        stop_running_monitor()
