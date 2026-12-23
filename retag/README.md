# Rewrite tag files

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): write a saved folder's tag files again,
another way, without fetching anything.

Saved a folder with commas between tags and now want spaces? Wanted the artist first,
or the rating as a tag, or one of the extra steps? This extension writes the folder's tag files
again the way you now want, without saving the pictures again.

## Using it

In **History**, each folder's row has **Rewrite tag files…** (also on its right-click
menu). It opens the Save dialog's tag-file options (categories and their order,
what goes before them, the separator, escaping, spaces or underscores, tags left out,
and any further step), set as that dialog was last, with the first posts' tag files as
they are and as they would be.

**Rewrite** starts a job, and the Jobs panel follows it. When it ends, it says how many
tag files were written, how many were already that way, and any file whose post it could
not tell. No picture is touched.

## Which file is which post

A save records the posts it put in a folder, not their files' names, so the extension
reads the folder:

- a file whose content is the post's, as the site published it (its md5), is that
  post's;
- a file left over whose name holds a post's id or md5 as a word (`123.webp`,
  `cat_123.jpg`, `<md5>.png`) is that post's, resized or converted.

Only the posts the folder's record knows are looked for. A post's resized copy gets the
same tags as its original, whether the copies are in a `resized` folder inside or, for a
collection's batch, in the one beside it. The files other tools keep there (settings,
notes, caches) are skipped. A file named some other way and changed since it was saved is reported, not guessed at.

A `metadata.jsonl` in the folder, which holds every tag file's text once more, is not
rewritten. The job says so, and handing the folder off again with it ticked renews it.

From code, the same job is the `retag_folder` operation (through `boorulab call`), and
`retag_preview` shows the first posts' tag files without writing any.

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
