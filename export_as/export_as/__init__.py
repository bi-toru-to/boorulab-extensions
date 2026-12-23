"""Export as: the posts a search selects -- or a whole database -- in another format,
starting with SQLite, a file any SQL tool opens.

File > Export as… asks what to export, in which format, and where; a job writes it.
The formats are a point other extensions add to (``export formats``): an entry has a
``name``, ``label``, ``help``, ``suffix`` and ``write(directory, target, site=...,
version=..., reporter=..., cancel=...)``, given a BooruLab export (Parquet) of the
selection to turn into the file ``target``.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

from pydantic import Field

from boorulab.contribution_points import contribution_point
from boorulab.errors import ConfigError
from boorulab.events import Cancellation, Reporter
from boorulab.i18n import msg
from boorulab.operations import operation
from boorulab.service.ops import QueryArgs

from .sqlite import write_sqlite

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Export as",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "Export the posts a search selects, or a whole database, as an SQLite "
    "file, or in any format another extension adds.",
}

__all__ = ["BOORULAB_EXTENSION", "FORMATS", "write_sqlite"]

#: The formats there are; other extensions add to it.
FORMATS = contribution_point("export formats", "The formats File > Export as… can write.")
FORMATS.add(
    {
        "name": "sqlite",
        "order": 10,
        "suffix": ".sqlite",
        "label": "SQLite database",
        "help": "One file any SQL tool opens: posts, tags, the tags of each post, pools "
        "and what was exported, indexed for joins.",
        "write": write_sqlite,
    }
)

_FILE_NAME = re.compile(r"^[^\\/:*?\"<>|]{1,120}$")


class ExportArgs(QueryArgs):
    """What to export, in which format, and where."""

    everything: bool = Field(default=False, description="The whole database, not the query.")
    format: str = Field(default="sqlite", description="A format's name (export_formats).")
    folder: str = Field(min_length=1, description="The folder the file goes in.")
    file_name: str = Field(
        min_length=1, description="The file's name; the format's suffix is added when it lacks it."
    )
    replace: bool = Field(default=False, description="Write over a file already there.")


def _target(args: ExportArgs) -> tuple[Any, Path]:
    spec = next((f for f in FORMATS.specs() if f["name"] == args.format), None)
    if spec is None:
        raise ConfigError(
            msg(
                "no export format {name!r}; one of {names}",
                name=args.format,
                names=", ".join(FORMATS.names()),
            ),
            field_path=("format",),
            input_value=args.format,
        )
    if not _FILE_NAME.match(args.file_name) or args.file_name.strip(" .") != args.file_name.strip():
        raise ConfigError(
            msg("{name!r} cannot be a file's name", name=args.file_name),
            field_path=("file_name",),
            input_value=args.file_name,
        )
    folder = Path(args.folder).expanduser()
    if not folder.is_dir():
        raise ConfigError(
            msg("the folder {folder} is not there", folder=str(folder)),
            field_path=("folder",),
            input_value=args.folder,
        )
    name = args.file_name.strip()
    target = folder / (name if name.lower().endswith(spec["suffix"]) else name + spec["suffix"])
    if target.exists() and not args.replace:
        raise ConfigError(
            msg("{file} is there already; choose another name, or replace it", file=target.name),
            field_path=("file_name",),
            input_value=args.file_name,
        )
    return spec, target


def _check(svc: Any, args: ExportArgs) -> None:
    """Before the job starts: the format, the file and the query are as they must be."""
    _target(args)
    if not args.everything:
        svc.query(args)


@operation(
    "export_formats", QueryArgs, group="export", light=True, words=frozenset({"label", "help"})
)
def _export_formats(svc: Any, args: QueryArgs) -> list[dict[str, Any]]:
    """The formats File > Export as… offers: each one's name, label, help and suffix."""
    return [{k: f.get(k, "") for k in ("name", "label", "help", "suffix")} for f in FORMATS.specs()]


@operation(
    "export_as",
    ExportArgs,
    job=True,
    group="export",
    check=lambda svc, a: _check(svc, a),
    title=lambda a: msg("Export as {file}", file=a.file_name),
    folder=lambda svc, a: str(Path(a.folder).expanduser()),
)
def _export_as(
    svc: Any, args: ExportArgs, reporter: Reporter, cancel: Cancellation
) -> dict[str, Any]:
    """Export the posts the query selects, or the whole database, with their tags and
    pools, as one file in one of the formats export_formats lists."""
    from boorulab import Query, __version__ as boorulab_version
    from boorulab.database_export import write_database_export

    spec, target = _target(args)
    ws = svc.workspace(args.db)
    query = Query() if args.everything else svc.query(args)
    work = target.with_name(f".{target.name}.boorulab-export")
    try:
        exported = write_database_export(
            ws, query, work, replace=True, reporter=reporter, cancel=cancel
        )
        counts = spec["write"](
            work, target, site=ws.site, version=boorulab_version, reporter=reporter, cancel=cancel
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {
        "path": str(target),
        "format": spec["name"],
        "posts": exported.posts,
        "tags": exported.tags,
        "pools": exported.pools,
        "rows": counts,
        "bytes": target.stat().st_size,
    }
