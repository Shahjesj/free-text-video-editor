"""Cutting: turn kept intervals into an edited audio/video file.

The transcript says *which* seconds survive; ffmpeg does the cutting.
For audio we trim each kept interval and concatenate the pieces
(re-encoding to WAV/MP3). For video we trim video+audio together and
concatenate, re-encoding the video with libx264 (fast preset) so the
cuts land exactly on the requested times — stream-copy would only cut
on keyframes and drift by seconds.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .transcript import Transcript, kept_intervals


class ExportError(RuntimeError):
    pass


def _run_ffmpeg(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", "-nostdin", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-5:]
        raise ExportError("ffmpeg failed: " + " | ".join(tail))


def _trim_filter(intervals: list[tuple[float, float]], has_video: bool) -> str:
    """Build a filter_complex that trims + concatenates intervals.

    ``[0:a]atrim=start=..:end=..`` per interval, then ``concat``.
    Video adds a matching ``trim``/``setpts`` chain per interval.
    """
    parts: list[str] = []
    for i, (start, end) in enumerate(intervals):
        parts.append(
            f"[0:a]atrim=start={start:.3f}:end={end:.3f},"
            f"asetpts=PTS-STARTPTS[a{i}]"
        )
        if has_video:
            parts.append(
                f"[0:v]trim=start={start:.3f}:end={end:.3f},"
                f"setpts=PTS-STARTPTS[v{i}]"
            )
    n = len(intervals)
    a_inputs = "".join(f"[a{i}]" for i in range(n))
    if has_video:
        # concat with v=1:a=1 wants interleaved [v0][a0][v1][a1]...
        interleaved = "".join(f"[v{i}][a{i}]" for i in range(n))
        parts.append(f"{interleaved}concat=n={n}:v=1:a=1[vout][aout]")
        return ";".join(parts), "[vout]", "[aout]"
    parts.append(f"{a_inputs}concat=n={n}:a=1:v=0[aout]")
    return ";".join(parts), None, "[aout]"


def export_media(
    source: str | Path,
    transcript: Transcript,
    output: str | Path,
    *,
    has_video: bool = False,
    audio_format: str = "wav",
) -> Path:
    """Export the edited media: only the not-deleted words survive.

    ``audio_format`` is ``wav`` or ``mp3`` for audio exports; video
    exports are always MP4 (libx264 + AAC).
    """
    source, output = Path(source), Path(output)
    intervals = kept_intervals(transcript)
    if not intervals:
        raise ExportError("Nothing left to export — every word is deleted.")
    output.parent.mkdir(parents=True, exist_ok=True)
    filt, vmap, amap = _trim_filter(intervals, has_video)
    if has_video:
        _run_ffmpeg([
            "-i", str(source),
            "-filter_complex", filt,
            "-map", vmap, "-map", amap,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            str(output),
        ])
    elif audio_format == "mp3":
        _run_ffmpeg([
            "-i", str(source),
            "-filter_complex", filt,
            "-map", amap,
            "-c:a", "libmp3lame", "-b:a", "192k",
            str(output),
        ])
    else:
        _run_ffmpeg([
            "-i", str(source),
            "-filter_complex", filt,
            "-map", amap,
            "-c:a", "pcm_s16le", "-ar", "16000",
            str(output),
        ])
    return output


def make_test_video(audio: str | Path, output: str | Path, duration: float) -> Path:
    """Build a simple test video (black frame + audio) from an audio file."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    _run_ffmpeg([
        "-f", "lavfi", "-i", f"color=c=0x111827:s=640x360:d={duration:.2f}",
        "-i", str(audio),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart",
        str(output),
    ])
    return output
