"""Mesh booleans (union / cut / intersect) with BSP trees, after Evan Wallace's csg.js, in pure Python.
Works on triangle meshes (jcad.backend_mesh.Mesh), needs no cadquery. The result is welded and its T-junctions are repaired so it can be
sliced and exported as a closed mesh. Quality caveats: tolerance based (1e-7 mm), coplanar faces are handled but not perfectly: let tools
poke out of the part (through holes should be longer than the part) for clean results."""
import math, sys
sys.setrecursionlimit(max(sys.getrecursionlimit(), 30000))
EPS = 1e-7
FRONT, BACK, COPLANAR, SPANNING = 1, 2, 0, 3
_dot = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

class Plane:
    __slots__ = ("n", "w")
    def __init__(s, n, w): s.n = n; s.w = w
    def flip(s): s.n = (-s.n[0], -s.n[1], -s.n[2]); s.w = -s.w
    def copy(s): return Plane(s.n, s.w)

def plane_of(v):
    nx = ny = nz = 0.0
    for i in range(len(v)):
        a, b = v[i], v[(i + 1) % len(v)]
        nx += (a[1] - b[1]) * (a[2] + b[2]); ny += (a[2] - b[2]) * (a[0] + b[0]); nz += (a[0] - b[0]) * (a[1] + b[1])
    L = math.sqrt(nx * nx + ny * ny + nz * nz)
    if L < 1e-14: return None
    n = (nx / L, ny / L, nz / L); return Plane(n, _dot(n, v[0]))

class Poly:
    __slots__ = ("v", "p")
    def __init__(s, v, p): s.v = v; s.p = p
    def flip(s): s.v.reverse(); s.p.flip()

def _clone(polys): return [Poly(list(p.v), p.p.copy()) for p in polys]

def _split(pl, poly, cf, cb, f, b):
    types = []; pt = 0
    for v in poly.v:
        t = _dot(pl.n, v) - pl.w; ty = BACK if t < -EPS else FRONT if t > EPS else COPLANAR; pt |= ty; types.append(ty)
    if pt == COPLANAR: (cf if _dot(pl.n, poly.p.n) > 0 else cb).append(poly)
    elif pt == FRONT: f.append(poly)
    elif pt == BACK: b.append(poly)
    else:
        fv = []; bv = []; n = len(poly.v)
        for i in range(n):
            j = (i + 1) % n; ti, tj = types[i], types[j]; vi, vj = poly.v[i], poly.v[j]
            if ti != BACK: fv.append(vi)
            if ti != FRONT: bv.append(vi)
            if (ti | tj) == SPANNING:
                d = (vj[0] - vi[0], vj[1] - vi[1], vj[2] - vi[2]); t = (pl.w - _dot(pl.n, vi)) / _dot(pl.n, d)
                v = (vi[0] + d[0] * t, vi[1] + d[1] * t, vi[2] + d[2] * t); fv.append(v); bv.append(v)
        if len(fv) >= 3: f.append(Poly(fv, poly.p.copy()))
        if len(bv) >= 3: b.append(Poly(bv, poly.p.copy()))

class Node:
    __slots__ = ("plane", "front", "back", "polys")
    def __init__(s, polys=None):
        s.plane = None; s.front = None; s.back = None; s.polys = []
        if polys: s.build(polys)
    def invert(s):
        for p in s.polys: p.flip()
        if s.plane: s.plane.flip()
        if s.front: s.front.invert()
        if s.back: s.back.invert()
        s.front, s.back = s.back, s.front
    def clip_polys(s, polys):
        if s.plane is None: return list(polys)
        f = []; b = []
        for p in polys: _split(s.plane, p, f, b, f, b)
        if s.front: f = s.front.clip_polys(f)
        b = s.back.clip_polys(b) if s.back else []
        return f + b
    def clip_to(s, bsp):
        s.polys = bsp.clip_polys(s.polys)
        if s.front: s.front.clip_to(bsp)
        if s.back: s.back.clip_to(bsp)
    def clip2(s, polys):
        """Push polygons through the tree: returns (outside_parts, inside_parts)."""
        of = []; ob = []; st = [(s, polys)]
        while st:
            nd, ps = st.pop()
            if not ps: continue
            if nd.plane is None: of += ps; continue
            f = []; b = []
            for p in ps: _split(nd.plane, p, f, b, f, b)
            if nd.front: st.append((nd.front, f))
            else: of += f
            if nd.back: st.append((nd.back, b))
            else: ob += b
        return of, ob
    def all_polys(s):
        out = list(s.polys)
        if s.front: out += s.front.all_polys()
        if s.back: out += s.back.all_polys()
        return out
    def build(s, polys):
        if not polys: return
        if s.plane is None: s.plane = polys[0].p.copy()
        f = []; b = []
        for p in polys: _split(s.plane, p, s.polys, s.polys, f, b)
        if f:
            if s.front is None: s.front = Node()
            s.front.build(f)
        if b:
            if s.back is None: s.back = Node()
            s.back.build(b)

