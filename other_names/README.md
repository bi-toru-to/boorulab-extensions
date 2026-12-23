# Tags by their other names

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): the search box finds a tag by what else
it is called.

Typing 初音ミク, 初音未来 or 하츠네미쿠 offers `hatsune_miku`; カントク offers the artist
`kantoku`; 猫 offers `cat`. The suggestion inserts the tag, and shows the name it was
found by beside it. One character is enough when it is not plain ASCII.

These examples need a database of Danbooru posts, since Danbooru is where tags and
characters have such names. On e621, only artists do
([Where the names come from](#where-the-names-come-from)).

Matching ignores full-width and half-width forms and case, and katakana matches
hiragana, so ねこ finds a tag listed as ネコ. Names that start with what was typed come first, then
names that hold it, each most-used tag first. For plain ASCII, the tags' own names
come first, and this extension adds at most three other spellings that start with the word.

## Where the names come from

The sites' own pages list each tag's other names:

- **Danbooru**: its wiki pages and artists: Japanese, Chinese and Korean names, and
  other spellings. BooruLab looks them up through Danbooru's API with the posts, for the
  tags the posts use, and keeps only the names, not the pages' text.
- **e621**: its artists, from the `artists-YYYY-MM-DD.csv.gz` export beside the other
  exports (from the same page). e621's wiki pages list no other names.

A database made before the extension was installed has no names yet. Fetch or top it
up again (Danbooru), or add the artists export and build again (e621). E-mail
addresses and links some artists list are left out.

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
