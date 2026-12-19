#!/usr/bin/env bash
# Cài môi trường cho skill video-giai-toan-ai (chạy 1 lần). Cần: python3 ≥ 3.10, ffmpeg.
set -e
V="${VGT_VENV:-$HOME/.cache/video-giai-toan-ai/venv}"
command -v ffmpeg >/dev/null || { echo "Thiếu ffmpeg (mac: brew install ffmpeg | win: winget install ffmpeg)"; exit 1; }
if command -v uv >/dev/null; then uv venv -q "$V" --python 3.12 2>/dev/null || uv venv -q "$V"; PIP="uv pip install -q --python $V/bin/python";
else python3 -m venv "$V"; PIP="$V/bin/pip install -q"; fi
$PIP "playwright==1.60.0" edge-tts pycapcut numpy requests
"$V/bin/python" -m playwright install chromium-headless-shell >/dev/null
echo "Xong. Python của skill: $V/bin/python"
