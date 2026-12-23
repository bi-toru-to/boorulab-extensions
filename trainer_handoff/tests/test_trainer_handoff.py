"""Hand off to a trainer: each trainer's file reads back as its tool reads it (TOML or
JSON), pointing at the folders and cut as the family wants; HANDOFF.md says what is
for what and what does not fit, in the user's language; the save step needs tag
files, and is planned with its words; a folder saved before is handed off from History;
the form's choices carry their words in every language it ships.

Runs with BooruLab's suite (its fixtures are borrowed from there).
"""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

import polars as pl
import pytest

from boorulab import Workspace, i18n
from boorulab.db import build_database
from boorulab.extensions import load_extensions
from boorulab.operations import OPERATIONS
from boorulab.runner import STAGES
from tests import fixtures

HERE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded, ext.error
    assert ext.contributed == {"operations": ["handoff_folder"], "stages": ["trainer_handoff"]}
    assert ext.web is not None
    yield ext
    STAGES.discard("trainer_handoff")
    OPERATIONS.discard("handoff_folder")
    i18n.remove_folder(ext.locales)


@pytest.fixture(scope="module")
def mod(extension):
    return sys.modules["boorulab_extension_trainer_handoff"]


def folder_of(tmp_path: Path) -> Path:
    saved = tmp_path / "saved"
    (saved / "clips").mkdir(parents=True)
    for name, caption in (
        ("1.png", "cat, solo, outdoors"),
        ("2.jpg", "dog, red_scarf"),
        ("3.webp", None),
    ):
        (saved / name).write_bytes(b"picture")
        if caption is not None:
            (saved / name).with_suffix(".txt").write_text(caption, encoding="utf-8")
    (saved / "clips" / "4.webm").write_bytes(b"video")
    (saved / "clips" / "4.txt").write_text("a cat walks", encoding="utf-8")
    (saved / "notes.csv").write_text("not media", encoding="utf-8")
    return saved


