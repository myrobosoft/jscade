"""Multi-loop sketch extrusions (jcad/0.2): one outer loop (`lines`) plus any number of hole loops (`holes`: lists of lines, arcs and corner fillets
allowed) and circle holes (`circles`), with optional top/bottom edge chamfers/fillets (`edges`). Pure math, no B-Rep kernel: every loop is a stack of
mitred insets joined by strips, the caps are triangulated with the holes bridged into the outline (ear clipping)."""
import math
from .geom import corner_segments, arc_pts

CIRCLE_SEGMENTS = 48

def area(p): return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2

def loop_polygon(lines, q, fillets=None, chamfers=None, n_arc=16):
    pts = []
    for a, b, m in corner_segments(lines, q, fillets, chamfers):
        pts.append(tuple(a))
        if m: pts += arc_pts(a, m, b, n_arc)[:-1]
    return [p for i, p in enumerate(pts) if math.dist(p, pts[i - 1]) > 1e-9]

def circle_polygon(c, r, n=CIRCLE_SEGMENTS): return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]

def validate_loops(outer, holes):
    """Raise ValueError unless every loop is simple, every hole lies inside the outline and holes neither touch nor contain each other."""
    from .cam import _inside
    allp = [outer] + holes
    def edges(p): return [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
    for k, p in enumerate(allp):
        E = edges(p); n = len(E)
        for i in range(n):
            for j in range(i + 2, n):
                if i == 0 and j == n - 1: continue
                if _cross_seg(E[i][0], E[i][1], E[j][0], E[j][1]): raise ValueError("a loop of the sketch crosses itself")
    for k, h in enumerate(holes):
        if not _inside([outer], h[0]): raise ValueError("a hole lies outside the outline")
        for p, q in edges(h):
            for u, v in edges(outer):
                if _cross_seg(p, q, u, v): raise ValueError("a hole touches or crosses the outline")
        for k2 in range(k + 1, len(holes)):
            h2 = holes[k2]
            for p, q in edges(h):
                for u, v in edges(h2):
                    if _cross_seg(p, q, u, v): raise ValueError("a hole touches or crosses another hole")
            if _inside([h], h2[0]) or _inside([h2], h[0]): raise ValueError("a hole lies inside another hole")

def slot_polygon(a, b, r, n=24):
    """Stadium around the segment a-b (CCW): two semicircles of radius r joined by straight sides."""
    th = math.atan2(b[1] - a[1], b[0] - a[0]); pts = []
    for c, start in ((b, th - math.pi / 2), (a, th + math.pi / 2)):
        pts += [(c[0] + r * math.cos(start + math.pi * i / n), c[1] + r * math.sin(start + math.pi * i / n)) for i in range(n + 1)]
    return pts

def sketch_components(spec, q, n_arc=16):
    """[(outer CCW, [holes CW])...]: the main outline and every island (`islands`: extra outer loops), each hole assigned to the INNERMOST outline that contains it
    (an island may stand inside a hole of its parent). With `booleans` the whole material region is first clipped by every boolean (jcad.boolops)."""
    from .cam import _inside
    if spec.get("booleans"):
        from .boolops import evaluate
        outers, holes = evaluate(spec, q)
    else:
        def outer_of(lines):
            p = loop_polygon(lines, q, spec.get("fillets"), spec.get("chamfers"), n_arc); return p if area(p) > 0 else p[::-1]
        outers = [outer_of(spec["lines"])] + [outer_of(l) for l in spec.get("islands") or []]
        holes = []
        for h in spec.get("holes") or []:
            p = loop_polygon(h, q, spec.get("fillets"), spec.get("chamfers"), n_arc); holes.append(p if area(p) < 0 else p[::-1])
        for c in spec.get("circles") or []: holes.append(circle_polygon(q[c["c"]], float(c["r"]))[::-1])
        for sl in spec.get("slots") or []: holes.append(slot_polygon(q[sl["a"]], q[sl["b"]], float(sl["r"]))[::-1])
    # outlines may be nested only as islands INSIDE a hole of their parent (the innermost outline that contains them)
    for i in range(len(outers)):
        for j in range(i + 1, len(outers)):
            A, B = outers[i], outers[j]
            for k in range(len(A)):
                for m in range(len(B)):
                    if _cross_seg(A[k], A[(k + 1) % len(A)], B[m], B[(m + 1) % len(B)]): raise ValueError("an island touches or crosses another outline")
    def owner(pt, exclude=None):
        cands = [k for k, o in enumerate(outers) if k != exclude and _inside([o], pt)]
        return min(cands, key=lambda k: abs(area(outers[k]))) if cands else None
    parents = [None if k == 0 else owner(outers[k][0], k) for k in range(len(outers))]
    if outers and owner(outers[0][0], 0) is not None: raise ValueError("an island cannot lie inside another outline")                 # the main outline is the outermost
    groups = [[] for _ in outers]
    for hp in holes:
        k = owner(hp[0])
        if k is None: raise ValueError("a hole lies outside the outline")
        groups[k].append(hp)
    for k, par in enumerate(parents):                    # a nested island must sit fully inside one hole of its parent
        if par is None: continue
        if not any(_inside([hp], outers[k][0]) and not any(_cross_seg(outers[k][i], outers[k][(i + 1) % len(outers[k])], hp[m], hp[(m + 1) % len(hp)]) for i in range(len(outers[k])) for m in range(len(hp))) for hp in groups[par]):
            raise ValueError("an island cannot lie inside another outline")
    comps = list(zip(outers, groups))
    for outer, hs in comps: validate_loops(outer, hs)
    return comps

def sketch_polygons(spec, q, n_arc=16):
    """(outer CCW, [holes CW]) of a sketch_extrude: tessellated lines/arcs/fillets of the outline, the `holes` loops and the `circles`."""
    outer = loop_polygon(spec["lines"], q, spec.get("fillets"), spec.get("chamfers"), n_arc)
    if area(outer) < 0: outer = outer[::-1]
    holes = []
    for h in spec.get("holes") or []:
        p = loop_polygon(h, q, spec.get("fillets"), spec.get("chamfers"), n_arc)
        holes.append(p if area(p) < 0 else p[::-1])
    for c in spec.get("circles") or []: holes.append(circle_polygon(q[c["c"]], float(c["r"]))[::-1])
    for sl in spec.get("slots") or []: holes.append(slot_polygon(q[sl["a"]], q[sl["b"]], float(sl["r"]))[::-1])
    validate_loops(outer, holes)
    return outer, holes

def inset(poly, d):
    """Mitred inset of a polygon by d towards the material (left of every edge: CCW outer loops shrink, CW hole loops grow). Vertex count preserved."""
    n = len(poly); nrm = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]; L = math.dist(a, b); nrm.append((-(b[1] - a[1]) / L, (b[0] - a[0]) / L))
    out = []
    for i in range(n):
        n1, n2 = nrm[i - 1], nrm[i]; k = 1 + n1[0] * n2[0] + n1[1] * n2[1]
        if k < 1e-6: raise ValueError("edge size too large for a sharp corner")
        out.append((poly[i][0] + (n1[0] + n2[0]) / k * d, poly[i][1] + (n1[1] + n2[1]) / k * d))
    for i in range(n):
        a, b, c, e = poly[i], poly[(i + 1) % n], out[i], out[(i + 1) % n]
        if (b[0] - a[0]) * (e[0] - c[0]) + (b[1] - a[1]) * (e[1] - c[1]) <= 0: raise ValueError("edge size too large for this outline")
    return out

