# BooruLab extensions

Extensions for [BooruLab](https://github.com/bi-toru-to/boorulab). Each folder here is one
extension: optional, kept apart from BooruLab itself, and built only on what any extension
can use. Each holds its code (a Python package of the same
name), its translations (`locales/`), its tests and a `pyproject.toml`. To add one to
BooruLab, pick it from the table and follow [Installing one](#installing-one).

| Extension | What it adds |
|---|---|
| [drop_implied](drop_implied/) | A tag-file step that leaves out the tags a post's other tags imply. |
| [other_names](other_names/) | The search box finds a tag by its other names: 初音ミク finds `hatsune_miku`. |
| [compare_runs](compare_runs/) | In History, each folder's runs side by side, and what two of them differ by. |
| [minigame](minigame/) | While a save or a fetch runs, a game that follows its progress. |
| [retag](retag/) | In History, a saved folder's tag files written again, another way, without fetching anything. |
| [export_as](export_as/) | File > Export as…: a search's posts, or a whole database, as an SQLite file, or in a format another extension adds. |
| [video_ffmpeg](video_ffmpeg/) | Videos resized with FFmpeg, as the Save dialog resizes images. |
| [video_advanced](video_advanced/) | Videos converted, resampled and re-encoded with FFmpeg, with every setting. |
| [smallest_format](smallest_format/) | Each image saved in whichever of several formats is smallest. |
| [checksums](checksums/) | A save step writing a checksum of every file saved. |
| [keep_only](keep_only/) | A tag-file step writing only the tags named. |
| [trainer_handoff](trainer_handoff/) | The settings files other tools read, written beside a saved folder; its README says which tools. |
| [similar_images](similar_images/) | Search for the saved posts whose pictures look like a post's, or a file's. |
| [one_per_pool](one_per_pool/) | A search step: each pool among the results shown as one post, its first page or its best. |

**Contents:** [Installing one](#installing-one) · [Updating one](#updating-one) · [Making one](#making-one) · [Problems and questions](#problems-and-questions)

## Installing one

> **An extension is code BooruLab runs with your rights**, as any program you install is:
> it can read and change your files. Install only extensions you trust; [what an extension
> can do](SECURITY.md#what-an-extension-can-do) says more.

Use either of these ways, then start BooruLab again. Settings > Extensions then lists it.

- **Copy its package** (the inner folder, e.g. `drop_implied/drop_implied/`) into the
  `extensions` folder of BooruLab's config folder. Settings > Extensions shows where
  that is.
- **Or install it** into BooruLab's own environment. With pipx:

  ```bash
  pipx inject boorulab "git+https://github.com/bi-toru-to/boorulab-extensions#subdirectory=drop_implied"
  ```

  With uv, in the folder you installed BooruLab from:

  ```bash
  uv tool install --reinstall ".[images,keyring]" --with "git+https://github.com/bi-toru-to/boorulab-extensions#subdirectory=drop_implied"
  ```

Settings > Extensions switches one off without removing it, and
`boorulab --no-extensions` runs without any.

## Updating one

Settings > Extensions > **Check for newer versions**, or `boorulab update --extensions`,
says which of the extensions you have installed have a newer version released here.
Nothing is downloaded or installed. To update one, install it again the way you
installed it: copy its package over the one in the `extensions` folder, or run the
same command again. [CHANGELOG.md](CHANGELOG.md) says what each version changed.

## Making one

An extension is Python code that registers into BooruLab's registries (filters,
sites, search steps, tag steps, save steps, file handlers, extra tables, operations) and, with a
`web/` folder, panels, views and commands in the app. BooruLab's
[Writing an extension](https://github.com/bi-toru-to/boorulab/blob/main/docs/extending.md)
says what an extension can add, including search terms, keyboard shortcuts and settings of
its own, and which of the extensions here to start from. A web part builds what it shows with `app.ui` (elements, numbers and dates in the user's language,
dialogs, and the app's forms `schemaForm` and `tagFiles`) and says its words with `app.t`.
`compare_runs` and `retag` are two that do.

Its words go through `msg()` (in Python) and `t()` (in the app), and its labels and
help are found from what it registers. To translate them:

```bash
boorulab locale update --extension drop_implied/drop_implied
boorulab locale new ja --extension drop_implied/drop_implied
boorulab locale check --extension drop_implied/drop_implied
```

The first writes `locales/template.json`, with every text the extension shows. The second
starts a language's file with each text empty, and the third says what a file lacks.
Each extension has its own version, written in its `pyproject.toml` and as `__version__`
in its package, and is released by a tag `<name>-v<version>`. The app's check for newer versions reads
that tag, in the repository its `BOORULAB_EXTENSION` names.

The extensions' tests (`pytest`, from this folder) keep each one's translations complete.
They use BooruLab's own test helpers, from a BooruLab checkout beside this one
(`../boorulab`) or the one `BOORULAB_SRC` names.

## Problems and questions

Report a problem, or ask a question, in the extensions'
[issue tracker](https://github.com/bi-toru-to/boorulab-extensions/issues). Say which
extension, what you did, what you expected, and what happened instead.
Report security problems privately, as
[SECURITY.md](SECURITY.md) says.

Checked against BooruLab 0.1.0 by bi-toru-to.
