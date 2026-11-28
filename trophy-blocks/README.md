# Trophy blocks animation

`trophy-blocks.gif` is a 4.00s looping animation (723x416, 30fps, 120 frames). The trophy turns to the side, picks up block C, throws it, C spins once and lands back on the stack, and the trophy turns back to the front.

Files:

- `trophy-blocks.gif` - white background.
- `trophy-blocks.svg` - transparent, animated with SMIL (4s, loops forever), no fonts, images or external dependencies. Use this one in the product.

The loop is seamless: the last frame matches the first exactly.

## Timing (seconds from loop start)

### Master turn value `k(t)`
`k` goes from 0 (front-facing) to 1 (turned to the side).

```
turn_in(t)  = EASE_OUT( clamp((t - 0.10) / 0.70) )   # 0.10s -> 0.80s
turn_out(t) = EASE_IN ( clamp((t - 2.75) / 1.05) )   # 2.75s -> 3.80s
k(t) = turn_in(t) * (1 - turn_out(t))
```

Easing curves are cubic-beziers (x1, y1, x2, y2):

- EASE_OUT: `(0.30, 0.35, 0.20, 1.0)`
- EASE_IN: `(0.45, 0.0, 0.20, 1.0)`

### What `k` drives
- **Face:** blends from the front face (k=0) to the side face (k=1).
- **Front-face tweaks**, scaled by `(1 - k)`: right eyebrow 2.5px right, mouth 20% wider, right eye 1.5px left.
- **Left arm offset:** both arm copies move `-6 * sin(pi * k)` px. That is out to the left, then back.
- **Left arm layering:** there are two copies of the arm. The back copy is always behind the torso. The front copy is drawn over the torso with opacity `smoothstep((k - 0.42) / 0.16)`.

| Time | Left arm |
|---|---|
| 0 - 0.25s | behind the torso |
| 0.25 - 0.30s | moves out and switches to in front (peak offset about 0.28s) |
| 0.30s - 3.11s | in front of the torso, offset back to 0 by about 0.57s |
| 3.11 - 3.17s | moves out and switches to behind (peak offset about 3.14s) |
| 3.17s - end | behind the torso, offset back to 0 |

The arm starts and ends behind the torso, so the loop closes. Treat `k = 0` as "behind", not as "no logic".

### Eyebrows (separate timeline)
- Rest: 3px lowered. Raised: 2px above the drawn position.
- Raise 1.52 - 1.66s, tied to the arm swing.
- Hold until 1.95s.
- Ease back down 1.95 - 2.35s (smoothstep).

### Body timeline
- Lift 0.30 - 1.30s.
- Wind-up about 1.52s, swing peak about 1.66s.
- Block released 1.62s, flies 0.95s, lands about 2.57s.
- Arm back at rest by about 2.65s.
- After the landing, blocks A and B get a short jolt and a small sway (fades out by the loop end).

### Face and arm follow the body
- The face moves and tilts with the torso (about -4.3 degrees when lifted, more on the swing), rotating around the torso centre.
- The legs lean 0.6px per degree of torso tilt. The feet stay planted.
- The torso, both arms, the face and the held block shift sideways together so the torso bottom sits on the leg tops.

## Rebuilding the GIF

The generator is in `source/`. It needs Python 3 with `source/requirements.txt`, and it reads the singing animation's `trophy-singing/trophy-singing.svg` for the stage, so keep the folders side by side.

```bash
cd trophy-blocks/source
python3 -m venv venv && venv/bin/pip install -r requirements.txt
venv/bin/python scripts/make27.py /tmp/raw.gif        # renders 120 frames into frames27/
venv/bin/python scripts/encode.py frames27 ../trophy-blocks.gif 10
venv/bin/python scripts/export_svg.py ../trophy-blocks.svg
```

- `assets/` holds the exported Figma key frames (body, face and block SVGs, outlined letters).
- `scripts/anim.py` and `scripts/smooth.py` build and interpolate the scenes. `scripts/make27.py` has the timeline and constants.
- `scripts/encode.py` writes the final GIF: one shared palette, ordered dithering, frame differencing.
- `scripts/export_svg.py` samples the same 120 frames and writes each changing value (paths, transforms, gradients, filter regions) as one SMIL animation with 121 evenly spaced values over 4s.
- Running these produces the committed GIF exactly.

## Notes
- The 6px arm offset, the 0.42 - 0.58 switch window, brow offsets, leg lean and front-face tweaks are additions, not taken from the source key frames.
- The block spin is a flat in-plane spin, not a 3D tumble.
- GIF frame delays are 3, 3, 4 centiseconds repeating (4.00s total).
