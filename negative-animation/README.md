# Negative animation

`negative-animation.mp4` is a 2.47s loop (800x800, 60fps, 148 frames, white background); `negative-animation.gif` is the 400x400, 30fps version (one shared palette, fixed ordered dither at 4/255, delays 3,3,4 cs). The trophy droops once, holds, then returns smoothly to rest. Last frame == first frame.

| Frames (60fps) | What happens |
|---|---|
| 0-3 | Rest (0.05s) |
| 3-39 | One slow droop, rest to mid pose to deep pose as one continuous move (36 frames, smootherstep) |
| 39-84 | Hold the deep droop (45 frames) |
| 84-136 | Slow, smooth return to rest (52 frames, smootherstep) |
| 136-148 | Rest (0.2s; the face is still settling during the first part of it) |

Files: `negative-animation.mp4` (master, 60fps), `negative-animation.gif` (400x400, 30fps), `negative-animation.svg` (self-playing SVG: an SVG container around the rendered frames stored as WebP, played with SMIL `<animate>`, no JavaScript; not editable vector artwork).

The face follows the body, with the eyebrows leading on the way down: the brows follow the body curve by only 2 frames (smoothed over +-4), the eyes and mouth by 7 frames (smoothed over +-5), so the brows start first and the rest of the face a few frames after. On the way back up the brows move together with the eyes and mouth (same timing). Everything is back at rest before the last frame.

In keyframe 1 the hand end and elbow of both arms are moved in to the torso edge (like keyframes 2 and 3), so the hands are half hidden under the torso and look the same size throughout (see the note in `source/assets/keyframes.py`).

The drooped mouth (keyframe 3) is moved 3px to the left of the Figma frame on request (see the note in `source/assets/keyframes.py`).

## How the in-between frames are made

Every frame is drawn from the real vector layers of the Figma keyframes ("key frames negative", node 15868:2640) — no cross-fades, no optical flow. `source/assets/keyframes.py` holds the vector data of the three keyframes (read with the Figma Plugin API, read-only; the Figma file was not modified). `source/scripts/vecrender.py` interpolates them and rasterises the result at 4x then downsamples:

- torso: same shape in all keyframes, it just moves down (79 -> 90 -> 98 px at 1x), so the cup top stays a clean edge
- arms: vertices and bezier handles interpolated, gradient placement interpolated
- eyes: outline vertices and handles interpolated; brows and mouth: end points and handles interpolated (flipped where needed so they don't collapse)
- gradients and inner shadows are redrawn to match Figma; the rendered keyframes differ from the Figma exports by under 0.5/255 on average

`source/assets/figma-frames/` has the 1x exports of the three keyframes, only used as a reference to check the renderer.

Rebuild: `cd source && PYTHON=<venv>/bin/python ./run_all.sh` (needs `requirements.txt`).

Deviations from the positive animation's rules:
- The cup sinks as in the Figma keyframes, so torso and legs are not pixel-identical across frames.
- Keyframe 3 lifts the feet 5px off the ground in Figma; here the feet stay planted on y=683 (legs fixed, only the cup sinks over them).
- No extra squash/stretch is added; the sink is the body motion.
- Figma's faint grey outline on the shapes' edges is not reproduced.
