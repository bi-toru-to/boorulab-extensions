# One post per pool

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): a search step that shows each pool among
the results as one post, so a forty-page comic is one post in the grid, not forty.

## Using it

In the Filters panel, add the shaping step **One post per pool**, or write it in the
search box:

| In the search box | Keeps |
|---|---|
| `one_per_pool:first` | each pool's earliest page among the results, and every post in no pool |
| `one_per_pool:score` | each pool's best post by score (or `fav_count`, `date`, `id`, `file_size`) |
| `one_per_pool:pick=first;ungrouped=drop` | only the pools' posts, one each |

A post that opens two pools is kept once. In the Inspector, a post's pools are links,
and ≡ opens a pool alone, in page order. The step runs after every filter, with the other
shaping steps in the order written. For example, `one_per_pool:first limit_per:group=artist;n=3`
means "one per pool, then at most three per artist".

It needs the database's pools, so the app offers it only where there are some. In
Python:

```python
Query(require="comic").shaped("one_per_pool", pick="score")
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
