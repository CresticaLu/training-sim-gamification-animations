# Trophy singing animation

`trophy-singing.gif` is a 4.00s looping animation (723x416, 30fps, 120 frames). The trophy turns toward the mic, tips the mic head down to its mouth, sings (two bursts of sound lines), then turns back to the front.

Files:

- `trophy-singing.gif` - white background.
- `trophy-singing.svg` - transparent, animated with SMIL, no font or external dependencies. The main product asset.
- `trophy-singing.webp` - transparent, animated.

The loop is seamless: the last frame matches the first. The stage is drawn under the trophy at the same position and scale as the stage frame in Figma.

## Timing (seconds from loop start)

### Master turn value `k(t)`
`k` goes from 0 (front-facing) to 1 (turned to the side and singing).

```
turn_in(t)  = EASE_OUT( clamp((t - 0.10) / 0.90) )   # 0.10s -> 1.00s
turn_out(t) = EASE_IN ( clamp((t - 2.56) / 1.34) )   # 2.56s -> 3.90s
k(t) = turn_in(t) * (1 - turn_out(t))
```

Easing curves are cubic-beziers (x1, y1, x2, y2). Both start and end at zero speed:

- EASE_OUT: `(0.32, 0.0, 0.18, 1.0)`
- EASE_IN: `(0.42, 0.0, 0.30, 1.0)`

### What `k` drives
- **Pose:** every part blends from the front key frame (frame 1) to the singing key frames (3 and 4). Frames 2 and 5 are not used.
- **Singing:** from 1.00s to 2.56s the pose moves between key frame 3 and key frame 4 three times, 0.52s per move, with a cosine ease so each end is a standstill.
- **Right arm and mic:** follow the same turn.
- **Torso, face, legs:** follow the same turn.

### Mouth (separate timeline)
- The mouth *position* follows `k` like the rest of the face.
- The mouth *shape* changes from the smile to the open talking mouth later: 0.40s -> 1.15s, same EASE_OUT curve. It closes again with `turn_out`.
- The smile is a filled shape built from the stroked smile so it can morph into the open mouth.

### Mic
- **Head tilt:** the mic head rotates -28 degrees around the top of the stand so it points at the mouth. It follows `turn_in`, holds, then tilts back up. The tilt back leads the face slightly: it is an even mix of `turn_out` and a smootherstep from 2.0s to 3.90s.
- **Whole-mic lean:** the whole mic, pole included, leans 3.5 degrees to the left around its base, with the same timing as the head tilt.
- **Hand:** the right hand end of the arm rotates with the head tilt (weighted by x position, 245 -> 290 px in frame units) so it keeps gripping the mic.

### Left arm (the handle)
- **Pose:** follows the face closely. Own window 0.10 -> 1.08s, curve `(0.34, 0, 0.18, 1)`, then `turn_out` for the way back.
- **Swing out:** an extra offset of 6.5px (frame units) to the left that rises to a peak and falls back to 0. On the way in it runs on its own slower window 0.00 -> 1.45s, curve `(0.30, 0, 0.25, 1)`. On the way out it follows `turn_out`.
- **Peak** is at progress 0.5 of that curve.
- **Layering:** there are two copies of the arm. The back copy is always behind the torso. The front copy is drawn over the torso and is switched on and off with a hard cut at the peak of each swing.

| Time | Left arm |
|---|---|
| 0 - ~0.48s | behind the torso, swings out to the left |
| ~0.48s | peak offset, switches to in front |
| ~0.48 - 1.45s | in front, offset eases back to 0 |
| 1.45s - ~3.09s | in front of the torso, at rest |
| ~3.09s | peak offset, switches to behind |
| ~3.09s - 3.90s | behind the torso, offset eases back to 0 |

The arm starts and ends behind the torso, so the loop closes.

### Sound lines
- Three dashes (design from Figma, `#4E74AA`, stroke 9.95 in frame units) fan out from just above the head.
- Two bursts, starting at 0.90s and 2.05s, one per 3 -> 4 singing move.
- Each dash lives 0.85s: pops in with a small overshoot, drifts 14px outward along its own direction, then fades out with a smootherstep. Dashes in a burst start 0.05s apart.

## Rebuilding

The generator is in `source/`. It needs Python 3 with `source/requirements.txt`, and Node with `playwright-core` and its Chromium to render the frames.

```bash
cd trophy-singing/source
python3 -m venv venv && venv/bin/pip install -r requirements.txt
npm install playwright-core && npx playwright-core install chromium
PATH="$PWD/venv/bin:$PATH" scripts/build.sh /tmp/singing-out
```

- `assets/figma-frames/` holds the six key frames exported from Figma as SVG (training simulator file `B5tJUlNnKbbjVfxH44nqNl`, nodes `15715:8718`, `15715:8722`, `15715:8763`, `15715:8825`, `15715:8859`, `15715:8889`). `assets/figma-frames-new-mouth/` has key frames 3 and 4 with the new open mouth, which is the only part read from them.
- `scripts/build_svg.py` matches the parts across frames and builds the animated SVG: the `k(t)` turn, arm layering, mic tilt, mouth morph, sound lines and stage. Every timing above is a constant in that file and can be overridden with an environment variable.
- `scripts/capture.cjs` renders the SVG frame by frame at 30fps. `scripts/make_gif.py` and `scripts/make_webp.py` write the GIF and WebP. `scripts/build.sh` runs all of it.
- Running these produces the committed SVG, GIF and WebP exactly.
- The stage frame (position and scale reference) is Figma node `15741:3724`, and the sound lines are node `15741:3754`.
- `build_svg.py` was grown step by step while iterating, so it still has some code paths that are no longer used (the old whole-handle pull, the older uniform-keyframe timing). The active path is the `k(t)` model, on by default. Frames are matched by layer name, so keep the names if you re-export from Figma.

## Notes
- The 6.5px arm offset, the mic lean, the head tilt angle, the hand rotation and the sound-line motion are additions, not taken from the source key frames.
- Key frames 1, 3 and 4 are used exactly. Frame 6 matches frame 1.
- The Figma drop shadow is exported with a hard cut-out under each shape, which leaves a thin light line around the character. The cut-out is removed so the shadow sits against the edge.
- The stage glow is centred and shrunk slightly so it fades to nothing on both sides.
- GIF: one shared 256-colour palette for the whole file, built from the flat Figma colours plus sampled frames, with a fixed ordered dither. This keeps the face colours matching Figma and stops colour shimmer on gradients between frames.
- GIF frame delays are merged by the encoder where frames are identical (4.00s total).
