"""Hand off to a trainer: the files a training tool reads, written beside what a save put
in its folder.

A save with tag files already makes what every LoRA trainer reads -- pictures and
videos, each with a caption file of the same name. This adds the small file each tool
wants pointing at it (:mod:`.trainers`): kohya-ss sd-scripts and musubi-tuner,
diffusion-pipe, ostris ai-toolkit, SimpleTuner, or a ``metadata.jsonl``; cut up as the
model family wants (:mod:`.families`) -- its size, its videos' frame counts and rate --
and ``HANDOFF.md``, saying which file is for which tool, what the family wants and what
in the folder does not fit it. Nothing is trained here, and nothing is sent anywhere.

Two ways in: a save step ("Hand off to a trainer" under the Save dialog's further
steps, after the files land, are resized and get their tag files), and, for a folder
saved before, "Hand off to a trainer…" on its row in History.
"""

from __future__ import annotations

import codecs
import locale
import os
import re
from collections.abc import Callable, Collection, Iterable
from pathlib import Path
from typing import Annotated, Any, Literal, NamedTuple

import polars as pl
from pydantic import BaseModel, Field

from boorulab.errors import ConfigError
from boorulab.i18n import msg
from boorulab.operations import operation
from boorulab.runner import StageContext, stage
from boorulab.service.ops import DbArgs

from .families import FAMILIES, Family
from .notes import NOTES, notes
from .trainers import PICTURES, TRAINERS, VIDEOS, Folder, Plan

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Hand off to a trainer",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "Writes the files training tools read beside a saved folder: kohya-ss, "
    "musubi-tuner, diffusion-pipe, ai-toolkit, SimpleTuner.",
}

__all__ = ["BOORULAB_EXTENSION", "FAMILIES", "TRAINERS", "HandoffOptions", "hand_off"]

TrainerName = Literal[
    "kohya_sd_scripts",
    "musubi_tuner",
    "diffusion_pipe",
    "ai_toolkit",
    "simpletuner",
    "metadata_jsonl",
]
FamilyName = Literal[
    "tag_image", "text_image", "wan_video", "ltx_video", "hunyuan_video", "other_video"
]


class HandoffOptions(BaseModel):
    family: FamilyName = Field(
        default="tag_image",
        title="Model family",
        description="What the model is like: its size, its videos' frame counts and rate, "
        "and whether it reads tags or sentences.",
        json_schema_extra={"x-choice-labels": {f.name: f.choice for f in FAMILIES.values()}},
    )
    trainers: tuple[TrainerName, ...] = Field(
        default=(),
        title="Files for",
        description="The tools a file is written for; each is small. None ticked: those "
        "known to train the family.",
        json_schema_extra={
            "x-choice-labels": {t.name: t.label for t in TRAINERS.values()},
            "x-empty": msg("(none: those known to train the family)"),
        },
    )
    resolution: int | None = Field(
        default=None,
        ge=256,
        le=4096,
        title="Size",
        description="The side of the square whose area each picture "
        "is trained at. Empty: the family's.",
        json_schema_extra={"x-empty": msg("(the family's)")},
    )
    frames: tuple[Annotated[int, Field(ge=1)], ...] | None = Field(
        default=None,
        title="Frame counts",
        description="What videos are cut to, each rounded down to a count the family "
        "allows. Empty: the family's.",
        json_schema_extra={"x-empty": msg("(the family's)")},
    )
    keep_first: int = Field(
        default=1,
        ge=0,
        le=100,
        title="First tags kept in place",
        description="How many tags at the start of each caption stay there where a tool "
        "shuffles tags: a word of your own before them, such as a style's name. "
        "ai-toolkit can keep none, so it shuffles only at 0.",
    )
    repeats: int = Field(
        default=1,
        ge=1,
        le=1000,
        title="Repeats",
        description="How many times each file is seen in a pass.",
    )


def _family(options: HandoffOptions) -> Family:
    return FAMILIES[options.family]


def _trainers(options: HandoffOptions) -> tuple[str, ...]:
    """The tools chosen, or those known to train the family."""
    return options.trainers or _family(options).trainers


def read_caption(path: Path) -> tuple[str, bool]:
    """The text of a caption file, and whether it is UTF-8. A save's always is; one put
    there by another program may not be: UTF-16, as Windows PowerShell's ``>`` writes, or
    the system's own code page."""
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig").strip(), True
    except UnicodeDecodeError:
        utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
        encoding = "utf-16" if utf16 else locale.getencoding()
        return data.decode(encoding, errors="replace").strip(), False


