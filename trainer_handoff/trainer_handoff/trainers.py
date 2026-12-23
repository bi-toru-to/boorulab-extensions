"""The file each trainer reads to find a dataset, made from a saved folder.

Every trainer here reads the same thing: a folder of pictures and videos, each with a
caption file of the same name -- which is what a save with tag files is. What differs
is the small file that points at it and says how it is cut up: sizes, frame counts,
repeats. One function a trainer, registered by name, so another can be added the same
way (:func:`trainer`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable

from boorulab.i18n import msg

from .families import Family

PICTURES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".bmp", ".avif", ".gif"})
VIDEOS = frozenset({".mp4", ".webm", ".mov", ".mkv"})


@dataclass(frozen=True)
class Folder:
    """A folder of the dataset, and what is in it."""

    path: Path
    images: int = 0
    videos: int = 0
    #: (media, caption) for each file, the caption file's text or "".
    items: tuple[tuple[Path, str], ...] = ()
    #: The caption files that are not UTF-8, the one encoding the trainers read.
    not_utf8: tuple[Path, ...] = ()


@dataclass(frozen=True)
class Plan:
    """What the files describe: the folders, and how they are cut up."""

    folders: tuple[Folder, ...]
    family: Family
    resolution: int
    frames: tuple[int, ...]
    repeats: int
    #: Where the files go, and where caches are pointed.
    home: Path
    #: The same pictures in the other size, full or resized, in folders not listed.
    left_out: tuple[Path, ...] = ()
    #: Folders in ``home`` not listed, holding files of the same names: masks, a backup.
    aside: tuple[Path, ...] = ()
    #: Folders a tool made there that hold pictures: ai-toolkit's ``_controls``.
    made: tuple[Path, ...] = ()
    #: How many tags at the start of a caption stay there when a tool shuffles them.
    keep_first: int = 0

    def seen_by(self, made: Trainer) -> Plan:
        """The plan as ``made`` finds it: without the pictures it does not open, nor a
        folder that then holds nothing."""
        if not made.unread:
            return self
        folders = []
        for folder in self.folders:
            items = tuple(i for i in folder.items if i[0].suffix.lower() not in made.unread)
            lost = len(folder.items) - len(items)
            if items:
                folders.append(replace(folder, images=folder.images - lost, items=items))
        return replace(self, folders=tuple(folders))


@dataclass(frozen=True)
class Trainer:
    name: str
    label: str
    file: str
    write: Callable[[Plan], str] = field(repr=False)
    #: How the trainer is pointed at the file, for the notes; ``{file}`` is its path.
    use: str = ""
    #: Whether it takes videos.
    video: bool = True
    #: Whether it reads a folder's subfolders too.
    subfolders: bool = False
    #: The names of subfolders it passes over all the same.
    passes_over: frozenset[str] = frozenset()
    #: Pictures it does not open, and passes over.
    unread: frozenset[str] = frozenset()
    #: Whether it runs on Windows only in WSL 2, where a path is written another way.
    linux: bool = False

    def path(self, path: Path) -> Path | str:
        """``path`` as the tool is given it."""
        return in_wsl(path) if self.linux else path


TRAINERS: dict[str, Trainer] = {}


def trainer(name: str, *, label: str, file: str, use: str, **rest: Any) -> Callable:
    """Register a trainer's file: ``fn(plan) -> text``."""

    def register(fn: Callable[[Plan], str]) -> Callable[[Plan], str]:
        TRAINERS[name] = Trainer(name, label, file, fn, use, **rest)
        return fn

    return register


def q(value: object) -> str:
    """A TOML (or JSON) string or value; a path is written with forward slashes."""
    if isinstance(value, Path):
        value = value.as_posix()
    return json.dumps(value, ensure_ascii=False)


def in_wsl(path: Path) -> str:
    """``path`` as WSL 2 sees it: ``C:/pictures`` is ``/mnt/c/pictures`` there."""
    text = path.as_posix()
    return f"/mnt/{text[0].lower()}{text[2:]}" if re.match("[A-Za-z]:/", text) else text


def _images(plan: Plan) -> list[Folder]:
    return [f for f in plan.folders if f.images]


def _videos(plan: Plan) -> list[Folder]:
    return [f for f in plan.folders if f.videos]


