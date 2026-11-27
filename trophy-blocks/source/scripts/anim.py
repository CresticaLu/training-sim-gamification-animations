"""Scene builder for the trophy + blocks animation.

All geometry comes from the Figma key frames (2.1, 2.2, 2.3, 2.5, 2.6) in
400x400 frame coordinates; the scene is placed on the 723x416 canvas with
translate(168, 9) at scale 1 (verified against trophy-singing.svg).
"""
import re, io, math, base64
import numpy as np
import resvg_py
from PIL import Image

import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '..', '..', 'trophy-singing')
NUM = re.compile(r'-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')
BG = (252, 252, 252)
W, H = 723, 416
OFFSET = (168.0, 9.0)


def asset(name):
    return open(f'{ROOT}/assets/{name}.svg').read()


# ---------------------------------------------------------------- svg helpers
def normalize_paths(svg):
    """Rewrite every path to absolute M/L/C/Z so keyframes share topology."""
    def fix(m):
        d = m.group(1)
        toks = re.findall(r'[MHVLCZ]|-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', d)
        out, i, cx, cy, cmd = [], 0, 0.0, 0.0, None
        while i < len(toks):
            t = toks[i]
            if t in 'MHVLCZ':
                cmd = t; i += 1
                if cmd == 'Z':
                    out.append('Z')
                continue
            if cmd == 'H':
                cx = float(t); i += 1; out.append(f'L{t} {fmt(cy)}')
            elif cmd == 'V':
                cy = float(t); i += 1; out.append(f'L{fmt(cx)} {t}')
            elif cmd in 'ML':
                cx, cy = float(toks[i]), float(toks[i + 1])
                out.append(f'{cmd}{toks[i]} {toks[i+1]}'); i += 2
                if cmd == 'M': cmd = 'L'
            elif cmd == 'C':
                v = toks[i:i + 6]; cx, cy = float(v[4]), float(v[5])
                out.append('C' + ' '.join(v)); i += 6
        return ' d="' + ''.join(out) + '"'
    return re.sub(r' d="([^"]*)"', fix, svg)


def fmt(x):
    return ('%.4f' % x).rstrip('0').rstrip('.')


def lerp_svg(a, b, t):
    """Interpolate every number between two svgs with identical skeleton."""
    ta, tb = NUM.findall(a), NUM.findall(b)
    assert len(ta) == len(tb), (len(ta), len(tb))
    it = iter(zip(ta, tb))
    def rep(m):
        x, y = next(it)
        if x == y: return x
        return fmt(float(x) + (float(y) - float(x)) * t)
    return NUM.sub(rep, a)


def inner(svg, prefix):
    """Strip outer <svg>, namespace ids so many assets can share a document."""
    body = re.sub(r'^\s*<svg[^>]*>', '', svg.strip())
    body = re.sub(r'</svg>\s*$', '', body)
    ids = set(re.findall(r'\bid="([^"]+)"', body))
    for i in ids:
        body = body.replace(f'id="{i}"', f'id="{prefix}{i}"')
        body = body.replace(f'url(#{i})', f'url(#{prefix}{i})')
        body = body.replace(f'href="#{i}"', f'href="#{prefix}{i}"')
    return '<g fill="none">' + body + '</g>'


def fix_shadow(svg):
    """Figma 'drop shadow' filters cut the shadow out of the shape
    (feComposite out) which leaves a thin light seam along antialiased edges.
    Let the shadow sit under the shape instead."""
    return svg.replace('<feComposite in2="hardAlpha" operator="out"/>', '')


def vbsize(svg):
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    return float(m.group(1)), float(m.group(2))


# --------------------------------------------------------------- key frames
KEYS = ['2.1', '2.2', '2.3', '2.5', '2.6']

# trophy body: (svg asset, element left/top/w/h, inset t r b l in %)
BODY = {
    '2.1': ('f21_body', (77, 101.76, 191.204, 182.873), (0, -7.08, -7.01, -5.92)),
    '2.2': ('f22_body', (77, 101.76, 195.255, 182.873), (0, -6.89, -7.01, -5.79)),
    '2.3': ('f23_body', (71.49, 97.24, 202.854, 187.389), (-2.46, -1.38, -6.84, -4.81)),
    '2.5': ('f25_body', (77, 101.76, 195.255, 182.873), (0, -6.89, -7.01, -5.79)),
}
BODY['2.6'] = ('f26_body',) + BODY['2.1'][1:]

