"""Similar pictures: find the saved posts whose pictures look like a post's, or a file's.

Searching for what a picture looks like needs the picture, and the database has none --
so this works on what you have saved. "Hash saved pictures" (a job, on a database's
row in Sources) reads every picture the database's saves put in their folders and keeps
a 64-bit hash of each (:mod:`.index`); then a search can ask for the posts that look
like one:

* ``similar_to:12345`` -- saved posts whose pictures look like post 12345's (itself
  among them), with every other search term as usual: ``similar_to:12345 rating:safe``.
* ``similar_to:hash:0f1e2d3c4b5a6978`` -- like a picture from anywhere: "Find posts like
  a picture…" hashes a file and searches for it.
* ``similar_within:6`` -- how alike counts: at most this many of the 64 bits apart
  (10 unless said; 0 is the same picture resized or re-saved).

On a post, the right-click menu's "Find similar saved pictures" searches for it.

In a search of several databases a post id is the home database's post, and the others
are asked for what looks like its picture (by its hash): each numbers its own posts.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import polars as pl
from pydantic import Field

from boorulab.errors import ConfigError
from boorulab.events import Cancellation, Reporter
from boorulab.i18n import msg
from boorulab.operations import operation
from boorulab.registry import POST, FieldSpec, FilterContext, FilterSpec, register_filter
from boorulab.service.ops import DbArgs

from .index import VERSION, build, dhash, distances, load, to_hex

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Similar pictures",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "Search for the saved posts whose pictures look like a post's, or a file's.",
}

__all__ = ["BOORULAB_EXTENSION", "SimilarTo", "SimilarWithin", "dhash"]

#: Bits apart that still count as alike, unless a search says.
WITHIN = 10
_HASH = re.compile(r"^hash:([0-9a-f]{16})$")


def _index(ctx: FilterContext, value: Any) -> pl.DataFrame:
    """The database's hashed pictures, or the error saying how to hash them."""
    root = getattr(getattr(ctx.store, "paths", None), "root", None)
    index = load(root) if root is not None else None
    if index is None:
        raise ConfigError(
            msg(
                "no saved pictures are hashed yet: in Sources, right-click the "
                "database and choose Hash saved pictures"
            ),
            field_path=("similar_to",),
            input_value=value,
        )
    return index


def _target(value: str, index: pl.DataFrame) -> int:
    """The hash a ``similar_to`` value names: a post's saved picture, or one given."""
    text = str(value).strip().lower()
    found = _HASH.match(text)
    if found:
        return int(found.group(1), 16)
    if not text.isdigit():
        raise ConfigError(
            msg("give a post id, or hash: and 16 hex digits, not {value!r}", value=value),
            field_path=("similar_to",),
            input_value=value,
        )
    rows = index.filter(pl.col("id") == int(text)).sort("path")
    if not rows.height:
        raise ConfigError(
            msg(
                "post {id} has no saved picture that is hashed: save it, then hash "
                "the saved pictures again",
                id=int(text),
            ),
            field_path=("similar_to",),
            input_value=value,
        )
    return int(rows["hash"][0])


@register_filter
class SimilarTo(FilterSpec):
    """Looks like: saved posts whose pictures look like this post's, or a hashed file's."""

    entity = POST
    name = "similar_to"
    column = "id"
    cost = 400
    honours_missing = False
    depends_on = ("similar_within",)
    field = FieldSpec(
        annotation=str,
        label="Looks like",
        help="Saved posts whose pictures look like this post's (its id), or a "
        "picture's (hash: and its 16 hex digits). Needs the saved pictures "
        "hashed.",
        examples=("12345",),
    )

    def normalise(self, value: Any) -> Any:
        # The index changes when pictures are hashed again: a cached answer must not.
        return (str(value).strip().lower(), VERSION[0])

    def elsewhere(self, value: Any, home: FilterContext) -> Any:
        # A post id is the home database's post: another database is asked for what
        # looks like its picture, since post 12345 there is another picture.
        if _HASH.match(str(value).strip().lower()):
            return value
        return f"hash:{to_hex(_target(value, _index(home, value)))}"

    def expr(self, value: Any, ctx: FilterContext) -> pl.Expr:
        index = _index(ctx, value)
        within = ctx.values.get("similar_within")
        near = distances(index, _target(value, index)).filter(
            pl.col("distance") <= (WITHIN if within is None else within)
        )
        return pl.col("id").cast(pl.Int64).is_in(near["id"].to_list())

    def describe(self, value: Any) -> str:
        return msg("looks like {what}", what=value)


@register_filter
class SimilarWithin(FilterSpec):
    """How alike counts, for ``similar_to``: at most this many of the 64 bits apart."""

    entity = POST
    name = "similar_within"
    column = "id"
    cost = 401
    honours_missing = False
    field = FieldSpec(
        annotation=int,
        ge=0,
        le=32,
        label="Alike within",
        help="For Looks like: at most this many of the hashes' 64 bits apart. "
        "0 is the same picture resized or saved again; 10 if not set.",
        widget="number",
        examples=(6,),
    )

    def expr(self, value: Any, ctx: FilterContext) -> pl.Expr:
        return pl.lit(True)  # read by similar_to

    def describe(self, value: Any) -> str:
        return msg("alike within {n} bits", n=value)


@operation(
    "similar_index", DbArgs, job=True, group="sources", title=lambda a: msg("Hash saved pictures")
)
def _similar_index(
    svc: Any, args: DbArgs, reporter: Reporter, cancel: Cancellation
) -> dict[str, Any]:
    """Hash every picture this database's saves put in their folders, each with its
    post, so a search can ask what looks like one; pictures hashed before and unchanged
    are kept."""
    return build(svc.workspace(args.db), reporter=reporter, cancel=cancel)


class PictureArgs(DbArgs):
    path: str = Field(min_length=1, description="A picture file, anywhere.")


@operation("similar_hash_file", PictureArgs, group="sources", light=True)
def _similar_hash_file(svc: Any, args: PictureArgs) -> dict[str, Any]:
    """A picture's hash, as similar_to takes it: hash: and 16 hex digits."""
    path = Path(args.path.strip().strip('"'))
    if not path.is_file():
        raise ConfigError(
            msg("there is no file at {path}", path=str(path)),
            field_path=("path",),
            input_value=args.path,
        )
    try:
        value = dhash(path)
    except Exception as exc:
        raise ConfigError(
            msg("{name} could not be read as a picture", name=path.name),
            field_path=("path",),
            input_value=args.path,
        ) from exc
    return {"value": f"hash:{to_hex(value)}"}


class PostArgs(DbArgs):
    id: int = Field(ge=1, description="A post of this database, by its id.")


@operation("similar_hash_post", PostArgs, group="sources", light=True)
def _similar_hash_post(svc: Any, args: PostArgs) -> dict[str, Any]:
    """The hash of a post's saved picture, as similar_to takes it: hash: and 16 hex digits."""
    # What "Find similar saved pictures" asks for a row of a several-database search:
    # an id there would name the home database's post, not the row's.
    ctx = svc.workspace(args.db).context()
    return {"value": f"hash:{to_hex(_target(str(args.id), _index(ctx, args.id)))}"}


@operation("similar_status", DbArgs, group="sources", light=True)
def _similar_status(svc: Any, args: DbArgs) -> dict[str, Any]:
    """How many saved pictures, of how many posts, are hashed (0 before the first time)."""
    index = load(svc.workspace(args.db).paths.root)
    return {
        "pictures": 0 if index is None else index.height,
        "posts": 0 if index is None else index["id"].n_unique(),
    }
