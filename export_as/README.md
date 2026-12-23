# Export as

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): the posts a search selects, or a whole
database, as one file in another format. The first is **SQLite**, a database any SQL
tool opens (DB Browser for SQLite, DBeaver, Python's `sqlite3`, DuckDB, spreadsheets'
database links).

## Using it

**File > Export as…** asks:

- **Export**: the posts the search selects, or the whole database;
- **Format**: SQLite database, or any format another extension adds;
- **Folder** (type it or Browse…) and **File name** (the format's ending is added).

A job writes the file, and the Jobs panel follows it. When the job ends, it says how many
posts went where, with "Open the folder". A file that is already there is not written
over.

## The SQLite file

| Table | Holds |
|---|---|
| `posts` | one row a post, every column the database has; `tags` the tag names joined by spaces, `source` one a line, dates as ISO text |
| `tags` | each tag the posts use: `name`, `category` (the site's code), `category_name`, `post_count` (on the whole site) |
| `post_tags` | (`post_id`, `tag`), one row a post's tag, indexed both ways |
| `pools`, `pool_posts` | the pools holding the posts, and (`pool_id`, `post_id`, `position`) |
| `tag_aliases` | where the database has them |
| `meta` | (`key`, `value`): the site, what was exported and when, by which BooruLab |

For example, the artists of the exported posts, most frequent first:

```sql
SELECT pt.tag, count(*) FROM post_tags pt JOIN tags t ON t.name = pt.tag
WHERE t.category_name = 'artist' GROUP BY pt.tag ORDER BY 2 DESC;
```

The file is written as a `.partial` file and put in place only when it is whole, so a stopped
export leaves nothing half-written under the name asked for.

## More formats

Other extensions can add formats, from Python:

```python
from boorulab.contribution_points import contribution_point

contribution_point("export formats").add(
    {
        "name": "jsonl",
        "label": "JSON Lines",
        "help": "…",
        "suffix": ".jsonl",
        "order": 20,
        "write": write_jsonl,  # (directory, target, *, site, version, reporter, cancel)
    }
)
```

`write` is given a BooruLab export of the selection (Parquet; see
`boorulab.exchange`) and the file to make.

## Installing

See [the extensions' README](../README.md#installing-one).

## Languages

English, Japanese, Simplified Chinese and Russian. The translations were made by a
language model, as BooruLab's own were.

## Problems and questions

Report a problem, or ask a question, in the extensions'
[issue tracker](https://github.com/bi-toru-to/boorulab-extensions/issues). Say which
extension, what you did, what you expected, and what happened instead.

Checked against BooruLab 0.1.0 by bi-toru-to.