# face: asset, container centre, inner w/h, rotation, inset t r b l
FACE = {
    '2.1': ('f21_face', (179.19, 121.94), (52.386, 47.876), 0, (-0.48, -7.2, -2.79, -7.2)),
    '2.2': ('f25_face', (164.69, 121.83), (51.386, 49.664), 0, (-0.47, -7.34, -2.69, -7.34)),
    '2.3': ('f23_face', (158.73, 117.56), (52.846, 53.249), -5.49, (-0.43, -7.14, -2.51, -7.14)),
    '2.5': ('f25_face', (169.69, 122.83), (51.386, 49.664), 0, (-0.47, -7.34, -2.69, -7.34)),
}
FACE['2.6'] = ('f26_face', (179.19, 122.44), (52.386, 48.877), 0, (-0.47, -7.2, -2.73, -7.2))

# rigid pose of blocks 2 and 3: (union centre x, y, rotation deg)
POSE = {
    'b2': {'2.1': (284.5, 210.5, 0), '2.2': (278.95, 206.95, -11.21),
           '2.3': (265.98, 202.61, -33.78), '2.5': (278.95, 206.95, -11.21),
           '2.6': (284.5, 210.5, 0)},
    'b3': {'2.1': (281.413, 154.991, 0), '2.2': (277.41, 129.295, -7.99),
           '2.3': (275.17, 107.92, -28.54), '2.5': (277.41, 129.295, -7.99),
           '2.6': (281.413, 154.991, 0)},
}
REST = {'b1': (279.67, 263.1), 'b2': (284.5, 210.5), 'b3': (281.413, 154.991)}

# block pieces at rest (key frame 2.1): asset, container box, inner box+rot/flip, inset
# kind 'u' = union (no rotation), 'r' = rotated/flipped rectangle
def U(asset_, box, inset): return ('u', asset_, box, None, None, inset)
def R(asset_, box, inner_wh, rot, inset): return ('r', asset_, box, inner_wh, rot, inset)

PIECES = {
    'b1': [
        U('b1_union', (244.38, 228.29, 70.583, 69.633), (0, 0, .15, 0)),
        R('b1_r3433', (296.18, 233.91, 19.518, 64.281), (18.502, 63.995), -179.09, (.83, .19, 2.84, 0)),
        R('b1_r3432', (243.35, 240.29, 55.495, 57.905), (54.594, 57.044), -179.09, (.37, .25, .47, .19)),
        R('b1_r3434', (243.85, 228.03, 71.747, 17.345), (71.498, 16.209), -179.09, (.44, 3.16, .34, 1.96)),
    ],
    'b2': [
        U('b2_union', (251, 177, 67, 67), (0, 0, .24, 0)),
        R('b2_r3437', (247.05, 178.87, 18.743, 63.73), (14.544, 62.894), -176.14, (.53, .34, .83, .39)),
        R('b2_r3436', (250.59, 173.04, 67.174, 18.869), (66.353, 14.437), -176.14, (.4, .75, .38, 1.41)),
        R('b2_r3435', (257.36, 182.27, 64.299, 65.495), (60.292, 61.578), -176.14, (.44, .3, .55, .29)),
    ],
    'b3': [
        U('b3_union', (245.95, 118.5, 70.926, 72.982), (0, 0, .19, 0)),
        R('b3_r3433', (298.58, 123.73, 19.698, 68.203), (17.815, 67.733), -178.4, (1.09, .1, 1.49, .19)),
        R('b3_r3434', (245.51, 118, 71.823, 19.808), (71.354, 17.824), -178.4, (.3, 3.14, .28, 1.49)),
        R('b3_r3432', (244.34, 132.2, 57.359, 59.276), (55.769, 57.743), -178.4, (.32, .14, .32, .14)),
    ],
}
LETTERS = {}  # filled from letters.json


def piece_svg(p, prefix, shadow_fix=True):
    kind, name, box, inner_wh, rot, ins = p
    svg = asset(name)
    vw, vh = vbsize(svg)
    t, r, b, l = [v / 100 for v in ins]
    if kind == 'u':
        x, y, w, h = box
        ix, iy = x + l * w, y + t * h
        iw, ih = w * (1 - l - r), h * (1 - t - b)
        tr = f'translate({fmt(ix)} {fmt(iy)}) scale({iw/vw:.6f} {ih/vh:.6f})'
    else:
        x, y, w, h = box
        cx, cy = x + w / 2, y + h / 2
        w0, h0 = inner_wh
        ix, iy = -w0 / 2 + l * w0, -h0 / 2 + t * h0
        iw, ih = w0 * (1 - l - r), h0 * (1 - t - b)
        tr = (f'translate({fmt(cx)} {fmt(cy)}) rotate({rot}) scale(1 -1) '
              f'translate({fmt(ix)} {fmt(iy)}) scale({iw/vw:.6f} {ih/vh:.6f})')
    return f'<g transform="{tr}">{inner(svg, prefix)}</g>'


