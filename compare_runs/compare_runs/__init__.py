"""Compare a collection's runs: what each run into a folder chose and saved, and what
two of them differ by.

In the History screen, a folder's row offers "Compare runs…": a table of every run
into that folder -- when, what it chose, saved, found already there, failed, missed --
and, for any two, the posts only the earlier chose, only the later chose, both chose;
those that landed the second time after failing the first (recovered), and those that
never landed in either. Each of those becomes a post list in one click, to search or
leave out.

Read from the ledger every save keeps (:mod:`boorulab.history`); nothing is written but
the post lists asked for.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from boorulab.errors import ConfigError
from boorulab.i18n import msg, msgn
from boorulab.operations import operation
from boorulab.service.ops import DbArgs

from .runs import PARTS, compare, runs

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Compare runs",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "In History, each folder's runs side by side: what each chose and "
    "saved, and what two of them differ by.",
}

__all__ = ["BOORULAB_EXTENSION", "PARTS", "compare", "runs"]

Part = Literal["only_a", "only_b", "both", "recovered", "still_missing"]


class FolderArgs(DbArgs):
    """One folder of a ledger."""

    name: str = Field(min_length=1, description="The ledger's name.")
    run: str = Field(min_length=1, description="The folder, as the ledger names it.")


class CompareArgs(FolderArgs):
    """Two runs into a folder, by number (1 the first)."""

    a: int = Field(ge=1, description="The earlier run.")
    b: int = Field(ge=1, description="The later run.")


class ListArgs(CompareArgs):
    """One part of a comparison, put in a post list."""

    part: Part
    list: str = Field(min_length=1, description="The post list to add them to.")


def _frame(svc: Any, args: FolderArgs) -> Any:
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
    return ws.history(args.name).frame()


def _numbers(svc: Any, args: CompareArgs) -> Any:
    frame = _frame(svc, args)
    count = len(runs(frame, args.run))
    for key in ("a", "b"):
        if getattr(args, key) > count:
            raise ConfigError(
                msgn(
                    "{folder} has {n} run; there is no run {number}",
                    "{folder} has {n} runs; there is no run {number}",
                    count,
                    folder=args.run,
                    number=getattr(args, key),
                ),
                field_path=(key,),
                input_value=getattr(args, key),
            )
    return frame


@operation("runs_of_folder", FolderArgs, group="history", light=True)
def _runs_of_folder(svc: Any, args: FolderArgs) -> list[dict[str, Any]]:
    """Every run into one folder of a ledger, oldest first: when it started, the posts
    it chose, and how many were saved, already there, failed, missing, never landed."""
    return runs(_frame(svc, args), args.run)


@operation("runs_compare", CompareArgs, group="history", light=True)
def _runs_compare(svc: Any, args: CompareArgs) -> dict[str, Any]:
    """What two runs into a folder differ by: how many posts only the earlier chose,
    only the later, both; recovered (landed the second time, not the first), and still
    missing (landed in neither)."""
    parts = compare(_numbers(svc, args), args.run, args.a, args.b)
    return {"a": args.a, "b": args.b, "parts": {name: len(ids) for name, ids in parts.items()}}


@operation("runs_list", ListArgs, group="history", light=True)
def _runs_list(svc: Any, args: ListArgs) -> dict[str, Any]:
    """Put one part of a comparison of two runs in a post list, so a search can name
    it: list:name, -list:name."""
    from boorulab.lists import PostLists

    ids = compare(_numbers(svc, args), args.run, args.a, args.b)[args.part]
    if not ids:
        raise ConfigError(
            msg("no posts are in that part"), field_path=("part",), input_value=args.part
        )
    return {"list": args.list, "added": len(ids), "count": PostLists().add(args.list, ids)}