def union(a, b):
    A = Node(_clone(a)); B = Node(_clone(b)); A.clip_to(B); B.clip_to(A); B.invert(); B.clip_to(A); B.invert(); A.build(B.all_polys()); return A.all_polys()
def subtract(a, b):
    A = Node(_clone(a)); B = Node(_clone(b)); A.invert(); A.clip_to(B); B.clip_to(A); B.invert(); B.clip_to(A); B.invert(); A.build(B.all_polys()); A.invert(); return A.all_polys()
def intersect(a, b):
    A = Node(_clone(a)); B = Node(_clone(b)); A.invert(); B.clip_to(A); B.invert(); A.clip_to(B); B.clip_to(A); A.build(B.all_polys()); A.invert(); return A.all_polys()
OPS = {"union": union, "cut": subtract, "intersect": intersect}

def mesh_polys(m):
    out = []
    for a, b, c in m.t:
        v = [m.v[a], m.v[b], m.v[c]]
        u = (v[1][0] - v[0][0], v[1][1] - v[0][1], v[1][2] - v[0][2]); w = (v[2][0] - v[0][0], v[2][1] - v[0][1], v[2][2] - v[0][2])
        cr = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]); L2 = max(_dot(u, u), _dot(w, w))
        if _dot(cr, cr) < 1e-18 * L2 * L2: continue          # zero-area triangle (e.g. fan triangles on a radial line): its plane would be garbage; the T-junction repair restores the edges
        p = plane_of(v)
        if p: out.append(Poly(v, p))
    return out

def polys_mesh(polys, weld=1e-6):
    """Weld, repair T-junctions (insert vertices that lie on a neighbour's edge) and triangulate without degenerate triangles."""
    from .backend_mesh import Mesh
    m = Mesh(); idx = {}; polys_i = []
    for p in polys:
        loop = []
        for v in p.v:
            k = (round(v[0] / weld), round(v[1] / weld), round(v[2] / weld))
            if k not in idx: idx[k] = len(m.v); m.v.append(tuple(v))
            i = idx[k]
            if not loop or loop[-1] != i: loop.append(i)
        if len(loop) > 1 and loop[0] == loop[-1]: loop.pop()
        if len(loop) >= 3: polys_i.append(loop)
    V = m.v; n = len(V)
    # spatial hash of the vertices (each inserted into every cell its tolerance ball touches) -> only vertices near an edge are tested for lying on it
    lo = [min(v[k] for v in V) for k in range(3)] if V else [0, 0, 0]; hi = [max(v[k] for v in V) for k in range(3)] if V else [1, 1, 1]
    h = max(0.5, max(hi[k] - lo[k] for k in range(3)) / 50); tol = 5e-6; rad = h / 16 + tol; grid = {}; fl = math.floor   # edge samples are h/8 apart, so a vertex on an edge is always within h/16 of a sample
    for i, v in enumerate(V):
        c0 = [int(fl((v[k] - rad) / h)) for k in range(3)]; c1 = [int(fl((v[k] + rad) / h)) for k in range(3)]
        for cx in range(c0[0], c1[0] + 1):
            for cy in range(c0[1], c1[1] + 1):
                for cz in range(c0[2], c1[2] + 1): grid.setdefault((cx, cy, cz), []).append(i)
    cache = {}
    def inside(i, j):
        key = (i, j) if i < j else (j, i)
        if key not in cache:
            a, b = V[key[0]], V[key[1]]; d = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); L2 = _dot(d, d); L = math.sqrt(L2); ns = max(1, int(L / (h / 8)) + 1); cand = set()
            for sidx in range(ns + 1):
                t = sidx / ns; cand.update(grid.get((int(fl((a[0] + d[0] * t) / h)), int(fl((a[1] + d[1] * t) / h)), int(fl((a[2] + d[2] * t) / h))), ()))
            res = []
            for q in cand:
                if q == key[0] or q == key[1]: continue
                p = V[q]; w = (p[0] - a[0], p[1] - a[1], p[2] - a[2]); t = _dot(w, d) / L2
                if 1e-9 < t < 1 - 1e-9:
                    c = (w[0] - d[0] * t, w[1] - d[1] * t, w[2] - d[2] * t)
                    if _dot(c, c) < 2.5e-11: res.append((t, q))
            res.sort(); cache[key] = [q for _, q in res]
        return cache[key] if i < j else cache[key][::-1]
    for loop in polys_i:
        full = []
        for k in range(len(loop)):
            i, j = loop[k], loop[(k + 1) % len(loop)]; full.append(i); full += inside(i, j)
        ring = list(full); nx = ny = nz = 0.0                 # ear clipping (polygons are convex, may carry collinear points): never drops a boundary vertex
        for k in range(len(ring)):
            p, q = V[ring[k]], V[ring[(k + 1) % len(ring)]]; nx += (p[1] - q[1]) * (p[2] + q[2]); ny += (p[2] - q[2]) * (p[0] + q[0]); nz += (p[0] - q[0]) * (p[1] + q[1])
        L = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0; nrm = (nx / L, ny / L, nz / L)
        while len(ring) > 3:
            best = None; nr = len(ring)
            for q in range(nr):
                a_, b_, c_ = V[ring[q - 1]], V[ring[q]], V[ring[(q + 1) % nr]]
                u = (b_[0] - a_[0], b_[1] - a_[1], b_[2] - a_[2]); w = (c_[0] - a_[0], c_[1] - a_[1], c_[2] - a_[2])
                d = _dot((u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]), nrm)
                if d > 1e-12 and (best is None or d > best[0]): best = (d, q)
            q = best[1] if best else 1
            m.t.append((ring[q - 1], ring[q], ring[(q + 1) % nr])); ring.pop(q)
        m.t.append((ring[0], ring[1], ring[2]))
    return m

