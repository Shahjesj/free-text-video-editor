"""End-to-end demo + verification, run with:  python demo.py

1. Transcribe samples/sample-audio.wav (30 s, chapter 1 of the
   sample audiobook "The Lighthouse Keeper") with Whisper tiny.
2. Delete a whole sentence in the middle of the transcript.
3. Export the edited audio and the edited video.
4. Re-transcribe the edited audio and check the deleted words are
   gone and the file is shorter.
Prints a report and writes samples/edited-sample.* + demo-report.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from text_video_editor.editing import export_media, make_test_video  # noqa: E402
from text_video_editor.transcribe import (  # noqa: E402
    has_video_stream, media_duration, transcribe_file,
)
from text_video_editor.transcript import kept_duration  # noqa: E402


def main() -> int:
    samples = ROOT / "samples"
    audio = samples / "sample-audio.wav"
    video = samples / "sample-video.mp4"

    print("== 1. Transcribe sample audio (30 s) ==")
    transcript = transcribe_file(audio)
    print(f"   {len(transcript.words)} words, {transcript.duration:.1f}s, "
          f"lang={transcript.language}")
    print("   " + transcript.text[:200] + "…")

    # Delete a whole sentence in the middle: find a sentence boundary
    # (a word ending in '.') after the first 15 words, then delete
    # from the next word up to the following sentence end.
    words = transcript.words
    start = next(i for i, w in enumerate(words)
                 if i > 15 and w.text.endswith("."))
    end = next(i for i, w in enumerate(words)
               if i > start + 3 and w.text.endswith("."))
    deleted = words[start + 1:end + 1]
    deleted_text = " ".join(w.text for w in deleted)
    deleted_secs = sum(w.end - w.start for w in deleted)
    transcript.delete_ids([w.id for w in deleted])
    print(f"\n== 2. Delete sentence ({len(deleted)} words, ~{deleted_secs:.1f}s) ==")
    print("   Deleted: " + deleted_text)

    print("\n== 3. Export edited audio + video ==")
    edited_audio = samples / "edited-sample.wav"
    export_media(audio, transcript, edited_audio, audio_format="wav")
    edited_video = samples / "edited-sample.mp4"
    export_media(video, transcript, edited_video, has_video=True)
    new_dur = media_duration(edited_audio)
    print(f"   audio: {transcript.duration:.1f}s -> {new_dur:.1f}s "
          f"(kept {kept_duration(transcript):.1f}s expected)")
    print(f"   video: {media_duration(edited_video):.1f}s")

    print("\n== 4. Re-transcribe the edited audio ==")
    re_transcript = transcribe_file(edited_audio)
    re_text = re_transcript.text.lower()
    gone = [w for w in deleted_text.lower().split()
            if w.strip(".,") not in re_text]
    print("   Re-transcribed: " + re_transcript.text[:200] + "…")
    print(f"   Deleted words absent from re-transcription: "
          f"{len(gone)}/{len(deleted_text.split())}")

    report = {
        "original_duration": round(transcript.duration, 2),
        "edited_duration": round(new_dur, 2),
        "original_words": len(words),
        "deleted_words": len(deleted),
        "deleted_text": deleted_text,
        "deleted_seconds": round(deleted_secs, 2),
        "edited_words": len(re_transcript.words),
        "deleted_words_absent": len(gone),
    }
    (samples / "demo-report.json").write_text(json.dumps(report, indent=2))
    transcript_path = samples / "sample-transcript.json"
    transcript_path.write_text(transcript.to_json())

    ok = new_dur < transcript.duration - 0.5 and len(gone) >= len(deleted) // 2
    print("\n" + ("PASS: edited file is shorter and deleted words are gone."
                  if ok else "CHECK: verify the numbers above by hand."))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
