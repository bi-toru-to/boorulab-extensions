# Hand off to a trainer

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): it writes the files LoRA
training tools read beside a saved folder, so the folder can be trained on as it is. Nothing
is trained here, and nothing is sent anywhere. To start, [install it](#installing), then use
it as [Using it](#using-it) says.

**Contents:** [What it writes](#what-it-writes) · [Using it](#using-it) · [Its settings](#its-settings) · [What to know about each tool first](#what-to-know-about-each-tool-first) · [A model the table does not name](#a-model-the-table-does-not-name) · [Installing](#installing) · [Languages](#languages) · [Problems and questions](#problems-and-questions)

## What it writes

A save with tag files already makes what these tools read: pictures and videos, each with a
caption file of the same name. Each tool also wants a small file that points at the folder
and says how to cut it up. This extension writes those files, and `HANDOFF.md`, which says:

- which file is for which tool;
- what the model family wants;
- what in the folder does not fit it: files with no caption; caption files another program
  wrote that are not UTF-8; underscores in captions for a model reading sentences;
  backslashes before parentheses; tags that say something of the file and not of the
  picture; videos for a picture model.

## Using it

- **In a save**: add **Hand off to a trainer** under the Save dialog's further steps, with
  tag files on. It runs after the files land, are resized and get their tag files.
- **A folder saved before**: choose **Hand off to a trainer…** on its row in History.

Either way the files cover everything in the folder, earlier saves into it included. Each
picture is listed once:

- the resized copies where there are any, else the files as saved;
- if some files were saved without resizing, the full-size files for the whole folder, so
  none is left out (`HANDOFF.md` says so);
- where some originals were deleted as well, so that each size has pictures the other
  lacks, the size with more of them (`HANDOFF.md` says how many are left out).

The extension recognises the resized copies by the app's folder for them, `resized`. In a
folder that one of your collections names, it recognises them by the report the save left
in `_reports`, even if the folder was moved or renamed since.

These are left out:

- any other folder in it, at any depth and among the resized copies too, that holds only
  files of the same names as the pictures it is of, such as masks or a backup. `HANDOFF.md`
  names it.
- the folders the tools make, such as ai-toolkit's `_controls`.
- for a picture model, every video.

ai-toolkit and SimpleTuner read subfolders as well. Where that would show them a picture
twice, a mask, or (to SimpleTuner) what is in `_controls`, `HANDOFF.md` says what to move.

## Its settings

- the **model family**;
- the **tools** to write files for (with none ticked, those known to train the family);
- to set by hand: the size, the frame counts, the repeats, and how many **first tags are
  kept in place**.

kohya-ss shuffles the tags of a tag-trained model at every step. The first one stays where
it is unless you say otherwise, so a word you put before the tags keeps its place.
ai-toolkit can keep none in place, so it is told to shuffle only when that setting is 0.

## What to know about each tool first

`HANDOFF.md` says these beside each tool's file:

- An empty caption file stops sd-scripts.
- A video without a caption file stops musubi-tuner.
- Only diffusion-pipe and SimpleTuner read GIFs.
- SimpleTuner leaves out videos shorter than the longest frame count.
- sd-scripts stops if it is told both to shuffle tags, as its file here does, and to keep
  the text encoder's output (`--cache_text_encoder_outputs`).
- For SD 1.5 and SDXL, sd-scripts reads the first 75 tokens of a caption, about 20 tags,
  unless given `--max_token_length 225`.

diffusion-pipe and SimpleTuner run on Windows in WSL 2 only, where `C:/pictures` is
`/mnt/c/pictures`. Their files, written on Windows, give the paths that way.

| Tool | File | Pointed at it with |
|---|---|---|
| kohya-ss sd-scripts | `kohya_dataset.toml` | `--dataset_config` (pictures only) |
| kohya-ss musubi-tuner | `musubi_dataset.toml` | `--dataset_config` |
| diffusion-pipe | `diffusion_pipe_dataset.toml` | `dataset = '…'` in the run's config |
| ostris ai-toolkit | `ai_toolkit_datasets.yaml` | its `datasets:` list, in the job's config |
| SimpleTuner | `multidatabackend.json` | `--data_backend_config` |
| A Hugging Face image folder | `metadata.jsonl` | Hugging Face `datasets`, diffusers' scripts and others |

| Family | Covers | Size | Videos | Captions |
|---|---|---|---|---|
| Pictures, tag-trained models | SDXL, Illustrious, NoobAI, Anima, SD 1.5 | 1024 (set 512 for SD 1.5) | -- | booru tags |
| Pictures, models reading sentences | FLUX.1, FLUX.2, Krea, Chroma, Qwen-Image, Z-Image, HiDream | 1024 | -- | sentences (tags work) |
| Videos, Wan | Wan 2.1, 2.2 | 480 | 16 fps; 4k+1 frames: 17, 33, 49, 81 | sentences |
| Videos, LTX | LTX-Video, LTX-2 | 512 | 24 fps; 8k+1 frames: 25, 49, 97 | sentences |
| Videos, HunyuanVideo | HunyuanVideo | 512 | 24 fps; 4k+1 frames: 25, 45, 65 | sentences |
| Videos, another model | -- | 512 | set by hand | sentences |

## A model the table does not name

A model the table does not name takes the family it is like, by its text encoder and its
frame rule. Set its numbers by hand. A tool's own documentation says which models it
trains. Models whose
weights are not published cannot be trained on a computer at all. A frame count the family
does not allow is rounded down to one it does.

The tools read a video's frames differently:

- diffusion-pipe brings it to the family's frame rate;
- musubi-tuner takes its frames as they are, or from the `source_fps` you add to its file;
- ai-toolkit spreads its frames over the whole video.

So give videos the family's frame rate first, as the `video_advanced` extension's "Frame
rate at most" does, and cut long ones short. How hard a run works the graphics card
(precision, offloading, batch size) is the tool's own setting.

## Installing

See [the extensions' README](../README.md#installing-one).

## Languages

English, Japanese, Simplified Chinese and Russian, `HANDOFF.md` included. The
translations were made by a language model, as BooruLab's own were.

## Problems and questions

Report a problem, or ask a question, in the extensions'
[issue tracker](https://github.com/bi-toru-to/boorulab-extensions/issues). Say which
extension, what you did, what you expected, and what happened instead.

Checked against BooruLab 0.1.0 by bi-toru-to.
