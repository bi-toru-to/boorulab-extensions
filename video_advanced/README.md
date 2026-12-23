# Videos, with FFmpeg (advanced)

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): a file handler that converts, resamples
and re-encodes webm and mp4 videos with FFmpeg, with every setting. For the simple
case (the save's shorter side, the same format), `video_ffmpeg` is enough.

## Using it

In the Save dialog, under Images with resizing on, choose **Videos, with FFmpeg
(advanced)** under "Other code". Its settings:

| Setting | What it does |
|---|---|
| Format | mp4 or webm, or the one each video came in |
| Video codec | H.264 or H.265 (mp4), VP9 (webm), AV1 (either); auto is H.264 in mp4, VP9 in webm |
| Quality (CRF), Speed | how good, and how hard the encoder tries; empty CRF is the codec's usual |
| Longer side at most | a limit on the longer side, beside the save's own "Shorter side at most" |
| Resampling | lanczos (sharpest), bicubic, spline, bilinear or area (softest) |
| Frame rate at most | a higher frame rate is lowered to it; a lower one is kept |
| Bit rate at most | a ceiling, for places that limit the bit rate |
| 10-bit colour | for H.265, VP9 and AV1 |
| Sound, Sound bit rate | AAC in mp4, Opus in webm; or no sound |
| Longest kept | a longer video is cut after this many seconds |
| Keep metadata | when off, the file's title, dates and other tags are left out |
| Encode every video | encode even when nothing above asks for it |

If no setting asks for a change, a video is kept as it came. If only its metadata must
be left out, it is copied without encoding. While a video encodes, the save's progress
says how far along it is. In a collection's file:

```json
{"images": {"max_short_side": 720, "handlers": [
  {"handler": "ffmpeg_video_advanced", "format": "mp4", "codec": "h265", "max_fps": 30}]}}
```

It needs FFmpeg and FFprobe, either on PATH or named by their whole paths in
`BOORULAB_FFMPEG` and `BOORULAB_FFPROBE`. A collection's settings never name them, so a
collection written by someone else cannot choose a program to run. Before fetching
anything, a save says if either is missing, if a codec does not go in the format chosen,
or if this FFmpeg lacks an encoder asked for.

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
