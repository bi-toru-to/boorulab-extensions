"""Checksum file: a save step writing a checksum of every file saved.

After the files land (and are resized, if they are), it writes ``checksums.txt`` into
the folder -- one line a file, as ``sha256sum`` writes them -- so the folder can be
checked later, wherever it is copied: ``sha256sum -c checksums.txt``. In the Save
dialog under "Further steps"; a profile takes it as ``"stages": [..., "checksums"]``
with its settings in ``stage_options.checksums``.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from boorulab.i18n import msg
from boorulab.images import DONE
from boorulab.runner import StageContext, stage

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Checksum file",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "A save step: a checksum of every file saved.",
}


class ChecksumOptions(BaseModel):
    algorithm: Literal["sha256", "sha1", "md5"] = Field(
        default="sha256", title="Hash", description="The hash: sha256 unless a tool wants another."
    )
    file: str = Field(
        default="checksums.txt",
        pattern=r"^[\w.-]+$",
        title="File name",
        description="The file written into the save's folder.",
    )


def _saved(ctx: StageContext) -> list[Path]:
    """The files the save holds now: the resized ones where they were made, else those
    that landed, else whatever is in the folder."""
    resized = ctx.results.get("resize")
    if resized is not None:
        done = resized.df.filter(resized.df["status"].is_in(DONE))
        return [Path(p) for p in done["output"].to_list()]
    landed = ctx.results.get("download")
    if landed is not None:
        return [Path(p) for p in landed.ok["path"].to_list()]
    return sorted(p for p in ctx.dest.rglob("*") if p.is_file() and p.suffix != ".txt")


def _summary(options: ChecksumOptions, profile: Any) -> str:
    return msg(
        "{algorithm} of each saved file, into {file}",
        algorithm=options.algorithm,
        file=options.file,
    )


# Once for the whole folder: a save from several sites writes one file of all of them.
@stage(
    "checksums",
    order=60,
    label="Checksum file",
    options=ChecksumOptions,
    summary=_summary,
    scope="folder",
)
def checksums(ctx: StageContext) -> dict[str, Any]:
    """Write a checksum of every saved file into the folder, as sha256sum does."""
    sums = {}
    for path in _saved(ctx):
        digest = hashlib.new(ctx.options.algorithm)
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        # Relative to the folder the file is in: resized copies may be beside it.
        sums[Path(os.path.relpath(path, ctx.dest)).as_posix()] = digest.hexdigest()
    (ctx.dest / ctx.options.file).write_text(
        "".join(f"{sums[name]}  {name}\n" for name in sorted(sums)), encoding="utf-8"
    )
    return {"files": len(sums)}
