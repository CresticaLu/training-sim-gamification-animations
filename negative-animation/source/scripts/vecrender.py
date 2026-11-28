"""Vector in-betweens of the trophy and a small rasteriser for them (gradients + inner shadows, like Figma's).
pose(u): u in [0,2]; 0 = keyframe 1, 1 = keyframe 2, 2 = keyframe 3. Every in-between is built from the REAL vector layers:
torso position, arm vertices + bezier handles, eye outlines, brow / mouth strokes are interpolated; nothing is cross-faded."""
import os, sys
import numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets'))
import keyframes as K

# ------------------------------------------------------------------------------------------------------------------
def seg_pts(p0, p1, ts, te, n=48):
    c1 = (p0[0]+ts[0], p0[1]+ts[1]); c2 = (p1[0]+te[0], p1[1]+te[1])
    t = np.linspace(0, 1, n+1)[:, None]; m = 1-t
    return m**3*np.array(p0)+3*m*m*t*np.array(c1)+3*m*t*t*np.array(c2)+t**3*np.array(p1)
def apply(T, p): return (T[0][0]*p[0]+T[0][1]*p[1]+T[0][2], T[1][0]*p[0]+T[1][1]*p[1]+T[1][2])
def lin(T, p): return (T[0][0]*p[0]+T[0][1]*p[1], T[1][0]*p[0]+T[1][1]*p[1])
lerp = lambda a, b, s: a+(b-a)*s
def lerpl(a, b, s): return [lerp(x, y, s) for x, y in zip(a, b)]
def seg_of(u):
    u = min(max(float(u), 0.0), 2.0); i = min(int(u), 1); return i, u-i

def to_frame(layer):
    """layer with T, v (local verts), s (segments) -> frame-space verts + segments [(a,b,ts,te)]"""
    T = layer['T']; V = [apply(T, v) for v in layer['v']]
    S = layer['s'] if isinstance(layer['s'][0], (list, tuple)) else [layer['s']]
    return V, [(s[0], s[1], lin(T, (s[2], s[3])), lin(T, (s[4], s[5]))) for s in S]
def lerp_path(A, B, s):
    (VA, SA), (VB, SB) = A, B
    V = [(lerp(a[0], b[0], s), lerp(a[1], b[1], s)) for a, b in zip(VA, VB)]
    S = [(a[0], a[1], (lerp(a[2][0], b[2][0], s), lerp(a[2][1], b[2][1], s)), (lerp(a[3][0], b[3][0], s), lerp(a[3][1], b[3][1], s))) for a, b in zip(SA, SB)]
    return V, S
def path_pts(V, S):
    pts = []
    for k, (a, b, ts, te) in enumerate(S):
        p = seg_pts(V[a], V[b], ts, te); pts.append(p if k == 0 else p[1:])
    return np.vstack(pts)
def match(A, B):
    """flip a 2-vertex stroke B if that matches A better (so brows / mouth don't collapse)"""
    if len(A[0]) != 2: return B
    (VA, _), (VB, SB) = A, B
    d = lambda p, q: np.hypot(p[0]-q[0], p[1]-q[1])
    if d(VA[0], VB[1])+d(VA[1], VB[0]) < d(VA[0], VB[0])+d(VA[1], VB[1]):
        a, b, ts, te = SB[0]; return [VB[1], VB[0]], [(0, 1, te, ts)]
    return B

# ---- pose -------------------------------------------------------------------------------------------------------------
def aff_to_M(gt, T, wh):
    """gradient matrix in frame space: frame coords -> gradient space (gt applied to the node-normalised coordinates)"""
    A = np.array([[T[0][0], T[0][1], T[0][2]], [T[1][0], T[1][1], T[1][2], ], [0, 0, 1]], float)
    Ai = np.linalg.inv(A); S = np.array([[1/wh[0], 0, 0], [0, 1/wh[1], 0], [0, 0, 1]])
    G = np.vstack([np.array(gt, float), [0, 0, 1]])
    return (G@S@Ai)[:2]

def cup_y(u):
    i, s = seg_of(u); return lerp(K.TORSO_Y[i], K.TORSO_Y[i+1], s)

