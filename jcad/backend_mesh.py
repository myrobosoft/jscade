"""Dependency-free mesh backend: JCAD -> triangle mesh -> binary STL.
Needs only the Python standard library (scipy only for 'sketch_extrude')."""
import math, struct
from .gears import spur_profile
from .geom import arc_pts, corner_segments

class Mesh:
    def __init__(s): s.v = []; s.t = []
    def vertex(s, p): s.v.append(tuple(map(float, p))); return len(s.v) - 1
    def loop(s, pts): i = len(s.v); s.v += [tuple(map(float, p)) for p in pts]; return list(range(i, i + len(pts)))
    def strip(s, A, B):
        n = len(A)
        for i in range(n):
            j = (i + 1) % n; s.t += [(A[i], A[j], B[j]), (A[i], B[j], B[i])]
    def fan(s, c, L, up=True):
        n = len(L)
        for i in range(n):
            j = (i + 1) % n; s.t.append((c, L[i], L[j]) if up else (c, L[j], L[i]))
    def volume(s):
        t = 0
        for a, b, c in s.t:
            (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = s.v[a], s.v[b], s.v[c]
            t += x1 * (y2 * z3 - z2 * y3) - y1 * (x2 * z3 - z2 * x3) + z1 * (x2 * y3 - y2 * x3)
        return t / 6

def _circle(r, n=64): return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]

def _extrude(outer, h, hole_r=None):
    m = Mesh(); z0, z1 = -h / 2, h / 2
    ob = m.loop([(x, y, z0) for x, y in outer]); ot = m.loop([(x, y, z1) for x, y in outer]); m.strip(ob, ot)
    if hole_r:
        ang = [math.atan2(y, x) for x, y in outer]
        hb = m.loop([(hole_r * math.cos(a), hole_r * math.sin(a), z0) for a in ang])
        ht = m.loop([(hole_r * math.cos(a), hole_r * math.sin(a), z1) for a in ang])
        m.strip(ht, hb); m.strip(ot, ht); m.strip(hb, ob)
    else:  # fan caps: valid for polygons star-shaped about their centroid
        cx = sum(x for x, _ in outer) / len(outer); cy = sum(y for _, y in outer) / len(outer)
        m.fan(m.vertex((cx, cy, z1)), ot, True); m.fan(m.vertex((cx, cy, z0)), ob, False)
    return m

