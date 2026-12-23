"""Rewrite tag files: a saved folder's files matched to their posts -- by content, then
by the id or md5 in a name -- and the job that writes their tag files again, leaving
alone those already as asked; and its own words in every language it ships.

Runs with BooruLab's suite (its fixtures are borrowed from there).
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import polars as pl
import pytest

from boorulab import Workspace, i18n
from boorulab.db import build_database
from boorulab.extensions import load_extensions
from boorulab.i18n import tools
from boorulab.operations import OPERATIONS
from tests import fixtures

HERE = Path(__file__).resolve().parents[1]
PACKAGE = HERE / "retag"


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded, ext.error
    assert ext.contributed == {"operations": ["retag_folder", "retag_preview"]}
    assert ext.web is not None
    yield ext
    OPERATIONS.discard("retag_folder")
    OPERATIONS.discard("retag_preview")
    i18n.remove_folder(ext.locales)


def test_files_are_matched_by_content_then_by_name(extension, tmp_path):
    match_files = sys.modules["boorulab_extension_retag"].match_files
    original = b"an original file"
    posts = pl.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "md5": [hashlib.md5(original).hexdigest(), "b" * 32, "c" * 32, "d" * 32],
        }
    )
    (tmp_path / "whatever.png").write_bytes(original)  # by content
    (tmp_path / "2.webp").write_bytes(b"resized")  # by id
    (tmp_path / f"cat_{'c' * 32}.jpg").write_bytes(b"converted")  # by md5, among other words
    (tmp_path / "1.png").write_bytes(b"a second copy of post 1")  # post 1 has its file already
    (tmp_path / "notes.png").write_bytes(b"no post")
    (tmp_path / "whatever.txt").write_text("old tags", encoding="utf-8")  # a tag file is no post
    found, unmatched = match_files(tmp_path, posts)
    assert dict(found.iter_rows()) == {
        1: str(tmp_path / "whatever.png"),
        2: str(tmp_path / "2.webp"),
        3: str(tmp_path / f"cat_{'c' * 32}.jpg"),
    }
    assert sorted(p.name for p in unmatched) == ["1.png", "notes.png"]
    # Every file of a post, when asked: the original first.
    found, unmatched = match_files(tmp_path, posts, copies=True)
    assert found.filter(pl.col("id") == 1)["path"].to_list() == [
        str(tmp_path / "whatever.png"),
        str(tmp_path / "1.png"),
    ]
    assert [p.name for p in unmatched] == ["notes.png"]


def finished(svc, job):
    for _ in range(200):
        job = svc.call("job", {"id": job["id"]})
        if job["state"] not in ("queued", "running"):
            return job
        time.sleep(0.05)
    raise AssertionError("the job did not finish")


def test_the_job_rewrites_a_folders_tag_files(extension, tmp_path, monkeypatch):
    from boorulab.service import Service, ServiceError

    monkeypatch.setenv("BOORULAB_CONFIG_DIR", str(tmp_path / "config"))
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    ws = Workspace(root).load_db()
    ids = sorted(ws.collect(__import__("boorulab").Query()).df["id"].to_list())[:3]
    folder = tmp_path / "saved"
    folder.mkdir()
    for post in ids:
        (folder / f"{post}.png").write_bytes(f"picture {post}".encode())
    (folder / "stray.png").write_bytes(b"not a post")
    ws.history("refs").record(pl.DataFrame({"id": ids, "status": ["ok"] * 3}), run=str(folder))
    svc = Service({"main": root}, config_dir=tmp_path / "config")
    try:
        args = {
            "db": "main",
            "name": "refs",
            "run": str(folder),
            "tag_options": {"tag_sep": " ", "replace_underscores": False},
        }
        done = finished(svc, svc.call("retag_folder", args))
        assert done["state"] == "done" and done["folder"] == str(folder), done.get("error")
        assert done["result"] == {
            "folder": str(folder),
            "matched": 3,
            "unmatched": 1,
            "unmatched_examples": ["stray.png"],
            "written": 3,
            "unchanged": 0,
            "stale": [],
        }
        written = (folder / f"{ids[0]}.txt").read_text(encoding="utf-8")
        assert written and ", " not in written
        assert finished(svc, svc.call("retag_folder", args))["result"]["unchanged"] == 3
        changed = finished(
            svc, svc.call("retag_folder", {**args, "tag_options": {"tag_sep": ", "}})
        )
        assert changed["result"]["written"] == 3 and (folder / "stray.txt").exists() is False
        with pytest.raises(ServiceError, match="not there"):
            svc.call("retag_folder", {**args, "run": str(tmp_path / "gone")})
    finally:
        svc.close()


@pytest.fixture
def saved(extension, tmp_path, monkeypatch):
    """A service, and a folder of three saved posts its record knows, as a batch of a
    collection: its resized copies are in "resized" beside it."""
    from boorulab import Query
    from boorulab.service import Service

    monkeypatch.setenv("BOORULAB_CONFIG_DIR", str(tmp_path / "config"))
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    ws = Workspace(root).load_db()
    ids = sorted(ws.collect(Query()).df["id"].to_list())[:3]
    folder = tmp_path / "set" / "batch"
    for where in (folder, folder / "resized", tmp_path / "set" / "resized" / "batch"):
        where.mkdir(parents=True)
        for post in ids:
            (where / f"{post}.png").write_bytes(f"{where} {post}".encode())
            (where / f"{post}.txt").write_text("old tags", encoding="utf-8")
    (folder / f"{ids[0]}.other.txt").write_text("another site's", encoding="utf-8")
    (folder / "dataset.toml").write_text("", encoding="utf-8")  # a tool's: no post
    ws.history("refs").record(pl.DataFrame({"id": ids, "status": ["ok"] * 3}), run=str(folder))
    svc = Service({"main": root}, config_dir=tmp_path / "config")
    yield svc, folder, ids
    svc.close()


def test_the_resized_copies_get_the_new_tags_too(saved):
    svc, folder, ids = saved
    (folder / "metadata.jsonl").write_text("{}", encoding="utf-8")
    args = {"db": "main", "name": "refs", "run": str(folder)}
    job = finished(svc, svc.call("retag_folder", {**args, "tag_options": {"tag_sep": " | "}}))
    assert job["state"] == "done", job.get("error")
    done = job["result"]
    assert (done["matched"], done["written"], done["unmatched"]) == (9, 9, 0)
    assert done["stale"] == ["metadata.jsonl"]  # it still says the old tags
    texts = {
        (where / f"{ids[0]}.txt").read_text(encoding="utf-8")
        for where in (folder, folder / "resized", folder.parent / "resized" / "batch")
    }
    assert len(texts) == 1 and " | " in texts.pop()


def test_a_preview_shows_the_tag_files_now_and_after(saved):
    from boorulab.service import ServiceError

    svc, folder, ids = saved
    args = {"db": "main", "name": "refs", "run": str(folder)}
    with pytest.raises(ServiceError) as new:  # a step just added, its text not typed yet
        svc.call(
            "retag_preview", {**args, "tag_options": {"steps": [{"op": "replace", "old": ""}]}}
        )
    assert new.value.payload["message"] == 'Replace in tags: fill in "Text to replace"'
    shown = svc.call("retag_preview", {**args, "tag_options": {"tag_sep": " | "}})["posts"]
    assert sorted(p["id"] for p in shown) == ids
    assert {p["now"] for p in shown} == {"old tags"} and any(" | " in p["after"] for p in shown)
    assert (folder / f"{ids[0]}.txt").read_text(encoding="utf-8") == "old tags"


def test_it_speaks_every_language_it_ships(extension):
    template = json.loads((PACKAGE / "locales" / "template.json").read_text(encoding="utf-8"))
    keys = {k: v for k, v in template.items() if not k.startswith("@")}
    for path in sorted((PACKAGE / "locales").glob("*.json")):
        if path.stem != "template":
            data = json.loads(path.read_text(encoding="utf-8"))
            assert tools.check(path.stem, data, keys) == [], path.name
    assert i18n.translate("Rewrite tag files…", "ja") == "タグファイルを書き直す…"