def ear_clip(poly, idx=None):
    """Triangles (index triples into `poly`, CCW) of a simple or weakly simple (hole bridges) CCW cycle given by `idx`."""
    idx = list(range(len(poly))) if idx is None else list(idx); tris = []
    cross = lambda a, b, c: (poly[b][0] - poly[a][0]) * (poly[c][1] - poly[a][1]) - (poly[b][1] - poly[a][1]) * (poly[c][0] - poly[a][0])
    def inside(p, a, b, c): return cross(a, b, p) > 1e-12 and cross(b, c, p) > 1e-12 and cross(c, a, p) > 1e-12
    while len(idx) > 3:
        best = None; n = len(idx)
        for k in range(n):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % n]
            if cross(a, b, c) > 1e-12 and not any(inside(o, a, b, c) for o in idx if o not in (a, b, c)): best = (k, a, b, c); break
        if best is None:
            k = max(range(n), key=lambda k: cross(idx[k - 1], idx[k], idx[(k + 1) % n])); best = (k, idx[k - 1], idx[k], idx[(k + 1) % n])
        tris.append(best[1:]); idx.pop(best[0])
    tris.append(tuple(idx)); return tris

def _cross_seg(p, q, r, s):       # do segments pq and rs intersect (touching counts)?
    d = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2, d3, d4 = d(r, s, p), d(r, s, q), d(p, q, r), d(p, q, s)
    if ((d1 > 1e-12 and d2 < -1e-12) or (d1 < -1e-12 and d2 > 1e-12)) and ((d3 > 1e-12 and d4 < -1e-12) or (d3 < -1e-12 and d4 > 1e-12)): return True
    on = lambda a, b, c: abs(d(a, b, c)) <= 1e-12 and min(a[0], b[0]) - 1e-12 <= c[0] <= max(a[0], b[0]) + 1e-12 and min(a[1], b[1]) - 1e-12 <= c[1] <= max(a[1], b[1]) + 1e-12
    return on(r, s, p) or on(r, s, q) or on(p, q, r) or on(p, q, s)

