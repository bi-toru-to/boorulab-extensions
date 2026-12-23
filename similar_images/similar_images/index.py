"""The index: a 64-bit picture hash of every image saved into the workspace's folders,
each with its post.

The hash is a difference hash: the picture shrunk to 9 by 8 grey pixels, each bit
saying whether a pixel is brighter than the one to its right. Resizing, converting and
re-compressing barely change it; a different picture changes about half its bits. Two
pictures are as alike as the bits their hashes share -- 0 to 64 apart. libvips does the
shrinking, as it does BooruLab's resizing.

Kept beside the database (``similar_images/hashes.parquet``); built again, a file whose
size and time have not changed keeps its hash, so only new saves are read.
"""

from __future__ import annotations

import logging

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import polars as pl

from boorulab.events import NEVER_CANCELLED, Cancellation, NullReporter, Reporter, Stage
from boorulab.i18n import msg
from boorulab.paths import write_parquet_atomic
from boorulab.saved_files import match_files, saved_folders

log = logging.getLogger(__name__)

#: What is hashed: pictures libvips reads. A video or a zip is passed over.
PICTURES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".bmp", ".tif", ".tiff"})
SCHEMA = {
    "id": pl.Int64,
    "path": pl.String,
    "size": pl.Int64,
    "mtime": pl.Float64,
    "hash": pl.UInt64,
}
#: Bumped whenever an index is written, so a search's cached answer is not reused.
VERSION = [0]
_LOCK = threading.Lock()
_LOADED: dict[str, tuple[float, pl.DataFrame]] = {}


def index_path(root: str | os.PathLike[str]) -> Path:
    return Path(root) / "similar_images" / "hashes.parquet"


def dhash(path: str | os.PathLike[str]) -> int:
    """The picture's difference hash, as a 64-bit unsigned integer."""
    import pyvips

    # From its bytes, not its name: libvips would keep the file open, and on Windows an
    # open file cannot be replaced or deleted while the app runs.
    image = pyvips.Image.thumbnail_buffer(Path(path).read_bytes(), 9, height=8, size="force")
    if image.hasalpha():
        image = image.flatten(background=[255] * (image.bands - 1))
    image = image.colourspace("b-w")
    if image.format != "uchar":
        image = image.cast("uchar") if image.format == "char" else (image / 257).cast("uchar")
    pixels = image.extract_band(0).write_to_memory()
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (pixels[y * 9 + x] > pixels[y * 9 + x + 1])
    return bits


def to_hex(value: int) -> str:
    return f"{value:016x}"


def load(root: str | os.PathLike[str]) -> pl.DataFrame | None:
    """The index, or None where none was made; read once per change."""
    path = index_path(root)
    if not path.exists():
        return None
    stamp = path.stat().st_mtime
    with _LOCK:
        found = _LOADED.get(str(path))
        if found is None or found[0] != stamp:
            found = _LOADED[str(path)] = (stamp, pl.read_parquet(path))
        return found[1]


def build(
    ws: Any, *, reporter: Reporter | None = None, cancel: Cancellation = NEVER_CANCELLED
) -> dict[str, Any]:
    """Hash every picture saved into the workspace's folders, each with its post; what
    was hashed before and has not changed is kept. What it did, counted."""
    reporter = reporter or NullReporter()
    before = load(ws.paths.root)
    known = (
        {(p, s, m): h for p, s, m, h in before.select("path", "size", "mtime", "hash").iter_rows()}
        if before is not None
        else {}
    )
    folders = saved_folders(ws)
    found: list[tuple[int, Path]] = []
    unmatched = 0
    for saved in folders:
        frame, left = match_files(saved.folder, saved.posts, reporter=reporter, cancel=cancel)
        found += [
            (int(i), Path(p)) for i, p in frame.iter_rows() if Path(p).suffix.lower() in PICTURES
        ]
        unmatched += sum(1 for p in left if p.suffix.lower() in PICTURES)
    rows: list[tuple] = []
    todo: list[tuple[int, Path, int, float]] = []
    for post, path in dict.fromkeys(found):
        stat = path.stat()
        old = known.get((str(path), stat.st_size, stat.st_mtime))
        if old is not None:
            rows.append((post, str(path), stat.st_size, stat.st_mtime, old))
        else:
            todo.append((post, path, stat.st_size, stat.st_mtime))
    failed = []
    with (
        Stage(
            msg("hash the pictures"), reporter, total=len(todo), unit=msg("files"), cancel=cancel
        ) as stage,
        ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool,
    ):

        def one(item: tuple[int, Path, int, float]) -> tuple | None:
            if cancel.is_cancelled:
                return None
            try:
                return (item[0], str(item[1]), item[2], item[3], dhash(item[1]))
            except Exception as exc:  # not a picture libvips reads: named, not fatal
                log.debug("no fingerprint for %s: %s", item[1], exc)
                failed.append(item[1].name)
                return None

        for row in pool.map(one, todo):
            if row is not None:
                rows.append(row)
            stage.advance(1)
    cancel.check()
    frame = pl.DataFrame(rows, schema=SCHEMA, orient="row").sort(["id", "path"])
    path = index_path(ws.paths.root)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_parquet_atomic(frame, path)
    VERSION[0] += 1
    return {
        "folders": len(folders),
        "pictures": frame.height,
        "posts": frame["id"].n_unique(),
        "hashed": len(todo) - len(failed),
        "kept": frame.height - (len(todo) - len(failed)),
        "unmatched": unmatched,
        "failed": len(failed),
        "failed_examples": failed[:5],
    }


def distances(index: pl.DataFrame, target: int) -> pl.DataFrame:
    """``(id, distance)``: each post's nearest saved picture to ``target``, nearest first."""
    return (
        index.select(
            "id",
            (pl.col("hash") ^ pl.lit(target, dtype=pl.UInt64))
            .bitwise_count_ones()
            .cast(pl.Int32)
            .alias("distance"),
        )
        .group_by("id")
        .agg(pl.col("distance").min())
        .sort(["distance", "id"])
    )
