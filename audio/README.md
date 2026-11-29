# Idiom audio

Adds a spoken phrase and example to each card in the "Idioms and Phrases" deck, using
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (voice `af_heart`, speed 1.0) on this Mac.
Both clips autoplay when you reveal the back of the card.

Same order as the images: `../idioms.json` (new cards first, then learned; suspended skipped).
Kokoro runs inside `gen_audio.py`: the model loads when the script starts and is freed when it exits.

## Setup (once)

```
cd audio
brew install uv ffmpeg
uv venv -p 3.12 .venv && VIRTUAL_ENV=.venv uv pip install kokoro soundfile pip
```

Kokoro needs Python ≤ 3.13; the model (~330 MB) downloads to `~/.cache/huggingface/` on first run.

## Steps

Each takes `-n N` to stop after N new notes, skips work already done, and can be stopped with Ctrl+C
and rerun to resume.

| Step | Script | Reads | Writes |
|---|---|---|---|
| 1 | `gen_audio.py` | `../idioms.json` | `clips/<note_id>_phrase.mp3`, `_example.mp3` (mono 48 kbps), `gallery.html` |
| 2 | `attach_audio.py` | `clips/` | Anki `Audio` field (`[sound:…]`), `data/attached.json` |

```
.venv/bin/python gen_audio.py      # ~1.3 s per note, ~80 min and ~155 MB for all
.venv/bin/python attach_audio.py   # Anki open; back up the collection first
```

- `gallery.html` lists every clip made so far, for a listening check.
- `attach_audio.py` adds the `Audio` field and puts `{{Audio}}` at the bottom of the card back itself.
- For long runs: `nohup .venv/bin/python gen_audio.py > audio.log 2>&1 &`.