def _lathe(profile, n=48):
    m = Mesh(); rings = [m.loop([(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]) for z, r in profile]
    for a, b in zip(rings, rings[1:]): m.strip(a, b)
    m.fan(m.vertex((0, 0, profile[0][0])), rings[0], False); m.fan(m.vertex((0, 0, profile[-1][0])), rings[-1], True)
    return m

def _sphere(R, nseg=48, nlat=24):
    m = Mesh(); S = m.vertex((0, 0, -R)); rings = [m.loop([(R * math.sin(math.pi * k / nlat) * math.cos(2 * math.pi * i / nseg), R * math.sin(math.pi * k / nlat) * math.sin(2 * math.pi * i / nseg), -R * math.cos(math.pi * k / nlat)) for i in range(nseg)]) for k in range(1, nlat)]
    N = m.vertex((0, 0, R)); m.fan(S, rings[0], False)
    for a, b in zip(rings, rings[1:]): m.strip(a, b)
    m.fan(N, rings[-1], True); return m

def _cone(r1, r2, h, n=48):
    if r1 > 0 and r2 > 0: return _lathe([(-h / 2, r1), (h / 2, r2)], n)
    if r1 <= 0 and r2 <= 0: raise ValueError("cone needs r1 > 0 or r2 > 0")
    big, zb, za = (r1, -h / 2, h / 2) if r1 > 0 else (r2, h / 2, -h / 2)
    m = Mesh(); ring = m.loop([(big * math.cos(2 * math.pi * i / n), big * math.sin(2 * math.pi * i / n), zb) for i in range(n)]); apex = m.vertex((0, 0, za)); cap = m.vertex((0, 0, zb))
    m.fan(cap, ring, zb > 0)
    for i in range(n):
        j = (i + 1) % n; m.t.append((ring[i], ring[j], apex) if r1 > 0 else (ring[j], ring[i], apex))
    return m

def _torus(R, r, nu=48, nv=24):
    m = Mesh(); g = [[m.vertex(((R + r * math.cos(2 * math.pi * j / nv)) * math.cos(2 * math.pi * i / nu), (R + r * math.cos(2 * math.pi * j / nv)) * math.sin(2 * math.pi * i / nu), r * math.sin(2 * math.pi * j / nv))) for j in range(nv)] for i in range(nu)]
    for i in range(nu):
        for j in range(nv):
            a, b, c, d = g[i][j], g[(i + 1) % nu][j], g[(i + 1) % nu][(j + 1) % nv], g[i][(j + 1) % nv]; m.t += [(a, b, c), (a, c, d)]
    return m

def _xf(m, pos, rot):
    o = Mesh(); o.v = [tuple(c + d for c, d in zip(_rot(p, rot), pos)) for p in m.v]; o.t = list(m.t); return o

def part_mesh(s, lib=None, _d=0):
    t = s["type"]
    if _d > 16: raise ValueError("boolean nesting too deep (cycle?)")
    if t == "box":
        x, y, z = s["size"]; m = _extrude([(-x / 2, -y / 2), (x / 2, -y / 2), (x / 2, y / 2), (-x / 2, y / 2)], z)
    elif t == "cylinder": m = _extrude(_circle(s["r"]), s["h"])
    elif t == "bearing": m = _extrude(_circle(s["od"] / 2), s["w"], s["id"] / 2)
    elif t == "spur_gear":
        b = s.get("bore"); m = _extrude(spur_profile(s["module"], int(s["teeth"]), backlash=s.get("backlash", 0.0)), s["width"], b / 2 if b else None)
    elif t == "hex_nut":
        R = s["s"] / math.sqrt(3); c = [(R * math.cos(i * math.pi / 3), R * math.sin(i * math.pi / 3)) for i in range(7)]
        m = _extrude([(c[i][0] + (c[i + 1][0] - c[i][0]) * j / 8, c[i][1] + (c[i + 1][1] - c[i][1]) * j / 8) for i in range(6) for j in range(8)], s["h"], s["hole"] / 2)
    elif t == "stl":
        from . import stl; m = stl.load(s["file"], s.get("scale", 1.0))
    elif t == "sphere": m = _sphere(s["r"])
    elif t == "cone": m = _cone(s["r1"], s["r2"], s["h"])
    elif t == "torus": m = _torus(s["R"], s["r"])
    elif t == "prism": m = _extrude([(s["r"] * math.cos(2 * math.pi * i / s["n"]), s["r"] * math.sin(2 * math.pi * i / s["n"])) for i in range(int(s["n"]))], s["h"])
    elif t == "boolean":   # BSP mesh boolean (jcad.csg): union / cut / intersect, tools in the base part's frame
        from . import csg
        lib = lib or {}; m = csg.boolean_chain(s["op"], part_mesh(lib[s["base"]], lib, _d + 1), [_xf(part_mesh(lib[tl["part"]], lib, _d + 1), tl.get("pos", [0, 0, 0]), tl.get("rot", [0, 0, 0])) for tl in s["tools"]])
    elif t == "turned": m = _lathe(s["profile"])
    elif t == "sketch_extrude" and (s.get("edges") or s.get("holes") or s.get("circles") or s.get("slots") or s.get("islands") or s.get("booleans")):
        from .sketch import solve; from .loops import extrude_mesh; m = extrude_mesh(s, solve(s))
    elif t == "sketch_extrude":
        from .sketch import solve
        q = solve(s); pts = []
        for a_, b_, m_ in corner_segments(s["lines"], q, s.get("fillets"), s.get("chamfers")):
            pts.append(tuple(a_))
            if m_: pts += arc_pts(a_, m_, b_)[:-1]
        if sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) < 0: pts.reverse()
        m = _extrude(pts, s["depth"])
    else: raise ValueError(f"unknown part type '{t}'")
    if m.volume() < 0: m.t = [(a, c, b) for a, b, c in m.t]
    return m

def _rot(p, rot):  # Rx*Ry*Rz (same Euler order as the web viewer)
    x, y, z = p; rx, ry, rz = (math.radians(a) for a in rot)
    c, s = math.cos(rz), math.sin(rz); x, y = c * x - s * y, s * x + c * y
    c, s = math.cos(ry), math.sin(ry); x, z = c * x + s * z, -s * x + c * z
    c, s = math.cos(rx), math.sin(rx); y, z = c * y - s * z, s * y + c * z
    return x, y, z

def instance_triangles(doc):  # doc must be resolved; yields (instance id, triangles in world coordinates)
    cache = {}
    for a in doc["assembly"]:
        m = cache.setdefault(a["part"], part_mesh(doc["parts"][a["part"]], doc["parts"]))
        rot = a.get("rot", [0, 0, 0]); pos = a.get("pos", [0, 0, 0])
        V = [tuple(c + d for c, d in zip(_rot(p, rot), pos)) for p in m.v]
        yield a["id"], [(V[i], V[j], V[k]) for i, j, k in m.t]

def triangles(doc): return [t for _, ts in instance_triangles(doc) for t in ts]

def write_stl(tris, path):
    with open(path, "wb") as f:
        f.write(b"jcad".ljust(80, b" ")); f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            u = [b[i] - a[i] for i in range(3)]; w = [c[i] - a[i] for i in range(3)]
            n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
            L = math.sqrt(sum(x * x for x in n)) or 1.0
            f.write(struct.pack("<12fH", *[x / L for x in n], *a, *b, *c, 0))
