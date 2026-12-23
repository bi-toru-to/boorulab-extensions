# Drop implied tags

A tag-file step for [BooruLab](https://github.com/bi-toru-to/boorulab): it leaves out the tags a post's other
tags imply.

On e621, `red_fox` implies `fox`, which implies `canine`, which implies `canid`. A post
tagged `red_fox` carries all four, so its tag file lists three words that say nothing
`red_fox` did not. With this step, the file keeps the most specific tags.

## Using it

In the Save dialog, under Tag files > More steps, add **Drop implied tags**. It has two
settings:

- **Implications that count**, by the site's status: active ones by default. Add
  `pending` to count those too.
- **Follow chains**: on by default, so `red_fox` drops both `fox` and `canine`. When it
  is off, only what a tag implies directly is dropped.

When two tags imply each other, which is a site's mistake, neither is dropped.

In a collection's file, it is a step in `tag_files.steps`:

```json
{"tag_files": {"steps": [{"op": "drop_implied", "statuses": ["active", "pending"]}]}}
```

## What it needs

The site's tag implications:

- **Danbooru**: they are fetched through its API with the posts, and this extension tells
  BooruLab how.
- **e621**: a database built from the site's exports needs
  `tag_implications-YYYY-MM-DD.csv.gz` beside the other exports (from the same page).
  One fetched through e621's API gets them with the posts.

A database made before the extension was installed has none yet. The step says so, and
how to get them (download the export, or fetch or top up the database again).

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
