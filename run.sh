#!/bin/bash
# Run the Free Text Video Editor web app.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
mkdir -p data
echo "Open http://127.0.0.1:8000"
.venv/bin/python -m text_video_editor.app