def body_layers(u, leg_dy=0.0):
    i, s = seg_of(u); L = []
    for side in ('R', 'L'):          # arms are behind everything
        a, b = K.ARMS[i][side], K.ARMS[i+1][side]
        pa, pb = to_frame(a), to_frame(b)
        V, S = lerp_path(pa, pb, s)
        # gradient: interpolate the frame-space matrices
        Ma, Mb = aff_to_M(a['gt'], a['T'], a['wh']), aff_to_M(b['gt'], b['T'], b['wh'])
        L.append(dict(kind='stroke', pts=path_pts(V, S), w=K.ARM_W, grad=('lin', Ma+(Mb-Ma)*s, K.LIMB_STOPS_LIN), shadow=K.LIMB_SHADOW))
    for leg in K.LEGS:
        T = [[1, 0, leg['T'][0]], [0, 1, leg['T'][1]+leg_dy]]
        V = [apply(T, v) for v in leg['v']]
        L.append(dict(kind='stroke', pts=np.vstack([seg_pts(V[0], V[1], (0, 0), (0, 0), 2), seg_pts(V[1], V[2], (0, 0), (0, 0), 2)[1:]]),
                      w=K.ARM_W, grad=('rad', aff_to_M(leg['gt'], T, (50.5, 75.5)), K.LIMB_STOPS_RAD), shadow=K.LIMB_SHADOW))
    ty = cup_y(u); T = [[1, 0, K.TORSO_X], [0, 1, ty]]
    V = [apply(T, v) for v in K.TORSO_V]; SG = K.TORSO_S; loop = K.TORSO_LOOP; pts = []
    # the region loop lists SEGMENT indices; chain them by shared vertices
    first, second = SG[loop[0]], SG[loop[1]]
    cur = first[0] if first[1] in (second[0], second[1]) else first[1]
    for si in loop:
        a, b, tsx, tsy, tex, tey = SG[si]
        if a == cur: p = seg_pts(V[a], V[b], lin(T, (tsx, tsy)), lin(T, (tex, tey)), 24); cur = b
        else:        assert cur == b; p = seg_pts(V[a], V[b], lin(T, (tsx, tsy)), lin(T, (tex, tey)), 24)[::-1]; cur = a
        pts.append(p[:-1])
    L.append(dict(kind='fill', pts=np.vstack(pts), grad=('rad', aff_to_M(K.TORSO_GT, T, (152, 167)), K.TORSO_STOPS), shadow=K.TORSO_SHADOW))
    return L

def face_layers(u, parts=('eyes', 'brows', 'mouth')):
    """face parts at pose u; the eyes, brows and mouth can be asked for separately so they can run on different timings"""
    i, s = seg_of(u); L = []
    for e in ((0, 1) if 'eyes' in parts else ()):                  # eyes: closed 6-vertex outlines
        pa, pb = to_frame(K.EYE_V[i][e]), to_frame(K.EYE_V[i+1][e]); V, S = lerp_path(pa, pb, s)
        L.append(dict(kind='fill', pts=path_pts(V, S), color=K.EYE_COLOR))
    strokes = []
    if 'brows' in parts: strokes += [(K.BROW_L, K.BROW_COLOR, K.FACE_STROKE), (K.BROW_R, K.BROW_COLOR, K.FACE_STROKE)]
    if 'mouth' in parts: strokes += [(K.MOUTH, K.MOUTH_COLOR, K.FACE_STROKE)]
    for lay, col, wdt in strokes:
        pa = to_frame(lay[i]); pb = match(pa, to_frame(lay[i+1])); V, S = lerp_path(pa, pb, s)
        L.append(dict(kind='stroke', pts=path_pts(V, S), w=wdt, color=col))
    return L

# ---- rasteriser -------------------------------------------------------------------------------------------------------
def mask_of(layer, SC, size):
    m = np.zeros((size, size), np.uint8); P = layer['pts']*SC
    if layer['kind'] == 'fill':
        cv2.fillPoly(m, [np.round(P*16).astype(np.int32)], 255, lineType=cv2.LINE_8, shift=4)
    else:
        r = layer['w']/2*SC
        for a, b in zip(P[:-1], P[1:]):
            cv2.line(m, tuple(np.round(a*16).astype(int)), tuple(np.round(b*16).astype(int)), 255, int(round(2*r)), cv2.LINE_8, 4)
        for p in (P[0], P[-1]) + tuple(P[::6]):
            cv2.circle(m, tuple(np.round(p*16).astype(int)), int(round(r*16)), 255, -1, cv2.LINE_8, 4)
    return m.astype(np.float32)/255

def color_field(layer, SC, size):
    if 'color' in layer:
        return np.ones((size, size, 1), np.float32)*np.array(layer['color'], np.float32)
    kind, M, stops = layer['grad']
    ys, xs = np.mgrid[0:size, 0:size].astype(np.float32); xs = (xs+0.5)/SC; ys = (ys+0.5)/SC
    gx = M[0][0]*xs+M[0][1]*ys+M[0][2]; gy = M[1][0]*xs+M[1][1]*ys+M[1][2]
    t = gx if kind == 'lin' else np.hypot(gx-0.5, gy-0.5)/0.5
    st = np.array(stops, np.float32); t = np.clip(t, st[0, 0], st[-1, 0])
    return np.stack([np.interp(t, st[:, 0], st[:, c]) for c in (1, 2, 3)], -1).astype(np.float32)

def draw(layers, SC=4, size=400, bg=None):
    """returns (rgb float image at scale SC, alpha) of the layers composited in order"""
    S = size*SC; rgb = np.zeros((S, S, 3), np.float32); alpha = np.zeros((S, S), np.float32)
    if bg is not None: rgb[:] = bg; alpha[:] = 1
    for L in layers:
        m = mask_of(L, SC, S); col = color_field(L, SC, S)*np.ones((S, S, 3), np.float32)
        if 'shadow' in L:
            c, rad = L['shadow']; sig = rad/2*SC
            inv = cv2.GaussianBlur(1-m, (0, 0), sig)
            a = (inv*c[3])[..., None]; col = col*(1-a)+np.array(c[:3], np.float32)*a
        m3 = m[..., None]
        rgb = rgb*(1-m3)+col*m3; alpha = alpha*(1-m)+m
    return rgb, alpha
