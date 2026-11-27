import copy
import os
import math
import re
import sys
import xml.etree.ElementTree as ET

SVG = 'http://www.w3.org/2000/svg'
ET.register_namespace('', SVG)
NS = '{%s}' % SVG

SRC_DIR = sys.argv[1]
OUT = sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 60
SEQ = [0, 1, 2, 3, 2, 3, 4, 5]
KEY_DT = 0.5
LOOP = KEY_DT * len(SEQ)
LEFT_ARM = sys.argv[4] if len(sys.argv) > 4 else 'front'
NUM_RE = re.compile(r'-?\d*\.?\d+(?:e[-+]?\d+)?')
URL_RE = re.compile(r'url\(#([^)]+)\)')


def tag(e):
    return e.tag.replace(NS, '')


def load(n):
    return ET.parse(f'{SRC_DIR}/frame{n}.svg').getroot()


def fix_frame1(root):
    for e in root.iter(NS + 'path'):
        if e.get('id') == 'right-eye':
            parent = [p for p in root.iter() if e in list(p)][0]
            idx = list(parent).index(e)
            g = ET.Element(NS + 'g', {'id': 'right-eye'})
            e.set('id', 'right-eye_2')
            g.append(e)
            parent.remove(e)
            parent.insert(idx, g)
    for e in root.iter(NS + 'ellipse'):
        if e.get('id') == 'Ellipse 50' and not e.get('transform'):
            e.set('transform', f"rotate(0 {e.get('cx')} {e.get('cy')})")


def prep(root):
    for e in root.iter(NS + 'ellipse'):
        if not e.get('transform'):
            e.set('transform', f"rotate(0 {e.get('cx')} {e.get('cy')})")


def index_tree(root):
    idx = {}

    def walk(e, pkey):
        counts = {}
        for c in e:
            t = tag(c)
            if t in ('defs', 'rect') and c.get('id') is None and e is root:
                continue
            i = c.get('id')
            if i:
                key = i
            else:
                counts[t] = counts.get(t, -1) + 1
                key = f'{pkey}>{t}{counts[t]}'
            idx[key] = c
            walk(c, key)

    walk(root, 'root')
    return idx


frames = [load(n) for n in range(1, 7)]
fix_frame1(frames[0])
for f in frames:
    prep(f)
indices = [index_tree(f) for f in frames]
defs_by_frame = []
for f in frames:
    d = [c for c in f.iter(NS + 'defs')][0]
    defs_by_frame.append({c.get('id'): c for c in d})


def parse_path(d):
    toks = re.findall(r'[MLHVCZ]|-?\d*\.?\d+(?:e[-+]?\d+)?', d)
    i = 0
    subs = []
    cur = None
    start = None
    cmd = None

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    while i < len(toks):
        if re.match(r'[MLHVCZ]', toks[i]):
            cmd = toks[i]
            i += 1
            if cmd == 'Z':
                x0, y0 = start
                segs.append(((cur[0] + (x0 - cur[0]) / 3, cur[1] + (y0 - cur[1]) / 3),
                             (cur[0] + 2 * (x0 - cur[0]) / 3, cur[1] + 2 * (y0 - cur[1]) / 3),
                             (x0, y0)))
                cur = start
                closed = True
                subs.append((start, segs, True))
                segs = None
                continue
        if cmd == 'M':
            cur = (num(), num())
            start = cur
            segs = []
            cmd = 'L'
        elif cmd == 'L':
            p = (num(), num())
            segs.append((_lerp(cur, p, 1 / 3), _lerp(cur, p, 2 / 3), p))
            cur = p
        elif cmd == 'H':
            p = (num(), cur[1])
            segs.append((_lerp(cur, p, 1 / 3), _lerp(cur, p, 2 / 3), p))
            cur = p
        elif cmd == 'V':
            p = (cur[0], num())
            segs.append((_lerp(cur, p, 1 / 3), _lerp(cur, p, 2 / 3), p))
            cur = p
        elif cmd == 'C':
            c1 = (num(), num())
            c2 = (num(), num())
            p = (num(), num())
            segs.append((c1, c2, p))
            cur = p
    if segs is not None and (not subs or subs[-1][1] is not segs):
        subs.append((start, segs, False))
    return subs


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def path_vec(d):
    subs = parse_path(d)
    flat = []
    skel = []
    for start, segs, closed in subs:
        flat += [start[0], start[1]]
        skel.append('M{} {}')
        for c1, c2, p in segs:
            flat += [c1[0], c1[1], c2[0], c2[1], p[0], p[1]]
            skel.append('C{} {} {} {} {} {}')
        if closed:
            skel.append('Z')
    return flat, ''.join(skel)


def fmt(v, prec):
    s = f'{v:.{prec}f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def fill_skel(skel, vals, prec):
    it = iter(vals)
    return re.sub(r'\{\}', lambda m: fmt(next(it), prec), skel)


def num_skel(s):
    vals = [float(x) for x in NUM_RE.findall(s)]
    skel = NUM_RE.sub('{}', s)
    return vals, skel


WARP = {'on': False, 'face': None, 'min': 4.0}


def warp_time(s):
    fx = WARP['face']
    WARP['on'] = False
    seq = [fx[k] for k in SEQ]
    K = len(seq)
    u = (s / KEY_DT) % K
    seg = int(math.floor(u + 1e-9))
    t = u - seg
    a, b = seq[seg % K][0], seq[(seg + 1) % K][0]
    if abs(b - a) < WARP['min']:
        WARP['on'] = True
        return s
    fs = cr_raw(fx, s)[0]
    WARP['on'] = True
    g = min(1.0, max(0.0, (fs - a) / (b - a)))
    return (s - t * KEY_DT) + g * KEY_DT


