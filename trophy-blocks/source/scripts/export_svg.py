import sys, re, os, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make27, anim

OUT = sys.argv[1]
DUR = 4.0
N = make27.N
TAG = re.compile(r'<[^<>]+>')
ATTR = re.compile(r'([\w:.-]+)="([^"]*)"')
NUM = re.compile(r'-?\d*\.?\d+(?:e-?\d+)?', re.I)
FUNC = re.compile(r'(translate|rotate|scale|skewX|skewY|matrix)\(([^)]*)\)')
TRANSFORM_ATTRS = {'transform': 'transform', 'gradientTransform': 'gradientTransform'}


def short(v):
    def r(m):
        x = round(float(m.group(0)), 3)
        s = f'{x:.3f}'.rstrip('0').rstrip('.')
        return '0' if s in ('-0', '') else s
    return NUM.sub(r, v)


def parse_tag(tag):
    name = re.match(r'<\s*(/?[\w:.-]+)', tag).group(1)
    return name, ATTR.findall(tag)


def decompose(a, b, c, d, e, f):
    orig = np.array([[a, c], [b, d]])
    sx = math.hypot(a, b)
    a, b = a / sx, b / sx
    skew = a * c + b * d
    c, d = c - a * skew, d - b * skew
    sy = math.hypot(c, d)
    c, d, skew = c / sy, d / sy, skew / sy
    if a * d < b * c:
        a, b, skew, sx = -a, -b, -skew, -sx
    ang = math.atan2(b, a)
    R = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
    rebuilt = R @ np.array([[1, skew], [0, 1]]) @ np.diag([sx, sy])
    assert np.allclose(rebuilt, orig, atol=1e-6), 'matrix decomposition mismatch'
    return [('translate', f'{e:.4f} {f:.4f}'), ('rotate', f'{math.degrees(ang):.4f}'),
            ('skewX', f'{math.degrees(math.atan(skew)):.4f}'), ('scale', f'{sx:.5f} {sy:.5f}')]


def funcs(v):
    out = [(f, ' '.join(a.replace(',', ' ').split())) for f, a in FUNC.findall(v)]
    expanded = []
    for f, a in out:
        if f == 'matrix':
            expanded += decompose(*[float(x) for x in a.split()])
        else:
            expanded.append((f, a))
    out = expanded
    merged = []
    for f, a in out:
        if f == 'translate' and merged and merged[-1][0] == 'translate':
            p = [float(x) for x in (merged[-1][1].split() + ['0'])[:2]]
            q = [float(x) for x in (a.split() + ['0'])[:2]]
            merged[-1] = ('translate', f'{p[0] + q[0]:.4f} {p[1] + q[1]:.4f}')
        else:
            merged.append((f, a))
    return merged or [('translate', '0 0')]


ID_RE = re.compile(r'\bid="([^"]*)"')
REF_RE = re.compile(r'(url\(#|href="#)([^)"]*)')


def canon_ids(scenes):
    ids0 = ID_RE.findall(scenes[0])
    out = [scenes[0]]
    for sc in scenes[1:]:
        ids = ID_RE.findall(sc)
        assert len(ids) == len(ids0), 'id count differs'
        mp = dict(zip(ids, ids0))
        sc = ID_RE.sub(lambda m: f'id="{mp[m.group(1)]}"', sc)
        sc = REF_RE.sub(lambda m: m.group(1) + mp.get(m.group(2), m.group(2)), sc)
        res0 = RES_RE.findall(scenes[0])
        res = RES_RE.findall(sc)
        assert len(res) == len(res0), 'result count differs'
        rm = {}
        for a, b in zip(res, res0):
            assert rm.setdefault(a, b) == b, 'ambiguous filter result name'
        sc = RES_RE.sub(lambda m: f'result="{rm[m.group(1)]}"', sc)
        sc = INREF_RE.sub(lambda m: f'{m.group(1)}="{rm.get(m.group(2), m.group(2))}"', sc)
        out.append(sc)
    return out


RES_RE = re.compile(r'\bresult="([^"]*)"')
INREF_RE = re.compile(r'\b(in2?)="([^"]*)"')
DEFAULTS = {'transform': 'translate(0 0)', 'opacity': '1'}


