"""The step, and the implications it follows."""

from __future__ import annotations

from typing import Any, ClassVar, Literal

import polars as pl
from pydantic import Field

from boorulab.errors import ConfigError
from boorulab.i18n import msg
from boorulab.tagfiles import TagOp, register_op

#: How many links of a chain are followed: e621's longest are well under this.
DEPTH = 16


@register_op
class DropImplied(TagOp):
    """Leave out every tag that another tag of the same post implies, following chains
    (red_fox implies fox, which implies canine): the file keeps the most specific
    tags."""

    op: Literal["drop_implied"] = "drop_implied"
    label: ClassVar[str] = "Drop implied tags"
    statuses: tuple[str, ...] = Field(
        default=("active",),
        title="Implications that count",
        description="By the site's status: active ones, unless you want pending ones too.",
    )
    chains: bool = Field(
        default=True,
        title="Follow chains",
        description="red_fox implies fox, which implies canine: drop both. "
        "Off, only what a tag implies directly.",
    )
    tier: ClassVar[str] = "post"

    def post(self, elements: pl.DataFrame, ctx: Any) -> pl.DataFrame:
        """Drop each entry whose tag another tag of its post implies."""
        if ctx.tables is None:
            raise ConfigError(
                msg(
                    "Drop implied tags reads the database's tag implications; "
                    "there is no database here"
                ),
                field_path=("op",),
            )
        implied = implications(
            ctx.tables.get("tag_implications"), ctx.vocab.names, self.statuses, self.chains
        )
        present = elements.filter(pl.col("tag").is_not_null()).select("id", "tag").unique()
        dropped = (
            present.join(implied, left_on="tag", right_on="from", how="inner")
            .select("id", pl.col("to").alias("tag"))
            .unique()
        )
        return elements.join(dropped, on=["id", "tag"], how="anti", maintain_order="left")


def implications(
    table: pl.DataFrame, names: Any, statuses: tuple[str, ...] = ("active",), chains: bool = True
) -> pl.DataFrame:
    """``(from, to)`` tag ids -- positions in ``names``, the vocabulary -- for every
    tag each tag implies, through chains if asked. Two tags implying each other, a
    site's mistake, drop neither."""
    ids = pl.DataFrame({"name": names}).with_row_index("id")
    if "status" in table.columns and table["status"].null_count() < table.height:
        table = table.filter(
            pl.col("status").str.to_lowercase().is_in([s.lower() for s in statuses])
        )
    direct = (
        table.join(ids.rename({"name": "antecedent", "id": "from"}), on="antecedent")
        .join(ids.rename({"name": "consequent", "id": "to"}), on="consequent")
        .select(pl.col("from").cast(pl.UInt32), pl.col("to").cast(pl.UInt32))
        .unique()
    )
    found = direct
    for _ in range(DEPTH if chains else 0):
        further = found.join(direct, left_on="to", right_on="from", suffix="_next").select(
            "from", pl.col("to_next").alias("to")
        )
        grown = pl.concat([found, further]).unique()
        if grown.height == found.height:
            break
        found = grown
    mutual = found.select(pl.col("to").alias("from"), pl.col("from").alias("to"))
    return found.filter(pl.col("from") != pl.col("to")).join(mutual, on=["from", "to"], how="anti")
