"""One post per pool: each pool among the results kept as one post -- its first page
there, or its best -- beside the posts in no pool; written and read in the search box;
offered only where a database has pools, and refused before anything runs where it has
none; and its words in every language it ships.

Runs with BooruLab's suite (its fixtures are borrowed from there).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from boorulab import Query, Workspace, i18n, syntax
from boorulab.db import build_database
from boorulab.errors import BooruLabError
from boorulab.extensions import load_extensions
from boorulab.service import Service
from boorulab.shaping import SHAPERS
from tests import fixtures

HERE = Path(__file__).resolve().parents[1]

# The fixture's pools: 1 holds posts 1, 2, 3 (pages 1-3); 2 holds 5 and 11; 4 holds 1
# (and a deleted post and a missing one); 3 is empty. Posts 1-12 exist but for 6.
IN_NO_POOL = {4, 7, 8, 9, 10, 12}


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded and ext.contributed == {"shapers": ["one_per_pool"]}, ext.error
    yield ext
    SHAPERS.discard("one_per_pool")
    i18n.remove_folder(ext.locales)


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    root = tmp_path_factory.mktemp("pools")
    fixtures.write_all(root / "samples")
    build_database(root)
    return root


def ids(root, query):
    return set(Workspace(root).load_db().collect(query).ids())


def test_each_pool_shows_once(extension, root):
    assert ids(root, Query().shaped("one_per_pool")) == {1, 5} | IN_NO_POOL
    assert ids(root, Query().shaped("one_per_pool", ungrouped="drop")) == {1, 5}
    # Its first page among the results, not the pool's: page 1 left out, page 2 opens it.
    assert ids(root, Query(skip_ids=[1]).shaped("one_per_pool", ungrouped="drop")) == {2, 5}
    best = ids(root, Query().shaped("one_per_pool", pick="score", ungrouped="drop"))
    ws = Workspace(root).load_db()
    scores = dict(ws.collect(Query()).df.select("id", "score").iter_rows())
    assert best & {1, 2, 3} == {max((1, 2, 3), key=lambda i: (scores[i], -i))}
    assert best & {5, 11} == {max((5, 11), key=lambda i: (scores[i], -i))}


def test_it_composes_with_the_other_steps_in_order(extension, root):
    query = Query().shaped("one_per_pool").limit_per("rating", 1)
    assert len(ids(root, query)) <= 3  # the fixture's ratings, after the pools collapse
    assert query.explain()[-1]["description"].startswith("at most 1 per rating")


def test_it_is_written_and_read_in_the_search_box(extension):
    for query in (
        Query().shaped("one_per_pool"),
        Query().shaped("one_per_pool", pick="score", ungrouped="drop"),
    ):
        parsed = syntax.parse(syntax.format(query))
        assert not parsed.problems and Query(**parsed.query) == query
    parsed = syntax.parse("cat one_per_pool:date")
    assert parsed.query["shape"] == [{"op": "one_per_pool", "pick": "date"}]


def test_a_bad_value_and_no_pools_are_said_before_it_runs(extension, root, tmp_path):
    from boorulab.engine import context, validate

    ws = Workspace(root).load_db()
    with pytest.raises(BooruLabError, match="not 'sideways'") as caught:
        validate(Query().shaped("one_per_pool", pick="sideways"), context(ws))
    assert caught.value.field_path == ("shape", 0, "pick")
    bare = tmp_path / "bare"
    fixtures.write_posts_csv(
        (bare / "samples").mkdir(parents=True) or bare / "samples" / "posts-2026-01-01.csv"
    )
    fixtures.write_tags_csv(bare / "samples" / "tags-2026-01-01.csv")
    build_database(bare)
    without = Workspace(bare).load_db()
    with pytest.raises(BooruLabError, match="pools"):
        validate(Query().shaped("one_per_pool"), context(without))


def test_the_app_offers_it_only_where_there_are_pools(extension, root, tmp_path):
    svc = Service({"main": root}, config_dir=tmp_path / "config")
    try:
        catalog = svc.call("catalog", {})
    finally:
        svc.close()
    row = next(s for s in catalog["shapers"] if s["name"] == "one_per_pool")
    pick = next(f for f in row["fields"] if f["name"] == "pick")
    assert pick["widget"] == "select" and pick["choices"][0] == "first"
    bare = tmp_path / "bare"
    fixtures.write_posts_csv(
        (bare / "samples").mkdir(parents=True) or bare / "samples" / "posts-2026-01-01.csv"
    )
    fixtures.write_tags_csv(bare / "samples" / "tags-2026-01-01.csv")
    build_database(bare)
    other = Service({"bare": bare}, config_dir=tmp_path / "config2")
    try:
        assert "one_per_pool" not in {s["name"] for s in other.call("catalog", {})["shapers"]}
    finally:
        other.close()


def test_its_words_are_translated(extension):
    said = i18n.translate(
        Query().shaped("one_per_pool", pick="score").explain()[-1]["description"], "ja"
    )
    assert said != "one post per pool, its best by score" and "score" in said
    assert i18n.translate("One post per pool", "ru") != "One post per pool"
