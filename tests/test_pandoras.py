import logging

import pandas as pd
import pytest

import pandoras
from pandoras import PandorasDataFrame


def make_df():
    return PandorasDataFrame({"A": [1, 2, 3], "B": [4, 5, 6]})


def test_drop_undo_redo_roundtrip():
    df = make_df()
    df.drop(columns=["B"], inplace=True)
    assert list(df.columns) == ["A"]

    df.undo()
    assert list(df.columns) == ["A", "B"]
    assert df["B"].tolist() == [4, 5, 6]

    df.redo()
    assert list(df.columns) == ["A"]


def test_history_and_future_sizes():
    df = make_df()
    assert df.history_size == 0
    assert df.future_size == 0

    df.drop(columns=["B"], inplace=True)
    assert df.history_size == 1
    assert df.future_size == 0

    df.undo()
    assert df.history_size == 0
    assert df.future_size == 1

    df.redo()
    assert df.history_size == 1
    assert df.future_size == 0


def test_non_inplace_does_not_record_history():
    df = make_df()
    result = df.drop(columns=["B"])
    assert df.history_size == 0  # original untouched
    assert list(df.columns) == ["A", "B"]
    assert list(result.columns) == ["A"]


def test_new_change_clears_redo_stack():
    df = make_df()
    df.drop(columns=["B"], inplace=True)
    df.undo()
    assert df.future_size == 1

    df.rename(columns={"A": "Z"}, inplace=True)
    assert df.future_size == 0  # redo invalidated by new change


def test_max_history_limit():
    df = PandorasDataFrame({"A": [0]}, max_history=2)
    for i in range(1, 5):
        df.rename(columns={df.columns[0]: f"c{i}"}, inplace=True)
    assert df.history_size == 2


def test_invalid_max_history():
    with pytest.raises(ValueError):
        PandorasDataFrame({"A": [1]}, max_history=0)


def test_undo_without_history_warns(caplog):
    df = make_df()
    with caplog.at_level(logging.WARNING, logger="pandoras.pandoras"):
        df.undo()
    assert "No more undo steps" in caplog.text
    assert list(df.columns) == ["A", "B"]


def test_redo_without_future_warns(caplog):
    df = make_df()
    with caplog.at_level(logging.WARNING, logger="pandoras.pandoras"):
        df.redo()
    assert "No more redo steps" in caplog.text


def test_clear_history():
    df = make_df()
    df.drop(columns=["B"], inplace=True)
    df.undo()
    assert df.history_size + df.future_size > 0
    df.clear_history()
    assert df.history_size == 0
    assert df.future_size == 0


def test_index_preserved_across_undo():
    df = PandorasDataFrame({"A": [1, 2]}, index=["x", "y"])
    df.set_index(pd.Index([10, 20]), inplace=True)
    df.undo()
    assert df.index.tolist() == ["x", "y"]


def test_no_global_pandas_mutation():
    # The refactor must not monkeypatch the real pandas package.
    assert pd.DataFrame is not PandorasDataFrame
    plain = pd.DataFrame({"A": [1]})
    assert not isinstance(plain, PandorasDataFrame)


def test_pandoras_dataframe_alias_is_drop_in():
    assert pandoras.DataFrame is PandorasDataFrame
    df = pandoras.DataFrame({"A": [1, 2]})
    assert isinstance(df, PandorasDataFrame)