KMODE = os.environ.get('KMODE', '1') == '1'


def bezier_ease(x1, y1, x2, y2):
    def f(x):
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(60):
            t = (lo + hi) / 2
            bx = 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3
            if bx < x:
                lo = t
            else:
                hi = t
        t = (lo + hi) / 2
        return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3
    return f


EASE_OUT = bezier_ease(0.32, 0.0, 0.18, 1.0)
EASE_IN = bezier_ease(0.42, 0.0, 0.30, 1.0)
TURN_IN = (0.10, 1.00)
TURN_OUT = (2.56, 3.90)


def _c01(x):
    return max(0.0, min(1.0, x))


def turn_in(t):
    return EASE_OUT(_c01((t - TURN_IN[0]) / (TURN_IN[1] - TURN_IN[0])))


def turn_out(t):
    return EASE_IN(_c01((t - TURN_OUT[0]) / (TURN_OUT[1] - TURN_OUT[0])))


def kfun(t):
    return turn_in(t) * (1 - turn_out(t))


ARM_IN = (float(os.environ.get('ARMIN0', '0.10')), float(os.environ.get('ARMIN1', '1.08')))
EASE_ARM = bezier_ease(0.34, 0.0, 0.18, 1.0)


def arm_turn_in(t):
    return EASE_ARM(_c01((t - ARM_IN[0]) / (ARM_IN[1] - ARM_IN[0])))


EASE_ARM_SLOW = bezier_ease(0.30, 0.0, 0.25, 1.0)
ARM_SLOW = (0.0, 1.45)


def arm_slow_in(t):
    return EASE_ARM_SLOW(_c01((t - ARM_SLOW[0]) / (ARM_SLOW[1] - ARM_SLOW[0])))


def arm_k(t):
    return arm_turn_in(t) * (1 - turn_out(t))


MOUTH_MODE = [False]
MOUTH_IN = (float(os.environ.get('MOUTHIN0', '0.40')), float(os.environ.get('MOUTHIN1', '1.15')))


def mouth_k(t):
    a = EASE_OUT(_c01((t - MOUTH_IN[0]) / (MOUTH_IN[1] - MOUTH_IN[0])))
    return a * (1 - turn_out(t))


SING_T0 = float(os.environ.get('SINGT0', '1.0'))
SING_DT = float(os.environ.get('SINGDT', '0.52'))


def turned_weight(s):
    if s <= SING_T0:
        return 0.0
    if s >= SING_T0 + 3 * SING_DT:
        return 1.0
    ph = (s - SING_T0) / SING_DT
    n = int(ph)
    w = 0.5 - 0.5 * math.cos(math.pi * (ph - n))
    return w if n % 2 == 0 else 1 - w


RET = float(os.environ.get('RET', '0.375'))
RET_START = 3.0


def tau(s):
    if KMODE or RET >= 0.5 or s < RET_START:
        return s
    if s >= RET_START + RET:
        return 3.5
    u = (s - RET_START) / RET
    g = 0.75 * u + 1.5 * u * u - 1.25 * u * u * u
    if RET != 0.375:
        k = 0.5 / RET
        a = 1.0 / k
        g = a * u + (3 - 2 * a) * u * u + (a - 2) * u * u * u
    return RET_START + 0.5 * g


def cr(vecs, s):
    s = tau(s)
    if WARP['on'] and os.environ.get('WARP', '0') == '1':
        s = warp_time(s)
    return cr_raw(vecs, s)


def cr_raw(vecs, s):
    if KMODE:
        s = s % LOOP
        k, w = (arm_k(s) if WARP['on'] else kfun(s)), turned_weight(s)
        out = []
        for x0, x2, x3 in zip(vecs[0], vecs[2], vecs[3]):
            out.append(x0 + k * (x2 + (x3 - x2) * w - x0))
        if MOUTH_MODE[0]:
            km = mouth_k(s)
            shape = []
            for x0, x2, x3 in zip(vecs[0], vecs[2], vecs[3]):
                shape.append(x0 + km * (x2 + (x3 - x2) * w - x0))
            n = len(out) // 2
            cx = sum(out[0::2]) / n - sum(shape[0::2]) / n
            cy = sum(out[1::2]) / n - sum(shape[1::2]) / n
            out = [c + (cx if i % 2 == 0 else cy) for i, c in enumerate(shape)]
        return out
    vecs = [vecs[k] for k in SEQ]
    K = len(vecs)
    u = (s / KEY_DT) % K
    seg = int(math.floor(u + 1e-9))
    t = u - seg
    p0, p1, p2, p3 = vecs[(seg - 1) % K], vecs[seg % K], vecs[(seg + 1) % K], vecs[(seg + 2) % K]
    c = 0.7
    out = []
    for a, b, cc, d in zip(p0, p1, p2, p3):
        m1 = c * 0.5 * (cc - a)
        m2 = c * 0.5 * (d - b)
        t2, t3 = t * t, t * t * t
        out.append((2 * t3 - 3 * t2 + 1) * b + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * cc + (t3 - t2) * m2)
    return out


SAMPLES = [i * LOOP / N for i in range(N)]


def sample_values(vecs, skel, prec):
    vals = [fill_skel(skel, cr(vecs, s), prec) for s in SAMPLES]
    vals.append(vals[0])
    return vals


