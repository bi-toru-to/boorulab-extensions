# Smallest of several formats

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab) that saves each image in whichever of
several formats makes it smallest, such as PNG or lossless WebP.

## Using it

In the Save dialog, under Images, turn on resizing and add **Smallest of several
formats** under "Other code". For each image it writes every format named and keeps the
smallest file, at the save's own size, so a folder may end with a mix of extensions.
Its settings are the formats to try (png, webp, jpg) and whether WebP is lossless. JPEG is
never lossless and loses transparency.

In a collection's file, it is `{"handler": "smallest_format", "formats": ["png", "webp"]}`
in `images.handlers`. It also shows that a handler can call any library the same way: this
one uses libvips, which BooruLab already has.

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