def block_svg(bid, pose, prefix):
    parts = [piece_svg(p, f'{prefix}{i}_') for i, p in enumerate(PIECES[bid])]
    letter = LETTERS[bid]
    parts.append(f'<path transform="translate({letter[2]} {letter[3]})" d="{letter[0]}" fill="{letter[1]}"/>')
    cx, cy, rot = pose
    rx, ry = REST[bid]
    tf = f'translate({fmt(cx)} {fmt(cy)}) rotate({fmt(rot)}) translate({fmt(-rx)} {fmt(-ry)})'
    return f'<g transform="{tf}">{"".join(parts)}</g>'


def place_body(key):
    name, (ex, ey, ew, eh), (t, r, b, l) = BODY[key]
    svg = normalize_paths(asset(name))
    vw, vh = vbsize(svg)
    x0 = ex + l / 100 * ew; y0 = ey + t / 100 * eh
    w = ew * (1 - l / 100 - r / 100); h = eh * (1 - t / 100 - b / 100)
    return svg, (x0, y0, w / vw, h / vh)


def face_geom(key):
    name, (cx, cy), (w0, h0), rot, (t, r, b, l) = FACE[key]
    svg = asset(name)
    vw, vh = vbsize(svg)
    ix, iy = -w0 / 2 + l / 100 * w0, -h0 / 2 + t / 100 * h0
    iw, ih = w0 * (1 - l / 100 - r / 100), h0 * (1 - t / 100 - b / 100)
    return svg, (cx, cy, rot, ix, iy, iw / vw, ih / vh)


def lerp(a, b, t): return a + (b - a) * t


def lerp_t(a, b, t): return tuple(lerp(x, y, t) for x, y in zip(a, b))


def trophy_svg(ka, kb, t, prefix='t_'):
    sa, ga = place_body(ka); sb, gb = place_body(kb)
    svg = lerp_svg(sa, sb, t) if ka != kb else sa
    x0, y0, sx, sy = lerp_t(ga, gb, t)
    body = f'<g transform="translate({fmt(x0)} {fmt(y0)}) scale({sx:.6f} {sy:.6f})">{inner(fix_shadow(svg), prefix + "b_")}</g>'
    fa, fga = face_geom(ka); fb, fgb = face_geom(kb)
    fs = lerp_svg(fa, fb, t) if ka != kb else fa
    cx, cy, rot, ix, iy, sx, sy = lerp_t(fga, fgb, t)
    face = (f'<g transform="translate({fmt(cx)} {fmt(cy)}) rotate({fmt(rot)}) '
            f'translate({fmt(ix)} {fmt(iy)}) scale({sx:.6f} {sy:.6f})">{inner(fs, prefix + "f_")}</g>')
    return body + face


def stage_svg():
    s = open(f'{SRC}/trophy-singing.svg').read()
    grad = re.search(r'<radialGradient id="stage-fill".*?</radialGradient>', s, re.S).group(0)
    path = re.search(r'<path id="stage"[^>]*/>', s).group(0)
    return f'<defs>{grad}</defs>{path}'


STAGE = None


def scene(ka, kb, t, order_b2_over_b3=False, with_stage=True, canvas=True):
    """ka->kb are key names, t in [0,1] already eased."""
    global STAGE
    if STAGE is None: STAGE = stage_svg()
    p2 = lerp_t(POSE['b2'][ka], POSE['b2'][kb], t)
    p3 = lerp_t(POSE['b3'][ka], POSE['b3'][kb], t)
    b1 = block_svg('b1', (REST['b1'][0], REST['b1'][1], 0), 'k1_')
    b2 = block_svg('b2', p2, 'k2_')
    b3 = block_svg('b3', p3, 'k3_')
    blocks = b1 + (b3 + b2 if order_b2_over_b3 else b2 + b3)
    content = trophy_svg(ka, kb, t) + blocks
    if canvas:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                f'{STAGE if with_stage else ""}<g transform="translate({OFFSET[0]} {OFFSET[1]})">{content}</g></svg>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="400" height="400" viewBox="0 0 400 400">'
            f'<rect width="400" height="400" fill="white"/>{content}</svg>')


def render(svg):
    png = resvg_py.svg_to_bytes(svg_string=svg)
    return Image.open(io.BytesIO(bytes(png))).convert('RGBA')
