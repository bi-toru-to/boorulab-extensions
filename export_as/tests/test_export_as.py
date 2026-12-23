"""Export as: a search's posts, or a whole database, as an SQLite file -- its tables
and joins checked with SQL -- through the job the app starts, refused before it starts
when it could not succeed; the formats point; and its words in every language.

Runs with BooruLab's suite (its fixtures are borrowed from there).
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

import pytest

from boorulab import Workspace, i18n
from boorulab.contribution_points import POINTS
from boorulab.db import build_database
from boorulab.extensions import load_extensions
from boorulab.i18n import tools
from boorulab.operations import OPERATIONS
from tests import fixtures

HERE = Path(__file__).resolve().parents[1]
PACKAGE = HERE / "export_as"


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded, ext.error
    assert ext.contributed == {
        "operations": ["export_as", "export_formats"],
        "contribution points": ["export formats"],
        "export formats": ["sqlite"],
    }
    yield ext
    for name in ("export_as", "export_formats"):
        OPERATIONS.discard(name)
    POINTS.pop("export formats", None)
    i18n.remove_folder(ext.locales)


def finished(svc, job):
    for _ in range(300):
        job = svc.call("job", {"id": job["id"]})
        if job["state"] not in ("queued", "running"):
            return job
        time.sleep(0.05)
    raise AssertionError("the job did not finish")


@pytest.fixture()
def service(tmp_path, monkeypatch):
    from boorulab.service import Service

    monkeypatch.setenv("BOORULAB_CONFIG_DIR", str(tmp_path / "config"))
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    svc = Service({"main": root}, config_dir=tmp_path / "config")
    yield svc, Workspace(root).load_db()
    svc.close()


def test_a_database_as_an_sqlite_file(extension, service, tmp_path):
    svc, ws = service
    out = tmp_path / "out"
    out.mkdir()
    formats = svc.call("export_formats", {"db": "main"})
    assert [f["name"] for f in formats] == ["sqlite"] and formats[0]["suffix"] == ".sqlite"
    with i18n.using("ja"):
        assert svc.call("export_formats", {"db": "main"})[0]["label"] == "SQLite データベース"
    done = finished(
        svc,
        svc.call(
            "export_as", {"db": "main", "everything": True, "folder": str(out), "file_name": "all"}
        ),
    )
    assert done["state"] == "done", done.get("error")
    path = out / "all.sqlite"
    assert done["result"]["path"] == str(path) and not list(
        out.glob(".*")
    )  # the work folder is gone
    total = len(ws.collect(__import__("boorulab").Query()))
    db = sqlite3.connect(path)
    try:
        assert (
            db.execute("SELECT count(*) FROM posts").fetchone()[0]
            == total
            == done["result"]["posts"]
        )
        # A post's tags, by join and as text, agree; tags have their category's name.
        post_id, text = db.execute("SELECT id, tags FROM posts WHERE tags != '' LIMIT 1").fetchone()
        joined = {
            t for (t,) in db.execute("SELECT tag FROM post_tags WHERE post_id = ?", (post_id,))
        }
        assert joined == set(text.split())
        assert (
            db.execute("SELECT category_name FROM tags WHERE name = 'cat'").fetchone()[0]
            == "species"
        )
        assert db.execute("SELECT count(*) FROM pool_posts").fetchone()[0] > 0
        assert dict(db.execute("SELECT key, value FROM meta"))["site"] == ws.site.name
        indexes = {n for (n,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
        assert {"post_tags_tag", "post_tags_post"} <= indexes
    finally:
        db.close()


def test_a_search_and_the_refusals(extension, service, tmp_path):
    from boorulab.service import ServiceError

    svc, _ = service
    out = tmp_path / "out"
    out.mkdir()
    args = {
        "db": "main",
        "query": {"require": "cat"},
        "folder": str(out),
        "file_name": "cats.sqlite",
    }
    done = finished(svc, svc.call("export_as", args))
    assert done["state"] == "done", done.get("error")
    db = sqlite3.connect(out / "cats.sqlite")
    try:
        posts = db.execute("SELECT count(*) FROM posts").fetchone()[0]
        with_cat = db.execute(
            "SELECT count(DISTINCT post_id) FROM post_tags WHERE tag = 'cat'"
        ).fetchone()[0]
        assert posts == with_cat > 0
    finally:
        db.close()
    for bad, said in (
        ({"file_name": "cats"}, "there already"),
        ({"folder": str(tmp_path / "nowhere")}, "not there"),
        ({"format": "xlsx"}, "no export format"),
        ({"file_name": "a/b"}, "file's name"),
        ({"file_name": "x", "query": {"require": ["cat"]}}, "valid string"),
    ):
        with pytest.raises(ServiceError, match=said):
            svc.call("export_as", {**args, **bad})
    assert finished(svc, svc.call("export_as", {**args, "replace": True}))["state"] == "done"


def test_it_speaks_every_language_it_ships(extension):
    template = json.loads((PACKAGE / "locales" / "template.json").read_text(encoding="utf-8"))
    keys = {k: v for k, v in template.items() if not k.startswith("@")}
    for path in sorted((PACKAGE / "locales").glob("*.json")):
        if path.stem != "template":
            data = json.loads(path.read_text(encoding="utf-8"))
            assert tools.check(path.stem, data, keys) == [], path.name


def test_a_name_from_the_data_cannot_break_out_of_its_quotes(extension):
    import sys

    quoted = sys.modules["boorulab_extension_export_as.sqlite"]._quoted
    hostile = 'a" TEXT); DROP TABLE t; --'
    db = sqlite3.connect(":memory:")
    db.execute(f"CREATE TABLE t ({quoted(hostile)} TEXT)")
    assert [row[1] for row in db.execute("PRAGMA table_info(t)")] == [hostile]
