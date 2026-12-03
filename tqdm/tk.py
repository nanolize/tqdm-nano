import sys
import tkinter
import tkinter.ttk as ttk
from warnings import warn

from .gui import _meter_text
from .std import TqdmExperimentalWarning, TqdmWarning
from .std import tqdm as std_tqdm

__author__ = {"github.com/": ["richardsheridan", "casperdcl"]}
__all__ = ['tqdm_tk', 'ttkrange', 'tqdm', 'trange']


class tqdm_tk(std_tqdm):  # pragma: no cover
    """Extra keyword arguments: `grab` (take all input), `tk_parent` (parent window) and
    `cancel_callback` (adds a Cancel button; called before the bar closes)."""
    def __init__(self, *args, **kwargs):
        kwargs = kwargs.copy()
        kwargs['gui'] = True
        kwargs['disable'] = bool(kwargs.get('disable', False))
        self._warn_leave = 'leave' in kwargs
        grab = kwargs.pop('grab', False)
        tk_parent = kwargs.pop('tk_parent', None)
        self._cancel_callback = kwargs.pop('cancel_callback', None)
        super().__init__(*args, **kwargs)

        if self.disable:
            return

        if tk_parent is not None:
            self._tk_window = tkinter.Toplevel(tk_parent)
        else:
            try:
                tk_parent = tkinter._default_root
            except AttributeError:
                raise AttributeError(
                    "`tk_parent` required when using `tkinter.NoDefaultRoot()`")
            # the bar is the root window unless one exists already
            self._tk_window = tkinter.Tk() if tk_parent is None else tkinter.Toplevel()

        warn("GUI is experimental/alpha", TqdmExperimentalWarning, stacklevel=2)
        self._tk_dispatching = self._tk_dispatching_helper()

        window = self._tk_window
        window.protocol("WM_DELETE_WINDOW", self.cancel)
        window.wm_title(self.desc)
        window.wm_attributes("-topmost", 1)
        window.after(0, lambda: window.wm_attributes("-topmost", 0))
        self._tk_n_var = tkinter.DoubleVar(window, value=0)
        self._tk_text_var = tkinter.StringVar(window)
        pbar_frame = ttk.Frame(window, padding=5)
        pbar_frame.pack()
        ttk.Label(pbar_frame, textvariable=self._tk_text_var,
                  wraplength=600, anchor="center", justify="center").pack()
        self._tk_pbar = ttk.Progressbar(
            pbar_frame, variable=self._tk_n_var, length=450)
        if self.total is not None:
            self._tk_pbar.configure(maximum=self.total)
        else:
            self._tk_pbar.configure(mode="indeterminate")
        self._tk_pbar.pack()
        if self._cancel_callback is not None:
            ttk.Button(pbar_frame, text="Cancel", command=self.cancel).pack()
        if grab:
            window.grab_set()

    def close(self):
        if self.disable:
            return

        self.disable = True

        with self.get_lock():
            self._instances.remove(self)

        def _close():
            self._tk_window.after('idle', self._tk_window.destroy)
            if not self._tk_dispatching:
                self._tk_window.update()

        self._tk_window.protocol("WM_DELETE_WINDOW", _close)

        # a bar that is left stays open only while a mainloop serves its window
        if not self.leave:
            _close()
        elif not self._tk_dispatching:
            if self._warn_leave:
                warn("leave flag ignored if not in tkinter mainloop",
                     TqdmWarning, stacklevel=2)
            _close()

    def clear(self, *_, **__):
        pass

    def display(self, *_, **__):
        self._tk_n_var.set(self.n)
        self._tk_text_var.set(_meter_text(self))
        if not self._tk_dispatching:
            self._tk_window.update()

    def set_description(self, desc=None, refresh=True):
        self.set_description_str(desc, refresh)

    def set_description_str(self, desc=None, refresh=True):
        self.desc = desc
        if not self.disable:
            self._tk_window.wm_title(desc)
            if refresh and not self._tk_dispatching:
                self._tk_window.update()

    def cancel(self):
        if self._cancel_callback is not None:
            self._cancel_callback()
        self.close()

    def reset(self, total=None):
        if hasattr(self, '_tk_pbar'):
            if total is None:
                self._tk_pbar.configure(maximum=100, mode="indeterminate")
            else:
                self._tk_pbar.configure(maximum=total, mode="determinate")
        super().reset(total=total)

    @staticmethod
    def _tk_dispatching_helper():
        """Whether some thread is inside a tkinter mainloop."""
        codes = {tkinter.mainloop.__code__, tkinter.Misc.mainloop.__code__}
        for frame in sys._current_frames().values():
            while frame:
                if frame.f_code in codes:
                    return True
                frame = frame.f_back
        return False


def ttkrange(*args, **kwargs):
    return tqdm_tk(range(*args), **kwargs)


tqdm = tqdm_tk
trange = ttkrange
