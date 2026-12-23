"""Three of the extensions -- probes of the core's hooks for file handlers and further
save steps -- loaded as the app loads them, by what they add: offered by the Save dialog,
checked there, and kept by a collection, with no edit to BooruLab itself.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from boorulab.db import build_database
from boorulab.extensions import load_extensions
from boorulab.file_handlers import HANDLERS
from boorulab.runner import STAGES
from boorulab.service import Service, ServiceError

from tests import fixtures

EXTENSIONS = Path(__file__).resolve().parents[1]


@pytest.fixture()
def recipes(tmp_path):
    """Three of the extensions, loaded as the app loads them."""
    loaded = {}
    for folder, name in (
        ("video_ffmpeg", "ffmpeg_video"),
        ("smallest_format", "smallest_format"),
        ("checksums", "checksums"),
    ):
        (ext,) = load_extensions(directory=EXTENSIONS / folder, entry_points=False)
        loaded[name] = ext
    yield loaded
    for name in ("ffmpeg_video", "smallest_format"):
        HANDLERS.discard(name)
    STAGES.discard("checksums")


def test_the_examples_load_with_no_core_edit(recipes):
    assert recipes["ffmpeg_video"].contributed == {"file handlers": ["ffmpeg_video"]}
    assert recipes["smallest_format"].contributed == {"file handlers": ["smallest_format"]}
    assert recipes["checksums"].contributed == {"stages": ["checksums"]}


@pytest.fixture()
def svc(recipes, tmp_path):
    root = tmp_path / "db"
    fixtures.write_all(root / "samples")
    build_database(root)
    service = Service(
        {"main": root}, config_dir=tmp_path / "config", extensions=list(recipes.values())
    )
    yield service
    service.close()


def test_the_save_dialog_offers_and_checks_further_steps(svc, tmp_path):
    catalog = svc.call("catalog")
    step = next(s for s in catalog["stages"] if s["name"] == "checksums")
    assert step["label"] == "Checksum file"
    assert step["options_schema"]["properties"]["algorithm"]["default"] == "sha256"
    assert {s["name"] for s in catalog["stages"]}.isdisjoint({"download", "tag_files", "resize"})
    handler = next(h for h in catalog["file_handlers"] if h["name"] == "ffmpeg_video")
    assert handler["exts"] == ["mp4", "webm"] and "crf" in handler["schema"]["properties"]

    base = {"query": {"require": "cat"}, "dest": str(tmp_path / "out")}
    plan = svc.call("save_plan", {**base, "stages": {"checksums": {"algorithm": "md5"}}})
    steps = {s["name"]: s for s in plan["stages"]}
    assert list(steps) == ["download", "checksums"]
    assert steps["checksums"]["summary"] == "md5 of each saved file, into checksums.txt"
    with pytest.raises(ServiceError) as bad:
        svc.call("save_plan", {**base, "stages": {"checksums": {"algorithm": "crc"}}})
    assert bad.value.payload["field_path"] == ["stages", "checksums", "algorithm"]
    with pytest.raises(ServiceError) as unknown:
        svc.call("save_plan", {**base, "stages": {"nope": {}}})
    assert unknown.value.payload["field_path"] == ["stages", "nope"]
    with pytest.raises(ServiceError) as own:
        svc.call("save_plan", {**base, "stages": {"resize": {}}})
    assert own.value.payload["field_path"] == ["stages", "resize"]


def test_a_collection_keeps_its_further_steps(svc):
    svc.call("profile_new", {"template": "starter", "name": "mine"})
    options = svc.call("profile_options", {"name": "mine"})
    assert options["stages"] == {}
    options["stages"] = {"checksums": {"algorithm": "sha1"}, "gone_extension": {"x": 1}}
    svc.call("profile_set_options", {"name": "mine", "options": options})
    kept = svc.call("profile_options", {"name": "mine"})
    # One whose extension is not loaded is kept, to run where it is.
    assert kept["stages"] == {"checksums": {"algorithm": "sha1"}, "gone_extension": {"x": 1}}
    profile = svc.call("profile", {"name": "mine"})["profile"]
    assert profile["stages"][-2:] == ["checksums", "gone_extension"]
    options["stages"] = {}
    svc.call("profile_set_options", {"name": "mine", "options": options})
    assert svc.call("profile_options", {"name": "mine"})["stages"] == {}
    assert "checksums" not in svc.call("profile", {"name": "mine"})["profile"].get(
        "stage_options", {}
    )
