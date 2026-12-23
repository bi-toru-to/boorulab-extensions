"""Keep only these tags: a tag-file step writing only the tags named.

For tag files meant for a tool that knows a fixed list of tags: everything else the
post carries is left out. Too particular for a switch in the Save dialog, so it is a
step -- in the Save dialog's More steps as "Keep only these tags", in a profile as
``{"op": "keep_only", "names": [...]}`` in ``tag_files.steps``.
"""

from __future__ import annotations

from typing import ClassVar, Literal

import polars as pl
from pydantic import Field

from boorulab.tagfiles import TagOp, register_op, tag_matches

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Keep only these tags",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "A tag-file step: only the tags named are written.",
}


@register_op
class KeepOnly(TagOp):
    """Write only the tags named here; the post's other tags are left out. Tags a
    pipeline adds before or after the post's own are kept."""

    op: Literal["keep_only"] = "keep_only"
    label: ClassVar[str] = "Keep only these tags"
    names: tuple[str, ...] = Field(
        title="Tags kept",
        description="The tags written, by name; every other tag of the post is left out. * matches any run of characters.",
    )

    def tags(self, table: pl.DataFrame, ctx: object) -> pl.DataFrame:
        """Keep the named tags of the selection's distinct tags."""
        return table.with_columns(pl.col("keep") & tag_matches(self.names))