def add_anim(el, attr, values, kind='animate', extra=None):
    a = ET.SubElement(el, NS + kind, {'attributeName': attr, 'dur': f'{LOOP}s', 'repeatCount': 'indefinite',
                                      'values': ';'.join(values)})
    if extra:
        for k, v in extra.items():
            a.set(k, v)
    return a


def parse_transform(s):
    m = [1, 0, 0, 1, 0, 0]

    def mul(m1, m2):
        a1, b1, c1, d1, e1, f1 = m1
        a2, b2, c2, d2, e2, f2 = m2
        return [a1 * a2 + c1 * b2, b1 * a2 + d1 * b2, a1 * c2 + c1 * d2, b1 * c2 + d1 * d2,
                a1 * e2 + c1 * f2 + e1, b1 * e2 + d1 * f2 + f1]

    for fn, args in re.findall(r'(\w+)\(([^)]*)\)', s):
        a = [float(x) for x in re.split(r'[ ,]+', args.strip())]
        if fn == 'matrix':
            t = a
        elif fn == 'translate':
            t = [1, 0, 0, 1, a[0], a[1] if len(a) > 1 else 0]
        elif fn == 'scale':
            t = [a[0], 0, 0, a[1] if len(a) > 1 else a[0], 0, 0]
        elif fn == 'rotate':
            r = math.radians(a[0])
            t = [math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0]
        else:
            raise ValueError(fn)
        m = mul(m, t)
    return m


def decompose(m):
    a, b, c, d, e, f = m
    sx = math.hypot(a, b)
    th = math.atan2(b, a)
    ct, st = math.cos(th), math.sin(th)
    c2 = ct * c + st * d
    d2 = -st * c + ct * d
    sy = d2
    k = c2 / sy if sy else 0
    return [e, f, math.degrees(th), math.degrees(math.atan(k)), sx, sy]


def unwrap_angles(vecs, idx):
    for i in range(1, len(vecs)):
        while vecs[i][idx] - vecs[i - 1][idx] > 180:
            vecs[i][idx] -= 360
        while vecs[i][idx] - vecs[i - 1][idx] < -180:
            vecs[i][idx] += 360


def build_def(key, attr, idmap, out_defs, el_by_frame):
    cache_key = (key, attr)
    if cache_key in idmap:
        return idmap[cache_key]
    refs = []
    for f in range(6):
        el = el_by_frame[f]
        m = URL_RE.search(el.get(attr, '')) or URL_RE.search(el_by_frame[1].get(attr, ''))
        refs.append(defs_by_frame[f if URL_RE.search(el.get(attr, '')) else 1][m.group(1)])
    new_id = re.sub(r'[^A-Za-z0-9_]', '_', f'{attr}_{key}')
    idmap[cache_key] = new_id
    tmpl = copy.deepcopy(refs[1])
    tmpl.set('id', new_id)
    tween_element(tmpl, refs, is_def=True)
    out_defs.append(tmpl)
    return new_id


def tween_element(out, srcs, is_def=False, idmap=None, out_defs=None, key=None):
    t = tag(out)
    if is_def and t in ('radialGradient', 'linearGradient') and out.get('gradientTransform'):
        mats = [decompose(parse_transform(s.get('gradientTransform'))) for s in srcs]
        vecs = [list(v) for v in mats]
        for idx in (2, 3):
            unwrap_angles(vecs, idx)
        if not all(vecs[i] == vecs[0] for i in range(6)):
            del out.attrib['gradientTransform']
            samples = [cr(vecs, s) for s in SAMPLES]
            samples.append(samples[0])
            add_anim(out, 'gradientTransform', [f'{fmt(v[0], 3)} {fmt(v[1], 3)}' for v in samples], 'animateTransform',
                     {'type': 'translate', 'additive': 'sum'})
            add_anim(out, 'gradientTransform', [fmt(v[2], 3) for v in samples], 'animateTransform',
                     {'type': 'rotate', 'additive': 'sum'})
            add_anim(out, 'gradientTransform', [fmt(v[3], 3) for v in samples], 'animateTransform',
                     {'type': 'skewX', 'additive': 'sum'})
            add_anim(out, 'gradientTransform', [f'{fmt(v[4], 4)} {fmt(v[5], 4)}' for v in samples], 'animateTransform',
                     {'type': 'scale', 'additive': 'sum'})
    if is_def and t == 'filter':
        x0 = min(float(r.get('x')) for r in srcs) - 40
        y0 = min(float(r.get('y')) for r in srcs) - 40
        x1 = max(float(r.get('x')) + float(r.get('width')) for r in srcs) + 40
        y1 = max(float(r.get('y')) + float(r.get('height')) for r in srcs) + 40
        out.set('x', fmt(x0, 3))
        out.set('y', fmt(y0, 3))
        out.set('width', fmt(x1 - x0, 3))
        out.set('height', fmt(y1 - y0, 3))
    for attr in list(out.attrib):
        if attr in ('id', 'gradientTransform'):
            continue
        if t == 'filter' and attr in ('x', 'y', 'width', 'height'):
            continue
        raw = [s.get(attr) for s in srcs]
        if any(r is None for r in raw):
            continue
        if attr in ('filter', 'fill', 'stroke') and URL_RE.search(out.get(attr, '')) and not is_def:
            continue
        if attr == 'transform':
            continue
        if len(set(raw)) == 1:
            continue
        parsed = [num_skel(r) for r in raw]
        if len({p[1] for p in parsed}) != 1:
            continue
        add_anim(out, attr, sample_values([p[0] for p in parsed], parsed[0][1], 3))
    kids_out = list(out)
    kids_src = [[c for c in s if tag(c) not in ('animate', 'animateTransform')] for s in srcs]
    base_kids = [c for c in out if tag(c) not in ('animate', 'animateTransform')]
    if is_def and all(len(k) == len(base_kids) for k in kids_src):
        for i, c in enumerate(base_kids):
            tween_element(c, [k[i] for k in kids_src], is_def=True)


