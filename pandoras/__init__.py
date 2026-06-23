"""Pandoras 🐼🎭 — Undo/Redo-capable drop-in for :mod:`pandas`.

Importing pandoras re-exports the public pandas API and overrides only
``DataFrame`` with :class:`~pandoras.pandoras.PandorasDataFrame`, so::

    import pandoras as pd

    df = pd.DataFrame({"A": [1, 2, 3]})

behaves like pandas but with ``undo`` / ``redo`` support. Unlike earlier
versions, this no longer mutates the real ``pandas`` package or hijacks
``sys.modules`` — it has no global side effects on the rest of the process.
"""

from pandas import *  # noqa: F401,F403  re-export the pandas public API

from .pandoras import PandorasDataFrame

# Override the pandas ``DataFrame`` name within the pandoras namespace only.
DataFrame = PandorasDataFrame

__all__ = ["DataFrame", "PandorasDataFrame"]
