"""Tests for the ffmpeg export path, on synthetic media generated
with ffmpeg itself (a sine tone + a black test video). No Whisper
model needed — transcripts are built by hand.
"""

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from text_video_editor.editing import (  # noqa: E402
    ExportError, export_media, make_test_video,
)
from text_video_editor.transcribe import has_video_stream, media_duration  # noqa: E402
from text_video_editor.transcript import Transcript, Word  # noqa: E402


@pytest.fixture(scope="module")
def tone_wav(tmp_path_factory):
    out = tmp_path_factory.mktemp("media") / "tone.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-nostdin", "-f", "lavfi",
         "-i", "sine=frequency=440:duration=10",
         "-c:a", "pcm_s16le", "-ar", "16000", str(out)],
        capture_output=True, check=True,
    )
    return out


@pytest.fixture(scope="module")
def test_video(tmp_path_factory, tone_wav):
    out = tmp_path_factory.mktemp("media") / "test.mp4"
    make_test_video(tone_wav, out, duration=10.0)
    return out


def _words_for(duration=10.0, n=10):
    step = duration / n
    return [Word(id=i, text=f"w{i}", start=i * step, end=(i + 1) * step - 0.1)
            for i in range(n)]


def test_media_duration(tone_wav):
    assert abs(media_duration(tone_wav) - 10.0) < 0.2


def test_has_video_stream(test_video, tone_wav):
    assert has_video_stream(test_video) is True
    assert has_video_stream(tone_wav) is False


def test_export_audio_is_shorter_after_deletion(tone_wav, tmp_path):
    t = Transcript("tone.wav", 10.0, words=_words_for())
    t.delete_range(3, 5)  # cut ~3 of 10 seconds
    out = tmp_path / "edited.wav"
    export_media(tone_wav, t, out, audio_format="wav")
    assert out.exists() and out.stat().st_size > 0
    assert abs(media_duration(out) - 7.0) < 0.6


def test_export_mp3(tone_wav, tmp_path):
    t = Transcript("tone.wav", 10.0, words=_words_for())
    t.delete_ids([0])
    out = tmp_path / "edited.mp3"
    export_media(tone_wav, t, out, audio_format="mp3")
    assert out.exists() and out.stat().st_size > 0
    assert media_duration(out) > 8.0


def test_export_video_is_shorter(test_video, tmp_path):
    t = Transcript("test.mp4", 10.0, words=_words_for())
    t.delete_range(0, 4)  # cut the first half
    out = tmp_path / "edited.mp4"
    export_media(test_video, t, out, has_video=True)
    assert out.exists() and out.stat().st_size > 0
    assert abs(media_duration(out) - 5.0) < 0.8
    assert has_video_stream(out) is True


def test_export_nothing_deleted_raises(tone_wav, tmp_path):
    t = Transcript("tone.wav", 10.0, words=_words_for())
    t.delete_ids(range(10))
    with pytest.raises(ExportError):
        export_media(tone_wav, t, tmp_path / "edited.wav")


def test_make_test_video_duration(test_video):
    assert abs(media_duration(test_video) - 10.0) < 0.3
