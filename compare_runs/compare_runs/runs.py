"""A folder's runs, read from the ledger a save keeps, and what two of them differ by.

A ledger (:mod:`boorulab.history`) is append-only: each time a collection or a save
puts posts into a folder, it records the posts it chose (status ``selected``), all
with one timestamp, then what became of each (``ok``, ``skipped``, ``failed``,
``missing``). So a run is a ``selected`` timestamp, and everything recorded for that
folder after it and before the next one. A run that found nothing new chose nothing
and left no record.
"""

from __future__ import annotations

from typing import Any

import polars as pl

from boorulab.history import ON_DISK

#: The parts a comparison of an earlier run (A) and a later one (B) has, in order.
PARTS = ("only_a", "only_b", "both", "recovered", "still_missing")


def _rows(frame: pl.DataFrame, folder: str) -> pl.DataFrame:
    """The folder's rows, each with its run's number (1 the first); rows recorded
    before any selection -- by code that recorded outcomes alone -- go with the first."""
    rows = frame.filter(pl.col("run") == folder).sort("recorded_at")
    starts = rows.filter(pl.col("status") == "selected")["recorded_at"].unique().sort()
    if not starts.len():
        return rows.with_columns(pl.lit(1, pl.UInt32).alias("number")).head(0)
    number = (
        starts.search_sorted(rows["recorded_at"], side="right")
        .cast(pl.Int64)
        .clip(lower_bound=1)
        .cast(pl.UInt32)
    )
    return rows.with_columns(number.alias("number"))


def _outcomes(rows: pl.DataFrame) -> pl.DataFrame:
    """Per run and post: chosen, and its last outcome there (null before any)."""
    chosen = rows.filter(pl.col("status") == "selected").select("number", "id").unique()
    last = (
        rows.filter(pl.col("status") != "selected")
        .group_by("number", "id")
        .agg(pl.col("status").last())
    )
    return chosen.join(last, on=["number", "id"], how="left")


def runs(frame: pl.DataFrame, folder: str) -> list[dict[str, Any]]:
    """Each run into ``folder``, oldest first: when it started, the posts it chose, and
    how many were saved, were already there, failed, were missing from the site, and
    never landed."""
    rows = _rows(frame, folder)
    if not rows.height:
        return []
    started = rows.group_by("number").agg(pl.col("recorded_at").min().alias("started"))
    counted = (
        _outcomes(rows)
        .group_by("number")
        .agg(
            pl.len().alias("wanted"),
            (pl.col("status") == "ok").sum().alias("saved"),
            (pl.col("status") == "skipped").sum().alias("already_there"),
            (pl.col("status") == "failed").sum().alias("failed"),
            (pl.col("status") == "missing").sum().alias("missing"),
            (~pl.col("status").is_in(sorted(ON_DISK)).fill_null(False)).sum().alias("never_landed"),
        )
    )
    table = started.join(counted, on="number").sort("number")
    return [{**row, "started": row["started"].isoformat()} for row in table.iter_rows(named=True)]


def compare(frame: pl.DataFrame, folder: str, a: int, b: int) -> dict[str, list[int]]:
    """The posts that tell run ``a`` from run ``b``, by part: chosen only by A, only by
    B, by both; chosen by both and landed in B though not in A (recovered), and in
    neither (still missing). Each part's ids sorted."""
    outcomes = _outcomes(_rows(frame, folder))

    def of(number: int) -> tuple[set[int], set[int]]:
        run = outcomes.filter(pl.col("number") == number)
        landed = run.filter(pl.col("status").is_in(sorted(ON_DISK)))
        return set(run["id"].to_list()), set(landed["id"].to_list())

    wanted_a, landed_a = of(a)
    wanted_b, landed_b = of(b)
    both = wanted_a & wanted_b
    parts = {
        "only_a": wanted_a - wanted_b,
        "only_b": wanted_b - wanted_a,
        "both": both,
        "recovered": {i for i in both if i in landed_b and i not in landed_a},
        "still_missing": {i for i in both if i not in landed_a and i not in landed_b},
    }
    return {name: sorted(ids) for name, ids in parts.items()}
