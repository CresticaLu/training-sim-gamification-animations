"""Continuous (no-hold) motion through the key frames using a cardinal/Catmull-Rom
spline expressed as per-key weights, so every number in the vector art blends the same way."""
import json, re, sys
import numpy as np
sys.path.insert(0, '.')
import anim
from anim import NUM, fmt, inner, fix_shadow, normalize_paths, asset

anim.LETTERS.update(json.load(open(anim.ROOT + '/assets/letters.json')))
KEYS = ['2.1', '2.2', '2.3', '2.5', '2.6']
TIMES = [0.35, 1.05, 1.65, 2.25, 3.35]
BLEND_BACK = (3.70, 4.00)  # 2.6 -> 2.1 so the loop closes (they differ only at the mouth)


def spline_weights(t):
    w = np.zeros(len(KEYS))
    if t <= TIMES[0]: w[0] = 1; return w
    if t >= TIMES[-1]: w[-1] = 1
    else:
        k = max(i for i in range(len(TIMES) - 1) if TIMES[i] <= t)
        h = TIMES[k + 1] - TIMES[k]; s = (t - TIMES[k]) / h
        h00, h10, h01, h11 = 2*s**3-3*s**2+1, s**3-2*s**2+s, -2*s**3+3*s**2, s**3-2*s**2+s
        h11 = s**3 - s**2
        w[k] += h00; w[k + 1] += h01
        if k > 0:   # tangent at k = (v[k+1]-v[k-1])/(t[k+1]-t[k-1])
            d = TIMES[k + 1] - TIMES[k - 1]; w[k + 1] += h10 * h / d; w[k - 1] -= h10 * h / d
        if k + 1 < len(TIMES) - 1:
            d = TIMES[k + 2] - TIMES[k]; w[k + 2] += h11 * h / d; w[k] -= h11 * h / d
    if t > BLEND_BACK[0]:
        b = min(1, (t - BLEND_BACK[0]) / (BLEND_BACK[1] - BLEND_BACK[0])); b = b*b*(3-2*b)
        w = w * (1 - b); w[0] += b
    return w


class Sk:
    def __init__(self, svgs):
        toks = [NUM.findall(s) for s in svgs]
        assert all(len(t) == len(toks[0]) for t in toks), [len(t) for t in toks]
        self.parts = NUM.split(svgs[0])
        self.vals = np.array([[float(x) for x in t] for t in toks])
        self.same = np.array([len(set(c)) == 1 for c in zip(*toks)])
        self.orig = toks[0]
    def at(self, w):
        v = w @ self.vals
        out = [self.parts[0]]
        for i, x in enumerate(v):
            out.append(self.orig[i] if self.same[i] else fmt(x)); out.append(self.parts[i + 1])
        return ''.join(out)


BODY_SK = FACE_SK = None
BODY_G = FACE_G = None


def init():
    global BODY_SK, FACE_SK, BODY_G, FACE_G
    bs, bg, fs, fg = [], [], [], []
    for k in KEYS:
        s, g = anim.place_body(k); bs.append(s); bg.append(g)
        s, g = anim.face_geom(k); fs.append(s); fg.append(g)
    BODY_SK, FACE_SK = Sk(bs), Sk(fs)
    BODY_G, FACE_G = np.array(bg), np.array(fg)
init()
POSE = {b: np.array([anim.POSE[b][k] for k in KEYS]) for b in ('b2', 'b3')}


def pad_filters(svg, pad=10.0):
    def rep(m):
        x, y, w, h = (float(m.group(i)) for i in (2, 3, 4, 5))
        return f'{m.group(1)}{fmt(x - pad)}" y="{fmt(y - pad)}" width="{fmt(w + 2 * pad)}" height="{fmt(h + 2 * pad)}"'
    return re.sub(r'(<filter id="[^"]+" x=")(-?[\d.]+)" y="(-?[\d.]+)" width="([\d.]+)" height="([\d.]+)"', rep, svg)


ARM_PIVOT=(37.2,73.8)


