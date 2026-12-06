@echo off
REM Run the Free Text Video Editor web app (Windows).
cd /d %~dp0
if not exist .venv (
  python -m venv .venv
)
.venv\Scripts\pip install -q -r requirements.txt
if not exist data mkdir data
echo Open http://127.0.0.1:8000
.venv\Scripts\python -m text_video_editor.app
