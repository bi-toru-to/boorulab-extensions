# Keep only these tags

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): a tag-file step that writes only the tags
you name, for tag files meant for a tool that knows a fixed list of tags.

## Using it

In the Save dialog, under Tag files > More steps, add **Keep only these tags** and list
the tags to keep, as the site spells them (`still_life`) or as a tag file shows them
("Still life"). `*` stands for any run of characters (`*_hair`). Every other tag of the
post is left out, but tags you add before or after the post's own are kept. In a
collection's file:

```json
{"tag_files": {"steps": [{"op": "keep_only", "names": ["cat", "solo"]}]}}
```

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
