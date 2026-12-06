"""Local transcription with faster-whisper (no cloud, no API key).

Uses the ``tiny`` model by default (fast on CPU, ~75 MB, already
cached by the sibling Voice Studio project). ``base``/``small`` are
more accurate and still run on CPU. Word timestamps are turned on so
every word has a start/end time for text-based editing.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .transcript import Transcript, Word

DEFAULT_MODEL = "tiny"


def media_duration(path: str | Path) -> float:
    """Duration in seconds, via ffprobe. Returns 0.0 on failure."""
    try:
        out = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ],
            capture_output=True, text=True, timeout=30,
        )
        return float(out.stdout.strip())
    except (ValueError, subprocess.SubprocessError, OSError):
        return 0.0


def has_video_stream(path: str | Path) -> bool:
    """True if the file contains a video stream (i.e. it is a video)."""
    try:
        out = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=codec_type",
                "-of", "csv=p=0", str(path),
            ],
            capture_output=True, text=True, timeout=30,
        )
        return "video" in out.stdout
    except (subprocess.SubprocessError, OSError):
        return False


class Transcriber:
    """Thin wrapper around faster-whisper's WhisperModel."""

    def __init__(self, model: str = DEFAULT_MODEL, device: str = "cpu"):
        self.model_name = model
        self.device = device
        self._model = None

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self.model_name, device=self.device, compute_type="int8"
            )
        return self._model

    def transcribe(self, path: str | Path, media_name: str | None = None) -> Transcript:
        """Transcribe a file and return a word-timed Transcript.

        Audio is decoded with ffmpeg to a 16 kHz mono NumPy array
        first: faster-whisper 1.2.1 calls ``av.open`` with an argument
        newer PyAV removed, so letting it decode the file itself
        crashes. Decoding here also means video files work, since
        ffmpeg extracts their audio track.
        """
        import numpy as np

        path = Path(path)
        model = self._load()
        proc = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
             "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
            capture_output=True, timeout=600,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                "ffmpeg could not decode " + str(path) + ": "
                + proc.stderr.decode(errors="replace")[-300:]
            )
        audio = np.frombuffer(proc.stdout, dtype=np.float32)
        segments, info = model.transcribe(
            audio, word_timestamps=True, vad_filter=True
        )
        words: list[Word] = []
        wid = 0
        for segment in segments:
            for w in segment.words or []:
                words.append(
                    Word(id=wid, text=w.word.strip(), start=w.start, end=w.end)
                )
                wid += 1
        duration = media_duration(path)
        return Transcript(
            media_name=media_name or path.name,
            duration=duration,
            language=info.language or "en",
            words=words,
        )


def transcribe_file(path: str | Path, model: str = DEFAULT_MODEL) -> Transcript:
    """One-shot helper used by the CLI and the API."""
    return Transcriber(model=model).transcribe(path)
