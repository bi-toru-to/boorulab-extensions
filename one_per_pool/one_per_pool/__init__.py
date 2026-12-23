"""One post per pool: a search step that shows each pool among the results once.

A comic of forty pages fills a grid with forty near-alike posts; with this step it is
one -- its first page among the results, or its best by score, favourites or date --
beside the posts in no pool, which stay as they are (or go, if asked). So a search
reads as a list of the comics, series and collections in it, each opened with ``pool:``
(the Inspector's ≡) to see the rest in page order.

It is a shaping step -- one whose verdict on a post depends on the others -- so it runs
after every filter and before the order, and composes with the others in the order
written. A post that opens two pools is kept once. The step needs the database's pools,
so the app offers it only where there are some, and a search without them says so
before anything runs.

In the app, under Filters > Shaping, as "One post per pool"; in the search box,
``one_per_pool:first`` or ``one_per_pool:pick=score;ungrouped=drop``; in Python,
``Query(...).shaped("one_per_pool", pick="score")``.
"""

from __future__ import annotations

from typing import Any

import polars as pl

from boorulab.errors import ConfigError
from boorulab.i18n import msg
from boorulab.registry import FieldSpec, FilterContext
from boorulab.shaping import BY_COLUMNS, ShapeSpec, register_shaper

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "One post per pool",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "A search step: each pool among the results shows as one post.",
}

#: "first" is the pool's earliest page among the results; the rest rank as the core
#: shapers do, best first.
PICKS = ("first", *BY_COLUMNS)


@register_shaper
class OnePerPool(ShapeSpec):
    """Each pool among the results as one post: its first page there, or its best."""

    name = "one_per_pool"
    label = "One post per pool"
    help = "Each pool among the results shows as one post: its first page there, or its best."
    needs = frozenset({"pools"})
    fields = {
        "pick": FieldSpec(
            annotation=str,
            default="first",
            label="Which post",
            widget="select",
            choices=PICKS,
            help="first: the pool's earliest page among the results; or its "
            "best by score, favourites, date, id or file size.",
        ),
        "ungrouped": FieldSpec(
            annotation=str,
            default="keep",
            label="Posts in no pool",
            widget="select",
            choices=("keep", "drop"),
            help="Kept as they are, unless dropped.",
        ),
    }

    def check(self, params: Any, ctx: FilterContext) -> None:
        if params.pick not in PICKS:
            raise ConfigError(
                msg("pick one of {picks}, not {pick!r}", picks=", ".join(PICKS), pick=params.pick),
                field_path=("pick",),
                input_value=params.pick,
            )
        if params.ungrouped not in ("keep", "drop"):
            raise ConfigError(
                msg("posts in no pool are kept or dropped, not {value!r}", value=params.ungrouped),
                field_path=("ungrouped",),
                input_value=params.ungrouped,
            )
        if ctx.pools is None:
            raise ConfigError(msg("one post per pool needs a database with pools"))
        ctx.pools.members  # noqa: B018 -- not built: says which files are missing

    def apply(self, frame: pl.LazyFrame, params: Any, ctx: FilterContext) -> pl.LazyFrame:
        """The first (or best) selected post of each pool, and those in no pool."""
        self.check(params, ctx)
        members = ctx.pools.members.lazy().select(
            pl.col("post_id").cast(pl.Int64).alias("id"), "pool_id", "position"
        )
        if params.pick == "first":
            order, descending = [pl.col("position"), pl.col("id")], [False, False]
        else:
            # Ties fall to the older post, as the core shapers' do.
            order, descending = [pl.col("_by"), pl.col("id")], [True, False]
        selected = frame.select(
            pl.col("id").cast(pl.Int64), pl.col(BY_COLUMNS.get(params.pick, "id")).alias("_by")
        )
        pairs = selected.join(members, on="id", how="inner")
        covers = (
            pairs.sort(order, descending=descending)
            .group_by("pool_id", maintain_order=True)
            .first()
            .select("id")
            .unique()
        )
        keyed = frame.with_columns(pl.col("id").cast(pl.Int64).alias("_id"))
        kept = keyed.join(covers.rename({"id": "_id"}), on="_id", how="semi")
        if params.ungrouped == "keep":
            alone = keyed.join(
                pairs.select(pl.col("id").alias("_id")).unique(), on="_id", how="anti"
            )
            kept = pl.concat([kept, alone])
        return kept.drop("_id")

    def describe(self, params: Any) -> str:
        which = (
            msg("its first page")
            if params.pick == "first"
            else msg("its best by {by}", by=params.pick)
        )
        if params.ungrouped == "drop":
            return msg("one post per pool, {which}; posts in no pool left out", which=which)
        return msg("one post per pool, {which}", which=which)


__all__ = ["BOORULAB_EXTENSION", "OnePerPool", "PICKS"]
