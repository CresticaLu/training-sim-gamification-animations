import glob
import sys

from PIL import Image

src, out = sys.argv[1], sys.argv[2]
frames = [Image.open(f).convert('RGBA').resize((723, 416), Image.LANCZOS) for f in sorted(glob.glob(f'{src}/f*.png'))]
frames[0].save(out, save_all=True, append_images=frames[1:], duration=1000 / 30, loop=0, quality=90, method=4)
