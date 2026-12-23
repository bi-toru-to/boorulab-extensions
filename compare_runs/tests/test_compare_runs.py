"""Compare runs: a folder's runs told apart in the ledger, two of them compared, each
part made a post list through the extension's operations, and its own words in every
language it ships.

Runs with BooruLab's suite (its fixtures are borrowed from there).
"""

from __future__ import annotations

import json
import sys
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
PACKAGE = HERE / "compare_runs"
OPS = ("runs_of_folder", "runs_compare", "runs_list")


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded, ext.error
    assert ext.contributed == {"operations": sorted(OPS)} and ext.web is not None
    yield ext
    for name in OPS:
        OPERATIONS.discard(name)
    i18n.remove_folder(ext.locales)


def outcome(ids_status: dict[int, str]) -> pl.DataFrame:
    return pl.DataFrame({"id": list(ids_status), "status": list(ids_status.values())})


@pytest.fixture()
def ledger(tmp_path):
    """Three runs into "nature": the first chooses 1-3 (3 fails), the second retries
    3 and adds 4 (missing from the site), the third adds 5 (already there); a save into
    another folder in between belongs to neither."""
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    ws = Workspace(root).load_db()
    history = ws.history("collection")
    history.record(outcome({1: "selected", 2: "selected", 3: "selected"}), run="nature")
    history.record(outcome({1: "ok", 2: "ok", 3: "failed"}), run="nature")
    history.record(outcome({9: "selected"}), run="elsewhere")
    history.record(outcome({9: "ok"}), run="elsewhere")
    history.record(outcome({3: "selected", 4: "selected"}), run="nature")
    history.record(outcome({3: "ok", 4: "missing"}), run="nature")
    history.record(outcome({5: "selected"}), run="nature")
    history.record(outcome({5: "skipped"}), run="nature")
    return root, history


def module():
    return sys.modules["boorulab_extension_compare_runs"]


def test_a_folders_runs_are_told_apart(extension, ledger):
    _, history = ledger
    runs = module().runs(history.frame(), "nature")
    counts = [
        {
            k: r[k]
            for k in (
                "number",
                "wanted",
                "saved",
                "already_there",
                "failed",
                "missing",
                "never_landed",
            )
        }
        for r in runs
    ]
    assert counts == [
        {
            "number": 1,
            "wanted": 3,
            "saved": 2,
            "already_there": 0,
            "failed": 1,
            "missing": 0,
            "never_landed": 1,
        },
        {
            "number": 2,
            "wanted": 2,
            "saved": 1,
            "already_there": 0,
            "failed": 0,
            "missing": 1,
            "never_landed": 1,
        },
        {
            "number": 3,
            "wanted": 1,
            "saved": 0,
            "already_there": 1,
            "failed": 0,
            "missing": 0,
            "never_landed": 0,
        },
    ]
    assert runs[0]["started"] < runs[1]["started"] < runs[2]["started"]
    assert [r["wanted"] for r in module().runs(history.frame(), "elsewhere")] == [1]
    assert module().runs(history.frame(), "nowhere") == []


def test_two_runs_compared(extension, ledger):
    _, history = ledger
    parts = module().compare(history.frame(), "nature", 1, 2)
    assert parts == {
        "only_a": [1, 2],
        "only_b": [4],
        "both": [3],
        "recovered": [3],
        "still_missing": [],
    }
    assert module().compare(history.frame(), "nature", 2, 2)["still_missing"] == [4]


def test_the_operations(extension, ledger, tmp_path, monkeypatch):
    from boorulab.lists import read_list
    from boorulab.service import Service, ServiceError

    monkeypatch.setenv("BOORULAB_CONFIG_DIR", str(tmp_path / "config"))
    root, _ = ledger
    svc = Service({"main": root}, config_dir=tmp_path / "config")
    try:
        where = {"db": "main", "name": "collection", "run": "nature"}
        assert [r["number"] for r in svc.call("runs_of_folder", where)] == [1, 2, 3]
        compared = svc.call("runs_compare", {**where, "a": 1, "b": 2})
        assert compared["parts"] == {
            "only_a": 2,
            "only_b": 1,
            "both": 1,
            "recovered": 1,
            "still_missing": 0,
        }
        made = svc.call(
            "runs_list", {**where, "a": 1, "b": 2, "part": "only_a", "list": "first-only"}
        )
        assert made == {"list": "first-only", "added": 2, "count": 2}
        assert sorted(read_list("first-only")) == ["1", "2"]
        with pytest.raises(ServiceError, match="no posts"):
            svc.call("runs_list", {**where, "a": 1, "b": 2, "part": "still_missing", "list": "x"})
        with i18n.using("ru"), pytest.raises(ServiceError) as caught:
            svc.call("runs_compare", {**where, "a": 1, "b": 4})
        assert caught.value.payload["message"] == "у nature 3 запуска; запуска 4 нет"
        with pytest.raises(ServiceError, match="no record"):
            svc.call("runs_of_folder", {**where, "name": "nobody"})
    finally:
        svc.close()


def test_its_web_part_is_served_and_names_its_entry(extension):
    source = (PACKAGE / "web" / "index.js").read_text(encoding="utf-8")
    assert 'target: "ledger-run"' in source and "inline: true" in source


def test_it_speaks_every_language_it_ships(extension):
    template = json.loads((PACKAGE / "locales" / "template.json").read_text(encoding="utf-8"))
    keys = {k: v for k, v in template.items() if not k.startswith("@")}
    assert "Saved" not in keys  # BooruLab's own, translated with it
    for path in sorted((PACKAGE / "locales").glob("*.json")):
        if path.stem != "template":
            data = json.loads(path.read_text(encoding="utf-8"))
            assert tools.check(path.stem, data, keys) == [], path.name
    assert i18n.translate("Compare runs…", "ja") == "実行を比較…"
