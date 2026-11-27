#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="${1:-out}"
mkdir -p "$OUT/frames-white" "$OUT/frames-transparent"

PULL=0 python3 scripts/build_svg.py assets/figma-frames "$OUT/trophy-singing.svg" 120
node scripts/capture.cjs "$OUT/trophy-singing.svg" "$OUT/frames-white" 30 white
node scripts/capture.cjs "$OUT/trophy-singing.svg" "$OUT/frames-transparent" 30 transparent
python3 scripts/make_gif.py "$OUT/frames-white" "$OUT/trophy-singing.gif" 2 bayer "$OUT/trophy-singing.svg"
python3 scripts/make_webp.py "$OUT/frames-transparent" "$OUT/trophy-singing.webp"