def _bb(p):
    xs = [v[0] for v in p.v]; ys = [v[1] for v in p.v]; zs = [v[2] for v in p.v]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
def _bbox(polys):
    lo = [1e300] * 3; hi = [-1e300] * 3
    for p in polys:
        for v in p.v:
            for k in range(3): lo[k] = min(lo[k], v[k]); hi[k] = max(hi[k], v[k])
    return lo, hi
def _overlap(p, lo, hi):
    a, b = _bb(p); return all(a[k] <= hi[k] and b[k] >= lo[k] for k in range(3))
def _tris(p):
    return [Poly([p.v[0], p.v[i], p.v[i + 1]], p.p.copy()) for i in range(1, len(p.v) - 1)] if len(p.v) > 3 else [p]
def _mid4(p):
    a, b, c = p.v; m = lambda u, v: ((u[0] + v[0]) / 2, (u[1] + v[1]) / 2, (u[2] + v[2]) / 2); ab, bc, ca = m(a, b), m(b, c), m(c, a)
    return [Poly(list(t), p.p.copy()) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
_RD = (0.0123, 0.0171, 1.0)          # ray direction: tilted so it never runs along box edges or faces
class _Index:
    """Ray parity (point in closed polygon soup) with a 2D grid over the triangles' xy boxes."""
    def __init__(s, polys):
        s.t = []; bx = []
        for p in polys:
            for t in _tris(p):
                v0, v1, v2 = t.v; s.t.append((v0, (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]), (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])))
                bx.append((min(v0[0], v1[0], v2[0]), min(v0[1], v1[1], v2[1]), max(v0[0], v1[0], v2[0]), max(v0[1], v1[1], v2[1])))
        xs0 = min((q[0] for q in bx), default=0); ys0 = min((q[1] for q in bx), default=0); xs1 = max((q[2] for q in bx), default=1); ys1 = max((q[3] for q in bx), default=1)
        s.zmax = max((max(v[2] for v in (t[0], (t[0][0] + t[1][0], t[0][1] + t[1][1], t[0][2] + t[1][2]), (t[0][0] + t[2][0], t[0][1] + t[2][1], t[0][2] + t[2][2]))) for t in s.t), default=0)
        s.h = max(max(xs1 - xs0, ys1 - ys0) / max(8, int(math.sqrt(len(s.t)) * 2)), 1e-6); s.g = {}
        for i, q in enumerate(bx):
            for cx in range(int(math.floor(q[0] / s.h)), int(math.floor(q[2] / s.h)) + 1):
                for cy in range(int(math.floor(q[1] / s.h)), int(math.floor(q[3] / s.h)) + 1): s.g.setdefault((cx, cy), []).append(i)
    def inside(s, pt):
        tmax = max(s.zmax - pt[2], 0) + 1.0; x1 = pt[0] + _RD[0] * tmax; y1 = pt[1] + _RD[1] * tmax; cand = set()
        for cx in range(int(math.floor(min(pt[0], x1) / s.h)), int(math.floor(max(pt[0], x1) / s.h)) + 1):
            for cy in range(int(math.floor(min(pt[1], y1) / s.h)), int(math.floor(max(pt[1], y1) / s.h)) + 1): cand.update(s.g.get((cx, cy), ()))
        hits = 0; D = _RD
        for i in cand:
            v0, e1, e2 = s.t[i]
            pv = (D[1] * e2[2] - D[2] * e2[1], D[2] * e2[0] - D[0] * e2[2], D[0] * e2[1] - D[1] * e2[0]); det = e1[0] * pv[0] + e1[1] * pv[1] + e1[2] * pv[2]
            if abs(det) < 1e-14: continue
            f = 1.0 / det; tv = (pt[0] - v0[0], pt[1] - v0[1], pt[2] - v0[2]); u = f * (tv[0] * pv[0] + tv[1] * pv[1] + tv[2] * pv[2])
            if u < 0 or u > 1: continue
            q = (tv[1] * e1[2] - tv[2] * e1[1], tv[2] * e1[0] - tv[0] * e1[2], tv[0] * e1[1] - tv[1] * e1[0]); v = f * (D[0] * q[0] + D[1] * q[1] + D[2] * q[2])
            if v < 0 or u + v > 1: continue
            if f * (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) > 1e-9: hits += 1
        return hits % 2 == 1
