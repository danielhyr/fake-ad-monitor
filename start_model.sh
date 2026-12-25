#!/bin/bash
# Installs imajev-4b in ~/models/imajev (first run only, about 10 GB) and serves it on this computer only. Apple silicon Macs.
set -e
DIR="${IMAJEV_HOME:-$HOME/models/imajev}"
mkdir -p "$(dirname "$DIR")"
PY=$(command -v python3.13 || command -v python3.12 || command -v python3.11 || true)
[ -n "$PY" ] || { echo "Needs Python 3.11 to 3.13. With Homebrew: brew install python@3.12"; exit 1; }
if [ ! -d "$DIR" ]; then
  git clone https://github.com/mohit67890/imajev "$DIR"
  git -C "$DIR" checkout -q 318e8dad55c12a1c6faddbec5f30489d2ee529ff
fi
cd "$DIR"
[ -d .venv ] || "$PY" -m venv .venv
. .venv/bin/activate
[ -f .model-ready ] || pip install -q -e ".[serve,mlx]"
[ -f .model-ready ] || { python scripts/download_model.py --model 4b && hf download mohit67890/imajev-4b --revision 27d4e54fc11efeea2ea4d10e910643440d2333b5 --include "mlx/*" --include "calibration*.json" --local-dir adapters/imajev-4b && touch .model-ready; }
echo "Serving on http://127.0.0.1:8765 . Leave this window open."
PYTHONPATH=src:scripts exec python scripts/playground/server.py --backend mlx --model-bundle artifacts/model-qwen4b.json \
  --adapter adapters/imajev-4b/mlx --rotations 4 --calibration adapters/imajev-4b/calibration-rot4.json --model-name imajev-4b --port 8765
