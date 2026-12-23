"""HANDOFF.md: which file is for which tool, what the model family wants, and what in the
folder does not fit it, in the user's language."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path

from boorulab.i18n import msg, msgn, translate

from .trainers import (
    TRAINERS,
    Plan,
    Trainer,
    in_wsl,
    longest,
    q,
    relative,
    seen_twice,
    walked_into,
)

NOTES = "HANDOFF.md"
#: How many files a note names.
NAMED = 10


def say(text: object) -> str:
    return str(translate(text))


def notes(plan: Plan, trainers: tuple[str, ...], found: dict[str, int]) -> str:
    f = plan.family
    lines = [
        f"# {say(msg('Hand-off to a trainer'))}",
        "",
        say(
            msg(
                "Made by BooruLab. Each picture or video here has a caption file of the same name; "
                "the files below point a trainer at them."
            )
        ),
        "",
        f"## {say(msg('Files'))}",
        "",
    ]
    for name in trainers:
        made = TRAINERS[name]
        # By its whole path: a tool is started from its own folder, not from this one.
        use = msg(str(made.use), file=q(made.path(plan.home / made.file)))
        lines.append(f"- `{made.file}`: {say(made.label)} -- {say(use)}")
        lines += [f"  - {say(text)}" for text in _of_tool(made, plan, found)]
    older = [t.file for t in TRAINERS.values() if t.name not in trainers]
    if older := [file for file in older if (plan.home / file).is_file()]:
        text = msg("from an earlier hand-off, not renewed: {files}", files=", ".join(older))
        lines.append(f"- {say(text)}")
    lines += [
        "",
        f"## {say(msg('The model family'))}",
        "",
        f"**{say(f.label)}**" + (f" ({f.models})" if f.models else ""),
        "",
        *(f"- {say(text)}" for text in _of_family(plan)),
        "",
        f"## {say(msg('In the folder'))}",
        "",
        *(f"- {say(text)}" for text in _of_folder(plan, found)),
    ]
    return "\n".join(lines) + "\n"


def _of_tool(made: Trainer, plan: Plan, found: dict[str, int]) -> Iterator[object]:
    """What one tool does with this folder that is worth knowing first."""
    if plan.family.trainers and made.name not in (*plan.family.trainers, "metadata_jsonl"):
        yield msg("it is not known to train this family")
    seen = plan.seen_by(made)
    if not any(f.images or (f.videos and made.video and _of_video(plan)) for f in seen.folders):
        yield msg("nothing in this folder is for it: its file lists no picture or video")
    if made.linux and in_wsl(plan.home) != plan.home.as_posix():
        yield msg("on Windows it runs in WSL 2, so the paths are as they are there: /mnt/c/…")
    if not made.video and found["videos"]:
        yield msg("it takes pictures only: the videos are left out of it")
    unread = [
        media.suffix.lower()
        for folder in plan.folders
        for media, _ in folder.items
        if media.suffix.lower() in made.unread
    ]
    if unread:
        yield msgn(
            "it does not read {kinds} files: {n} is left out",
            "it does not read {kinds} files: {n} are left out",
            len(unread),
            kinds=", ".join(sorted(set(unread))),
        )
    if made.subfolders and (twice := seen_twice(plan)):
        yield msgn(
            "it reads subfolders too, and would train {n} file twice, full size and resized: move one of the two out of the folder first",
            "it reads subfolders too, and would train {n} files twice, full size and resized: move one of the two out of the folder first",
            twice,
        )
    if made.subfolders and (walked := walked_into(plan, made)):
        yield msg(
            "it reads subfolders too, so it would train what is in {folders}: move that out of the folder first",
            folders=_named(walked, plan),
        )
    if made.name == "kohya_sd_scripts":
        yield from _of_kohya(plan, found)
    if found["videos"] and plan.family.kind == "video":
        yield from _of_videos(made, plan)


def _of_video(plan: Plan) -> bool:
    return plan.family.kind == "video"


def _named(folders: Sequence[Path], plan: Plan) -> str:
    names = [relative(folder, plan.home) for folder in folders]
    return ", ".join(names[:NAMED]) + (", …" if len(names) > NAMED else "")


def _of_kohya(plan: Plan, found: dict[str, int]) -> Iterator[object]:
    if found["empty"]:
        yield msg("it stops at an empty caption file: write something in it, or take it out")
    if plan.family.captions != "tags":
        return
    if found["no_commas"]:
        yield msg("it shuffles tags by splitting at commas, so yours stay in order")
    yield msg(
        "it shuffles the tags at every step, and so stops if started with --cache_text_encoder_outputs: leave that out, or write shuffle_caption = false in its file"
    )
    if found["long"]:
        yield msgn(
            "for SD 1.5 and SDXL it reads the first 75 tokens of a caption, about 20 tags, and {n} caption is longer: start it with --max_token_length 225",
            "for SD 1.5 and SDXL it reads the first 75 tokens of a caption, about 20 tags, and {n} captions are longer: start it with --max_token_length 225",
            found["long"],
        )


def _of_videos(made: Trainer, plan: Plan) -> Iterator[object]:
    """How a tool reads a video's frames: they differ."""
    frames, fps = longest(plan), plan.family.fps
    if made.name == "musubi_tuner":
        yield msg("it stops at a video without a caption file")
        if fps:
            yield msg(
                "it takes a video's frames as they are: give videos {fps} frames a second first, or add source_fps, the rate they have, to its file",
                fps=fps,
            )
    elif made.name == "diffusion_pipe":
        yield msg("it brings videos to the model's frame rate itself")
    elif made.name == "ai_toolkit":
        yield msg(
            "it spreads {frames} frames over the whole of each video, so a long one plays faster: cut videos short first",
            frames=frames,
        )
    elif made.name == "simpletuner":
        yield msg("it leaves out videos shorter than {frames} frames", frames=frames)


