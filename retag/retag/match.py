"""What a rewrite reports. Which file is which post is the core's
(:func:`boorulab.saved_files.match_files`): by content for originals, by the id or md5
in the name for resized or converted ones."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from boorulab.saved_files import match_files

__all__ = ["copies_folder", "match_files", "summary"]


def copies_folder(folder: Path) -> Path | None:
    """Where a collection keeps the resized copies of one batch's folder: in "resized"
    beside it. A save's own are inside its folder, and found there."""
    beside = folder.parent / "resized" / folder.name
    return beside if beside.is_dir() else None


def summary(reports: list[Any], unmatched: list[Path], folder: Path) -> dict[str, Any]:
    """What a rewrite did: the files matched to a post and not, the tag files written
    or already as asked, and any file of the folder that still holds the old ones."""
    counts: dict[str, int] = {}
    for report in reports:
        for status, n in report.df["status"].value_counts().iter_rows():
            counts[status] = counts.get(status, 0) + n
    # Every tag file's text once more, in one file: the hand-off extension writes it.
    stale = [n for n in ("metadata.jsonl",) if counts.get("written") and (folder / n).is_file()]
    return {
        "folder": str(folder),
        "matched": sum(report.df.height for report in reports),
        "unmatched": len(unmatched),
        "unmatched_examples": [p.name for p in unmatched[:5]],
        "written": counts.get("written", 0),
        "unchanged": counts.get("unchanged", 0),
        "stale": stale,
    }