import os
PULL = float(os.environ.get('PULL', '7'))
PULL_SKEW = float(os.environ.get('PULL_SKEW', '1.4'))
PULL_WINDOWS = (0.0, 3.0)
PULL_LEN = 0.5
SWAP_FRAC = 0.5 ** (1 / PULL_SKEW)


def pull_bump(s):
    for a in PULL_WINDOWS:
        if a <= s < a + PULL_LEN:
            u = (s - a) / PULL_LEN
            return math.sin(math.pi * u ** PULL_SKEW) ** 2
    return 0.0


def pull_deform(v, s):
    b = pull_bump(s)
    out = list(v)
    for i in range(0, len(out), 2):
        w = 1.0
        out[i] -= PULL * b * w
    return out


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


ARM_OFF = float(os.environ.get('ARMOFF', '6.5'))


def _solve(f, target, lo, hi):
    for _ in range(60):
        mid = (lo + hi) / 2
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


ARM_PEAK_P = float(os.environ.get('ARMPEAK', '0.5'))
ARM_T_IN = _solve(arm_slow_in, ARM_PEAK_P, ARM_SLOW[0], ARM_SLOW[1])
ARM_T_OUT = _solve(turn_out, ARM_PEAK_P, TURN_OUT[0], TURN_OUT[1])


def arm_off(s):
    s = s % LOOP
    sm = lambda x: x * x * x * (x * (x * 6 - 15) + 10) if 0 < x < 1 else (0.0 if x <= 0 else 1.0)
    p = arm_slow_in(s) if s < TURN_OUT[0] else turn_out(s)
    if p <= 0 or p >= 1:
        return 0.0
    if p < ARM_PEAK_P:
        return sm(p / ARM_PEAK_P)
    return 1 - sm((p - ARM_PEAK_P) / (1 - ARM_PEAK_P))


def arm_deform(v, s):
    o = ARM_OFF * arm_off(s)
    return [c - o if i % 2 == 0 else c for i, c in enumerate(v)]


HEAD_ANGLE = float(os.environ.get('HEADANG', '-28'))
HEAD_T = [float(x) for x in os.environ.get('HEADT', '0.0,1.0,2.5,3.375').split(',')]
HAND_FRAC = float(os.environ.get('HANDFRAC', '1.0'))
HAND_X = (float(os.environ.get('HANDX0', '245')), float(os.environ.get('HANDX1', '290')))


def smoother(x):
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6 - 15) + 10)


def head_ramp(t):
    t = t % LOOP
    lead = float(os.environ.get('LEADT', '2.0'))
    mix = float(os.environ.get('LEADMIX', '0.5'))
    rel = (1 - mix) * turn_out(t) + mix * smoother((t - lead) / (TURN_OUT[1] - lead))
    return turn_in(t) * (1 - rel)


def pivot_of(el):
    v = path_vec(el.get('d'))[0]
    return [(v[0] + v[6]) / 2, (v[1] + v[7]) / 2]


PIVOTS = None
BASEP = None
LEAN = float(os.environ.get('LEAN', '-3.5'))


def hand_deform(v, s):
    px, py = cr(PIVOTS, s % LOOP)
    phi = math.radians(HEAD_ANGLE * head_ramp(s) * HAND_FRAC)
    out = list(v)
    for i in range(0, len(out), 2):
        w = smooth((out[i] - HAND_X[0]) / (HAND_X[1] - HAND_X[0]))
        a = phi * w
        ca, sa = math.cos(a), math.sin(a)
        dx, dy = out[i] - px, out[i + 1] - py
        out[i] = px + dx * ca - dy * sa
        out[i + 1] = py + dx * sa + dy * ca
    bx, by = cr(BASEP, s % LOOP)
    lean = math.radians(LEAN * head_ramp(s) * HAND_FRAC)
    cl, sl = math.cos(lean), math.sin(lean)
    for i in range(0, len(out), 2):
        w = smooth((v[i] - HAND_X[0]) / (HAND_X[1] - HAND_X[0]))
        a = lean * w
        ca, sa = math.cos(a), math.sin(a)
        dx, dy = out[i] - bx, out[i + 1] - by
        out[i] = bx + dx * ca - dy * sa
        out[i + 1] = by + dx * sa + dy * ca
    return out


