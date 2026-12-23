"""A BooruLab export as one SQLite file: a database any SQL tool opens.

Tables:

* ``posts`` -- one row a post, every column the export has; ``tags`` as the post's tag
  names joined by spaces, ``source`` its sources one a line, dates as ISO text.
* ``tags`` -- each tag the posts use: its name, category (the site's code and name) and
  how many posts on the whole site carry it.
* ``post_tags`` -- (post_id, tag): one row a post's tag, indexed both ways, for joins.
* ``pools`` and ``pool_posts`` (pool_id, post_id, position), where there are pools;
  ``tag_aliases`` where the export has them.
* ``meta`` -- (key, value): the site, what was exported and when, by which BooruLab.

Written to a ``.partial`` file a batch at a time, then put in place whole, so a
stopped export never leaves a half-written file under the name asked for.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import sqlite3
from pathlib import Path
from typing import Any

import polars as pl

from boorulab.events import NEVER_CANCELLED, Cancellation, NullReporter, Reporter, Stage
from boorulab.i18n import msg

#: Rows written at a time.
BATCH = 20_000
#: Joined into text: a post's tags by spaces, its sources one a line.
_JOINS = {"tags": " ", "source": "\n"}


def _sql_type(dtype: pl.DataType) -> str:
    if dtype.is_integer() or dtype == pl.Boolean:
        return "INTEGER"
    if dtype.is_float():
        return "REAL"
    return "TEXT"


def _plain(frame: pl.DataFrame) -> pl.DataFrame:
    """Columns SQLite takes: lists joined, dates and times as ISO text, booleans 0/1."""
    out = []
    for name, dtype in frame.schema.items():
        column = pl.col(name)
        if isinstance(dtype, pl.List):
            column = column.cast(pl.List(pl.String)).list.join(_JOINS.get(name, " "))
        elif dtype in (pl.Date, pl.Datetime) or isinstance(dtype, (pl.Datetime, pl.Date)):
            column = column.dt.to_string("iso")
        elif dtype == pl.Boolean:
            column = column.cast(pl.Int8)
        elif not (dtype.is_numeric() or dtype == pl.String):
            column = column.cast(pl.String)
        out.append(column.alias(name))
    return frame.select(out)


def _quoted(name: str) -> str:
    """A table or column name as an SQL identifier: a column named by a site's extra table
    may hold anything, a double quote included."""
    return '"' + name.replace('"', '""') + '"'


def _create(
    db: sqlite3.Connection, table: str, frame: pl.DataFrame, key: str | None = None
) -> None:
    columns = ", ".join(
        f"{_quoted(name)} {_sql_type(dtype)}{' PRIMARY KEY' if name == key else ''}"
        for name, dtype in frame.schema.items()
    )
    db.execute(f"CREATE TABLE {_quoted(table)} ({columns})")


def _insert(db: sqlite3.Connection, table: str, frame: pl.DataFrame) -> int:
    if not frame.height:
        return 0
    marks = ", ".join("?" * frame.width)
    # Identifiers quoted, values bound: nothing from the data is spliced into the SQL.
    db.executemany(f"INSERT INTO {_quoted(table)} VALUES ({marks})", frame.iter_rows())  # noqa: S608 -- see above
    return frame.height


def write_sqlite(
    directory: Path,
    target: Path,
    *,
    site: Any,
    version: str = "",
    reporter: Reporter | None = None,
    cancel: Cancellation = NEVER_CANCELLED,
) -> dict[str, int]:
    """Write the BooruLab export in ``directory`` as the SQLite file ``target``;
    returns how many rows each table got."""
    from boorulab.exchange import iter_posts, read_manifest, read_table

    reporter = reporter or NullReporter()
    manifest = read_manifest(directory)
    partial = target.with_name(target.name + ".partial")
    partial.unlink(missing_ok=True)
    counts: dict[str, int] = {}
    db = sqlite3.connect(partial)
    try:
        db.execute("PRAGMA journal_mode = OFF")
        db.execute("PRAGMA synchronous = OFF")
        with Stage(
            msg("write the posts"),
            reporter,
            total=manifest.rows("posts"),
            unit=msg("posts"),
            cancel=cancel,
        ) as stage:
            created = False
            counts["posts"] = counts["post_tags"] = 0
            for batch in iter_posts(directory, manifest, batch_rows=BATCH):
                cancel.check()
                if not created:
                    _create(db, "posts", _plain(batch.head(0)), key="id")
                    db.execute('CREATE TABLE "post_tags" ("post_id" INTEGER, "tag" TEXT)')
                    created = True
                counts["posts"] += _insert(db, "posts", _plain(batch))
                pairs = (
                    batch.select(pl.col("id").alias("post_id"), pl.col("tags").alias("tag"))
                    .explode("tag", empty_as_null=False)
                    .drop_nulls()
                )
                counts["post_tags"] += _insert(db, "post_tags", pairs)
                stage.advance(batch.height)
        tags = read_table(directory, manifest, "tags")
        if tags is not None:
            names = site.category_names()
            tags = tags.with_columns(
                pl.col("category")
                .replace_strict(names, default=None, return_dtype=pl.String)
                .alias("category_name")
            )
            _create(db, "tags", _plain(tags.head(0)), key="name")
            counts["tags"] = _insert(db, "tags", _plain(tags))
        pools = read_table(directory, manifest, "pools")
        if pools is not None and pools.height:
            members = (
                pools.select(pl.col("id").alias("pool_id"), pl.col("post_ids").alias("post_id"))
                .explode("post_id", empty_as_null=False)
                .drop_nulls()
                .with_columns(pl.int_range(1, pl.len() + 1).over("pool_id").alias("position"))
            )
            flat = _plain(pools.drop("post_ids"))
            _create(db, "pools", flat.head(0), key="id")
            counts["pools"] = _insert(db, "pools", flat)
            _create(db, "pool_posts", members.head(0))
            counts["pool_posts"] = _insert(db, "pool_posts", members)
        aliases = read_table(directory, manifest, "tag_aliases")
        if aliases is not None and aliases.height:
            _create(db, "tag_aliases", _plain(aliases.head(0)))
            counts["tag_aliases"] = _insert(db, "tag_aliases", _plain(aliases))
        meta = {
            "site": manifest.site,
            "exported_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
            "boorulab": version,
            "source": json.dumps(manifest.source, default=str),
            "tag_counts": manifest.tag_counts,
            **{f"rows.{k}": str(v) for k, v in counts.items()},
        }
        db.execute('CREATE TABLE "meta" ("key" TEXT PRIMARY KEY, "value" TEXT)')
        db.executemany('INSERT INTO "meta" VALUES (?, ?)', [(k, str(v)) for k, v in meta.items()])
        for name, table, column in (
            ("post_tags_tag", "post_tags", "tag"),
            ("post_tags_post", "post_tags", "post_id"),
            ("pool_posts_post", "pool_posts", "post_id"),
        ):
            if table in counts:
                db.execute(f'CREATE INDEX "{name}" ON "{table}" ("{column}")')
        db.commit()
    except BaseException:
        db.close()
        partial.unlink(missing_ok=True)
        raise
    db.close()
    os.replace(partial, target)
    return counts
