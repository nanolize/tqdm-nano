import os
import sys
from warnings import warn

try:
    if 'ipykernel.zmqshell' in sys.modules:
        # qtconsole and spyder are consoles
        if any(i == 'QT_API' or i.startswith('SPYDER') for i in os.environ):
            raise ImportError("console")
        ipy = sys.modules['IPython'].get_ipython().__class__.__name__.lower()
        if 'qt' in ipy or 'spyder' in ipy:
            raise ImportError("console")
    elif 'IPython.utils._process_emscripten' not in sys.modules:  # not jupyterlite either
        raise ImportError("console")

    from .notebook import WARN_NOIPYW, IProgress
    if IProgress is None:
        from .std import TqdmWarning
        warn(WARN_NOIPYW, TqdmWarning, stacklevel=2)
        raise ImportError('ipywidgets')
except Exception:
    from .std import tqdm, trange
else:  # pragma: no cover
    from .notebook import tqdm, trange
    from .std import TqdmExperimentalWarning
    warn("Using `tqdm.autonotebook.tqdm` in notebook mode."
         " Use `tqdm.tqdm` instead to force console mode"
         " (e.g. in jupyter console)", TqdmExperimentalWarning, stacklevel=2)
__all__ = ["tqdm", "trange"]
