# Positive animation

`positive-animation.mp4` is a 1.97s looping animation (800x800, 60fps, 118 frames). The trophy smiles and raises its arms, then keeps going straight into a first celebratory pump (the arms reach even higher, then settle back to raised), pumps a second time, and lowers its arms back to the rest pose while its face relaxes a little later than the arms. There is no jump.

Files:

- `positive-animation.mp4` - master copy, white background, 60fps.
- `positive-animation.gif` - 400x400, 30fps, white background. One shared palette with a light fixed ordered dither, so the gradients do not shimmer.
- `positive-animation.svg` - the same animation as a self-playing SVG (800x800 viewBox, shown at 400x400). See the note below.

The loop is seamless: the last frame matches the first exactly.

## Timing (seconds from loop start, 60fps)

| Time | What happens |
|---|---|
| 0 - 0.13s | Rest. |
| 0.13 - 0.63s | Arms raise and the smile arrives with them. The raise flows straight into the first pump with no stop at the raised pose: the arms keep rising and reach about 50px higher than the raised pose. |
| 0.63 - 0.65s | Top of the first pump. |
| 0.65 - 0.88s | Arms drop back to just short of the raised pose (14 frames, smooth ease in and out). |
| 0.88 - 1.02s | Second pump: the arms turn around without stopping and snap back up (8 frames, smooth and fast). The two pumps are 25 frames (0.42s) apart, top to top. |
| 1.02 - 1.03s | Top of the second pump. |
| 1.03 - 1.80s | Lowering, one continuous motion with no hold: from the top of the pump, down through the raised pose and on to rest. It starts gently, speeds up and lands softly. |
| about 1.45 - 1.80s | The face keeps its smile while the arms start down and only then relaxes, so the face does not move at the same time as the arms. |
| 1.80s - end | Short rest, then the loop restarts. |

Each pump is a smooth fast way up (8 frames) and a slower way down (14 frames), both with a smootherstep curve (no sudden change in speed or acceleration), and the turnaround at the bottom flows without a stop. The body gets a very slight stretch at the top of a pump (about 1%) and the feet stay planted.

## What the pipeline fixes

The Figma frames are exported at 2x and then cleaned up so nothing flickers:

- Every frame gets the rest frame's legs, so the leg gradient is identical everywhere.
- The arm shading glides from the rest look to the raised look instead of jumping between the first poses, and the pale outer edge of the arms fades out evenly, bottoms out and comes back as the hand pales.
- The exported poses drift (cup about 1% bigger and up to 4px higher in the later poses), so every frame is aligned to the rest cup.
- Torso, legs, feet and the face background are copied pixel for pixel from the rest frame into every frame. Only the arms and the facial features differ from frame to frame, so the dither pattern of the gradients never changes between poses.
- The ground shadow is drawn underneath the character and is masked out wherever the character is.

## Rebuilding

The pipeline is in `source/`. It needs Python 3 with `source/requirements.txt`.

```bash
cd positive-animation/source
python3 -m venv venv && venv/bin/pip install -r requirements.txt
PYTHON=venv/bin/python ./run_all.sh           # writes ../positive-animation.mp4, .gif and .svg
```

| # | script | what it does |
|---|---|---|
| 1 | `scripts/armsmooth7.py` | copies the rest legs into every frame and smooths the arm shading through the first poses |
| 2 | `scripts/palefade2.py` | fades the pale outer arm edge evenly |
| 3 | `scripts/alignframes3.py` | aligns the cup of every frame to the rest frame |
| 4 | `scripts/fixstatic3.py` | locks torso, legs, feet and face background identical in every frame |
| 5 | `scripts/assemble33.py` | the timeline: raise into the first pump, second pump, continuous lowering with a delayed face change, shadow, MP4 and GIF |
| 6 | `scripts/build_svg.py` | packages the rendered frames into the self-playing SVG |

`scripts/armlib.py` is the shared helper (arm masks and arm-relative coordinates).

- `assets/figma-frames/` holds the poses exported from Figma at 2x (800x800 PNG): `k1` rest, `12a-12e` rest to mid, `23a-23e` mid to arms up (`w9` is the arms-up pose the pumps start from). The other `w*` and `r*` poses are not used by the final timeline.
- `figma/morph_frames.js` is the Figma Plugin API script that generated the in-between frames from the real vector layers (vertex and bezier-handle interpolation, a length-and-turning-angle morph for curves that flip direction, gradient colours locked to the rest frame). Fill in your own node ids before running it.
- `scripts/history/` has every earlier iteration of the scripts (the jumping versions, the wave and cross-fade experiments, the eyebrow-motion experiments, optical-flow and ellipse-fit attempts). They are not needed for the build.
- Running `run_all.sh` reproduces the committed MP4, GIF and SVG exactly.

Tuning knobs at the top of `scripts/assemble33.py`: `GIF_PX` (GIF size, 400), `DITHER` (GIF dither strength, 4.0), `ARM_RISE` and `ARM_STRETCH` (how far the pumps reach above the raised pose, 32px and 10%), and in the timeline `D1`/`F1` (length of the raise into the first pump), `PUMP_DOWN`, `PUMP_UP`, `PUMP_TOP` and `PUMP_LOW` (the spacing and depth of the two pumps; `PUMP_LOW` = how far the arms drop between them) and `D`/`FA` (length of the final lowering).

## Notes
- **The SVG is a container around the rendered frames, not editable vector artwork.** It stores each of the 73 distinct frames once as a WebP image and switches them on and off with SMIL `<animate>` elements, so it plays the exact same timeline as the MP4 and GIF, with no JavaScript. It works in browsers and as `<img src="positive-animation.svg">`, and is about 0.9 MB. `trophy-singing.svg` in this repo is true vector; a vector version of this animation would need the arm shading fixes above re-created as SVG gradients.
- This animation is 800x800 on a plain white background, not the 723x416 stage the other two use.
- The arm pumps reach higher than the raised pose by lifting and slightly stretching the arms along the cup's sides (done in the assemble script); none of the exported poses has the arms any higher than straight up.
- GIF frame delays follow the timeline (identical consecutive frames are merged by the encoder).
