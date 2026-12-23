# Videos, with FFmpeg

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): videos resized as the Save dialog resizes
images. It is deliberately simple, and uses an FFmpeg you have installed.

## Using it

In the Save dialog, under Images, turn on resizing and add **Videos, with FFmpeg** under
"Other code". A video's shorter side then follows the save's own "Shorter side at most",
without being enlarged, and the video keeps the format it came in (VP9 and Opus for webm,
H.264 and AAC for mp4).
Its settings:

- **Quality (CRF)**: lower is better and larger, and around 23 to 32 is usual.
- **Speed (mp4)**: slower makes a smaller file.
- **Encode every video**: encode even with no size limit, to shrink videos by quality
  alone.
- **Keep the sound**.

BooruLab uses the FFmpeg on PATH, or the one `BOORULAB_FFMPEG` names by its whole path. A
collection's settings never name it, so a collection written by someone else cannot choose
a program to run.

The resize step does the rest, as for images: a video made before is kept, the file moves
into place whole, its tag file goes with it, and the original is deleted only if asked. A
stopped save stops FFmpeg too. Without FFmpeg, a save says so before fetching anything.
In a collection's file, it is `{"handler": "ffmpeg_video", "crf": 30}` in `images.handlers`.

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
