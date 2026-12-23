"""Drop implied tags: the step, on a database built from e621's exports and on ones
fetched through e621's and Danbooru's APIs; its chains; and its own words, in every
language it ships.

Runs with BooruLab's suite (its fixtures and fake site API are borrowed from there).
"""

from __future__ import annotations

import json
from pathlib import Path

import polars as pl
import pytest

from boorulab import Query, Workspace, i18n
from boorulab.api import fetch
from boorulab.db import build_database
from boorulab.db.from_export import build_from_export
from boorulab.errors import ConfigError
from boorulab.extensions import load_extensions
from boorulab.i18n import tools
from boorulab.options import TagFileOptions
from boorulab.sites import DANBOORU, E621, EXTRA_TABLES
from boorulab.tagfiles import OPS
from boorulab.tagfiles.opbase import tag_op_rows
from tests import fixtures
from tests.fake_api import ApiServer, FakeApi, local_site
from tests.test_api import FAST, creds_for
from tests.test_extra_tables import write_implications

HERE = Path(__file__).resolve().parents[1]
PACKAGE = HERE / "drop_implied"


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded, ext.error
    assert ext.contributed == {"tag ops": ["drop_implied"], "extra tables": ["tag_implications"]}
    yield ext
    OPS.discard("drop_implied")
    EXTRA_TABLES.discard("tag_implications", "danbooru")
    i18n.remove_folder(ext.locales)


def lines(ws, step: dict) -> dict[int, str]:
    pipeline = TagFileOptions(steps=[step]).to_pipeline()
    return dict(pipeline.lines(ws.collect(Query()), ws.vocab).iter_rows())


def test_on_a_database_built_from_exports(tmp_path, extension):
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    write_implications(root / "samples" / "tag_implications-2026-01-01.csv")
    build_database(root)
    ws = Workspace(root).load_db()
    plain = lines(ws, {"op": "dedupe"})
    dropped = lines(ws, {"op": "drop_implied"})
    assert "outdoors" in plain[7] and "landscape" in dropped[7]
    assert "outdoors" not in dropped[7]  # landscape implies it
    assert "outdoors" in dropped[1]  # no landscape on post 1
    assert "solo" in dropped[1]  # cat -> solo is only pending
    with_pending = lines(ws, {"op": "drop_implied", "statuses": ["active", "pending"]})
    assert "solo" not in with_pending[1] and "cat" in with_pending[1]


def test_without_the_table_it_says_how_to_get_it(tmp_path, extension):
    root = tmp_path / "plain"
    fixtures.write_all(root / "samples")
    build_database(root)
    with pytest.raises(ConfigError, match=r"tag_implications-YYYY-MM-DD\.csv\.gz"):
        lines(Workspace(root).load_db(), {"op": "drop_implied"})


@pytest.mark.parametrize("name", ["e621", "danbooru"])
def test_on_a_database_fetched_through_the_api(tmp_path, extension, name):
    with ApiServer(FakeApi()) as server:
        site = (
            local_site(E621, server.base)
            if name == "e621"
            else local_site(DANBOORU, server.base + "/d")
        )
        report = fetch(
            site,
            tmp_path / "exp",
            query=Query(require="forest"),
            credentials=creds_for(server),
            client_options=FAST,
        )
    assert report.extra == {"tag_implications": 2}
    build_from_export(tmp_path / "ws", tmp_path / "exp")
    ws = Workspace(tmp_path / "ws").load_db()
    plain, dropped = lines(ws, {"op": "dedupe"}), lines(ws, {"op": "drop_implied"})
    with_tree = [i for i, line in plain.items() if "tree" in line.split(", ")]
    assert with_tree and all("tree" not in dropped[i].split(", ") for i in with_tree)
    assert all("forest" in dropped[i] for i in with_tree)


def test_a_fetch_without_the_table_says_to_fetch_again(tmp_path, extension):
    with ApiServer(FakeApi()) as server:
        fetch(
            local_site(DANBOORU, server.base + "/d"),
            tmp_path / "exp",
            query=Query(require="forest"),
            credentials=creds_for(server),
            extra=False,
            client_options=FAST,
        )
    build_from_export(tmp_path / "ws", tmp_path / "exp")
    with pytest.raises(ConfigError, match="fetch its posts' tags and details from the site again"):
        lines(Workspace(tmp_path / "ws").load_db(), {"op": "drop_implied"})


def test_chains_are_followed_and_a_cycle_drops_nothing(extension):
    import sys

    implications = sys.modules["boorulab_extension_drop_implied"].implications
    names = pl.Series(["red_fox", "fox", "canine", "a", "b"])
    table = pl.DataFrame(
        {
            "antecedent": ["red_fox", "fox", "a", "b"],
            "consequent": ["fox", "canine", "b", "a"],
            "status": ["active"] * 4,
        }
    )

    def pairs(chains: bool) -> set:
        return set(implications(table, names, ("active",), chains).rows())

    assert pairs(True) == {(0, 1), (1, 2), (0, 2)}  # red_fox -> canine through fox; a <-> b neither
    assert pairs(False) == {(0, 1), (1, 2)}


def test_it_speaks_every_language_it_ships(extension):
    """Its template holds every text it shows, and each language file translates them
    all: the step's name in the app is its own, in Japanese too."""
    template = json.loads((PACKAGE / "locales" / "template.json").read_text(encoding="utf-8"))
    keys = {k: v for k, v in template.items() if not k.startswith("@")}
    for path in sorted((PACKAGE / "locales").glob("*.json")):
        if path.stem != "template":
            data = json.loads(path.read_text(encoding="utf-8"))
            assert tools.check(path.stem, data, keys) == [], path.name
    row = next(r for r in tag_op_rows() if r["name"] == "drop_implied")
    shown = i18n.localize(row, "ja", {"label", "help", "title", "description"})
    assert shown["label"] == "含意されるタグを除外"
    assert shown["schema"]["properties"]["chains"]["title"] == "連鎖をたどる"