def test_each_trainers_file_reads_back_as_its_tool_reads_it(mod, tmp_path):
    saved = folder_of(tmp_path)
    options = mod.HandoffOptions(family="wan_video", trainers=list(mod.TRAINERS), repeats=3)
    done = mod.hand_off(saved, options)
    assert done["files"] == [
        "kohya_dataset.toml",
        "musubi_dataset.toml",
        "diffusion_pipe_dataset.toml",
        "ai_toolkit_datasets.yaml",
        "multidatabackend.json",
        "metadata.jsonl",
        "HANDOFF.md",
    ]
    assert (done["pictures"], done["videos"], done["uncaptioned"], done["underscores"]) == (
        3,
        1,
        1,
        1,
    )
    pictures, clips = saved.as_posix(), (saved / "clips").as_posix()

    kohya = tomllib.loads((saved / "kohya_dataset.toml").read_text(encoding="utf-8"))
    assert (
        kohya["general"]["caption_extension"] == ".txt"
        and kohya["general"]["shuffle_caption"] is False
    )
    assert [s["image_dir"] for s in kohya["datasets"][0]["subsets"]] == [pictures]  # pictures only
    assert kohya["datasets"][0]["subsets"][0]["num_repeats"] == 3

    musubi = tomllib.loads((saved / "musubi_dataset.toml").read_text(encoding="utf-8"))
    assert musubi["general"]["resolution"] == [480, 480]  # the area, as the others have it
    images, videos = musubi["datasets"]
    assert images["image_directory"] == pictures and videos["video_directory"] == clips
    assert videos["target_frames"] == [17, 33, 49, 81]  # Wan's 4k+1
    assert images["cache_directory"] != videos["cache_directory"]  # never shared

    pipe = tomllib.loads((saved / "diffusion_pipe_dataset.toml").read_text(encoding="utf-8"))
    assert pipe["resolutions"] == [480] and pipe["frame_buckets"] == [1, 17, 33, 49, 81]
    assert [d["path"] for d in pipe["directory"]] == [told(saved), told(saved / "clips")]

    toolkit = json.loads((saved / "ai_toolkit_datasets.yaml").read_text(encoding="utf-8"))[
        "datasets"
    ]
    # It reads subfolders too: the clips' folder is in this one.
    assert [(d["folder_path"], d["num_frames"]) for d in toolkit] == [(pictures, 81)]
    assert toolkit[0]["num_repeats"] == 3

    backends = json.loads((saved / "multidatabackend.json").read_text(encoding="utf-8"))
    assert [(b.get("instance_data_dir"), b.get("dataset_type")) for b in backends] == [
        (told(saved), None),
        (told(saved / "clips"), "video"),
        (None, "text_embeds"),
    ]
    # Without these it takes 150 frames, and refuses a smaller min_frames than num_frames.
    assert backends[1]["video"] == {"num_frames": 81, "min_frames": 81}

    rows = [
        json.loads(line)
        for line in (saved / "metadata.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert {r["file_name"]: r["text"] for r in rows} == {
        "1.png": "cat, solo, outdoors",
        "2.jpg": "dog, red_scarf",
        "3.webp": "",
        "clips/4.webm": "a cat walks",
    }


def test_a_family_sets_the_cut_and_a_setting_overrides_it(mod, tmp_path):
    saved = folder_of(tmp_path)
    mod.hand_off(saved, mod.HandoffOptions(family="ltx_video", trainers=["diffusion_pipe"]))
    pipe = tomllib.loads((saved / "diffusion_pipe_dataset.toml").read_text(encoding="utf-8"))
    assert pipe["frame_buckets"] == [1, 25, 49, 97] and pipe["resolutions"] == [512]  # LTX's 8k+1
    mod.hand_off(
        saved,
        mod.HandoffOptions(
            family="tag_image", trainers=["kohya_sd_scripts"], resolution=768, frames=[1, 9]
        ),
    )
    kohya = tomllib.loads((saved / "kohya_dataset.toml").read_text(encoding="utf-8"))
    assert kohya["datasets"][0]["resolution"] == 768 and kohya["general"]["shuffle_caption"] is True


def test_the_notes_say_what_is_for_what_in_the_users_language(mod, tmp_path):
    saved = folder_of(tmp_path)
    mod.hand_off(
        saved,
        mod.HandoffOptions(family="text_image", trainers=["kohya_sd_scripts", "musubi_tuner"]),
    )
    notes = (saved / "HANDOFF.md").read_text(encoding="utf-8")
    # The whole path: the tool is started from its own folder.
    made = (saved / "kohya_dataset.toml").as_posix()
    assert f'`kohya_dataset.toml`: kohya-ss sd-scripts -- --dataset_config "{made}"' in notes
    assert "it takes pictures only" in notes and "FLUX.2" in notes
    assert "1 file has no caption file" in notes and "1 caption has underscores" in notes
    with i18n.using("ja"):
        mod.hand_off(saved, mod.HandoffOptions(family="text_image"))
    translated = (saved / "HANDOFF.md").read_text(encoding="utf-8")
    assert translated.startswith("# トレーナーへの引き渡し") and "FLUX.2" in translated


def put(folder: Path, *names: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(b"media")
        (folder / name).with_suffix(".txt").write_text("a cat", encoding="utf-8")


def step(mod, home: Path, *, resized=None, landed=()):
    """Run the save step on ``home``, as a save that fetched ``landed`` does."""
    from types import SimpleNamespace

    results = {"download": SimpleNamespace(ok=pl.DataFrame({"path": [str(p) for p in landed]}))}
    if resized is not None:
        results["resize"] = resized
    options = mod.HandoffOptions(trainers=list(mod.TRAINERS))
    return mod.trainer_handoff(SimpleNamespace(dest=home, options=options, results=results))


def told(path: Path) -> str:
    """A path as a tool running in WSL 2 is given it."""
    text = path.as_posix()
    return f"/mnt/{text[0].lower()}{text[2:]}" if text[1:2] == ":" else text


def kohya_folders(home: Path) -> list[str]:
    made = tomllib.loads((home / "kohya_dataset.toml").read_text(encoding="utf-8"))
    return [s["image_dir"] for s in made["datasets"][0]["subsets"]]


def test_saving_again_into_subfolders_keeps_the_earlier_pictures(mod, tmp_path):
    put(tmp_path / "ana", "1.png", "2.png")
    put(tmp_path / "ben", "3.png")  # this save's own
    done = step(mod, tmp_path, landed=[tmp_path / "ben" / "3.png"])
    assert done["pictures"] == 3
    assert kohya_folders(tmp_path) == [(tmp_path / n).as_posix() for n in ("ana", "ben")]
    assert len((tmp_path / "metadata.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_a_picture_and_its_resized_copy_are_listed_once(mod, tmp_path):
    """From History as from the step, whatever the layout under the folder."""
    home, batch = tmp_path / "saved", tmp_path / "set" / "batch"
    put(home, "1.png", "2.png")
    put(home / "resized", "1.jpg", "2.jpg")  # converted as well: the name is what matches
    put(batch / "ana", "3.png")
    put(tmp_path / "set" / "resized" / "batch" / "ana", "3.png")  # a collection's batch
    for folder, copies, count in (
        (home, home / "resized", 2),
        (batch, tmp_path / "set" / "resized" / "batch" / "ana", 1),
    ):
        done = mod.hand_off(folder, mod.HandoffOptions())
        assert (done["pictures"], done["full_size"]) == (count, 0)
        assert kohya_folders(folder) == [copies.as_posix()]


def test_pictures_saved_without_resizing_are_not_lost_to_the_resized_ones(mod, tmp_path):
    put(tmp_path, "1.png", "2.png", "3.png")
    put(tmp_path / "resized", "3.png")
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert (done["pictures"], done["full_size"]) == (3, 2)
    assert kohya_folders(tmp_path) == [tmp_path.as_posix()]
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert "2 files have no resized copy" in notes
    # ai-toolkit and SimpleTuner would walk into "resized" as well; kohya-ss does not.
    assert notes.count("would train 1 file twice") == 2


def test_the_notes_warn_of_a_tool_that_reads_both_sizes(mod, tmp_path):
    put(tmp_path, "1.png")  # saved in no artist's folder, and not resized
    for name in ("2.png", "3.png"):
        put(tmp_path / "ana", name)
        put(tmp_path / "resized" / "ana", name)
    done = mod.hand_off(tmp_path, mod.HandoffOptions(trainers=list(mod.TRAINERS)))
    assert (done["pictures"], done["full_size"]) == (3, 0)
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8").splitlines()
    tools = [line.split("`")[1] if line.startswith("- `") else "" for line in notes]
    warned = [
        next(tool for tool in reversed(tools[:i]) if tool)
        for i, line in enumerate(notes)
        if "would train 2 files twice" in line
    ]
    assert warned == [
        "ai_toolkit_datasets.yaml",
        "multidatabackend.json",
    ]


def test_a_file_that_could_not_be_resized_does_not_bring_the_originals_back(mod, tmp_path):
    from boorulab.images import ResizeReport

    put(tmp_path, "1.png", "broken.png")
    put(tmp_path / "small", "1.png")  # a folder of another name: the report says which
    report = ResizeReport(
        df=pl.DataFrame(
            {
                "source": [(tmp_path / n).as_posix() for n in ("1.png", "broken.png")],
                "output": [(tmp_path / "small" / n).as_posix() for n in ("1.png", "broken.png")],
                "status": ["resized", "failed"],
            }
        ),
        output_dir=str(tmp_path / "small"),
    )
    done = step(mod, tmp_path, resized=report, landed=[tmp_path / "1.png"])
    assert (done["pictures"], done["full_size"]) == (1, 0)
    assert kohya_folders(tmp_path) == [(tmp_path / "small").as_posix()]


def test_a_relative_folder_is_handed_off_as_its_whole_path_is(mod, tmp_path, monkeypatch):
    """A profile's output folder may be relative: a file that could not be resized is
    known by it all the same."""
    put(tmp_path / "saved", "1.png", "broken.png")
    put(tmp_path / "saved" / "small", "1.png")
    monkeypatch.chdir(tmp_path)
    home = Path("saved")
    done = mod.hand_off(
        home, mod.HandoffOptions(), resized=home / "small", unusable=[home / "broken.png"]
    )
    assert (done["pictures"], done["full_size"]) == (1, 0)
    assert kohya_folders(home) == [(tmp_path / "saved" / "small").as_posix()]


def resize_report(home: Path, folder: Path, base: Path | None = None) -> None:
    """The report of a save that put its resized copies in ``folder``, kept in ``base``:
    the folder saved into, or the one a collection's batch is in. Its first 150 files
    could not be resized."""
    reports = (base or home) / "_reports" / "saved"
    reports.mkdir(parents=True)
    failed = [str(home / "ana" / f"broken{i}.png") for i in range(150)]
    rows = {
        "source": [*failed, str(home / "ana" / "1.png")],
        "output": [*(None for _ in failed), str(folder / "ana" / "1.webp")],
    }
    pl.DataFrame(rows).write_parquet(reports / "resize.parquet")


@pytest.mark.parametrize("name", ["small", "sizes/small"])
def test_resized_copies_in_a_folder_of_any_name_are_known_from_history(mod, tmp_path, name):
    """A profile names that folder; the save's report says what it is called."""
    put(tmp_path / "ana", "1.png", "2.png")
    put(tmp_path / "ben", "3.png")
    put(tmp_path / name / "ana", "1.webp", "2.webp")
    put(tmp_path / name / "ben", "3.webp")
    resize_report(tmp_path, tmp_path / name)
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert (done["pictures"], done["full_size"], done["other_size"]) == (3, 0, 0)
    assert kohya_folders(tmp_path) == [(tmp_path / name / n).as_posix() for n in ("ana", "ben")]
    put(tmp_path / "resized" / "ana", "1.png", "2.png")  # the app's own, made as well
    put(tmp_path / "resized" / "ben", "3.png")
    assert mod.hand_off(tmp_path, mod.HandoffOptions())["pictures"] == 3
    assert kohya_folders(tmp_path)[0] == (tmp_path / "resized" / "ana").as_posix()


@pytest.mark.parametrize("copies", ["small", "resized"])
@pytest.mark.parametrize("batch", ["plain", "5_repeated", "sub/5_place"])
def test_a_batchs_copies_are_known_wherever_its_collection_keeps_them(mod, tmp_path, batch, copies):
    """A batch's folder is not named as its report is, with repeats or a folder of its
    own choosing; its copies and the report are in the collection's folder."""
    out = tmp_path / "out"
    home, resized = out / batch, out / copies / batch
    put(home / "ana", "1.png", "2.png")
    put(resized / "ana", "1.webp", "2.webp")
    put(out / "other", "1.png")  # another batch's
    if copies != "resized":  # which is known by its name
        resize_report(home, resized, out)
    mod.hand_off(home, mod.HandoffOptions())
    assert kohya_folders(home) == [(resized / "ana").as_posix()]
    # Moved or renamed since: the report has the old paths.
    moved = out.rename(tmp_path / "moved")
    done = mod.hand_off(moved / batch, mod.HandoffOptions())
    assert (done["pictures"], done["full_size"], done["aside"]) == (2, 0, 0)
    assert kohya_folders(moved / batch) == [(moved / copies / batch / "ana").as_posix()]


def test_a_folder_moved_since_its_save_still_has_its_copies_known(mod, tmp_path):
    put(tmp_path / "saved" / "ana", "1.png")
    put(tmp_path / "saved" / "small" / "ana", "1.webp")
    resize_report(tmp_path / "saved", tmp_path / "saved" / "small")
    moved = (tmp_path / "saved").rename(tmp_path / "moved")
    done = mod.hand_off(moved, mod.HandoffOptions())
    assert (done["pictures"], done["aside"]) == (1, 0)
    assert kohya_folders(moved) == [(moved / "small" / "ana").as_posix()]


@pytest.mark.parametrize("report", ["none", "in place", "broken"])
def test_masks_and_backups_never_take_the_saved_pictures_place(mod, tmp_path, report):
    """A subfolder of the same names that no report calls the resized copies: the saved
    pictures are listed, and it is named as left out."""
    put(tmp_path, "1.png", "2.png")
    put(tmp_path / "masks", "1.png", "2.png")
    put(tmp_path / "_controls", "1.jpg", "2.jpg")  # ai-toolkit's own
    if report != "none":
        (tmp_path / "_reports" / "saved").mkdir(parents=True)
        made = tmp_path / "_reports" / "saved" / "resize.parquet"
        own = [str(tmp_path / "1.png")]
        pl.DataFrame({"source": own, "output": own}).write_parquet(made)
        if report == "broken":
            made.write_bytes(b"PAR1")
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert (done["pictures"], done["aside"]) == (2, 1)
    assert kohya_folders(tmp_path) == [tmp_path.as_posix()]
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert "left out: masks, with only files of the same names" in notes
    # SimpleTuner goes into ai-toolkit's own folder too.
    assert notes.count("would train what is in masks: move that out") == 1
    assert notes.count("would train what is in _controls, masks: move that out") == 1
    assert notes.count("_controls") == 1 and "twice" not in notes


def test_masks_are_left_out_wherever_they_are(mod, tmp_path):
    """Beside the pictures they are of, or in a folder laid out as the saved one is. A
    tool reading subfolders meets only those inside a folder it is pointed at."""
    put(tmp_path / "ana", "1.png", "2.png")
    put(tmp_path / "ana" / "masks", "1.png", "2.png")
    put(tmp_path / "ben", "3.png")
    put(tmp_path / "masks" / "ben", "3.png")
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert (done["pictures"], done["uncaptioned"], done["aside"]) == (3, 0, 2)
    assert kohya_folders(tmp_path) == [(tmp_path / n).as_posix() for n in ("ana", "ben")]
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert "left out: ana/masks, masks, with only files of the same names" in notes
    assert notes.count("would train what is in ana/masks: move that out") == 2
    assert notes.count("would train what is in") == 2


def test_a_backup_with_a_backup_in_it_is_left_out_whole(mod, tmp_path):
    for folder in (tmp_path, tmp_path / "backup", tmp_path / "backup" / "old"):
        put(folder, "1.png", "2.png")
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert (done["pictures"], done["aside"]) == (2, 1)
    assert kohya_folders(tmp_path) == [tmp_path.as_posix()]


def test_masks_are_known_by_the_resized_copies_where_the_originals_are_gone(mod, tmp_path):
    put(tmp_path / "resized", "1.png", "2.png")
    put(tmp_path / "masks", "1.png", "2.png")
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert (done["pictures"], done["aside"]) == (2, 1)
    assert kohya_folders(tmp_path) == [(tmp_path / "resized").as_posix()]


@pytest.mark.parametrize("beside", ["the copies", "both", "a folder of the copies"])
def test_masks_beside_the_resized_copies_are_left_out_too(mod, tmp_path, beside):
    sub = "ana" if beside == "a folder of the copies" else "."
    put(tmp_path / sub, "1.png", "2.png")
    put(tmp_path / "resized" / sub, "1.webp", "2.webp")
    put(tmp_path / "resized" / sub / "masks", "1.png", "2.png")
    if beside == "both":
        put(tmp_path / "masks", "1.png", "2.png")
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert (done["pictures"], done["uncaptioned"]) == (2, 0)
    assert done["aside"] == (2 if beside == "both" else 1)
    assert kohya_folders(tmp_path) == [(tmp_path / "resized" / sub).as_posix()]
    masks = (Path("resized") / sub / "masks").as_posix()
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert f"{masks}, with only files of the same names" in notes
    assert notes.count(f"would train what is in {masks}: move that out") == 2


def test_copies_of_some_of_a_folder_are_not_called_masks(mod, tmp_path):
    """Its pictures have the names of others above it, as masks would; it is listed for the
    one that is nowhere else, and its copies are its own."""
    put(tmp_path, "1.png")
    put(tmp_path / "ana", "1.png", "9.png")
    put(tmp_path / "resized", "1.png")
    put(tmp_path / "resized" / "ana", "1.png")  # 9 was saved before resizing was chosen
    put(tmp_path / "resized" / "ana" / "masks", "1.png")
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert kohya_folders(tmp_path) == [(tmp_path / n).as_posix() for n in ("ana", "resized")]
    assert (done["pictures"], done["aside"]) == (3, 1)
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert "left out: resized/ana/masks, with only files of the same names" in notes


def test_a_folder_holding_more_than_copies_is_listed_whole(mod, tmp_path):
    put(tmp_path, "1.png", "2.mp4")
    put(tmp_path / "ana", "1.png", "9.png")  # 9 is nowhere else
    put(tmp_path / "stills", "2.jpg")  # a picture of the video, not a copy of it
    done = mod.hand_off(tmp_path, mod.HandoffOptions(trainers=["metadata_jsonl"]))
    assert (done["pictures"], done["videos"]) == (4, 1)


def test_where_each_size_lacks_some_the_fuller_one_is_listed_and_the_notes_say_so(mod, tmp_path):
    """An original deleted since, beside a picture saved without resizing."""
    few, many = tmp_path / "few", tmp_path / "many"
    put(few, "1.png", "2.png")
    put(few / "resized", "2.png", "3.png")  # as many: the full-size ones
    put(many, "1.png", "2.png")
    put(many / "resized", "2.png", "3.png", "4.png")
    for home, folder, full_size in ((few, few, 1), (many, many / "resized", 0)):
        done = mod.hand_off(home, mod.HandoffOptions())
        assert (done["full_size"], done["other_size"]) == (full_size, 1)
        assert kohya_folders(home) == [folder.as_posix()]
        notes = (home / "HANDOFF.md").read_text(encoding="utf-8")
        assert "1 file is left out, so that none is trained twice" in notes
    # A tool reading subfolders meets one of them in both sizes: 3 is only in "resized".
    assert "would train 1 file twice" in (few / "HANDOFF.md").read_text(encoding="utf-8")


def test_a_tool_reading_subfolders_is_given_the_top_folder_alone(mod, tmp_path):
    put(tmp_path, "1.png")
    put(tmp_path / "ana", "2.png", "3.mp4")
    mod.hand_off(tmp_path, mod.HandoffOptions(trainers=list(mod.TRAINERS), family="wan_video"))
    toolkit = json.loads((tmp_path / "ai_toolkit_datasets.yaml").read_text(encoding="utf-8"))
    backends = json.loads((tmp_path / "multidatabackend.json").read_text(encoding="utf-8"))
    top, inner = tmp_path.as_posix(), (tmp_path / "ana").as_posix()
    assert [d["folder_path"] for d in toolkit["datasets"]] == [top]
    assert toolkit["datasets"][0]["num_frames"] == 81  # for the video inside
    # Pictures and videos apart: a backend takes one kind, from subfolders as well.
    folders = [told(tmp_path), told(tmp_path / "ana"), None]
    assert [b.get("instance_data_dir") for b in backends] == folders
    assert kohya_folders(tmp_path) == [top, inner]  # reads each folder by itself


def test_a_picture_models_files_leave_the_videos_out(mod, tmp_path):
    """musubi-tuner refuses a picture model's dataset file that has a video dataset."""
    put(tmp_path, "1.png", "2.mp4")
    for family, kinds in (("text_image", ["image"]), ("wan_video", ["image", "video"])):
        options = mod.HandoffOptions(family=family, trainers=["musubi_tuner", "simpletuner"])
        mod.hand_off(tmp_path, options)
        musubi = tomllib.loads((tmp_path / "musubi_dataset.toml").read_text(encoding="utf-8"))
        assert [
            k for d in musubi["datasets"] for k in ("image", "video") if f"{k}_directory" in d
        ] == kinds
        backends = json.loads((tmp_path / "multidatabackend.json").read_text(encoding="utf-8"))
        assert [b.get("dataset_type", "image") for b in backends[:-1]] == kinds


def test_no_file_for_a_picture_model_lists_a_video(mod, tmp_path):
    """And one that then lists nothing says so, truly."""
    put(tmp_path / "clips", "1.mp4")
    nothing = "nothing in this folder is for it: its file lists no picture or video"
    every = mod.HandoffOptions(trainers=list(mod.TRAINERS))
    for pictures in (0, 1):
        if pictures:
            put(tmp_path / "ana", "2.png", "3.mp4")
        mod.hand_off(tmp_path, every)
        assert (tmp_path / "HANDOFF.md").read_text(encoding="utf-8").count(nothing) == (
            0 if pictures else len(mod.TRAINERS)
        )
        toolkit = json.loads((tmp_path / "ai_toolkit_datasets.yaml").read_text(encoding="utf-8"))
        listed = [d["folder_path"] for d in toolkit["datasets"]]
        assert listed == [(tmp_path / "ana").as_posix()] * pictures
        rows = (tmp_path / "metadata.jsonl").read_text(encoding="utf-8").splitlines()
        assert [json.loads(row)["file_name"] for row in rows] == ["ana/2.png"] * pictures


def test_a_size_past_1024_does_not_stop_sd_scripts(mod, tmp_path):
    """It asserts that max_bucket_reso, 1024 unless given, is at least the size."""
    put(tmp_path, "1.png")
    for size in (None, 256, 1536, 4096):
        mod.hand_off(tmp_path, mod.HandoffOptions(resolution=size))
        made = tomllib.loads((tmp_path / "kohya_dataset.toml").read_text(encoding="utf-8"))
        (dataset,) = made["datasets"]
        assert dataset["max_bucket_reso"] >= max(1024, dataset["resolution"])


def test_a_path_is_written_as_wsl_has_it_for_a_tool_that_needs_wsl(mod):
    from pathlib import PureWindowsPath

    in_wsl = sys.modules[f"{mod.__name__}.trainers"].in_wsl
    assert in_wsl(PureWindowsPath("D:\\my art\\猫")) == "/mnt/d/my art/猫"
    assert in_wsl(PureWindowsPath("\\\\nas\\art")).startswith("//nas/art")  # no drive to change
    assert in_wsl(Path("/home/me/art")).endswith("/home/me/art")


def test_a_folder_with_nothing_for_the_family_says_so(mod, tmp_path):
    put(tmp_path / "clips", "1.mp4")  # and the family left as it was: pictures
    done = mod.hand_off(tmp_path / "clips", mod.HandoffOptions())
    notes = (tmp_path / "clips" / "HANDOFF.md").read_text(encoding="utf-8")
    assert done["usable"] == 0 and notes.count("nothing in this folder is for it") == 4
    pipe = (tmp_path / "clips" / "diffusion_pipe_dataset.toml").read_text(encoding="utf-8")
    assert "directory" not in tomllib.loads(pipe)
    done = mod.hand_off(tmp_path / "clips", mod.HandoffOptions(family="wan_video"))
    notes = (tmp_path / "clips" / "HANDOFF.md").read_text(encoding="utf-8")
    assert done["usable"] == 1 and "nothing in this folder" not in notes


def test_the_notes_say_what_spoils_tags_for_a_tag_trained_model(mod, tmp_path):
    put(tmp_path, "1.png", "2.png")
    told = [
        "with --cache_text_encoder_outputs",  # sd-scripts' own example for Anima has it
        "for SD 1.5, hand the folder off again with the size 512",
        "1 caption is longer: start it with --max_token_length 225",
        "1 caption has backslashes before parentheses",
        "1 caption has tags about the file",
    ]
    (tmp_path / "1.txt").write_text(
        ", ".join([r"ana \(artist\)", "highres", *(f"tag {n}" for n in range(30))]),
        encoding="utf-8",
    )
    mod.hand_off(tmp_path, mod.HandoffOptions(trainers=["kohya_sd_scripts"]))
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert [text for text in told if text not in notes] == []
    mod.hand_off(tmp_path, mod.HandoffOptions(trainers=["kohya_sd_scripts"], family="text_image"))
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert [text for text in told if text in notes] == [told[3]]  # that one is for any model


def test_no_tools_chosen_means_those_that_train_the_family(mod, tmp_path):
    """musubi-tuner trains no tag-trained model, and sd-scripts no video."""
    put(tmp_path, "1.png")
    for family, others in (
        ("tag_image", "musubi_dataset.toml"),
        ("wan_video", "kohya_dataset.toml"),
    ):
        files = mod.hand_off(tmp_path, mod.HandoffOptions(family=family))["files"]
        assert len(files) > 3 and others not in files
    mod.hand_off(tmp_path, mod.HandoffOptions(trainers=["musubi_tuner"]))
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert "not known to train this family" in notes
    assert "not renewed: kohya_dataset.toml, diffusion_pipe_dataset.toml" in notes


def test_the_first_tags_stay_first_where_tags_are_shuffled(mod, tmp_path):
    put(tmp_path, "1.png")
    for keep in (2, 0):
        mod.hand_off(tmp_path, mod.HandoffOptions(keep_first=keep))
        kohya = tomllib.loads((tmp_path / "kohya_dataset.toml").read_text(encoding="utf-8"))
        assert kohya["general"]["shuffle_caption"] and kohya["general"]["keep_tokens"] == keep
        toolkit = json.loads((tmp_path / "ai_toolkit_datasets.yaml").read_text(encoding="utf-8"))
        assert toolkit["datasets"][0]["shuffle_tokens"] is (keep == 0)  # it can keep none


def test_frame_counts_are_ones_the_family_allows(mod, tmp_path):
    put(tmp_path, "1.mp4")
    for family, counts in (("wan_video", [1, 17, 37]), ("ltx_video", [1, 17, 33])):
        options = mod.HandoffOptions(family=family, trainers=["diffusion_pipe"], frames=[20, 40])
        mod.hand_off(tmp_path, options)
        made = (tmp_path / "diffusion_pipe_dataset.toml").read_text(encoding="utf-8")
        assert tomllib.loads(made)["frame_buckets"] == counts
    with pytest.raises(ValueError, match="greater than or equal to 1"):
        mod.HandoffOptions(frames=[0])


def test_pictures_a_tool_does_not_open_are_not_listed_for_it(mod, tmp_path):
    put(tmp_path, "1.png", "2.gif")
    put(tmp_path / "moving", "3.gif")
    done = mod.hand_off(
        tmp_path, mod.HandoffOptions(trainers=["kohya_sd_scripts", "diffusion_pipe"])
    )
    assert done["pictures"] == 3
    assert kohya_folders(tmp_path) == [tmp_path.as_posix()]  # "moving" has none for it
    pipe = tomllib.loads((tmp_path / "diffusion_pipe_dataset.toml").read_text(encoding="utf-8"))
    assert len(pipe["directory"]) == 2
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert notes.count("it does not read .gif files: 2 are left out") == 1


def test_the_notes_tell_empty_captions_from_missing_ones(mod, tmp_path):
    put(tmp_path, "1.png", "2.png", "3.png")
    (tmp_path / "1.txt").write_text("", encoding="utf-8")  # sd-scripts stops at this one
    (tmp_path / "2.txt").unlink()
    (tmp_path / "3.txt").write_text("cat solo outdoors tree", encoding="utf-8")
    done = mod.hand_off(tmp_path, mod.HandoffOptions())
    assert (done["uncaptioned"], done["empty"], done["no_commas"]) == (1, 1, 1)
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert "stops at an empty caption file" in notes and "splitting at commas" in notes
    assert "1 file has no caption file" in notes and "1 caption file is empty" in notes


def test_a_caption_that_is_not_utf8_is_read_and_named(mod, tmp_path, monkeypatch):
    """It used to stop the hand-off; it stops most trainers, so the notes say which."""
    monkeypatch.setattr("locale.getencoding", lambda: "cp1252")  # as on a Western Windows
    put(tmp_path, "1.png", "2.png", "3.png", "4.png")
    put(tmp_path / "ana", "5.png")
    (tmp_path / "1.txt").write_bytes("café, cat".encode("cp1252"))
    (tmp_path / "ana" / "5.txt").write_bytes("猫, cat\r\n".encode("utf-16"))  # PowerShell's ">"
    (tmp_path / "2.txt").write_bytes("café, dog".encode("utf-8-sig"))  # UTF-8, with a mark
    (tmp_path / "3.txt").write_bytes(b"\xff\xfe")  # nothing but UTF-16's mark
    done = mod.hand_off(tmp_path, mod.HandoffOptions(trainers=["metadata_jsonl"]))
    assert (done["pictures"], done["not_utf8"], done["empty"]) == (5, 3, 1)
    rows = (tmp_path / "metadata.jsonl").read_text(encoding="utf-8").splitlines()
    texts = {row["file_name"]: row["text"] for row in map(json.loads, rows)}
    assert texts == {
        "1.png": "café, cat",
        "2.png": "café, dog",
        "3.png": "",
        "4.png": "a cat",
        "ana/5.png": "猫, cat",
    }
    notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    assert "3 caption files are not UTF-8" in notes and "(1.txt, 3.txt, ana/5.txt)" in notes


def test_the_notes_name_only_the_first_of_many_files_not_utf8(mod, tmp_path):
    put(tmp_path, *(f"{i:02}.png" for i in range(12)))
    assert mod.hand_off(tmp_path, mod.HandoffOptions())["not_utf8"] == 0
    assert "UTF-8" not in (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
    for i in range(12):
        (tmp_path / f"{i:02}.txt").write_bytes(b"caf\xe9")
    assert mod.hand_off(tmp_path, mod.HandoffOptions())["not_utf8"] == 12
    assert "08.txt, 09.txt, …)" in (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")


def test_the_notes_say_how_each_tool_reads_videos(mod, tmp_path):
    put(tmp_path, "1.mp4")
    for family in ("wan_video", "tag_image"):
        mod.hand_off(tmp_path, mod.HandoffOptions(family=family, trainers=list(mod.TRAINERS)))
        notes = (tmp_path / "HANDOFF.md").read_text(encoding="utf-8")
        videos = family == "wan_video"
        assert ("videos cut to 1, 17, 33, 49, 81 frames" in notes) is videos
        assert ("give videos 16 frames a second first" in notes) is videos
        assert ("shorter than 81 frames" in notes) is videos
        assert "cut to  frames" not in notes


def test_the_step_needs_tag_files_and_says_what_it_will_write(extension, tmp_path):
    from boorulab.service import Service, ServiceError

    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    svc = Service({"main": root}, config_dir=tmp_path / "config")
    try:
        base = {"query": {"require": "cat"}, "dest": str(tmp_path / "out"), "tag_files": True}
        plan = svc.call(
            "save_plan",
            {
                **base,
                "stages": {"trainer_handoff": {"family": "text_image", "trainers": ["ai_toolkit"]}},
            },
        )
        step = next(s for s in plan["stages"] if s["name"] == "trainer_handoff")
        assert (
            step["summary"] == "files for ostris ai-toolkit, for Pictures, models reading sentences"
        )
        with pytest.raises(ServiceError, match="tag files") as no_tags:
            svc.call("save_plan", {**base, "tag_files": False, "stages": {"trainer_handoff": {}}})
        assert no_tags.value.payload["field_path"][0] == "stages"
        # The form's choices, with their words, in the user's language.
        with i18n.using("ja"):
            catalog = svc.call("catalog", {})
        schema = next(s for s in catalog["stages"] if s["name"] == "trainer_handoff")[
            "options_schema"
        ]
        labels = schema["properties"]["family"]["x-choice-labels"]
        assert set(labels) == {
            "tag_image",
            "text_image",
            "wan_video",
            "ltx_video",
            "hunyuan_video",
            "other_video",
        }
        assert labels["wan_video"] != "Videos, Wan" and "Wan" in labels["wan_video"]
        assert schema["properties"]["trainers"]["items"]["enum"][0] == "kohya_sd_scripts"
    finally:
        svc.close()


def test_a_folder_saved_before_is_handed_off_from_history(extension, tmp_path):
    from boorulab.service import Service, ServiceError

    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    saved = folder_of(root / "downloads")
    Workspace(root).history("refs").record(
        pl.DataFrame({"id": [1, 2], "status": ["ok", "ok"]}), run="downloads/saved"
    )
    svc = Service({"main": root}, config_dir=tmp_path / "config")
    try:
        done = svc.call(
            "handoff_folder",
            {"name": "refs", "run": "downloads/saved", "options": {"trainers": ["diffusion_pipe"]}},
        )
        assert (
            done["files"] == ["diffusion_pipe_dataset.toml", "HANDOFF.md"] and done["pictures"] == 3
        )
        assert (saved / "diffusion_pipe_dataset.toml").is_file()
        with pytest.raises(ServiceError, match="not there"):
            svc.call("handoff_folder", {"name": "refs", "run": "downloads/gone"})
        with pytest.raises(ServiceError) as bad:
            svc.call(
                "handoff_folder",
                {
                    "name": "refs",
                    "run": "downloads/saved",
                    "options": {"trainers": ["a_cloud_service"]},
                },
            )
        assert bad.value.payload["errors"][0]["field_path"] == ["options", "trainers", 0]
    finally:
        svc.close()
