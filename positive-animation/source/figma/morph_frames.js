// Figma Plugin API script (run through the Figma MCP `use_figma` tool).
//
// Builds in-between frames for the trophy character by interpolating the REAL vector layers of three
// key frames (1 = rest, 2 = mid-raise, 3 = arms up): vertex positions, bezier handles, stroke weights
// and paints. It was run on duplicates of frame 1 so the original key frames are never modified.
//
// How it works
//   * every layer is read in frame coordinates (relativeTransform applied) so rotated / mirrored layers line up
//   * 2-vertex strokes (brows) are re-oriented so start/end match across key frames (fixes collapsing brows)
//   * arms and brows between key 2 and key 3 use a "turtle" morph: the stroke is resampled by arc length and
//     its segment LENGTH and TURNING ANGLE are interpolated, so a curve that flips direction swings instead of
//     collapsing (plain vertex lerp makes the arm vanish)
//   * gradient colours are locked to key frame 1 (frame 3's legs/arms/torso use a darker first stop)
//
// Fill in the node ids of YOUR file below before running. Ids shown are from the original working file.

const KEYS = {            // [frame 1 (rest), frame 2 (mid), frame 3 (arms up)]
  'torso':      ['15805:1898', '15805:1912', '15805:1826'],
  'left-leg':   ['15805:1896', '15805:1910', '15805:1824'],
  'right-leg':  ['15805:1897', '15805:1911', '15805:1825'],
  'left-arm':   ['15805:1895', '15808:1948', '15805:1822'],
  'right-arm':  ['15805:1894', '15808:1950', '15805:1823'],
  'right-eye':  ['15805:1900', '15805:1914', '15805:1830'],
  'left-eye':   ['15805:1901', '15805:1915', '15805:1831'],
  'left-brow':  ['15805:1903', '15805:1917', '15805:1827'],
  'right-brow': ['15805:1904', '15805:1918', '15805:1828'],
  'mouth':      ['15805:1902', '15805:1916', '15805:1832'],
};
// target frames: duplicates of frame 1, one per in-between pose
const IDS = { /* 'raise 01': '<frame id>', ... */ };
// per-frame pose: a / b = key indices (0,1,2) and u = 0..1 between them; L / R override the two arms
const spec = {};
const easeIO = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
for (let j = 1; j <= 15; j++) {                       // arms raise, eased, one distinct pose per video frame (16 frames)
  const s = 2 * easeIO(j / 16);
  spec['raise ' + String(j).padStart(2, '0')] = { all: s <= 1 + 1e-9 ? { a: 0, b: 1, u: Math.min(s, 1) } : { a: 1, b: 2, u: s - 1 } };
}
for (let k = 1; k <= 16; k++) {                       // waving: arms alternate between "up" and "half way" (16 phases)
  const ph = 2 * Math.PI * (k - 1) / 16;
  spec['wave ' + String(k).padStart(2, '0')] = {
    all: { a: 2, b: 2, u: 0 },
    L: { a: 1, b: 2, u: 0.81 + 0.19 * Math.cos(ph) },
    R: { a: 1, b: 2, u: 0.81 + 0.19 * Math.cos(ph + Math.PI) },
  };
}
const TURTLE = { 'left-arm': 32, 'right-arm': 32, 'left-brow': 14, 'right-brow': 14 };

const tp = (T, x, y) => ({ x: T[0][0] * x + T[0][1] * y + T[0][2], y: T[1][0] * x + T[1][1] * y + T[1][2] });
const tv = (T, x, y) => ({ x: T[0][0] * x + T[0][1] * y, y: T[1][0] * x + T[1][1] * y });
const L = (a, b, u) => a + (b - a) * u;
const lp = (a, b, u) => ({ x: L(a.x, b.x, u), y: L(a.y, b.y, u) });

