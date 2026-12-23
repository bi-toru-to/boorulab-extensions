"""Drop implied tags: a tag-file step leaving out the tags a post's other tags imply.

On e621, ``red_fox`` implies ``fox``, which implies ``canine``, which implies
``canid`` -- so a post tagged with the first carries all four, and a tag file lists
words that say nothing the first one did not. This step drops every tag another tag of
the same post implies, following chains, so the file keeps the most specific ones.

It reads the site's tag implications, a table the library keeps for extensions
(``ctx.tables.get("tag_implications")``):

* **e621** declares it in its profile: a database built from the site's exports needs
  ``tag_implications-YYYY-MM-DD.csv.gz`` beside the others, and one fetched through the
  API looks the implications up with the posts.
* **Danbooru** publishes no exports; this extension adds the table to it, fetched
  through its API with the posts (:func:`boorulab.sites.register_extra_table`).

In a save, the Save dialog's tag files offer it under "More steps"; a profile takes it
as ``{"op": "drop_implied"}`` in ``tag_files.steps``.
"""

from __future__ import annotations

from .step import DEPTH, DropImplied, implications

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Drop implied tags",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "A tag-file step: tags another tag of the post implies are left out.",
}

__all__ = ["BOORULAB_EXTENSION", "DEPTH", "DropImplied", "implications", "setup"]


def setup() -> None:
    """Danbooru has no exports: its implications are looked up through its API, by the
    names of the fetched posts' tags, every status (the step chooses which count)."""
    from boorulab.sites import register_extra_table

    register_extra_table(
        "danbooru",
        "tag_implications",
        {
            "columns": {
                "antecedent": {"sources": ["antecedent_name"]},
                "consequent": {"sources": ["consequent_name"]},
                "status": {"sources": ["status"], "required": False},
            },
            "api": {
                "path": "/tag_implications.json",
                "limit": 1000,
                "by": "search[antecedent_name_comma]",
                "sep": ",",
                "paging": {},
                "columns": {
                    "antecedent": "antecedent_name",
                    "consequent": "consequent_name",
                    "status": "status",
                },
            },
        },
    )
