# Positive animation

`positive-animation.mp4` is a 2.88s looping animation (800x800, 60fps, 173 frames) and `positive-animation.gif` is the same loop as a smaller preview (480x480, 30fps). The trophy smiles, raises its arms, jumps twice while waving, lowers its arms slowly and relaxes its face back to the rest pose.

Files:

- `positive-animation.mp4` - master copy, white background.
- `positive-animation.gif` - preview. One shared palette with ordered dithering, so it does not shimmer.

The loop is seamless: the last frame matches the first exactly.

## Timing (seconds from loop start, 60fps)

| Time | What happens |
|---|---|
| 0 - 0.25s | Rest pose. |
| 0.25 - 0.58s | Arms raise: 20 frames through the in-between poses, eased, the face smiles. |
| 0.58 - 0.75s | Crouch before the jump (gentle squash). |
| 0.75 - 1.82s | Two jumps, 95px high. The raised arms open slightly at the top of each jump: a 5 degree rotation about each shoulder, one slow flap per jump, back to the plain arms-up pose on landing. Gentle stretch in the air. The shadow stays on the ground. |
| 1.82s | Touch-down: gentle landing squash. The arms start lowering. |
| 1.82 - 2.38s | Arms lower over 0.57s with a slow start (`0.5*t^1.6 + 0.5*smoothstep(t)`). |
| about 2.05 - 2.38s | The face starts changing once the arms are 40% of the way down, so it does not move at the same time as the arms. |
| 2.38s - end | Rest pose, then the loop restarts. |

## What the pipeline fixes

The Figma frames are exported at 2x and then cleaned up so nothing flickers:

- Every frame gets the rest frame's legs, so the leg gradient is identical everywhere.
- The arm shading glides from the rest look to the raised look. The pale outer edge of the arms fades out evenly, bottoms out, and comes back as the hand pales.
- The exported poses drift (cup about 1% bigger and up to 4px higher in the later poses), so every frame is aligned to the rest cup.
- Torso, legs, feet and the face background are copied pixel for pixel from the rest frame into every frame. Only the arms and the facial features differ from frame to frame, so the dither pattern of the gradients never changes between poses.
- The ground shadow is drawn underneath the character and is masked out wherever the character is.

## Rebuilding

The pipeline is in `source/`. It needs Python 3 with `source/requirements.txt`.

```bash
cd positive-animation/source
python3 -m venv venv && venv/bin/pip install -r requirements.txt
PYTHON=venv/bin/python ./run_all.sh           # writes ../positive-animation.mp4 and .gif
```

| # | script | what it does |
|---|---|---|
| 1 | `scripts/armsmooth7.py` | copies the rest legs into every frame and smooths the arm shading through the first poses |
| 2 | `scripts/palefade2.py` | fades the pale outer arm edge evenly |
| 3 | `scripts/alignframes3.py` | aligns the cup of every frame to the rest frame |
| 4 | `scripts/fixstatic3.py` | locks torso, legs, feet and face background identical in every frame |
| 5 | `scripts/assemble14.py` | timeline, jumps with gentle squash and stretch, subtle arm flap, shadow, MP4 and GIF |

`scripts/armlib.py` is the shared helper (arm masks and arm-relative coordinates).

- `assets/figma-frames/` holds the poses exported from Figma at 2x (800x800 PNG): `k1` rest, `12a-12e` rest to mid, `23a-23e` mid to arms up, `w9-w13` wave poses, `r*` return poses (copies of forward poses).
- `figma/morph_frames.js` is the Figma Plugin API script that generated the in-between frames from the real vector layers (vertex and bezier-handle interpolation, a length-and-turning-angle morph for curves that flip direction, gradient colours locked to the rest frame). Fill in your own node ids before running it.
- `scripts/history/` has every earlier iteration of the scripts (first rig-based version, optical-flow and ellipse-fit experiments, earlier assemble and fix versions). They are not needed for the build.
- Running `run_all.sh` reproduces the committed MP4 and GIF exactly.

## Notes
- This animation is 800x800 on a plain white background, not the 723x416 stage the other two use.
- The jump height, squash and stretch, crouch and landing settle are added by the assemble script, not drawn in Figma.
- The arm flap during the jumps is a small rotation of the arms-up pose (`w9`) about the shoulders, not a cycle through the other wave frames (`w10-w13` are not used).
- Tuning knobs at the top of `scripts/assemble14.py`: `SQUASH` (scale of all squash and stretch, 0.5 now, 1.0 was the original amount), `WAVE_DEG` (peak arm rotation, 5.0) and `WAVE_PERIOD` (frames per flap, 32), plus `JH` (jump height in px, 95) in the jump loop.
