"""Tags by their other names: the search box finds a tag by what else it is called.

Typing 初音ミク, 初音未来 or 하츠네미쿠 offers ``hatsune_miku``; カントク offers the
artist ``kantoku``; 猫 offers ``cat``. The names come from the sites' own pages:

* **Danbooru**: its wiki pages and artists list every tag's other names -- Japanese,
  Chinese, Korean, other spellings. This extension tells BooruLab to look them up
  through Danbooru's API with the posts (:func:`boorulab.sites.register_extra_table`).
* **e621**: its artists' other names, from the ``artists-YYYY-MM-DD.csv.gz`` export
  beside the others, which e621's profile already declares.

Matching ignores width and case, and katakana matches hiragana (ねこ finds ネコ). A
suggestion inserts the tag, and says the name it was found by.
"""

from __future__ import annotations

from .names import SOURCES, fold, suggest_other_names

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Tags by their other names",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "The search box finds a tag by its names in other languages and "
    "spellings: 初音ミク finds hatsune_miku.",
}

__all__ = ["BOORULAB_EXTENSION", "SOURCES", "fold", "setup", "suggest_other_names"]


def _lookup(path: str, by: str, name: str) -> dict:
    """A Danbooru lookup by tag names that asks only for the columns read."""
    return {
        "path": path,
        "limit": 1000,
        "by": by,
        "sep": ",",
        "paging": {},
        "params": {"only": f"id,{name},other_names"},
        "columns": {name: name, "other_names": "other_names"},
    }


def setup() -> None:
    from boorulab.suggest import Suggester, register_suggester
    from boorulab.sites import register_extra_table

    # Danbooru publishes no exports: its wiki pages and artists are looked up through
    # its API by the fetched tags' names, only their names and other names.
    register_extra_table(
        "danbooru",
        "wiki_pages",
        {
            "columns": {
                "title": {"sources": ["title"]},
                "other_names": {"sources": ["other_names"], "type": "list"},
            },
            "api": _lookup("/wiki_pages.json", "search[title_comma]", "title"),
        },
    )
    register_extra_table(
        "danbooru",
        "artists",
        {
            "columns": {
                "name": {"sources": ["name"]},
                "other_names": {"sources": ["other_names"], "type": "list"},
            },
            "api": _lookup("/artists.json", "search[name_comma]", "name"),
        },
    )
    register_suggester(
        Suggester(
            "other_names",
            suggest_other_names,
            order=35,
            help="Tags by their other names: in other languages, scripts and spellings, "
            "as the site's wiki pages and artists list them.",
        )
    )