#: The tokens of a caption sd-scripts reads unless told otherwise: a word or a comma is
#: one at least.
CLIP_TOKENS = 75
_WORDS = re.compile(r"[^\s,]+|,")
#: Common tags that say something of the file or its upload, not of what it shows, as
#: they are spelled with spaces.
_ABOUT_FILE = frozenset(
    "highres,absurdres,incredibly absurdres,lowres,commentary,commentary request,"
    "english commentary,translation request,translated,bad id,md5 mismatch,"
    "hi res,absurd res,conditional dnp".split(",")
)


def _tags(caption: str) -> set[str]:
    return {tag.strip().replace("_", " ") for tag in caption.split(",")}


def read_folders(paths: list[Path]) -> list[Folder]:
    """Each folder holding saved media, with its files and their captions."""
    by_folder: dict[Path, list[Path]] = {}
    for path in paths:
        if path.suffix.lower() in PICTURES | VIDEOS:
            by_folder.setdefault(path.parent, []).append(path)
    out = []
    for folder, files in sorted(by_folder.items()):
        items, not_utf8 = [], []
        for media in sorted(files):
            caption = media.with_suffix(".txt")
            text, utf8 = read_caption(caption) if caption.is_file() else ("", True)
            items.append((media, text))
            if not utf8:
                not_utf8.append(caption)
        out.append(
            Folder(
                folder,
                images=sum(p.suffix.lower() in PICTURES for p in files),
                videos=sum(p.suffix.lower() in VIDEOS for p in files),
                items=tuple(items),
                not_utf8=tuple(not_utf8),
            )
        )
    return out


#: Folders the tools make in a folder they train on, and BooruLab's reports: what is in
#: them was not saved there (ai-toolkit's ``_controls`` are pictures, of the same names).
_MADE = frozenset({"_controls", "_latent_cache", "_cache", "_reports"})


def _media(folder: Path) -> tuple[dict[Path, list[Path]], set[Path]]:
    """Every picture and video under ``folder``, by the folder it is in, relative; and
    the folders a tool made there that hold some."""
    out: dict[Path, list[Path]] = {}
    made: set[Path] = set()
    if folder.is_dir():
        for path in sorted(folder.rglob("*")):
            if path.suffix.lower() in PICTURES | VIDEOS and path.is_file():
                place = path.parent.relative_to(folder)
                own = next((i for i, part in enumerate(place.parts, 1) if part in _MADE), None)
                if own is None:
                    out.setdefault(place, []).append(path)
                else:
                    made.add(folder.joinpath(*place.parts[:own]))
    return out, made


def _reported(home: Path) -> Path | None:
    """The folder the last save that resized put its copies in, as its report says: a
    profile may call it anything. None where there is no report, or the copies took the
    originals' place.

    The reports are in the folder saved into, or above it: a collection's batch has its
    own folder (``sub/5_batch``) under the one that holds them."""
    scans: dict[str, Callable[[Path], pl.LazyFrame]]
    scans = {".parquet": pl.scan_parquet, ".csv": pl.scan_csv}
    for base in (home, *home.parents):
        for path in sorted((base / "_reports").rglob("resize.*")):
            scan = scans.get(path.suffix)
            if scan is None:
                continue
            try:
                # One file with a copy says where they all are.
                paths = scan(path).select(pl.col("source", "output").cast(pl.String))
                made = paths.drop_nulls().head(1).collect()
            except (OSError, pl.exceptions.PolarsError):
                continue  # a report cut short, or another program's file of that name
            for source, output in made.iter_rows():
                folder = _copies_of(home, base, Path(source).absolute(), Path(output).absolute())
                if folder is not None and folder != home and folder.is_dir():
                    return folder
    return None


def _copies_of(home: Path, base: Path, source: Path, output: Path) -> Path | None:
    """The folder that holds the copies of ``home``'s files as ``home`` itself does, going
    by one of them, ``source``, and its copy; None where the file is not of ``home``.
    ``base`` is the folder that holds the report."""
    if not source.is_relative_to(home):
        # A folder moved or renamed since: the report has the paths of then.
        if source.anchor != output.anchor:
            return None
        then = Path(os.path.commonpath([source.parent, output.parent]))
        source, output = base / source.relative_to(then), base / output.relative_to(then)
        if not source.is_relative_to(home):
            return None
    depth = len(source.relative_to(home).parts)
    return output.parents[depth - 1] if depth <= len(output.parents) else None


