#!/usr/bin/env bash
# Rebuilds negative-animation.mp4 / .gif / .svg from the vector data of the three Figma keyframes.
#   usage:  cd negative-animation/source && ./run_all.sh [work_dir]     (default work_dir: ./work)
#   needs:  pip install -r requirements.txt
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"; W="${1:-$ROOT/work}"; PY="${PYTHON:-python3}"
mkdir -p "$W"
"$PY" -W ignore "$ROOT/scripts/build_droop.py" "$W" negative-animation          # vector in-betweens, timeline, shadow, MP4 + GIF
"$PY" -W ignore "$ROOT/scripts/build_svg.py" "$W/frames" "$ROOT/../negative-animation.svg" 60 800 90   # self-playing SVG
cp "$W/negative-animation.mp4" "$W/negative-animation.gif" "$ROOT/.."
echo "done -> $ROOT/../negative-animation.mp4 / .gif / .svg"