def unify(per):
    ref = max((p[1] for p in per), key=len)
    names = [a for a, _ in ref]
    res = []
    for name, attrs in per:
        d = dict(attrs)
        row = []
        for a in names:
            if a in d:
                row.append((a, d[a]))
            else:
                assert a in DEFAULTS, f'missing attr {a}'
                row.append((a, DEFAULTS[a]))
        assert set(d) <= set(names), 'extra attr'
        res.append((name, row))
    return res


def main():
    scenes = canon_ids([make27.frame_scene(i) for i in range(N)])
    tags = [TAG.findall(s) for s in scenes]
    n = len(tags[0])
    assert all(len(t) == n for t in tags), 'tag count differs between frames'
    base = scenes[0]
    out = []
    pos = 0
    animated_attrs = {}
    for k in range(n):
        m = TAG.search(base, pos)
        out.append(base[pos:m.start()])
        pos = m.end()
        t0 = tags[0][k]
        if t0.startswith('<?') or t0.startswith('<!') or t0.startswith('</'):
            for f in range(N):
                assert tags[f][k] == t0, f'closing/special tag differs at {k}'
            out.append(t0)
            continue
        name, attrs0 = parse_tag(t0)
        per = unify([parse_tag(tags[f][k]) for f in range(N)])
        attrs0 = per[0][1]
        for f in range(N):
            assert per[f][0] == name, f'tag {k} {name} differs in frame {f}'
        anims = []
        new_attrs = []
        for ai, (an, av) in enumerate(attrs0):
            vals = [per[f][1][ai][1] for f in range(N)]
            if all(v == vals[0] for v in vals):
                new_attrs.append((an, av))
                continue
            animated_attrs[an] = animated_attrs.get(an, 0) + 1
            if an in TRANSFORM_ATTRS:
                fl = [funcs(v) for v in vals]
                sig = [tuple(f for f, _ in x) for x in fl]
                for fi, (fn, _) in enumerate(fl[0]):
                    if fn == 'rotate' and all(len(x[fi][1].split()) == 1 for x in fl):
                        ang = np.degrees(np.unwrap(np.radians([float(x[fi][1]) for x in fl])))
                        for x, v in zip(fl, ang):
                            x[fi] = ('rotate', f'{v:.4f}')
                assert all(s == sig[0] for s in sig), f'transform function list differs on tag {k}'
                prefix_static = True
                kept = []
                for fi, (fn, _) in enumerate(fl[0]):
                    series = [x[fi][1] for x in fl]
                    if all(s == series[0] for s in series) and prefix_static:
                        kept.append(f'{fn}({series[0]})')
                        continue
                    prefix_static = False
                    close = series[0]
                    if fn == 'rotate':
                        first = series[0].split()
                        turns = round((float(series[-1].split()[0]) - float(first[0])) / 360)
                        close = ' '.join([f'{float(first[0]) + 360 * turns:.4f}'] + first[1:])
                    series = series + [close]
                    sv = ';'.join(short(s) for s in series)
                    if len(set(series)) == 1:
                        sv = short(series[0])
                    anims.append(f'<animateTransform attributeName="{an}" type="{fn}" additive="sum" dur="{DUR}s" repeatCount="indefinite" values="{sv}"/>')
                if kept:
                    new_attrs.append((an, ' '.join(kept)))
            else:
                series = vals + [vals[0]]
                sv = ';'.join(short(s) for s in series)
                anims.append(f'<animate attributeName="{an}" dur="{DUR}s" repeatCount="indefinite" values="{sv}"/>')
                new_attrs.append((an, short(av)))
        attr_s = ''.join(f' {a}="{v}"' for a, v in new_attrs)
        selfclose = t0.rstrip().endswith('/>')
        if anims:
            out.append(f'<{name}{attr_s}>{"".join(anims)}' + (f'</{name}>' if selfclose else ''))
        else:
            out.append(f'<{name}{attr_s}' + ('/>' if selfclose else '>'))
    out.append(base[pos:])
    svg = ''.join(out)
    svg = svg.replace('<svg ', '<svg fill="none" role="img" aria-label="Trophy picking up and throwing a block" ', 1)
    svg = svg.replace('xmlns:xlink="http://www.w3.org/1999/xlink" ', 'xmlns:xlink="http://www.w3.org/1999/xlink" ', 1)
    open(OUT, 'w').write(svg)
    print('saved', OUT, len(svg), 'bytes; animated attrs:', animated_attrs)


main()