def _outermost(folders: Iterable[Folder]) -> list[Folder]:
    """The folders that are in none of the others, each counting what those inside it
    hold: for a tool that reads a folder's subfolders too, and would take them twice."""
    out: list[Folder] = []
    for folder in sorted(folders, key=lambda f: len(f.path.parts)):
        for i, outer in enumerate(out):
            if folder.path.is_relative_to(outer.path):
                out[i] = replace(
                    outer,
                    images=outer.images + folder.images,
                    videos=outer.videos + folder.videos,
                    items=outer.items + folder.items,
                )
                break
        else:
            out.append(folder)
    return sorted(out, key=lambda f: f.path)


def _for_family(plan: Plan) -> list[Folder]:
    """The folders with something the family's model is trained on."""
    return list(plan.folders) if plan.family.kind == "video" else _images(plan)


def seen_twice(plan: Plan) -> int:
    """How many files a tool reading subfolders finds in both sizes: those left out that
    are inside a listed folder all the same."""
    kinds = PICTURES if plan.family.kind == "image" else PICTURES | VIDEOS
    listed = {f.path for f in _for_family(plan)}
    return sum(
        path.suffix.lower() in kinds and not listed.isdisjoint(path.parents)
        for path in plan.left_out
    )


def walked_into(plan: Plan, made: Trainer) -> list[Path]:
    """The folders left out that a tool reading subfolders, ``made``, reads all the same,
    being inside a listed one; each the outermost."""
    listed = {f.path for f in _for_family(plan)}
    left = {*plan.aside, *(f for f in plan.made if f.name not in made.passes_over)}
    return sorted(
        f for f in left if not listed.isdisjoint(f.parents) and left.isdisjoint(f.parents)
    )


def longest(plan: Plan) -> int:
    """The one frame count, for a tool that takes one."""
    return max(plan.frames, default=1)


@trainer(
    "kohya_sd_scripts",
    label="kohya-ss sd-scripts",
    file="kohya_dataset.toml",
    video=False,
    unread=frozenset({".gif"}),
    use="--dataset_config {file}",
)
def kohya(plan: Plan) -> str:
    tags = plan.family.captions == "tags"
    lines = [
        "[general]",
        'caption_extension = ".txt"',
        f"shuffle_caption = {q(tags)}",
        f"keep_tokens = {plan.keep_first if tags else 0}",
        "",
        "[[datasets]]",
        f"resolution = {plan.resolution}",
        "batch_size = 1",
        "enable_bucket = true",
        "bucket_no_upscale = true",
        # It stops where this is under the size, though unused while nothing is enlarged.
        f"max_bucket_reso = {max(1024, 2 * plan.resolution)}",
    ]
    for folder in _images(plan):
        lines += [
            "",
            "  [[datasets.subsets]]",
            f"  image_dir = {q(folder.path)}",
            f"  num_repeats = {plan.repeats}",
        ]
    return "\n".join(lines) + "\n"


@trainer(
    "musubi_tuner",
    label="kohya-ss musubi-tuner",
    file="musubi_dataset.toml",
    unread=frozenset({".gif"}),
    use="--dataset_config {file}",
)
def musubi(plan: Plan) -> str:
    # A width and a height, of which it keeps the area: the same as the other tools'.
    lines = [
        "[general]",
        f"resolution = [{plan.resolution}, {plan.resolution}]",
        'caption_extension = ".txt"',
        "batch_size = 1",
        "enable_bucket = true",
        "bucket_no_upscale = false",
    ]
    for i, folder in enumerate(_images(plan)):
        lines += [
            "",
            "[[datasets]]",
            f"image_directory = {q(folder.path)}",
            f"cache_directory = {q(plan.home / '_cache' / f'musubi_images_{i}')}",
            f"num_repeats = {plan.repeats}",
        ]
    # For a picture model musubi-tuner stops at a video dataset ("Unsupported architecture").
    for i, folder in enumerate(_videos(plan) if plan.family.kind == "video" else []):
        frames = [n for n in plan.frames if n > 1] or [1]
        lines += [
            "",
            "[[datasets]]",
            f"video_directory = {q(folder.path)}",
            f"cache_directory = {q(plan.home / '_cache' / f'musubi_videos_{i}')}",
            f"target_frames = [{', '.join(map(str, frames))}]",
            'frame_extraction = "head"',
            f"num_repeats = {plan.repeats}",
        ]
    return "\n".join(lines) + "\n"


