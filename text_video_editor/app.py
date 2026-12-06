"""FastAPI web app: upload -> transcribe -> edit text -> export.

State is kept in a tiny on-disk job store (``data/``): each upload
gets an id, its media file and its transcript JSON. The browser UI
talks to this API; the CLI uses the same core modules directly.
"""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .editing import ExportError, export_media
from .transcribe import Transcriber, has_video_stream, media_duration
from .transcript import Transcript

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Free Text Video Editor", version="1.0.0")
_transcriber: Transcriber | None = None


def get_transcriber() -> Transcriber:
    global _transcriber
    if _transcriber is None:
        _transcriber = Transcriber()
    return _transcriber


def _job_dir(job_id: str) -> Path:
    d = DATA_DIR / job_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load_transcript(job_id: str) -> Transcript:
    path = _job_dir(job_id) / "transcript.json"
    if not path.exists():
        raise HTTPException(404, "Job not found — transcribe a file first.")
    return Transcript.from_json(path.read_text(encoding="utf-8"))


def _save_transcript(job_id: str, transcript: Transcript) -> None:
    (_job_dir(job_id) / "transcript.json").write_text(
        transcript.to_json(), encoding="utf-8"
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "free-text-video-editor"}


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.post("/api/transcribe")
async def transcribe_endpoint(
    file: UploadFile = File(...), model: str = Form("tiny")
):
    job_id = uuid.uuid4().hex[:12]
    job = _job_dir(job_id)
    media_path = job / file.filename
    with media_path.open("wb") as fh:
        shutil.copyfileobj(file.file, fh)
    try:
        transcript = Transcriber(model=model).transcribe(media_path)
    except Exception as exc:  # model download failure, corrupt file, ...
        shutil.rmtree(job, ignore_errors=True)
        raise HTTPException(400, f"Transcription failed: {exc}") from exc
    _save_transcript(job_id, transcript)
    return {
        "job_id": job_id,
        "media_name": transcript.media_name,
        "duration": round(transcript.duration, 2),
        "language": transcript.language,
        "is_video": has_video_stream(media_path),
        "word_count": len(transcript.words),
        "transcript": transcript.to_dict(),
    }


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    transcript = _load_transcript(job_id)
    media = next(_job_dir(job_id).glob("*.*"), None)
    return {
        "job_id": job_id,
        "media_name": transcript.media_name,
        "duration": transcript.duration,
        "is_video": has_video_stream(media) if media else False,
        "transcript": transcript.to_dict(),
    }


@app.post("/api/jobs/{job_id}/delete-fillers")
def delete_fillers(job_id: str):
    transcript = _load_transcript(job_id)
    removed = transcript.delete_fillers()
    _save_transcript(job_id, transcript)
    return {"removed": removed, "transcript": transcript.to_dict()}


@app.post("/api/jobs/{job_id}/edit")
def edit_transcript(job_id: str, payload: dict):
    """Apply word deletions: {"deleted_ids": [3, 4, 5]}."""
    transcript = _load_transcript(job_id)
    ids = [int(i) for i in payload.get("deleted_ids", [])]
    transcript.delete_ids(ids)
    _save_transcript(job_id, transcript)
    return {"deleted": len(ids), "transcript": transcript.to_dict()}


@app.post("/api/jobs/{job_id}/export")
def export_job(job_id: str, payload: dict):
    """Export the edited media. {"format": "wav"|"mp3"|"mp4"}"""
    transcript = _load_transcript(job_id)
    job = _job_dir(job_id)
    media = next((p for p in job.iterdir() if p.suffix.lower() != ".json"), None)
    if media is None:
        raise HTTPException(404, "Media file not found for this job.")
    fmt = str(payload.get("format", "wav")).lower()
    is_video = has_video_stream(media)
    if fmt == "mp4" or is_video:
        out = job / "edited.mp4"
        try:
            export_media(media, transcript, out, has_video=True)
        except ExportError as exc:
            raise HTTPException(400, str(exc)) from exc
        media_type = "video/mp4"
    elif fmt == "mp3":
        out = job / "edited.mp3"
        try:
            export_media(media, transcript, out, audio_format="mp3")
        except ExportError as exc:
            raise HTTPException(400, str(exc)) from exc
        media_type = "audio/mpeg"
    else:
        out = job / "edited.wav"
        try:
            export_media(media, transcript, out, audio_format="wav")
        except ExportError as exc:
            raise HTTPException(400, str(exc)) from exc
        media_type = "audio/wav"
    return FileResponse(out, media_type=media_type, filename=out.name)


@app.get("/api/jobs/{job_id}/transcript.txt")
def export_transcript_text(job_id: str):
    transcript = _load_transcript(job_id)
    out = _job_dir(job_id) / "edited-transcript.txt"
    out.write_text(transcript.text, encoding="utf-8")
    return FileResponse(out, media_type="text/plain", filename=out.name)


def main() -> None:
    import uvicorn

    DATA_DIR.mkdir(exist_ok=True)
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
