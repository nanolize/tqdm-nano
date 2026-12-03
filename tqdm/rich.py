from warnings import warn

from rich.progress import (
    BarColumn, Progress, ProgressColumn, Text, TimeElapsedColumn, TimeRemainingColumn, filesize)

from .std import TqdmExperimentalWarning
from .std import tqdm as std_tqdm

__author__ = {"github.com/": ["casperdcl"]}
__all__ = ['tqdm_rich', 'trrange', 'tqdm', 'trange']


class _ScaledColumn(ProgressColumn):
    def _scale(self, base):
        """Returns the divisor for `base`, its suffix and the decimals to show."""
        if self.unit_scale:
            unit, suffix = filesize.pick_unit_and_suffix(
                base, ["", "K", "M", "G", "T", "P", "E", "Z", "Y"], self.unit_divisor)
        else:
            unit, suffix = filesize.pick_unit_and_suffix(base, [""], 1)
        return unit, suffix, 0 if unit == 1 else 1


class FractionColumn(_ScaledColumn):
    """completed/total in a common unit, e.g. '0.5/2.3 G'."""
    def __init__(self, unit_scale=False, unit_divisor=1000):
        self.unit_scale = unit_scale
        self.unit_divisor = unit_divisor
        super().__init__()

    def render(self, task):
        completed = int(task.completed)
        total = int(task.total) if task.total is not None else None
        unit, suffix, precision = self._scale(completed if total is None else total)
        total_str = "?" if total is None else f"{total/unit:,.{precision}f}"
        return Text(
            f"{completed/unit:,.{precision}f}/{total_str} {suffix}",
            style="progress.download")


class RateColumn(_ScaledColumn):
    def __init__(self, unit="", unit_scale=False, unit_divisor=1000):
        self.unit = unit
        self.unit_scale = unit_scale
        self.unit_divisor = unit_divisor
        super().__init__()

    def render(self, task):
        speed = task.speed
        if speed is None:
            return Text(f"? {self.unit}/s", style="progress.data.speed")
        unit, suffix, precision = self._scale(speed)
        return Text(f"{speed/unit:,.{precision}f} {suffix}{self.unit}/s",
                    style="progress.data.speed")


class tqdm_rich(std_tqdm):  # pragma: no cover
    """Extra keyword arguments: `progress` (the columns of `rich.progress.Progress`) and `options`
    (its keyword arguments)."""
    def __init__(self, *args, **kwargs):
        kwargs = kwargs.copy()
        kwargs['gui'] = True
        kwargs['disable'] = bool(kwargs.get('disable', False))
        progress = kwargs.pop('progress', None)
        options = kwargs.pop('options', {}).copy()
        super().__init__(*args, **kwargs)

        if self.disable:
            return

        warn("rich is experimental/alpha", TqdmExperimentalWarning, stacklevel=2)
        d = self.format_dict
        if progress is None:
            scale = {'unit_scale': d['unit_scale'], 'unit_divisor': d['unit_divisor']}
            progress = (
                "[progress.description]{task.description}"
                "[progress.percentage]{task.percentage:>4.0f}%",
                BarColumn(bar_width=None),
                FractionColumn(**scale),
                "[", TimeElapsedColumn(), "<", TimeRemainingColumn(),
                ",", RateColumn(unit=d['unit'], **scale), "]"
            )
        options.setdefault('transient', not self.leave)
        self._prog = Progress(*progress, **options)
        self._prog.__enter__()
        self._task_id = self._prog.add_task(self.desc or "", **d)

    def close(self):
        if self.disable:
            return
        self.display()  # shows the final count
        super().close()
        self._prog.__exit__(None, None, None)

    def clear(self, *_, **__):
        pass

    def display(self, *_, **__):
        if not hasattr(self, '_task_id'):
            return
        self._prog.update(self._task_id, completed=self.n, description=self.desc)

    def reset(self, total=None):
        if hasattr(self, '_prog'):
            self._prog.reset(total=total)
        super().reset(total=total)


def trrange(*args, **kwargs):
    return tqdm_rich(range(*args), **kwargs)


tqdm = tqdm_rich
trange = trrange
