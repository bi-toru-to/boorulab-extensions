"""Tags by their other names: Danbooru's wiki pages and artists fetched through its
API, e621's artists from its export, the search box's suggestions made from them, and
the extension's own words in every language it ships.

Runs with BooruLab's suite (its fixtures and fake site API are borrowed from there).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from boorulab import Workspace, i18n
from boorulab.api import fetch
from boorulab.db import build_database
from boorulab.db.from_export import build_from_export
from boorulab.extensions import load_extensions
from boorulab.i18n import tools
from boorulab.sites import DANBOORU, EXTRA_TABLES
from boorulab.suggest import SUGGESTERS, SuggestContext, suggest
from tests import fixtures
from tests.fake_api import ApiServer, FakeApi, local_site
from tests.test_api import FAST, creds_for

HERE = Path(__file__).resolve().parents[1]
PACKAGE = HERE / "other_names"


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded, ext.error
    assert ext.contributed == {
        "extra tables": ["artists", "wiki_pages"],
        "suggestion sources": ["other_names"],
    }
    yield ext
    SUGGESTERS.discard("other_names")
    for table in ("artists", "wiki_pages"):
        EXTRA_TABLES.discard(table, "danbooru")
    i18n.remove_folder(ext.locales)


def ask(ws, word: str) -> list[dict]:
    return [
        s
        for s in suggest(SuggestContext(word=word, limit=10, site=ws.site, workspace=ws))
        if s["source"] == "other_names"
    ]


@pytest.fixture(scope="module")
def danbooru(tmp_path_factory, extension):
    tmp = tmp_path_factory.mktemp("danbooru")
    with ApiServer(FakeApi()) as server:
        report = fetch(
            local_site(DANBOORU, server.base + "/d"),
            tmp / "exp",
            credentials=creds_for(server),
            client_options=FAST,
        )
        asked = [q for _, p, q, _ in server.requests if p == "/d/wiki_pages.json"]
    assert report.extra == {"wiki_pages": 2, "artists": 1}  # pages of tags the posts use
    assert asked and all(q["only"] == "id,title,other_names" for q in asked)
    build_from_export(tmp / "ws", tmp / "exp")
    return Workspace(tmp / "ws").load_db()


def test_the_name_typed_is_folded(extension):
    import sys

    fold = sys.modules["boorulab_extension_other_names"].fold
    assert fold("ﾈｺ") == fold("ネコ") == "ねこ" and fold("ＡＢＣ") == "abc"


def test_a_tag_is_found_by_its_other_names(danbooru):
    (forest,) = ask(danbooru, "森")
    assert forest["name"] == "forest" and forest["note"] == "森"
    assert forest["category"] == "general" and forest["post_count"] > 0
    assert i18n.translate(forest["help"], "ja") == "別名：森"
    # Katakana typed as hiragana, half-width as full-width.
    assert [s["name"] for s in ask(danbooru, "ねこ")] == ["cat"]
    assert [s["name"] for s in ask(danbooru, "ﾈｺ")] == ["cat"]
    (painter,) = ask(danbooru, "画家")
    assert painter["name"] == "painter_a" and painter["category"] == "artist"


def test_what_is_not_offered(danbooru):
    assert ask(danbooru, "未使用") == []  # a page of a tag no post uses
    assert ask(danbooru, "painter-a@") == []  # an e-mail address some artists list
    # In plain ASCII the tags answer first: only other spellings that start so, a few.
    assert [s["name"] for s in ask(danbooru, "pa_a")] == ["painter_a"]
    assert ask(danbooru, "alt") == []
    assert ask(danbooru, "rating:s") == []


def test_e621_artists_from_the_export(tmp_path, extension):
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    (root / "samples" / "artists-2026-01-01.csv").write_text(
        'id,name,other_names\n1,artist_alpha,"{アルファ,阿尔法,a@b.test}"\n2,artist_beta,{}\n',
        encoding="utf-8",
    )
    build_database(root)
    ws = Workspace(root).load_db()
    assert [s["name"] for s in ask(ws, "阿尔")] == ["artist_alpha"]
    assert [s["name"] for s in ask(ws, "あるふぁ")] == ["artist_alpha"]
    # A new export is read again.
    (root / "samples" / "artists-2026-01-02.csv").write_text(
        "id,name,other_names\n2,artist_beta,{ベータ}\n", encoding="utf-8"
    )
    (root / "samples" / "artists-2026-01-01.csv").unlink()
    build_database(root)
    assert ask(ws, "アルファ") == [] and [s["name"] for s in ask(ws, "ベータ")] == ["artist_beta"]


def test_without_the_tables_it_offers_nothing(tmp_path, extension):
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    assert ask(Workspace(root).load_db(), "森") == []


def test_it_speaks_every_language_it_ships(extension):
    template = json.loads((PACKAGE / "locales" / "template.json").read_text(encoding="utf-8"))
    keys = {k: v for k, v in template.items() if not k.startswith("@")}
    for path in sorted((PACKAGE / "locales").glob("*.json")):
        if path.stem != "template":
            data = json.loads(path.read_text(encoding="utf-8"))
            assert tools.check(path.stem, data, keys) == [], path.name
    shown = i18n.localize(extension.as_dict(), "ja", frozenset({"name", "description"}))
    assert shown["name"] == "別名でタグを探す"
