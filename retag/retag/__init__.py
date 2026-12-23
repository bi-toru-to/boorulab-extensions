"""Rewrite tag files: write a saved folder's tag files again, another way.

In History, each folder's row offers "Rewrite tag files…": the Save dialog's tag-file
options -- categories, order, separator, escaping, steps -- and a job that finds each
saved post's file in the folder and writes its tag file beside it, leaving alone those
already as asked. No picture is touched, and nothing is fetched.

Which file is which post is read from the folder (:mod:`.match`): by content for
originals, by the id or md5 in the name for resized or converted ones. A post with a
picture in both sizes gets a tag file beside each.
"""

from __future__ import annotations

import re
from itertools import islice
from pathlib import Path
from typing import Any

import polars as pl
from pydantic import Field

from boorulab.errors import ConfigError
from boorulab.events import Cancellation, Reporter
from boorulab.i18n import msg
from boorulab.operations import operation
from boorulab.options import TagFileOptions
from boorulab.service.ops import DbArgs

from .match import copies_folder, match_files, summary

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Rewrite tag files",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "Write a saved folder's tag files again, another way, without fetching "
    "anything.",
}

__all__ = ["BOORULAB_EXTENSION", "match_files"]


class RetagArgs(DbArgs):
    """A folder of a ledger, and how its tag files are to be written."""

    name: str = Field(min_length=1, description="The ledger's name.")
    run: str = Field(min_length=1, description="The folder, as the ledger names it.")
    tag_options: TagFileOptions = Field(
        default_factory=TagFileOptions, description="How the tag files are written."
    )


def _folder(svc: Any, args: RetagArgs) -> Path:
    folder = Path(args.run)
    if not folder.is_absolute():
        folder = Path(svc.workspace(args.db).paths.root) / folder
    return folder


def _check(svc: Any, args: RetagArgs) -> Path:
    """Before the job starts: the record, the folder and the options are as they must be."""
    ws = svc.workspace(args.db)
    if args.name not in ws.histories():
        raise ConfigError(
            msg(
                "no record named {name!r}; the records of this database: {names}",
                name=args.name,
                names=", ".join(sorted(ws.histories())) or msg("none yet: a save makes one"),
            ),
            field_path=("name",),
            input_value=args.name,
        )
    folder = _folder(svc, args)
    if not folder.is_dir():
        raise ConfigError(
            msg("the folder {folder} is not there", folder=str(folder)),
            field_path=("run",),
            input_value=args.run,
        )
    args.tag_options.check(ws.site, field_path=("tag_options",))
    return folder


@operation(
    "retag_folder",
    RetagArgs,
    job=True,
    group="history",
    check=lambda svc, a: _check(svc, a) and None,
    title=lambda a: msg("Rewrite the tag files in {folder}", folder=Path(a.run).name or a.run),
    folder=lambda svc, a: str(_folder(svc, a)),
)
def _retag_folder(
    svc: Any, args: RetagArgs, reporter: Reporter, cancel: Cancellation
) -> dict[str, Any]:
    """Write the tag files of one saved folder again, as the options say: each post the
    folder's record knows, found by its file's content or name, gets its tag file beside
    it; those already as asked are left alone. No picture is touched."""
    from boorulab import Query
    from boorulab.download.report import DownloadReport

    ws = svc.workspace(args.db)
    folder = _check(svc, args)
    frame = ws.history(args.name).frame()
    ids = frame.filter(frame["run"] == args.run)["id"].unique().sort().to_list()
    known = ws.collect(Query(only_ids=tuple(ids))) if ids else None
    if known is None or not len(known):
        return summary([], [], folder)
    rows = known.df.select("id", "md5")
    found, unmatched = match_files(folder, rows, copies=True, reporter=reporter, cancel=cancel)
    beside = copies_folder(folder)
    if beside is not None:
        more, strays = match_files(beside, rows, copies=True, reporter=reporter, cancel=cancel)
        found, unmatched = pl.concat([found, more]), unmatched + strays
    if not found.height:
        return summary([], unmatched, folder)
    posts = ws.collect(Query(only_ids=tuple(found["id"].unique().sort().to_list())))
    written = []
    # A post's files one at a time: the writer takes one file a post.
    for layer in found.with_columns(nth=pl.int_range(pl.len()).over("id")).partition_by("nth"):
        files = layer.select("id", "path", status=pl.lit("ok"))
        report = DownloadReport(df=files, dest=str(folder))
        written.append(
            ws.write_tag_files(
                posts, args.tag_options, report=report, reporter=reporter, cancel=cancel
            )
        )
    return summary(written, unmatched, folder)


#: How many posts a preview shows, and how many tag files it looks through for theirs.
SHOWN, LOOKED_AT = 3, 500


@operation("retag_preview", RetagArgs, group="history")
def _retag_preview(svc: Any, args: RetagArgs) -> dict[str, Any]:
    """The first few posts of a saved folder: each one's tag file as it is now, and as
    these options would write it. Nothing is written."""
    from boorulab import Query

    ws = svc.workspace(args.db)
    folder = _check(svc, args)
    frame = ws.history(args.name).frame()
    ids = {str(i) for i in frame.filter(frame["run"] == args.run)["id"].to_list()}
    now: dict[int, str] = {}
    for path in islice(folder.rglob("*.txt"), LOOKED_AT):
        if "." in path.stem:  # another site's, beside the post's own (1.danbooru.txt)
            continue
        post = next((w for w in re.findall(r"[0-9]+", path.stem) if w in ids), None)
        if post is not None and int(post) not in now:
            now[int(post)] = path.read_text(encoding="utf-8", errors="replace").strip()
        if len(now) == SHOWN:
            break
    # Files named without an id: the posts alone, as they would be.
    chosen = list(now) or sorted(int(i) for i in ids)[:SHOWN]
    if not chosen:
        return {"posts": []}
    posts = ws.collect(Query(only_ids=tuple(chosen)))
    lines = args.tag_options.to_pipeline().lines(posts, ws.vocab)
    return {"posts": [{"id": i, "now": now.get(i), "after": line} for i, line in lines.iter_rows()]}