def tween_node(out, key, el_by_frame, idmap, out_defs):
    t = tag(out)
    if t == 'path' and out.get('d'):
        parsed = [path_vec(e.get('d')) for e in el_by_frame]
        skel = parsed[0][1]
        if all(p[1] == skel for p in parsed):
            vecs = [p[0] for p in parsed]
            out.set('d', fill_skel(skel, vecs[1], 2))
            if key == 'left-arm>path0':
                ns = 480
                vals = [fill_skel(skel, arm_deform(cr(vecs, LOOP * i_ / ns), LOOP * i_ / ns), 2) for i_ in range(ns)]
                vals.append(vals[0])
                add_anim(out, 'd', vals)
            elif key == 'right-arm>path0':
                vals = [fill_skel(skel, hand_deform(cr(vecs, s_), s_), 2) for s_ in SAMPLES]
                vals.append(vals[0])
                add_anim(out, 'd', vals)
            elif any(vecs[i] != vecs[0] for i in range(6)):
                add_anim(out, 'd', sample_values(vecs, skel, 2))
        else:
            print('TOPOLOGY MISMATCH', key, [len(p[0]) for p in parsed], file=sys.stderr)
    for attr in ('filter', 'fill', 'stroke'):
        if URL_RE.search(out.get(attr, '')):
            new_id = build_def(key, attr, idmap, out_defs, el_by_frame)
            out.set(attr, f'url(#{new_id})')
    if out.get('transform') and t == 'ellipse':
        raw = [e.get('transform') for e in el_by_frame]
        parsed = [num_skel(r) for r in raw]
        vecs = [p[0] for p in parsed]
        out.attrib.pop('transform')
        samples = [cr(vecs, s) for s in SAMPLES]
        samples.append(samples[0])
        add_anim(out, 'transform', [' '.join(fmt(x, 3) for x in v) for v in samples], 'animateTransform',
                 {'type': 'rotate'})
    for attr in list(out.attrib):
        if attr in ('id', 'd', 'filter', 'fill', 'stroke', 'transform', 'xmlns'):
            continue
        raw = [e.get(attr) for e in el_by_frame]
        if any(r is None for r in raw) or len(set(raw)) == 1:
            continue
        parsed = [num_skel(r) for r in raw]
        if len({p[1] for p in parsed}) != 1:
            continue
        add_anim(out, attr, sample_values([p[0] for p in parsed], parsed[0][1], 3))


def walk_out(out, tmpl_el_key_parent, idmap, out_defs):
    counts = {}
    for c in list(out):
        t = tag(c)
        if t in ('animate', 'animateTransform'):
            continue
        i = c.get('id')
        if i:
            key = i
        else:
            counts[t] = counts.get(t, -1) + 1
            key = f'{tmpl_el_key_parent}>{t}{counts[t]}'
        els = [idx.get(key) for idx in indices]
        if key == 'left-arm':
            WARP['on'] = True
        if any(e is None for e in els):
            print('MISSING', key, [e is not None for e in els], file=sys.stderr)
        else:
            tween_node(c, key, els, idmap, out_defs)
        walk_out(c, key, idmap, out_defs)
        if key == 'left-arm':
            WARP['on'] = False


template = copy.deepcopy(frames[1])
for c in list(template):
    if tag(c) in ('rect', 'defs'):
        template.remove(c)
scenario = [c for c in template if c.get('id') == 'key frames scenario'][0]
frame_g = [c for c in scenario if c.get('id') == '2'][0]
for c in list(frame_g):
    if tag(c) == 'rect':
        frame_g.remove(c)

PIVOTS = [pivot_of(idx['Vector 85']) for idx in indices]
BASEP = [[float(idx['Ellipse 50'].get('cx')), float(idx['Ellipse 50'].get('cy'))] for idx in indices]
WARP['face'] = [[path_vec(idx['left-eye'].get('d'))[0][0]] for idx in indices]
idmap = {}
out_defs = []
walk_out(frame_g, '2_root_placeholder', idmap, out_defs)


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def find(root, i):
    return [e for e in root.iter() if e.get('id') == i][0]


body = find(frame_g, 'trophy-body')
left_arm = find(body, 'left-arm')
back = copy.deepcopy(left_arm)
back.set('id', 'left-arm-back')
body.insert(list(body).index(find(body, 'torso')), back)
SWAP_ON = float(os.environ.get('SWAPON', str(ARM_T_IN)))
SWAP_OFF = float(os.environ.get('SWAPOFF', str(ARM_T_OUT)))
left_arm.set('opacity', '0')
add_anim(left_arm, 'opacity', ['0', '1', '0'],
         extra={'calcMode': 'discrete', 'keyTimes': ';'.join(fmt(t / LOOP, 5) for t in (0, SWAP_ON, SWAP_OFF))})

H = 40.0
TAU_P = 0.28


def ease_out_back(x):
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def f_rise(t):
    return 0.5 * t + 0.5 * math.sin(math.pi * t / 2)


def make_note(src_group, center, pose_ts, life, direction):
    cx, cy = center
    outer = ET.Element(NS + 'g')
    mid = ET.SubElement(outer, NS + 'g', {'transform': f'translate({cx} {cy})'})
    inner = ET.SubElement(mid, NS + 'g', {'transform': f'translate({-cx} {-cy})'})
    inner.append(copy.deepcopy(src_group))
    tk = 0.5
    tr, ro, sc, al = [], [], [], []
    for s_ in SAMPLES + [LOOP]:
        t = None
        for pt in pose_ts:
            t0 = pt - tk * life
            if t0 <= s_ < t0 + life:
                t = (s_ - t0) / life
        if t is None:
            tr.append('0 0')
            ro.append('0')
            sc.append('0.01')
            al.append('0')
            continue
        y = -H * (f_rise(t) - f_rise(tk))
        ph = 2 * math.pi * 0.8 * (t - tk)
        x = direction * 6.0 * math.sin(ph)
        r = direction * 8.0 * math.sin(ph)
        sv = ease_out_back(t / TAU_P) if t < TAU_P else 1.0
        sv *= 1 - 0.08 * smooth((t - 0.7) / 0.3)
        a = smooth(t / 0.1) * (1 - smooth((t - 0.5) / 0.5))
        tr.append(f'{fmt(x, 3)} {fmt(y, 3)}')
        ro.append(fmt(r, 3))
        sc.append(fmt(max(sv, 0.01), 4))
        al.append(fmt(a, 3))
    add_anim(outer, 'transform', tr, 'animateTransform', {'type': 'translate'})
    add_anim(outer, 'opacity', al)
    add_anim(mid, 'transform', ro, 'animateTransform', {'type': 'rotate', 'additive': 'sum'})
    add_anim(mid, 'transform', sc, 'animateTransform', {'type': 'scale', 'additive': 'sum'})
    outer.set('opacity', '0')
    return outer


