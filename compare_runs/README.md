# Compare runs

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): each folder's runs side by side, and what
two of them differ by.

A collection saves into its folders again each time it runs. A run takes the new posts
it finds and leaves out what an earlier run already saved. This extension shows each of
those runs and compares any two.

## Using it

In **History**, each folder's row has **Compare runs…** (also on its right-click menu).
It shows every run into that folder, oldest first: when it started, how many posts it
chose, saved, found already there, failed, found missing from the site, and never
landed. A run that found nothing new chose nothing and left no record.

Pick an earlier and a later run (the last two at first) to see how many posts were:

- chosen only by the later run: what it brought;
- chosen only by the earlier run;
- chosen by both: usually what the earlier one did not get, tried again;
- landed in the later run after not landing in the earlier one;
- landed in neither.

**Search them** puts that part in a post list and searches it in the Workbench, so you
can look at it, save it elsewhere, or leave it out of a search (`-list:name`).

## How it knows

It reads the record (the ledger) that every save keeps: what each save chose, all at one
moment, and then what became of each post. It writes nothing except the post lists you
ask for. From code, the same operations are `runs_of_folder`, `runs_compare` and
`runs_list` (through `boorulab call`).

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