def trophy(w, prefix='t_', arm=0.0, pivot=None, wf=None, follow=None, brow_dy=0.0, leg_dx=0.0, front=0.0, front_brow_dx=2.5, front_mouth=0.2, upper_dx=0.0, front_eye_dx=-1.5, arm_turn=None, arm_out=6.0):
    wf = w if wf is None else wf
    x0, y0, sx, sy = w @ BODY_G
    bsvg = BODY_SK.at(w)
    if leg_dx:
        for nm in ('left-leg', 'right-leg'):
            bsvg = re.sub(r'(<g id="%s"[^>]*>\s*<path d="M)(-?[\d.]+)' % nm,
                          lambda m: m.group(1) + fmt(float(m.group(2)) + leg_dx), bsvg, count=1)
    am = re.search(r'<g id="left-arm"[^>]*>.*?</g>', bsvg, re.S)
    tm = re.search(r'<g id="torso"[^>]*>.*?</g>', bsvg, re.S)
    if am and tm:
        arm_front = am.group(0).replace('id="left-arm"', 'id="left-arm-front"', 1)
        bsvg = bsvg[:tm.end()] + '\n' + arm_front + bsvg[tm.end():]
    for nm in ('left-leg', 'right-leg'):
        fid = re.search(r'<g id="%s" filter="url\(#([^)]+)\)"' % nm, bsvg)
        if fid:
            def widen_region(m, pad=16.0):
                x, wd = float(m.group(2)), float(m.group(4))
                return f'{m.group(1)}{fmt(x - pad)}{m.group(3)}{fmt(wd + 2 * pad)}'
            bsvg = re.sub(r'(<filter id="%s" x=")(-?[\d.]+)(" y="-?[\d.]+" width=")([\d.]+)' % re.escape(fid.group(1)),
                          widen_region, bsvg, count=1)
    if upper_dx or arm_turn is not None:
        ax = 36.0
        for nm in ('right-arm', 'left-arm', 'left-arm-front', 'torso'):
            tr = f'translate({fmt(upper_dx / sx)} 0)' if upper_dx else ''
            extra = ''
            if nm in ('left-arm', 'left-arm-front') and arm_turn is not None:
                k = arm_turn
                import math
                tr += f' translate({fmt(-arm_out * math.sin(math.pi * k))} 0)'
            if nm == 'left-arm-front' and arm_turn is not None:
                u = min(1.0, max(0.0, (arm_turn - 0.42) / 0.16)); extra = f' opacity="{fmt(u * u * (3 - 2 * u))}"'
            bsvg = bsvg.replace(f'<g id="{nm}"', f'<g id="{nm}"{extra} transform="{tr.strip()}"', 1)
    body = (f'<g transform="translate({fmt(x0)} {fmt(y0)}) scale({sx:.6f} {sy:.6f})">'
            f'{inner(fix_shadow(pad_filters(bsvg)), prefix + "b_")}</g>')
    if arm:
        px, py = pivot or ARM_PIVOT
        body = body.replace(f'<g id="{prefix}b_left-arm"', f'<g id="{prefix}b_left-arm" transform="rotate({fmt(arm)} {px} {py})"')
    cx, cy, rot, ix, iy, fsx, fsy = wf @ FACE_G
    if follow is not None:
        import math
        c_t, c_rest, dth = follow
        a = math.radians(dth); rx, ry = cx - c_rest[0], cy - c_rest[1]
        cx = c_t[0] + rx * math.cos(a) - ry * math.sin(a)
        cy = c_t[1] + rx * math.sin(a) + ry * math.cos(a)
        rot = rot + dth
    fsvg = FACE_SK.at(wf)
    if front:
        def widen(m):
            nums = [float(v) for v in NUM.findall(m.group(2))]
            xs = nums[0::2]; c = (min(xs) + max(xs)) / 2; k = 1 + front_mouth * front
            for i in range(0, len(nums), 2): nums[i] = c + (nums[i] - c) * k
            it = iter(nums)
            return m.group(1) + NUM.sub(lambda _: fmt(next(it)), m.group(2)) + m.group(3)
        fsvg = re.sub(r'(<path id="mouth" d=")([^"]+)(")', widen, fsvg, count=1)
    face = (f'<g transform="translate({fmt(cx)} {fmt(cy)}) rotate({fmt(rot)}) translate({fmt(ix)} {fmt(iy)}) '
            f'scale({fsx:.6f} {fsy:.6f})">{inner(pad_filters(fsvg), prefix + "f_")}</g>')
    if front:
        face = face.replace(f'<g id="{prefix}f_right-eye"', f'<g id="{prefix}f_right-eye" transform="translate({fmt(front_eye_dx * front)} 0)"', 1)
    for nm in ('left-brow', 'right-brow'):
        dx = front_brow_dx * front if nm == 'right-brow' else 0.0
        if dx or brow_dy:
            face = face.replace(f'<path id="{prefix}f_{nm}"', f'<path id="{prefix}f_{nm}" transform="translate({fmt(dx)} {fmt(brow_dy)})"')
    return body + face


def poses(w):
    return tuple(w @ POSE['b2']), tuple(w @ POSE['b3'])


def scene(w, b2over, canvas=True):
    if anim.STAGE is None: anim.STAGE = anim.stage_svg()
    p2, p3 = poses(w)
    b1 = anim.block_svg('b1', (*anim.REST['b1'], 0), 'k1_')
    b2 = anim.block_svg('b2', p2, 'k2_'); b3 = anim.block_svg('b3', p3, 'k3_')
    content = trophy(w) + b1 + (b3 + b2 if b2over else b2 + b3)
    if canvas:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{anim.W}" height="{anim.H}" '
                f'viewBox="0 0 {anim.W} {anim.H}">{anim.STAGE}<g transform="translate({anim.OFFSET[0]} {anim.OFFSET[1]})">{content}</g></svg>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="400" height="400" viewBox="0 0 400 400">'
            f'<rect width="400" height="400" fill="white"/>{content}</svg>')