def _of_family(plan: Plan) -> Iterator[object]:
    f = plan.family
    yield msg("size: {px} pixels square, or the same area in other shapes", px=plan.resolution)
    if "SD 1.5" in f.models and plan.resolution > 768:
        yield msg("for SD 1.5, hand the folder off again with the size 512: it was made at that")
    if f.kind == "video":
        yield msg("videos cut to {frames} frames", frames=", ".join(map(str, plan.frames)))
        if f.fps:
            yield msg("videos at {fps} frames a second", fps=f.fps)
    if f.captions == "tags":
        yield msg("captions: booru tags work as they are")
    else:
        yield msg(
            "captions: its text encoder reads sentences; tags work too, but sentences describe better"
        )
    trainers = ", ".join(say(TRAINERS[t].label) for t in f.trainers if t in TRAINERS)
    if trainers:
        yield msg("known to train it: {trainers}", trainers=trainers)


def _of_folder(plan: Plan, found: dict[str, int]) -> Iterator[object]:
    yield msgn("{n} picture", "{n} pictures", found["pictures"])
    yield msgn("{n} video", "{n} videos", found["videos"])
    if found["uncaptioned"]:
        yield msgn(
            "{n} file has no caption file: diffusion-pipe passes it over, musubi-tuner too if it is a picture, and the others train it with an empty caption",
            "{n} files have no caption file: diffusion-pipe passes them over, musubi-tuner too if they are pictures, and the others train them with an empty caption",
            found["uncaptioned"],
        )
    if found["empty"]:
        yield msgn("{n} caption file is empty", "{n} caption files are empty", found["empty"])
    if found["not_utf8"]:
        names = [relative(p, plan.home) for folder in plan.folders for p in folder.not_utf8]
        yield msgn(
            "{n} caption file is not UTF-8, and most trainers stop at such a file: save it again as UTF-8 first ({files})",
            "{n} caption files are not UTF-8, and most trainers stop at such a file: save them again as UTF-8 first ({files})",
            found["not_utf8"],
            files=", ".join(names[:NAMED]) + (", …" if len(names) > NAMED else ""),
        )
    if found["full_size"]:
        yield msgn(
            "{n} file has no resized copy, so the full-size files are listed, not the resized ones",
            "{n} files have no resized copy, so the full-size files are listed, not the resized ones",
            found["full_size"],
        )
    if found["other_size"]:
        yield msgn(
            "{n} file is left out, so that none is trained twice: it is there only in the size not listed, full or resized",
            "{n} files are left out, so that none is trained twice: they are there only in the size not listed, full or resized",
            found["other_size"],
        )
    if plan.aside:
        yield msg(
            "left out: {folders}, with only files of the same names as those listed, such as masks or a backup",
            folders=_named(plan.aside, plan),
        )
    if found["escaped"]:
        yield msgn(
            "{n} caption has backslashes before parentheses, which a trainer reads as part of the tag: write the tag files with no escaping",
            "{n} captions have backslashes before parentheses, which a trainer reads as part of the tag: write the tag files with no escaping",
            found["escaped"],
        )
    if found["about_file"]:
        yield msgn(
            '{n} caption has tags about the file, such as highres or commentary, which teach nothing of the picture: write the tag files with "Only what the picture shows" on',
            '{n} captions have tags about the file, such as highres or commentary, which teach nothing of the picture: write the tag files with "Only what the picture shows" on',
            found["about_file"],
        )
    if found["underscores"]:
        yield msgn(
            "{n} caption has underscores; for a model reading sentences, write tag files with spaces",
            "{n} captions have underscores; for a model reading sentences, write tag files with spaces",
            found["underscores"],
        )
    if found["videos"] and plan.family.kind == "image":
        yield msg("this family is for pictures: its trainers pass the videos over")
