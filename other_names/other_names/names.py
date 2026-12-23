"""The names, folded for matching, and the suggestions made from them."""

from __future__ import annotations

import threading
import unicodedata
from typing import Any

import polars as pl

from boorulab.i18n import msg

#: The tables read, each with the column naming its tag. Any database that has one of
#: them with an ``other_names`` column is read, whatever its site.
SOURCES = (("artists", "name"), ("wiki_pages", "title"))

#: Katakana and the hiragana each stands for: the same sound, typed either way.
_KATAKANA = [chr(c) for c in range(0x30A1, 0x30F7)]
_HIRAGANA = [chr(c - 0x60) for c in range(0x30A1, 0x30F7)]
_TO_HIRAGANA = str.maketrans(dict(zip(_KATAKANA, _HIRAGANA, strict=True)))

#: How many suggestions a word in plain ASCII gets: the tags' own names answer it
#: first, so these are only other spellings.
ASCII_LIMIT = 3


def fold(text: str) -> str:
    """``text`` as it is matched: full-width and half-width alike (NFKC), case
    ignored, katakana as hiragana -- as the index's names are (lower(), not casefold(),
    which polars has no match for)."""
    return unicodedata.normalize("NFKC", text).lower().translate(_TO_HIRAGANA)


def _fold_expr(column: str) -> pl.Expr:
    return (
        pl.col(column)
        .str.normalize("NFKC")
        .str.to_lowercase()
        .str.replace_many(_KATAKANA, _HIRAGANA)
    )


class _Index:
    """``(key, other, tag)``: every other name, folded, with the name as written and
    the tag's id in the vocabulary -- for tags the database has posts of. Built on
    first use, again when a table's file changes."""

    def __init__(self) -> None:
        self._kept: dict[Any, tuple[tuple, pl.DataFrame]] = {}
        self._lock = threading.Lock()

    def of(self, workspace: Any) -> pl.DataFrame:
        tables = workspace.tables
        present = [(name, column) for name, column in SOURCES if name in tables]
        stamp = tuple(
            (name, tables.paths.extra_table(name).stat().st_mtime_ns) for name, _ in present
        )
        key = str(tables.paths.extra_dir)
        with self._lock:
            kept = self._kept.get(key)
            if kept is None or kept[0] != stamp:
                kept = (stamp, _build(workspace.vocab, [(tables.get(n), c) for n, c in present]))
                self._kept[key] = kept
        return kept[1]


def _build(vocab: Any, tables: list[tuple[pl.DataFrame, str]]) -> pl.DataFrame:
    frames = [
        t.select(pl.col(column).alias("name"), pl.col("other_names").alias("other")).explode(
            "other", empty_as_null=False
        )
        for t, column in tables
        if {column, "other_names"} <= set(t.columns)
    ]
    empty = pl.DataFrame(schema={"key": pl.String, "other": pl.String, "tag": pl.UInt32})
    if not frames:
        return empty
    ids = pl.DataFrame({"name": vocab.names, "count": vocab.post_counts}).with_row_index("tag")
    names = (
        pl.concat(frames)
        .filter(
            pl.col("other").is_not_null()
            & (pl.col("other") != pl.col("name"))
            # Not the e-mail addresses and links some artists list.
            & ~pl.col("other").str.contains("@|://")
        )
        .join(ids.filter(pl.col("count") > 0), on="name")
        .select(_fold_expr("other").alias("key"), "other", pl.col("tag").cast(pl.UInt32))
        .unique(subset=["key", "tag"], keep="first", maintain_order=True)
    )
    return names if names.height else empty


INDEX = _Index()


def suggest_other_names(ctx: Any) -> list[dict[str, Any]]:
    """Tags whose other names start with the word typed, then those holding it; each
    most-used first, once, saying the name it was found by."""
    if ctx.workspace is None or ctx.key is not None:
        return []
    needle = fold(ctx.word.strip())
    if not needle:
        return []
    index = INDEX.of(ctx.workspace)
    if not index.height:
        return []
    vocab = ctx.workspace.vocab
    plain = needle.isascii()
    starts = pl.col("key").str.starts_with(needle)
    hits = index.filter(starts if plain else pl.col("key").str.contains(needle, literal=True))
    if not hits.height:
        return []
    counts = vocab.post_counts.gather(hits["tag"])
    ranked = (
        hits.with_columns(prefix=hits["key"].str.starts_with(needle), count=counts)
        .sort(["prefix", "count"], descending=[True, True])
        .unique(subset=["tag"], keep="first", maintain_order=True)
        .head(min(ctx.limit, ASCII_LIMIT) if plain else ctx.limit)
    )
    categories = ctx.site.category_names()
    out = []
    for tag, other, count in ranked.select("tag", "other", "count").iter_rows():
        out.append(
            {
                "name": vocab.names[tag],
                "note": other,
                "post_count": int(count),
                "category": categories.get(int(vocab.categories[tag]), "other"),
                "help": msg("Also called {other}", other=other),
            }
        )
    return out
