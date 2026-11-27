import glob
import sys
from PIL import Image, ImageChops

src, out = sys.argv[1], sys.argv[2]
W, H = 723, 416
STRENGTH = int(sys.argv[3]) if len(sys.argv) > 3 else 5
MODE = sys.argv[4] if len(sys.argv) > 4 else 'bayer'

B8 = [[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38],
      [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
      [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]
tile = Image.new('L', (8, 8))
tile.putdata([128 + int(round((B8[y][x] / 63.0 - 0.5) * STRENGTH * 2)) for y in range(8) for x in range(8)])
noise = Image.new('L', (W, H))
for y in range(0, H, 8):
    for x in range(0, W, 8):
        noise.paste(tile, (x, y))
noise_rgb = Image.merge('RGB', (noise, noise, noise))

files = sorted(glob.glob(f'{src}/f*.png'))
frames = [Image.open(f).convert('RGB').resize((W, H), Image.LANCZOS) for f in files]
dith = [ImageChops.add(f, noise_rgb, 1.0, -128) for f in frames]

import re
svg_path = sys.argv[5] if len(sys.argv) > 5 else None
flat = []
if svg_path:
    txt = open(svg_path).read()
    seen = []
    for m in re.findall(r'(?:fill|stroke|stop-color)="#([0-9A-Fa-f]{6})"', txt):
        if m.upper() not in seen:
            seen.append(m.upper())
    flat = [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in seen]
sample = (frames if MODE == 'fs' else dith)[::10]
SW = 90
rows = (len(sample) + 1) // 2
sheet = Image.new('RGB', (W * 2, H * rows + SW * ((len(flat) + 7) // 8)))
for i, f in enumerate(sample):
    sheet.paste(f, ((i % 2) * W, (i // 2) * H))
for i, c in enumerate(flat):
    sheet.paste(Image.new('RGB', (SW, SW), c), ((i % 8) * SW, H * rows + (i // 8) * SW))
pal = sheet.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)

if MODE == 'fs':
    out_frames = [f.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG) for f in frames]
else:
    out_frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in dith]
out_frames[0].save(out, save_all=True, append_images=out_frames[1:], duration=1000 / 30, loop=0,
                   optimize=False, disposal=1)
print('frames', len(out_frames))