async function extract(id) {
  const n = await figma.getNodeByIdAsync(id);
  if (!n || n.type !== 'VECTOR') throw new Error('bad key node ' + id);
  const T = n.relativeTransform, vn = n.vectorNetwork;
  const verts = vn.vertices.map((v) => ({ ...v, ...tp(T, v.x, v.y) }));
  const segs = vn.segments.map((s) => ({
    start: s.start, end: s.end,
    ts: tv(T, (s.tangentStart || { x: 0 }).x || 0, (s.tangentStart || { y: 0 }).y || 0),
    te: tv(T, (s.tangentEnd || { x: 0 }).x || 0, (s.tangentEnd || { y: 0 }).y || 0),
  }));
  return { verts, segs, regions: vn.regions || [], sw: n.strokeWeight, fills: n.fills, strokes: n.strokes };
}
function rev2(d) { return { ...d, verts: [d.verts[1], d.verts[0]], segs: [{ start: 0, end: 1, ts: d.segs[0].te, te: d.segs[0].ts }] }; }
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
function orient(A, B) {                                 // flip a 2-vertex stroke if that makes its endpoints match A better
  if (A.verts.length !== 2 || B.verts.length !== 2) return B;
  const c = dist(A.verts[0], B.verts[0]) + dist(A.verts[1], B.verts[1]);
  const R = rev2(B);
  const cr = dist(A.verts[0], R.verts[0]) + dist(A.verts[1], R.verts[1]);
  return cr < c ? R : B;
}
function morph(a, b, u) {                               // plain interpolation of vertices + bezier handles
  return {
    verts: a.verts.map((v, i) => ({ ...v, x: L(v.x, b.verts[i].x, u), y: L(v.y, b.verts[i].y, u) })),
    segs: a.segs.map((s, i) => ({ start: s.start, end: s.end, ts: lp(s.ts, b.segs[i].ts, u), te: lp(s.te, b.segs[i].te, u) })),
    regions: a.regions, sw: L(a.sw, b.sw, u),
  };
}
function sample(d, N) {                                 // evaluate the beziers and resample by arc length into N+1 points
  const dense = [];
  d.segs.forEach((s, si) => {
    const P0 = d.verts[s.start], P1 = d.verts[s.end];
    const c1 = { x: P0.x + s.ts.x, y: P0.y + s.ts.y }, c2 = { x: P1.x + s.te.x, y: P1.y + s.te.y };
    for (let k = si === 0 ? 0 : 1; k <= 60; k++) {
      const t = k / 60, m = 1 - t;
      dense.push({
        x: m * m * m * P0.x + 3 * m * m * t * c1.x + 3 * m * t * t * c2.x + t * t * t * P1.x,
        y: m * m * m * P0.y + 3 * m * m * t * c1.y + 3 * m * t * t * c2.y + t * t * t * P1.y,
      });
    }
  });
  const cum = [0];
  for (let i = 1; i < dense.length; i++) cum.push(cum[i - 1] + Math.hypot(dense[i].x - dense[i - 1].x, dense[i].y - dense[i - 1].y));
  const tot = cum[cum.length - 1], out = [];
  let j = 0;
  for (let i = 0; i <= N; i++) {
    const target = tot * i / N;
    while (j < cum.length - 2 && cum[j + 1] < target) j++;
    const f = (target - cum[j]) / Math.max(cum[j + 1] - cum[j], 1e-9);
    out.push(lp(dense[j], dense[j + 1], Math.min(Math.max(f, 0), 1)));
  }
  return out;
}
function polar(pts) {
  const l = [], th = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const dx = pts[i + 1].x - pts[i].x, dy = pts[i + 1].y - pts[i].y;
    l.push(Math.hypot(dx, dy));
    let t = Math.atan2(dy, dx);
    if (i > 0) t += 2 * Math.PI * Math.round((th[i - 1] - t) / (2 * Math.PI));
    th.push(t);
  }
  return { l, th };
}
function turtle(a, b, u, N) {                           // interpolate segment length + turning angle (a whip, not a collapse)
  const pa = sample(a, N), pb = sample(b, N);
  const A = polar(pa), B = polar(pb);
  const sh = 2 * Math.PI * Math.round((A.th[0] - B.th[0]) / (2 * Math.PI));
  B.th = B.th.map((t) => t + sh);
  let cur = lp(pa[0], pb[0], u);
  const pts = [cur];
  for (let i = 0; i < N; i++) {
    const l = L(A.l[i], B.l[i], u), t = L(A.th[i], B.th[i], u);
    cur = { x: cur.x + l * Math.cos(t), y: cur.y + l * Math.sin(t) };
    pts.push(cur);
  }
  const st = a.verts[0];
  return {
    verts: pts.map((p) => ({ x: p.x, y: p.y, strokeCap: st.strokeCap || 'ROUND', strokeJoin: 'ROUND', cornerRadius: 0 })),
    segs: pts.slice(1).map((_, i) => ({ start: i, end: i + 1, ts: { x: 0, y: 0 }, te: { x: 0, y: 0 } })),
    regions: [], sw: L(a.sw, b.sw, u), round: true,
  };
}

const data = {};
for (const [name, ids] of Object.entries(KEYS)) {
  const arr = [];
  for (const id of ids) arr.push(await extract(id));
  arr[1] = orient(arr[0], arr[1]);
  arr[2] = orient(arr[1], arr[2]);
  data[name] = arr;
}
const done = [], errors = [];
for (const [fname, fid] of Object.entries(IDS)) {
  const frame = await figma.getNodeByIdAsync(fid);
  if (!frame || frame.type !== 'FRAME') { errors.push('no frame ' + fname); continue; }
  for (const name of Object.keys(KEYS)) {
    const node = frame.findOne((n) => n.name === name && n.type === 'VECTOR');
    if (!node) { errors.push(fname + ': missing ' + name); continue; }
    const sp = spec[fname];
    const ps = (name === 'left-arm' && sp.L) || (name === 'right-arm' && sp.R) || sp.all;
    const A = data[name][ps.a], B = data[name][ps.b], K0 = data[name][0];
    let m;
    if (TURTLE[name] && ps.a === 1 && ps.b === 2) m = turtle(A, B, ps.u, TURTLE[name]);
    else if (TURTLE[name] && ps.a === ps.b && name.endsWith('-arm')) m = turtle(A, A, 0, TURTLE[name]);
    else m = morph(A, B, ps.u);
    node.relativeTransform = [[1, 0, 0], [0, 1, 0]];
    await node.setVectorNetworkAsync({
      vertices: m.verts.map((v) => ({ ...v })),
      segments: m.segs.map((s) => ({ start: s.start, end: s.end, tangentStart: s.ts, tangentEnd: s.te })),
      regions: m.regions,
    });
    node.strokeWeight = m.sw;
    if (m.round) node.strokeJoin = 'ROUND';
    // paints: always key-frame-1 colours; arms may animate only the gradient placement
    for (const prop of ['fills', 'strokes']) {
      const p0 = K0[prop];
      if (!p0 || p0.length === 0) continue;
      if (name.endsWith('-arm') && p0[0].type.startsWith('GRADIENT') && A[prop][0].type === p0[0].type) {
        node[prop] = p0.map((p, i) => ({ ...p, gradientTransform: A[prop][i].gradientTransform }));
      } else node[prop] = p0.map((p) => p);
    }
  }
  done.push(fname);
}
return { done: done.length, errors };