import json

NEW_DIR = os.environ.get('NEWDIR', os.path.join(os.path.dirname(os.path.abspath(SRC_DIR)), 'figma-frames-new-mouth'))
SC = 0.75411
TX, TY = 207.29, 39.12
CW, CH = 723, 416

STAGE_D = 'M361.5 416C561.151 416 723 344.813 723 257H0C0 344.813 161.849 416 361.5 416Z'
STAGE_GRAD = ('<radialGradient xmlns="http://www.w3.org/2000/svg" id="stage-fill" cx="0" cy="0" r="1" '
              'gradientUnits="userSpaceOnUse" '
              'gradientTransform="translate(361.5 296.472) rotate(90) scale(107.6 334.4)">'
              '<stop stop-color="#EBF0F5"/><stop offset="0.67737" stop-color="#F8F9FA"/>'
              '<stop offset="1" stop-color="#F8F9FA" stop-opacity="0"/></radialGradient>')

DASHES = [
    ((229.1, 65.5), (239.1, 30.6)),
    ((245.0, 72.0), (275.8, 34.9)),
    ((256.1, 85.5), (286.7, 69.5)),
]
BURST_ORIGIN = (217.5, 105.7)
BURST_STARTS = [float(x) for x in os.environ.get('BURSTS', '0.9,2.05').split(',')]
DASH_STAGGER = float(os.environ.get('WSTAG', '0.05'))
DASH_LIFE = float(os.environ.get('WLIFE', '0.85'))
DASH_DRIFT = float(os.environ.get('WDRIFT', '14'))
DASH_N = 240


def make_dash(p0, p1, idx, start):
    cx, cy = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    ang = math.atan2(cy - BURST_ORIGIN[1], cx - BURST_ORIGIN[0])
    ux, uy = math.cos(ang), math.sin(ang)
    g1 = ET.Element(NS + 'g', {'opacity': '0'})
    g2 = ET.SubElement(g1, NS + 'g')
    g3 = ET.SubElement(g2, NS + 'g', {'transform': f'translate({fmt(cx, 3)} {fmt(cy, 3)})'})
    g4 = ET.SubElement(g3, NS + 'g')
    g5 = ET.SubElement(g4, NS + 'g', {'transform': f'translate({fmt(-cx, 3)} {fmt(-cy, 3)})'})
    ET.SubElement(g5, NS + 'path', {'d': f'M{p0[0]} {p0[1]}L{p1[0]} {p1[1]}', 'stroke': '#4E74AA',
                                    'stroke-width': '9.95', 'stroke-linecap': 'round',
                                    'stroke-linejoin': 'round'})
    tr, sc, al = [], [], []
    for i in range(DASH_N + 1):
        t = LOOP * i / DASH_N
        u = (t - (start + idx * DASH_STAGGER)) / DASH_LIFE
        if u < 0 or u >= 1:
            tr.append('0 0')
            sc.append('0.5')
            al.append('0')
            continue
        d = -0.6 * DASH_DRIFT + 1.6 * DASH_DRIFT * (1 - (1 - u) ** 2)
        s_ = 0.5 + 0.5 * ease_out_back(min(u / 0.3, 1.0))
        f_ = min(1.0, max(0.0, (u - 0.3) / 0.7))
        a = smooth(u / 0.1) * (1 - f_ * f_ * f_ * (f_ * (f_ * 6 - 15) + 10))
        tr.append(f'{fmt(ux * d, 3)} {fmt(uy * d, 3)}')
        sc.append(fmt(s_, 4))
        al.append(fmt(a, 3))
    add_anim(g2, 'transform', tr, 'animateTransform', {'type': 'translate'})
    add_anim(g4, 'transform', sc, 'animateTransform', {'type': 'scale'})
    add_anim(g1, 'opacity', al)
    return g1


burst_g = ET.Element(NS + 'g', {'id': 'sound-bursts'})
for st in BURST_STARTS:
    for i, (p0, p1) in enumerate(DASHES):
        burst_g.append(make_dash(p0, p1, i, st))
frame_g.append(burst_g)


def read_blob(n):
    root = ET.parse(f'{NEW_DIR}/frame{n}.svg').getroot()
    el = [e for e in root.iter() if e.get('id') == 'open-mouth'][0]
    return path_vec(el.get('d'))


def centroid(v):
    xs, ys = v[0::2], v[1::2]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def shifted(v, dx, dy):
    return [c + (dx if i % 2 == 0 else dy) for i, c in enumerate(v)]


def pts(v):
    return [(v[i], v[i + 1]) for i in range(0, len(v), 2)]


def blob_frame(v):
    p = pts(v)
    S, R, T, U, V = p[0], p[3], p[6], p[9], p[12]
    right = ((R[0] + T[0]) / 2, (R[1] + T[1]) / 2)
    left = ((U[0] + V[0]) / 2, (U[1] + V[1]) / 2)
    ax = (right[0] - left[0], right[1] - left[1])
    n = math.hypot(*ax)
    d = (ax[0] / n, ax[1] / n)
    nrm = (-d[1], d[0])
    allp = [q for q in p]
    cx = sum(q[0] for q in allp) / len(allp)
    cy = sum(q[1] for q in allp) / len(allp)
    us = [(q[0] - cx) * d[0] + (q[1] - cy) * d[1] for q in allp]
    vs = [(q[0] - cx) * nrm[0] + (q[1] - cy) * nrm[1] for q in allp]
    return (cx, cy), d, nrm, (min(us), max(us)), (min(vs), max(vs))


