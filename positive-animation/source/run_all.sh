#!/usr/bin/env bash
# Rebuilds positive-animation.mp4 / .gif / .svg from the exported Figma frames.
#   usage:  cd positive-animation/source && ./run_all.sh [work_dir]     (default work_dir: ./work)
#   needs:  pip install -r requirements.txt
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
W="${1:-$ROOT/work}"
PY="${PYTHON:-python3}"
mkdir -p "$W/fig" "$W/fig4/f"
cp "$ROOT/assets/figma-frames/k1.png" "$W/fig/k1.png"
for f in "$ROOT"/assets/figma-frames/*.png; do [ "$(basename "$f")" = k1.png ] || cp "$f" "$W/fig4/f/"; done
cp "$ROOT/scripts/armlib.py" "$W/armlib.py"
"$PY" -W ignore "$ROOT/scripts/armsmooth7.py"   "$W" 2.4   # 1) rest legs everywhere + smooth arm shading   (fig4  -> fig13)
"$PY" -W ignore "$ROOT/scripts/palefade2.py"    "$W"       # 2) fade the pale outer arm edge evenly         (fig13 -> fig16)
"$PY" -W ignore "$ROOT/scripts/alignframes3.py" "$W"       # 3) align every cup to the rest frame           (fig16 -> fig16a)
"$PY" -W ignore "$ROOT/scripts/fixstatic3.py"   "$W"       # 4) torso/legs/face background identical        (fig16a -> fig17)
"$PY" -W ignore "$ROOT/scripts/assemble33.py"   "$W"       # 5) timeline, arm pumps, shadow, MP4 + GIF      (-> out35/ frames)
"$PY" -W ignore "$ROOT/scripts/build_svg.py" "$W/out35" "$ROOT/../positive-animation.svg" 60 800 90   # 6) self-playing SVG
cp "$W/trophy_guy_loop_v34.mp4" "$ROOT/../positive-animation.mp4"
cp "$W/trophy_guy_loop_v34.gif" "$ROOT/../positive-animation.gif"
echo "done -> $ROOT/../positive-animation.mp4 / .gif / .svg"