def _centroid(p):
    n = len(p.v); return (sum(v[0] for v in p.v) / n, sum(v[1] for v in p.v) / n, sum(v[2] for v in p.v) / n)

def _coplanar(near, b):
    for p in b:
        n = p.p.n; w = p.p.w; lo, hi = _bb(p)
        for q in near:
            c = _dot(n, q.p.n)
            if abs(c) > 1 - 1e-9 and abs(w - c * q.p.w) < 1e-6 and _overlap(q, lo, hi): return True
    return False
def _grow(b, k):
    lo, hi = _bbox(b); c = [(lo[i] + hi[i]) / 2 for i in range(3)]; out = []
    for p in b:
        v = [tuple(c[i] + (x[i] - c[i]) * (1 + k) for i in range(3)) for x in p.v]; pl = plane_of(v)
        out.append(Poly(v, pl) if pl else p)
    return out

def apply(op, a, b):
    """a OP b on polygon lists (both closed). Only the part of `a` near b's bounding box is cut by b's BSP (big faces are tiled around the tool, so
    repeated operations stay local). The pieces of b are cut along a's near surface by a's BSP, and each piece is classified inside/outside the WHOLE
    of a by ray parity: a partial BSP of a would not be a closed boundary and would misclassify them."""
    if not a: return list(b) if op == "union" else []
    if not b: return list(a) if op != "intersect" else []
    lo, hi = _bbox(b); size = max(hi[k] - lo[k] for k in range(3)); pad = 1e-6 + 1e-6 * size
    lo = [x - pad for x in lo]; hi = [x + pad for x in hi]; near = []; far = []; stack = []
    for p in a: stack += _tris(p)
    while stack:
        p = stack.pop()
        if not _overlap(p, lo, hi): far.append(p); continue
        e = max(math.dist(p.v[i], p.v[(i + 1) % 3]) for i in range(3))
        if e > 1.5 * size and len(p.v) == 3: stack += _mid4(p)
        else: near.append(p)
    if _coplanar(near, b): b = _grow(b, 1e-5)               # faces flush with each other are ambiguous for any boolean: nudge the tool out by ~1e-5 relative (invisible, but exact classification)
    idx = _Index(a)
    if not near:                                           # b never touches a's surface: entirely inside or entirely outside
        inside = idx.inside(b[0].v[0])
        if op == "cut": return far + (_clone_flipped(b) if inside else [])
        if op == "union": return far if inside else far + _clone(b)
        return _clone(b) if inside else []
    a_out, a_in = Node(_clone(b)).clip2(_clone(near))
    frags = Node(_clone(near)).clip2(_clone(b)); frags = frags[0] + frags[1]
    b_in = []; b_out = []
    for f in frags: (b_in if idx.inside(_centroid(f)) else b_out).append(f)
    if op == "cut":
        for p in b_in: p.flip()
        return far + a_out + b_in
    if op == "union": return far + a_out + b_out
    return a_in + b_in
def _clone_flipped(b):
    c = _clone(b)
    for p in c: p.flip()
    return c

def boolean_chain(op, base, tools):
    """base: Mesh; tools: list of Mesh. Applies the operation tool by tool on polygons, welds once at the end."""
    polys = getattr(base, "polys", None) or mesh_polys(base)     # a boolean result keeps its clean convex polygons: re-deriving them from slivers would be inaccurate
    for t in tools: polys = apply(op, polys, mesh_polys(t))
    m = polys_mesh(polys); m.polys = polys; return m
def boolean_mesh(op, a, b): return boolean_chain(op, a, [b])
