# Checksum file

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): a save step that writes a checksum of
every file saved, so the folder can be checked later wherever it is copied.

## Using it

In the Save dialog, under **Further steps**, add **Checksum file**. After the files land
(and are resized, if they are), it writes `checksums.txt` into the folder, one line per
file, in the format `sha256sum` writes. This command then checks every file:

```
sha256sum -c checksums.txt
```

Its settings are the hash (sha256, sha1 or md5) and the file's name. A collection keeps
the step: its file lists it as `"stages": [..., "checksums"]`, with its settings in
`stage_options.checksums`.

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
