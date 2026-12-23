# Similar pictures

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): search for the saved posts whose pictures
look like a post's, or like a picture file from anywhere.

The database holds no pictures, so this extension searches what you have saved. It keeps
a small hash of each picture your saves put in their folders. A picture that is resized,
converted or saved again keeps nearly the same hash, while a different picture shares only
about half its bits.

## Using it

1. **Hash the saved pictures.** In Sources, right-click the database and choose
   **Hash saved pictures**. It reads every folder the database's saves went to (a
   save's record says which posts landed there), and finds each picture's post by its
   content or, if the picture was resized or converted, by the id or md5 in its name.
   When you do it again, only new or changed pictures are read.
2. **Search.**
   - Right-click a post and choose **Find similar saved pictures**.
   - Use Search > **Find posts like a picture…** for a file from anywhere.
   - In the search box, with any other terms:

| In the search box | Finds |
|---|---|
| `similar_to:12345` | saved posts whose pictures look like post 12345's (itself too) |
| `similar_to:hash:0f1e2d3c4b5a6978` | those like a picture with that hash (what "like a picture" searches for) |
| `similar_within:4` | closer: at most 4 of the 64 bits apart (10 unless set; 0 is the same picture resized or re-saved) |

In Python, with the extension loaded, `query_model("post")(similar_to="12345")`.

In a search of several sites (**+ Sites**), each site's saved pictures are searched.
Each site numbers its own posts, so a post id means the post of the database chosen in
the picker, and the other sites are asked for what looks like that post's picture.
**Find similar saved pictures** on any row searches for that row's own picture, by its
hash.

The hashes are kept in the workspace, in `similar_images/hashes.parquet`. Videos are
skipped.

## Installing

See [the extensions' README](../README.md#installing-one). It uses libvips, as BooruLab's
resizing does: BooruLab installed with its `images` extra, as
[its README](https://github.com/bi-toru-to/boorulab#install) says, has it.

## Languages

English, Japanese, Simplified Chinese and Russian. The translations were made by a
language model, as BooruLab's own were.

## Problems and questions

Report a problem, or ask a question, in the extensions'
[issue tracker](https://github.com/bi-toru-to/boorulab-extensions/issues). Say which
extension, what you did, what you expected, and what happened instead.

Checked against BooruLab 0.1.0 by bi-toru-to.