def bez(p0, c1, c2, p1, t):
    m = 1 - t
    return (m ** 3 * p0[0] + 3 * m * m * t * c1[0] + 3 * m * t * t * c2[0] + t ** 3 * p1[0],
            m ** 3 * p0[1] + 3 * m * m * t * c1[1] + 3 * m * t * t * c2[1] + t ** 3 * p1[1])


def blob_segments(v):
    p = pts(v)
    segs = []
    cur = p[0]
    for i in range(6):
        c1, c2, e = p[1 + 3 * i], p[2 + 3 * i], p[3 + 3 * i]
        segs.append((cur, c1, c2, e))
        cur = e
    return segs


def poly_len(poly):
    acc = [0.0]
    for i in range(1, len(poly)):
        acc.append(acc[-1] + math.hypot(poly[i][0] - poly[i - 1][0], poly[i][1] - poly[i - 1][1]))
    return acc


def at_len(poly, acc, L):
    L = max(0.0, min(acc[-1], L))
    lo, hi = 0, len(poly) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if acc[mid] <= L:
            lo = mid
        else:
            hi = mid
    d = acc[hi] - acc[lo]
    f = 0 if d == 0 else (L - acc[lo]) / d
    return (poly[lo][0] + f * (poly[hi][0] - poly[lo][0]), poly[lo][1] + f * (poly[hi][1] - poly[lo][1]))


def junction_fracs(v):
    segs = blob_segments(v)
    poly, marks = [], [0]
    for sg in segs:
        for i in range(0 if not poly else 1, 41):
            poly.append(bez(*sg, i / 40))
        marks.append(len(poly) - 1)
    acc = poly_len(poly)
    return [acc[m] / acc[-1] for m in marks[:6]] + [1.0]


def capsule_outline(stroke, width=10.0):
    q = pts(stroke)
    a, c1, c2, b = q[0], q[1], q[2], q[3]
    if a[0] > b[0]:
        a, c1, c2, b = b, c2, c1, a
    w = width / 2
    N = 120
    center, tang = [], []
    for i in range(N + 1):
        t = i / N
        m = 1 - t
        pt = bez(a, c1, c2, b, t)
        dx = 3 * m * m * (c1[0] - a[0]) + 6 * m * t * (c2[0] - c1[0]) + 3 * t * t * (b[0] - c2[0])
        dy = 3 * m * m * (c1[1] - a[1]) + 6 * m * t * (c2[1] - c1[1]) + 3 * t * t * (b[1] - c2[1])
        n = math.hypot(dx, dy)
        center.append(pt)
        tang.append((dx / n, dy / n))
    off = lambda i, sgn: (center[i][0] - tang[i][1] * w * sgn, center[i][1] + tang[i][0] * w * sgn)
    poly = []
    for i in range(N // 2, N + 1):
        poly.append(off(i, 1))
    t1 = tang[N]
    ang0 = math.atan2(off(N, 1)[1] - center[N][1], off(N, 1)[0] - center[N][0])
    for k in range(1, 40):
        ang = ang0 - math.pi * k / 40
        poly.append((center[N][0] + w * math.cos(ang), center[N][1] + w * math.sin(ang)))
    for i in range(N, -1, -1):
        poly.append(off(i, -1))
    ang0 = math.atan2(off(0, -1)[1] - center[0][1], off(0, -1)[0] - center[0][0])
    for k in range(1, 40):
        ang = ang0 - math.pi * k / 40
        poly.append((center[0][0] + w * math.cos(ang), center[0][1] + w * math.sin(ang)))
    for i in range(0, N // 2 + 1):
        poly.append(off(i, 1))
    return poly


def fit_cubic(samples):
    p0, p3 = samples[0], samples[-1]
    acc = poly_len(samples)
    total = acc[-1]
    if total < 1e-6:
        return [p0, p0, p0, p3]
    ts = [x / total for x in acc]
    t0 = (samples[1][0] - p0[0], samples[1][1] - p0[1])
    t3 = (p3[0] - samples[-2][0], p3[1] - samples[-2][1])
    n0, n3 = math.hypot(*t0) or 1, math.hypot(*t3) or 1
    t0, t3 = (t0[0] / n0, t0[1] / n0), (t3[0] / n3, t3[1] / n3)
    best = None
    for ia in range(1, 31):
        for ib in range(1, 31):
            la, lb = total * ia / 60, total * ib / 60
            c1 = (p0[0] + t0[0] * la, p0[1] + t0[1] * la)
            c2 = (p3[0] - t3[0] * lb, p3[1] - t3[1] * lb)
            err = 0.0
            for q, t in zip(samples, ts):
                bp = bez(p0, c1, c2, p3, t)
                err += (bp[0] - q[0]) ** 2 + (bp[1] - q[1]) ** 2
            if best is None or err < best[0]:
                best = (err, c1, c2)
    return [p0, best[1], best[2], p3]


def stroke_capsule(blob, stroke, width=10.0):
    poly = capsule_outline(stroke, width)
    acc = poly_len(poly)
    total = acc[-1]
    out = []
    first = None
    for j in range(5):
        l0, l1 = FRACS[j] * total, FRACS[j + 1] * total
        smp = [at_len(poly, acc, l0 + (l1 - l0) * i / 30) for i in range(31)]
        c = fit_cubic(smp)
        if first is None:
            first = c[0]
            out += [c[0][0], c[0][1]]
        out += [c[1][0], c[1][1], c[2][0], c[2][1], c[3][0], c[3][1]]
    end = at_len(poly, acc, total)
    out += [end[0], end[1]] * 3
    return out


old_stroke = [path_vec(idx['mouth'].get('d'))[0] for idx in indices]
(B3, blob_skel), (B4, blob_skel4) = read_blob(3), read_blob(4)
FRACS = junction_fracs(B3)
assert blob_skel == blob_skel4
blob_vecs = []
for k in range(6):
    if k == 2:
        blob_vecs.append(B3)
    elif k == 3:
        blob_vecs.append(B4)
    else:
        blob_vecs.append(stroke_capsule(B3 if k < 3 else B4, old_stroke[k]))

mouth_el = find(frame_g, 'mouth')
mouth_parent = [p for p in frame_g.iter() if mouth_el in list(p)][0]
blob_el = ET.Element(NS + 'path', {'id': 'mouth', 'fill': '#905B23',
                                   'd': fill_skel(blob_skel, blob_vecs[0], 3)})
MOUTH_MODE[0] = True
add_anim(blob_el, 'd', sample_values(blob_vecs, blob_skel, 3))
MOUTH_MODE[0] = False
mouth_parent.insert(list(mouth_parent).index(mouth_el), blob_el)
mouth_parent.remove(mouth_el)

HEAD_ANGLE = float(os.environ.get('HEADANG', '-28'))
HEAD_T = [float(x) for x in os.environ.get('HEADT', '0.0,1.0,2.5,3.375').split(',')]
HEAD_N = 240


def smoother(x):
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6 - 15) + 10)


