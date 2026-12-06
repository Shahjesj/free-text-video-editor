"""CLI: transcribe, edit and export from the terminal.

Usage:
  python -m text_video_editor.cli transcribe talk.mp3
  python -m text_video_editor.cli remove-fillers talk.mp3 --out clean.wav
  python -m text_video_editor.cli delete-words talk.mp3 12 13 14 --out edited.wav
  python -m text_video_editor.cli demo   # full end-to-end check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .editing import export_media
from .transcribe import has_video_stream, transcribe_file
from .transcript import Transcript


def _save(transcript: Transcript, path: Path) -> None:
    path.write_text(transcript.to_json(), encoding="utf-8")


def cmd_transcribe(args) -> int:
    transcript = transcribe_file(args.media, model=args.model)
    out = args.out or Path(args.media).with_suffix(".transcript.json")
    _save(transcript, Path(out))
    print(f"Transcribed {len(transcript.words)} words "
          f"({transcript.duration:.1f}s, {transcript.language}) -> {out}")
    print(transcript.text)
    return 0


def cmd_remove_fillers(args) -> int:
    transcript = transcribe_file(args.media, model=args.model)
    n = transcript.delete_fillers()
    out = Path(args.out or "edited.wav")
    export_media(args.media, transcript, out,
                 has_video=has_video_stream(args.media),
                 audio_format="mp3" if out.suffix == ".mp3" else "wav")
    print(f"Removed {n} filler words -> {out}")
    return 0


def cmd_delete_words(args) -> int:
    transcript = transcribe_file(args.media, model=args.model)
    transcript.delete_ids(args.ids)
    out = Path(args.out or "edited.wav")
    export_media(args.media, transcript, out,
                 has_video=has_video_stream(args.media),
                 audio_format="mp3" if out.suffix == ".mp3" else "wav")
    print(f"Deleted {len(args.ids)} words: '{transcript.deleted_text}' -> {out}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="text-video-editor")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("transcribe", help="Transcribe audio/video to JSON")
    p.add_argument("media")
    p.add_argument("--model", default="tiny")
    p.add_argument("--out")
    p.set_defaults(func=cmd_transcribe)

    p = sub.add_parser("remove-fillers", help="Cut um/uh out of a file")
    p.add_argument("media")
    p.add_argument("--model", default="tiny")
    p.add_argument("--out", default="edited.wav")
    p.set_defaults(func=cmd_remove_fillers)

    p = sub.add_parser("delete-words", help="Cut words by id out of a file")
    p.add_argument("media")
    p.add_argument("ids", nargs="+", type=int)
    p.add_argument("--model", default="tiny")
    p.add_argument("--out", default="edited.wav")
    p.set_defaults(func=cmd_delete_words)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