def triangulate(outer, holes):
    """Triangles over the combined vertex list outer + holes[0] + holes[1] + ... (CCW outer, CW holes): holes are bridged into the outline, then ear clipped."""
    from .cam import _inside
    pts = list(outer) + [p for h in holes for p in h]; off = [len(outer)]
    for h in holes: off.append(off[-1] + len(h))
    merged = list(range(len(outer))); bridges = []
    edges = [(i, (i + 1) % len(outer)) for i in range(len(outer))]
    for k, h in enumerate(holes): edges += [(off[k] + i, off[k] + (i + 1) % len(h)) for i in range(len(h))]
    for k in sorted(range(len(holes)), key=lambda k: -max(p[0] for p in holes[k])):
        hidx = list(range(off[k], off[k] + len(holes[k]))); cand = []
        for a in hidx:
            for j, b in enumerate(merged): cand.append((math.dist(pts[a], pts[b]), a, j, b))
        cand.sort(); done = False
        for _, a, j, b in cand:
            ok = True; mid = ((pts[a][0] + pts[b][0]) / 2, (pts[a][1] + pts[b][1]) / 2)
            for u, v in edges + bridges:
                if a in (u, v) or b in (u, v): continue
                if _cross_seg(pts[a], pts[b], pts[u], pts[v]): ok = False; break
            if ok and _inside([[pts[i] for i in merged]], mid):
                i = hidx.index(a); merged = merged[:j + 1] + hidx[i:] + hidx[:i + 1] + [merged[j]] + merged[j + 1:]; bridges.append((a, b)); done = True; break
        if not done: raise ValueError("a hole touches or crosses the outline or another hole")
    return ear_clip(pts, merged)

def rings(spec, steps=16):
    """[(z, offset)] from bottom to top: the profile of the rounded/bevelled edges."""
    H = spec["depth"]; e = spec.get("edges") or {}
    def prof(f):
        s = float(f["size"])
        if f.get("kind") == "fillet": return [(s * (1 - math.cos(math.pi / 2 * i / steps)), s * (1 - math.sin(math.pi / 2 * i / steps))) for i in range(steps + 1)]
        return [(0.0, s), (s, 0.0)]
    out = []; bot, top = e.get("bottom"), e.get("top")
    if bot and float(bot.get("size", 0)) > 0: out += [(-H / 2 + rise, d) for rise, d in prof(bot)]
    else: out.append((-H / 2, 0.0))
    if top and float(top.get("size", 0)) > 0: out += [(H / 2 - rise, d) for rise, d in reversed(prof(top))]
    else: out.append((H / 2, 0.0))
    out = [p for i, p in enumerate(out) if i == 0 or abs(p[0] - out[i - 1][0]) > 1e-9 or abs(p[1] - out[i - 1][1]) > 1e-9]
    if any(b[0] < a[0] - 1e-9 for a, b in zip(out, out[1:])): raise ValueError("top and bottom edge sizes overlap: reduce them or increase the depth")
    return out

def extrude_mesh(spec, q, steps=16):
    """jcad.backend_mesh.Mesh of a sketch_extrude with holes, islands and/or rounded edges (closed, outward oriented)."""
    from .backend_mesh import Mesh
    comps = sketch_components(spec, q); R = rings(spec, steps); m = Mesh()
    for outer, holes in comps:
        loops = [outer] + holes; ring_ids = []; top_polys = bot_polys = None
        for z, d in R:
            polys = [lp if d == 0 else inset(lp, d) for lp in loops]
            if top_polys is None: bot_polys = polys
            top_polys = polys; ring_ids.append([m.loop([(x, y, z) for x, y in p]) for p in polys])
        for k in range(len(R) - 1):
            for li in range(len(loops)): m.strip(ring_ids[k][li], ring_ids[k + 1][li])
        if area(top_polys[0]) - sum(abs(area(h)) for h in top_polys[1:]) <= 1e-9: raise ValueError("edge size too large for this outline")
        for polys, ids, flip in ((top_polys, ring_ids[-1], False), (bot_polys, ring_ids[0], True)):
            flat = [i for l in ids for i in l]
            for tri in triangulate(polys[0], polys[1:]):
                t = tuple(flat[i] for i in tri); m.t.append((t[0], t[2], t[1]) if flip else t)
    return m