def head_ramp(t):
    t = t % LOOP
    lead = float(os.environ.get('LEADT', '2.0'))
    mix = float(os.environ.get('LEADMIX', '0.5'))
    rel = (1 - mix) * turn_out(t) + mix * smoother((t - lead) / (TURN_OUT[1] - lead))
    return turn_in(t) * (1 - rel)


def pivot_of(el):
    v = path_vec(el.get('d'))[0]
    return [(v[0] + v[6]) / 2, (v[1] + v[7]) / 2]


pivots = [pivot_of(idx['Vector 85']) for idx in indices]
mic_el = find(frame_g, 'mic')
mic_kids = list(mic_el)
first_head = [k for k in mic_kids].index(find(mic_el, 'Rectangle 3439'))
head_kids = mic_kids[first_head:]
for k in head_kids:
    mic_el.remove(k)
hg1 = ET.SubElement(mic_el, NS + 'g', {'id': 'mic-head'})
hg2 = ET.SubElement(hg1, NS + 'g')
hg3 = ET.SubElement(hg2, NS + 'g')
for k in head_kids:
    hg3.append(k)
p_tr, p_neg, p_rot = [], [], []
for i in range(HEAD_N + 1):
    t = LOOP * i / HEAD_N
    px, py = cr(pivots, t % LOOP)
    p_tr.append(f'{fmt(px, 3)} {fmt(py, 3)}')
    p_neg.append(f'{fmt(-px, 3)} {fmt(-py, 3)}')
    p_rot.append(fmt(HEAD_ANGLE * head_ramp(t), 3))
add_anim(hg1, 'transform', p_tr, 'animateTransform', {'type': 'translate'})
add_anim(hg2, 'transform', p_rot, 'animateTransform', {'type': 'rotate'})
add_anim(hg3, 'transform', p_neg, 'animateTransform', {'type': 'translate'})

lean_kids = list(mic_el)
for k in lean_kids:
    mic_el.remove(k)
lg1 = ET.SubElement(mic_el, NS + 'g', {'id': 'mic-lean'})
lg2 = ET.SubElement(lg1, NS + 'g')
lg3 = ET.SubElement(lg2, NS + 'g')
for k in lean_kids:
    lg3.append(k)
l_tr, l_neg, l_rot = [], [], []
for i in range(HEAD_N + 1):
    t = LOOP * i / HEAD_N
    bx, by = cr(BASEP, t % LOOP)
    l_tr.append(f'{fmt(bx, 3)} {fmt(by, 3)}')
    l_neg.append(f'{fmt(-bx, 3)} {fmt(-by, 3)}')
    l_rot.append(fmt(LEAN * head_ramp(t), 3))
add_anim(lg1, 'transform', l_tr, 'animateTransform', {'type': 'translate'})
add_anim(lg2, 'transform', l_rot, 'animateTransform', {'type': 'rotate'})
add_anim(lg3, 'transform', l_neg, 'animateTransform', {'type': 'translate'})

for c in list(frame_g):
    if c.get('id') == 'shadow':
        frame_g.remove(c)

svg = ET.Element(NS + 'svg', {'width': str(CW), 'height': str(CH), 'viewBox': f'0 0 {CW} {CH}', 'fill': 'none',
                              'role': 'img', 'aria-label': 'Singing trophy mascot'})
defs = ET.SubElement(svg, NS + 'defs')
for d in out_defs:
    defs.append(d)
defs.append(ET.fromstring(STAGE_GRAD))
ET.SubElement(svg, NS + 'path', {'id': 'stage', 'd': STAGE_D, 'fill': 'url(#stage-fill)'})
wrap = ET.SubElement(svg, NS + 'g', {'id': 'trophy-scene', 'transform': f'translate({TX} {TY}) scale({SC})'})
for c in list(frame_g):
    wrap.append(c)
ET.indent(svg)
out_text = re.sub(r'\s*<feComposite in2="hardAlpha" operator="out"\s*/>', '', ET.tostring(svg, encoding='unicode'))
open(OUT, 'w').write(out_text)
print('bytes', len(out_text))
