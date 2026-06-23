"""PandorasDataFrame: a pandas DataFrame with undo/redo for in-place edits."""

import logging
from collections import deque

import pandas as pd
import pyarrow as pa

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())

# Methods whose in-place form mutates the frame and is therefore tracked.
_TRACKED_METHODS = (
    "drop",
    "rename",
    "replace",
    "reset_index",
    "set_index",
    "fillna",
    "dropna",
    "sort_values",
    "sort_index",
)


class PandorasDataFrame(pd.DataFrame):
    """A :class:`pandas.DataFrame` that can undo/redo in-place mutations.

    Before any tracked in-place operation, the current state is snapshotted as
    an Apache Arrow table and pushed onto an undo stack. :meth:`undo` restores
    the previous state (pushing the current one onto a redo stack) and
    :meth:`redo` reverses an undo.

    Only the ``inplace=True`` form of a tracked method records history; the
    non-mutating form returns a new frame and leaves history untouched.

    Tracked methods: ``drop``, ``rename``, ``replace``, ``reset_index``,
    ``set_index``, ``fillna``, ``dropna``, ``sort_values``, ``sort_index``.

    Parameters
    ----------
    max_history:
        Maximum number of undo (and redo) steps to retain. Must be ``>= 1``.
    """

    _metadata = ["_history", "_future", "_max_history"]

    def __init__(self, *args, max_history=10, **kwargs):
        if max_history < 1:
            raise ValueError("max_history must be >= 1")
        super().__init__(*args, **kwargs)
        self._max_history = max_history
        self._history = deque(maxlen=max_history)  # past states (undo stack)
        self._future = deque(maxlen=max_history)  # undone states (redo stack)

    # -- pandas plumbing ----------------------------------------------------
    def __finalize__(self, other, method=None, **kwargs):
        """Carry independent copies of the history onto derived frames."""
        super().__finalize__(other, method=method, **kwargs)
        if isinstance(other, PandorasDataFrame):
            self._max_history = other._max_history
            self._history = deque(other._history, maxlen=other._max_history)
            self._future = deque(other._future, maxlen=other._max_history)
        return self

    # -- snapshot helpers ---------------------------------------------------
    def _snapshot(self):
        """Return an Arrow snapshot of the current data."""
        return pa.Table.from_pandas(self, preserve_index=True)

    def _store_state(self):
        """Push the current state onto the undo stack and reset redo."""
        self._history.append(self._snapshot())
        self._future.clear()

    def _restore_state(self, table):
        """Replace the underlying data with ``table``, preserving history."""
        restored = table.to_pandas()
        for key, value in restored.__dict__.items():
            if key not in self._metadata:
                self.__dict__[key] = value

    # -- public API ---------------------------------------------------------
    def undo(self):
        """Revert to the previous state, if any. Returns ``self``."""
        if not self._history:
            logger.warning("No more undo steps available.")
            return self
        self._future.append(self._snapshot())
        self._restore_state(self._history.pop())
        return self

    def redo(self):
        """Re-apply the most recently undone state, if any. Returns ``self``."""
        if not self._future:
            logger.warning("No more redo steps available.")
            return self
        self._history.append(self._snapshot())
        self._restore_state(self._future.pop())
        return self

    @property
    def history_size(self):
        """Number of stored undo steps."""
        return len(self._history)

    @property
    def future_size(self):
        """Number of stored redo steps."""
        return len(self._future)

    def clear_history(self):
        """Clear both the undo and redo stacks."""
        self._history.clear()
        self._future.clear()


def _make_tracked(name):
    """Build an override of ``pd.DataFrame.<name>`` that snapshots on inplace."""
    parent = getattr(pd.DataFrame, name)

    def tracked(self, *args, **kwargs):
        if kwargs.get("inplace", False):
            self._store_state()
        return parent(self, *args, **kwargs)

    tracked.__name__ = name
    tracked.__qualname__ = f"{PandorasDataFrame.__name__}.{name}"
    tracked.__doc__ = (
        f"Tracked override of ``pandas.DataFrame.{name}``: snapshots state "
        f"before the call when ``inplace=True``.\n\n{parent.__doc__ or ''}"
    )
    return tracked


for _name in _TRACKED_METHODS:
    setattr(PandorasDataFrame, _name, _make_tracked(_name))


__all__ = ["PandorasDataFrame"]
