"""Builds positive-animation.svg: the final animation frames packaged as a self-playing SVG.

usage:  python build_svg.py <frames_dir> <out.svg> [fps] [size_px] [webp_quality]

* Every distinct frame of the animation is stored once (lossy WebP, base64) as an <image>.
* SMIL <animate> elements switch each image's visibility on and off, so the SVG plays the exact
  same timeline as the MP4 / GIF (no JavaScript, works in browsers and as <img src="...svg">).
* The loop is seamless: the last frame equals the first.

Note: this is an SVG container around the rendered frames, not editable vector artwork.
"""
import base64
import hashlib
import io
import sys

from PIL import Image

src, out = sys.argv[1], sys.argv[2]
FPS = float(sys.argv[3]) if len(sys.argv) > 3 else 60.0
PX = int(sys.argv[4]) if len(sys.argv) > 4 else 800
Q = int(sys.argv[5]) if len(sys.argv) > 5 else 90

import os
files = sorted(f for f in os.listdir(src) if f.endswith('.png'))
frames = [Image.open(os.path.join(src, f)).convert('RGB') for f in files]
N = len(frames)

# distinct images, in order of first appearance
uniq, index = [], []
seen = {}
for im in frames:
    h = hashlib.md5(im.tobytes()).hexdigest()
    if h not in seen:
        seen[h] = len(uniq)
        uniq.append(im)
    index.append(seen[h])

dur = N / FPS
W = H = frames[0].size[0]


def fmt(t):
    return ('%.6f' % t).rstrip('0').rstrip('.') or '0'


parts = []
parts.append(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{PX // 2}" height="{PX // 2}" '
    f'viewBox="0 0 {PX} {PX}" role="img" aria-label="Trophy mascot smiling, raising its arms and pumping them twice">'
)
parts.append(f'<rect width="{PX}" height="{PX}" fill="#fff"/>')
for u, im in enumerate(uniq):
    pic = im if PX == W else im.resize((PX, PX), Image.LANCZOS)
    b = io.BytesIO()
    pic.save(b, format='WEBP', quality=Q, method=6)
    data = base64.b64encode(b.getvalue()).decode('ascii')
    # intervals (in frames) where this image is on screen
    runs, start = [], None
    for i, k in enumerate(index + [-1]):
        if k == u and start is None:
            start = i
        elif k != u and start is not None:
            runs.append((start, i))
            start = None
    times, values = [], []
    if runs[0][0] != 0:
        times.append(0.0)
        values.append('hidden')
    for a, bnd in runs:
        times.append(a / N)
        values.append('visible')
        if bnd < N:
            times.append(bnd / N)
            values.append('hidden')
    first_state = values[0]
    parts.append(
        f'<image width="{PX}" height="{PX}" visibility="{first_state}" href="data:image/webp;base64,{data}">'
        f'<animate attributeName="visibility" calcMode="discrete" dur="{fmt(dur)}s" repeatCount="indefinite" '
        f'keyTimes="{";".join(fmt(t) for t in times)}" values="{";".join(values)}"/></image>'
    )
parts.append('</svg>')

with open(out, 'w') as f:
    f.write('\n'.join(parts))
print(f'{out}: {N} frames, {len(uniq)} distinct images, {dur:.3f}s loop, {os.path.getsize(out)/1048576:.2f} MB')
