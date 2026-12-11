#!/usr/bin/env bash
# Start the dashboard locally, headless on 127.0.0.1:8501 (log -> logs/streamlit.log).
# Data dir resolution (config.py): $MA_VISION_DATA_DIR -> bundled ./data -> /workspace/ma-vision.
cd "$(dirname "$0")"
PY="${PYTHON:-venv/bin/python}"
[[ -x "$PY" ]] || PY=python3
mkdir -p logs
exec "$PY" -m streamlit run app.py --server.port "${PORT:-8501}" --server.address 127.0.0.1 --server.headless true >> logs/streamlit.log 2>&1
