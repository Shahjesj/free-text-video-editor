# Free Text Video Editor — a free Descript alternative

Edit audio and video **by editing the text**. Upload a file, it transcribes
locally with Whisper, you click words to delete them, and the matching
audio/video is cut out. Export the edited file. Free forever, no account,
no subscription, nothing leaves your computer.

> Not affiliated with Descript. Original code, original UI. Inspired by
> Descript's text-based editing idea; nothing was copied from it.

![Free Text Video Editor](docs/screenshot.png)

## What it does

| Feature | How |
|---|---|
| Transcribe audio/video | faster-whisper, local (tiny/base/small model) |
| Word-level timings | every word has start/end times |
| Edit by deleting text | click words in the transcript — they turn red and are cut |
| Filler-word removal | one click removes um / uh / hmm / er |
| Export edited audio | WAV or MP3 |
| Export edited video | MP4 (libx264 + AAC, cuts land exactly) |
| Export edited transcript | plain text of what survives |
| CLI | transcribe, remove-fillers, delete-words |

Like Descript, **only the deleted words are cut** — natural pauses,
leading/trailing silence and the gaps between words are all kept, so the
edit does not sound rushed.

## Install & run

```bash
./run.sh            # macOS/Linux — opens http://127.0.0.1:8000
run.bat             # Windows
```

Requires Python 3.10+ and ffmpeg on your PATH. First run downloads the
Whisper `tiny` model (~75 MB, cached by Hugging Face) and then works
fully offline.

CLI:

```bash
.venv/bin/python -m text_video_editor.cli transcribe talk.mp3
.venv/bin/python -m text_video_editor.cli remove-fillers talk.mp3 --out clean.wav
.venv/bin/python -m text_video_editor.cli delete-words talk.mp3 12 13 14 --out edited.wav
.venv/bin/python demo.py   # full end-to-end verification
```

## Verified end-to-end (demo.py)

Sample: 30 s of chapter 1 of *The Lighthouse Keeper* (Kokoro narration).

- Transcribed: **93 words in 30.0 s**
- Deleted one sentence in the text: *"The lamp hummed when the wind
  came from the north."* (10 words, ~2.5 s)
- Edited audio: **30.0 s → 27.5 s**; edited video: **27.4 s**
- Re-transcribed the edited audio: **83 words**, the deleted sentence is
  gone (the 4 "missing" words in the check are common words — *the*,
  *when*, *from* — that also appear elsewhere in the text)

Tests: **23 passed** (`pytest tests/`) — transcript logic, ffmpeg
export on synthetic media (audio shorter after deletion, video shorter,
MP3 export, delete-everything rejected), and API endpoints.

## Honest limitations

- Transcription quality is the Whisper `tiny` model — good on clear
  speech, weaker on heavy accents, overlapping speakers or noisy audio.
  Use `base`/`small` in the UI for better accuracy (slower on CPU).
- Word timings are approximate (±0.1 s); a cut can clip a syllable edge
  on fast speech. The 0.05 s pad around cuts keeps this rare.
- Speaker labels are not supported — one transcript for the whole file.
- No cloud, no collaboration, no auto-captions burn-in (yet).
- Descript's AI features (Overdub voice cloning, Studio Sound, filler
  *replacement*) are not included — this is the text-editing core, free.
- Whisper sometimes mishears words (in the demo it heard "gulls" as
  "goals"); deleting a misheard word still cuts the right audio, because
  the timings come from the same model run.
- faster-whisper 1.2.1 + newer PyAV are incompatible, so audio is decoded
  with ffmpeg to a NumPy array before transcription (documented in the
  code) — video files work because ffmpeg extracts their audio track.

## Tech

Python 3.12 · FastAPI · faster-whisper · ffmpeg · HTML/CSS/JS (no build step)