@trainer(
    "diffusion_pipe",
    label="diffusion-pipe",
    file="diffusion_pipe_dataset.toml",
    linux=True,
    use=msg("dataset = {file} in the run's own config"),
)
def diffusion_pipe(plan: Plan) -> str:
    lines = [
        f"resolutions = [{plan.resolution}]",
        "enable_ar_bucket = true",
        "min_ar = 0.5",
        "max_ar = 2.0",
        "num_ar_buckets = 7",
    ]
    if plan.family.kind == "video":
        lines.append(f"frame_buckets = [{', '.join(map(str, sorted({1, *plan.frames})))}]")
    for folder in _for_family(plan):
        path = q(in_wsl(folder.path))
        lines += ["", "[[directory]]", f"path = {path}", f"num_repeats = {plan.repeats}"]
    return "\n".join(lines) + "\n"


@trainer(
    "ai_toolkit",
    label="ostris ai-toolkit",
    file="ai_toolkit_datasets.yaml",
    subfolders=True,
    passes_over=frozenset({"_controls"}),
    unread=frozenset({".gif", ".bmp", ".avif"}),
    use=msg("its datasets: list goes in the job's config, under process"),
)
def ai_toolkit(plan: Plan) -> str:
    sizes = sorted({min(plan.resolution, s) for s in (512, 768, plan.resolution)})
    datasets = []
    for folder in _outermost(_for_family(plan)):
        entry = {
            "folder_path": folder.path.as_posix(),
            "caption_ext": "txt",
            "caption_dropout_rate": 0.05,
            # It shuffles every tag, the first ones too.
            "shuffle_tokens": plan.family.captions == "tags" and not plan.keep_first,
            "cache_latents_to_disk": True,
            "resolution": sizes,
            "num_repeats": plan.repeats,
        }
        if folder.videos and plan.frames:
            entry["num_frames"] = longest(plan)
        datasets.append(entry)
    # JSON is YAML: written so, it reads the same in either.
    return json.dumps({"datasets": datasets}, ensure_ascii=False, indent=2) + "\n"


@trainer(
    "simpletuner",
    label="SimpleTuner",
    file="multidatabackend.json",
    subfolders=True,
    linux=True,
    use="--data_backend_config {file}",
)
def simpletuner(plan: Plan) -> str:
    backends: list[dict] = []
    # A backend takes pictures or videos, never both, from its folder and those inside.
    wanted: list[tuple[Folder, dict]] = [(folder, {}) for folder in _outermost(_images(plan))]
    if plan.family.kind == "video":
        # It wants the shortest video to take no shorter than the frames it trains on.
        video = {"num_frames": longest(plan), "min_frames": longest(plan)}
        wanted += [
            (f, {"dataset_type": "video", "video": video}) for f in _outermost(_videos(plan))
        ]
    for i, (folder, kind) in enumerate(wanted):
        backends.append(
            {
                "id": f"boorulab-{i}",
                "type": "local",
                "instance_data_dir": in_wsl(folder.path),
                "caption_strategy": "textfile",
                "resolution": plan.resolution,
                "resolution_type": "pixel_area",
                "minimum_image_size": plan.resolution // 2,
                "repeats": max(0, plan.repeats - 1),
                "cache_dir_vae": in_wsl(plan.home / "_cache" / f"simpletuner_vae_{i}"),
                **kind,
            }
        )
    backends.append(
        {
            "id": "text-embeds",
            "type": "local",
            "dataset_type": "text_embeds",
            "default": True,
            "cache_dir": in_wsl(plan.home / "_cache" / "simpletuner_text"),
        }
    )
    return json.dumps(backends, ensure_ascii=False, indent=2) + "\n"


@trainer(
    "metadata_jsonl",
    label=msg("A metadata.jsonl (Hugging Face image folder)"),
    file="metadata.jsonl",
    use=msg("a folder dataset read by Hugging Face datasets, diffusers' scripts and others"),
)
def metadata_jsonl(plan: Plan) -> str:
    rows = []
    for folder in _for_family(plan):
        for media, caption in folder.items:
            if plan.family.kind == "image" and media.suffix.lower() in VIDEOS:
                continue
            rows.append(
                json.dumps(
                    {"file_name": relative(media, plan.home), "text": caption},
                    ensure_ascii=False,
                )
            )
    return "\n".join(rows) + ("\n" if rows else "")


def relative(path: Path, home: Path) -> str:
    """``path`` as seen from ``home``, with forward slashes; whole where it is elsewhere."""
    return (path.relative_to(home) if path.is_relative_to(home) else path).as_posix()