def _copies_within(
    media: dict[Path, list[Path]],
    copies: dict[Path, list[Path]],
    sure: Collection[Path] = frozenset(),
) -> list[Path]:
    """The folders that hold nothing but second copies, each the outermost: every file of
    theirs is one of the same name and kind in the same place under a folder they are in,
    the saved folder itself (``masks/ana`` and ``ana``) or one inside it (``ana/masks`` and
    ``ana``), there or among the resized ``copies``. Masks, a backup or the copies of an
    earlier size, as likely as not: never taken for the saved pictures. The folders in
    ``sure`` are known to be none of those, nor is one they are in."""

    def known(files: list[Path]) -> set[tuple[str, bool]]:
        return {(p.stem, p.suffix.lower() in VIDEOS) for p in files}

    held = {place: known(files) for place, files in media.items()}
    names = {
        place: held.get(place, set()) | known(copies.get(place, [])) for place in {*held, *copies}
    }
    within: dict[Path, list[Path]] = {}
    for place in held:
        for top in (place, *place.parents)[:-1]:  # the last is the saved folder itself
            within.setdefault(top, []).append(place)
    found: set[Path] = set()
    # The innermost first: a backup of a backup leaves the outer one nothing but copies.
    for top in sorted(within, key=lambda top: -len(top.parts)):
        rest = [p for p in within[top] if found.isdisjoint((p, *p.parents))]
        if not any(p in sure for p in rest) and any(
            all(held[p] <= names.get(base / p.relative_to(top), set()) for p in rest)
            for base in top.parents
        ):
            found.add(top)
    return sorted(top for top in found if found.isdisjoint(top.parents))


class Gathered(NamedTuple):
    """What of a saved folder a trainer is pointed at."""

    #: The pictures and videos, each once.
    paths: list[Path]
    #: The same ones in the other size, left out.
    left: list[Path]
    #: How many have no resized copy, and so keep their folder's copies out.
    full_size: int
    #: How many are left out altogether: there only in the size their folder is not
    #: listed at.
    other_size: int
    #: Folders left out, holding only files of the same names as those listed.
    aside: list[Path]
    #: Folders a tool made that hold pictures, left out as well.
    made: list[Path]


def gather(home: Path, resized: Path | None = None, unusable: Iterable[Path] = ()) -> Gathered:
    """The pictures and videos of a saved folder, each once.

    Trainers are pointed at folders, not files. So a folder whose every file has a
    resized copy gives its place to the copies; one with files that have none (saved
    before resizing was chosen) stays, and its copies are left out. Where each size has
    files the other lacks (an original deleted since, as well), the size with more of
    them is listed: nothing is trained twice. A copy is the file of the same name,
    whatever its format, in the same place under ``resized`` -- not given, the "resized"
    folder the app's saves make, in ``home`` or, for a collection's batch, in the folder
    ``home`` is in, else the one the save's report names. Any other folder of files with
    the same names (masks, a backup), among the copies too, is left out, and named.
    ``unusable`` are files known to be broken, which need no copy.
    """
    media, made = _media(home)
    usual = (base / "resized" / home.relative_to(base) for base in (home, *home.parents))
    resized = resized or next((f for f in usual if f.is_dir()), None) or _reported(home)
    copies: dict[Path, list[Path]] = {}
    if resized is not None:
        copies, also = _media(resized)
        made |= also
        media = {p: files for p, files in media.items() if not (home / p).is_relative_to(resized)}
    again = _copies_within(media, copies)
    second = [home / place for place in again]
    if resized is not None:
        # Masks put beside the resized copies; not the copies of a folder that is listed.
        own = {p for p in media if not any(p.is_relative_to(folder) for folder in again)}
        again = _copies_within(copies, media, own)
        second += [resized / place for place in again]
        copies = {
            p: files
            for p, files in copies.items()
            if not any(p.is_relative_to(folder) for folder in again)
        }
    broken = set(unusable)
    out: list[Path] = []
    left: list[Path] = []
    full_size = other_size = 0
    for place, files in media.items():
        if any((home / place).is_relative_to(folder) for folder in second):
            continue
        names = {p.stem for p in files if p not in broken}
        copied = {p.stem for p in copies.get(place, ())}
        both = names & copied
        if copied and (both == names or (both and len(copied) > len(names))):
            left += [p for p in files if p.stem in copied]
            other_size += len(names - copied)
            continue
        out += files
        if both:
            left += [p for p in copies.pop(place) if p.stem in names]
            full_size += len(names - copied)
            other_size += len(copied - names)
    return Gathered(
        out + [p for files in copies.values() for p in files],
        left,
        full_size,
        other_size,
        sorted(second),
        sorted(made),
    )


