"""API tests. The Whisper model is stubbed out (monkeypatched) so
these run fast; the real transcription path is covered by demo.py.
"""

import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import text_video_editor.app as app_module  # noqa: E402
from text_video_editor.transcript import Transcript, Word  # noqa: E402


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(app_module, "DATA_DIR", tmp_path / "data")

    class FakeTranscriber:
        def __init__(self, model="tiny"):
            pass

        def transcribe(self, path, media_name=None):
            return Transcript(
                media_name=Path(path).name, duration=6.0, language="en",
                words=[
                    Word(0, "Hello", 0.0, 0.5),
                    Word(1, "um", 0.6, 0.9),
                    Word(2, "world", 1.0, 1.6),
                    Word(3, "this", 1.7, 2.1),
                    Word(4, "is", 2.2, 2.4),
                    Word(5, "a", 2.5, 2.6),
                    Word(6, "test", 2.7, 3.2),
                ],
            )

    monkeypatch.setattr(app_module, "Transcriber", FakeTranscriber)
    return TestClient(app_module.app)


def _upload(client):
    r = client.post(
        "/api/transcribe",
        files={"file": ("talk.wav", io.BytesIO(b"RIFFfake"), "audio/wav")},
        data={"model": "tiny"},
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_transcribe_returns_words(client):
    data = _upload(client)
    assert data["word_count"] == 7
    assert data["transcript"]["words"][0]["text"] == "Hello"


def test_delete_fillers(client):
    data = _upload(client)
    r = client.post(f"/api/jobs/{data['job_id']}/delete-fillers")
    assert r.status_code == 200
    assert r.json()["removed"] == 1
    words = r.json()["transcript"]["words"]
    assert words[1]["deleted"] is True


def test_edit_then_transcript_text(client):
    data = _upload(client)
    job = data["job_id"]
    r = client.post(f"/api/jobs/{job}/edit", json={"deleted_ids": [3, 4]})
    assert r.status_code == 200
    txt = client.get(f"/api/jobs/{job}/transcript.txt")
    assert txt.status_code == 200
    assert "this" not in txt.text and "Hello" in txt.text


def test_export_rejects_all_deleted(client):
    data = _upload(client)
    job = data["job_id"]
    client.post(f"/api/jobs/{job}/edit",
                json={"deleted_ids": [0, 1, 2, 3, 4, 5, 6]})
    r = client.post(f"/api/jobs/{job}/export", json={"format": "wav"})
    assert r.status_code == 400


def test_unknown_job_404(client):
    assert client.get("/api/jobs/nope123").status_code == 404