def hand_off(
    home: Path,
    options: HandoffOptions,
    *,
    resized: Path | None = None,
    unusable: Iterable[Path] = (),
) -> dict[str, Any]:
    """Write each chosen trainer's file, and the notes, into ``home`` for all the
    pictures and videos saved there (:func:`gather`). What was written and what does not
    fit, counted."""
    family = _family(options)
    home = home.absolute()
    got = gather(
        home, resized.absolute() if resized else None, [path.absolute() for path in unusable]
    )
    folders = tuple(read_folders(got.paths))
    plan = Plan(
        folders=folders,
        family=family,
        resolution=options.resolution or family.resolution,
        frames=family.counted(options.frames or family.frames),
        repeats=options.repeats,
        home=home,
        left_out=tuple(got.left),
        aside=tuple(got.aside),
        made=tuple(got.made),
        keep_first=options.keep_first,
    )
    home.mkdir(parents=True, exist_ok=True)
    items = [item for f in folders for item in f.items]
    written = []
    for name in _trainers(options):
        made = TRAINERS[name]
        text = made.write(plan.seen_by(made))
        (home / made.file).write_text(text, encoding="utf-8")
        written.append(made.file)
    tags = family.captions == "tags"
    missing = {media for media, _ in items if not media.with_suffix(".txt").is_file()}
    found = {
        "uncaptioned": len(missing),
        "empty": sum(1 for media, caption in items if not caption and media not in missing),
        "not_utf8": sum(len(f.not_utf8) for f in folders),
        "videos": sum(f.videos for f in folders),
        "pictures": sum(f.images for f in folders),
        "underscores": sum(1 for _, caption in items if "_" in caption)
        if family.captions == "sentences"
        else 0,
        # Tags apart by something else: a tool that shuffles them splits at commas.
        "no_commas": sum(1 for _, text in items if "," not in text and len(text.split()) > 3)
        if tags
        else 0,
        # A backslash is for a prompt box; a trainer reads the caption as it is.
        "escaped": sum(1 for _, text in items if re.search(r"\\[()\[\]]", text)),
        "about_file": sum(1 for _, text in items if tags and _ABOUT_FILE.intersection(_tags(text))),
        "long": sum(1 for _, text in items if tags and len(_WORDS.findall(text)) > CLIP_TOKENS),
        # What the family's model can be trained on at all.
        "usable": sum(f.images + (f.videos if family.kind == "video" else 0) for f in folders),
        "aside": len(got.aside),
        "full_size": got.full_size,
        "other_size": got.other_size,
    }
    (home / NOTES).write_text(notes(plan, _trainers(options), found), encoding="utf-8")
    return {"folder": str(home), "files": [*written, NOTES], **found}


def _check(options: HandoffOptions, profile: Any) -> None:
    if "tag_files" not in profile.stages:
        raise ConfigError(
            msg("a trainer reads each file's caption: turn on tag files for this save"),
            field_path=("stages",),
        )


def _summary(options: HandoffOptions, profile: Any) -> str:
    return msg(
        "files for {trainers}, for {family}",
        trainers=", ".join(TRAINERS[t].label for t in _trainers(options)),
        family=_family(options).label,
    )


@stage(
    "trainer_handoff",
    order=70,
    label="Hand off to a trainer",
    options=HandoffOptions,
    check=_check,
    summary=_summary,
    # Once for the whole folder: a save from several sites is one hand-off.
    scope="folder",
)
def trainer_handoff(ctx: StageContext) -> dict[str, Any]:
    """Write the files training tools read beside the saved pictures and videos, and
    HANDOFF.md saying which is for which tool."""
    # Everything the folder holds, not this run's alone: a folder saved into again
    # trains on all of it.
    resize = ctx.results.get("resize")
    if resize is None:
        return hand_off(Path(ctx.dest), ctx.options)
    failed = resize.df.filter(resize.df["status"] == "failed")["source"]
    return hand_off(
        Path(ctx.dest),
        ctx.options,
        resized=Path(resize.output_dir) if resize.output_dir else None,
        unusable=[Path(p) for p in failed.to_list()],
    )


class HandoffArgs(DbArgs):
    """A folder of a ledger, and how it is handed off."""

    name: str = Field(min_length=1, description="The ledger's name.")
    run: str = Field(min_length=1, description="The folder, as the ledger names it.")
    options: HandoffOptions = Field(default_factory=HandoffOptions)


@operation("handoff_folder", HandoffArgs, group="history")
def _handoff_folder(svc: Any, args: HandoffArgs) -> dict[str, Any]:
    """Write the files training tools read into a saved folder, and HANDOFF.md."""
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
    folder = Path(args.run)
    folder = folder if folder.is_absolute() else Path(ws.paths.root) / folder
    if not folder.is_dir():
        raise ConfigError(
            msg("the folder {folder} is not there", folder=str(folder)),
            field_path=("run",),
            input_value=args.run,
        )
    return hand_off(folder, args.options)
