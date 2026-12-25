import math, pathlib, time
from jcad import backend_mesh as bm, csg, model
def wt(m):
    E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]; S = set(E); return len(S) == len(E) and all((b, a) in S for a, b in S)
def poly_area(n, r): return n / 2 * r * r * math.sin(2 * math.pi / n)
def clip_area(P, lo, hi):   # area of polygon P clipped to the square [lo,hi]^2 (Sutherland-Hodgman)
    def clip(poly, inside, inter):
        out = []
        for i in range(len(poly)):
            a, b = poly[i - 1], poly[i]
            if inside(b):
                if not inside(a): out.append(inter(a, b))
                out.append(b)
            elif inside(a): out.append(inter(a, b))
        return out
    X = lambda x0: (lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0]))); Y = lambda y0: (lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0))
    for ins, it in ((lambda p: p[0] >= lo, X(lo)), (lambda p: p[0] <= hi, X(hi)), (lambda p: p[1] >= lo, Y(lo)), (lambda p: p[1] <= hi, Y(hi))): P = clip(P, ins, it)
    return abs(sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P)))) / 2 if len(P) > 2 else 0
def M(spec, lib=None): return bm.part_mesh(spec, lib)
def test_cut_union_intersect_volumes_and_watertightness():
    box = M({"type": "box", "size": [40, 30, 10]}); cyl = M({"type": "cylinder", "r": 4, "h": 20}); A = poly_area(64, 4)
    r = csg.boolean_mesh("cut", box, cyl); assert wt(r) and abs(r.volume() - (12000 - A * 10)) < 1e-6        # tool pokes out of both faces: exact
    b2 = bm._xf(M({"type": "box", "size": [20, 20, 10]}), [15, 5, 0], [0, 0, 0])            # overlaps the first box in a 15 x 20 x 10 region (x 5..25 is inside -20..20 only up to 20)
    ov = (20 - 5) * 20 * 10; u = csg.boolean_mesh("union", box, b2); assert wt(u) and abs(u.volume() - (12000 + 4000 - ov)) < 0.1, (u.volume(), 12000 + 4000 - ov)       # flush top/bottom faces: tool nudged by 1e-5 relative
    i = csg.boolean_mesh("intersect", box, b2); assert wt(i) and abs(i.volume() - ov) < 0.1
    sq = M({"type": "box", "size": [12, 12, 10]}); cy = M({"type": "cylinder", "r": 8, "h": 20}); ci = csg.boolean_mesh("intersect", sq, cy)
    pts = [(8 * math.cos(2 * math.pi * k / 64), 8 * math.sin(2 * math.pi * k / 64)) for k in range(64)]
    assert wt(ci) and abs(ci.volume() - clip_area(pts, -6, 6) * 10) < 1e-6                     # independent polygon-clipping check
def test_boolean_parts_in_the_mesh_backend_holes_counterbore_nesting():
    lib = {"plate": {"type": "box", "size": [60, 40, 8]}, "hole": {"type": "cylinder", "r": 3.3, "h": 14}, "cb": {"type": "cylinder", "r": 6, "h": 8}}
    four = {"type": "boolean", "op": "cut", "base": "plate", "tools": [{"part": "hole", "pos": [x, y, 0]} for x in (-20, 20) for y in (-10, 10)]}
    m = M(four, lib); A = poly_area(64, 3.3); assert wt(m) and abs(m.volume() - (60 * 40 * 8 - 4 * A * 8)) < 1e-6
    lib["p4"] = four; five = {"type": "boolean", "op": "cut", "base": "p4", "tools": [{"part": "cb", "pos": [0, 0, 4]}, {"part": "hole", "pos": [0, 0, 0]}]}     # nested boolean + counterbore
    m2 = M(five, lib); cbA = poly_area(64, 6); assert wt(m2) and abs(m2.volume() - (m.volume() - cbA * 4 - A * 4)) < 1e-6          # counterbore: r=6 for the top 4 mm, r=3.3 below
    assert csg.boolean_mesh("union", M({"type": "box", "size": [1, 1, 1]}), M({"type": "box", "size": [1, 1, 1]})).volume() > 0.999            # identical coplanar solids survive
def test_gear_with_a_bore_cut_by_boolean_and_timing():
    lib = {"g": {"type": "spur_gear", "module": 2, "teeth": 20, "width": 10, "bore": 0}, "bore": {"type": "cylinder", "r": 4, "h": 14}}
    t = time.time(); m = M({"type": "boolean", "op": "cut", "base": "g", "tools": [{"part": "bore"}]}, lib); dt = time.time() - t
    ref = M({"type": "spur_gear", "module": 2, "teeth": 20, "width": 10, "bore": 8}); assert wt(m) and abs(m.volume() - ref.volume()) / ref.volume() < 0.005 and dt < 20, (m.volume(), ref.volume(), dt)
def test_primitives_volumes_and_watertightness():
    cases = [({"type": "sphere", "r": 10}, 4 / 3 * math.pi * 1000, 0.02), ({"type": "torus", "R": 20, "r": 5}, 2 * math.pi ** 2 * 20 * 25, 0.02),
             ({"type": "cone", "r1": 10, "r2": 4, "h": 20}, 48 / 2 * math.sin(2 * math.pi / 48) * 20 * (100 + 40 + 16) / 3, 1e-9), ({"type": "cone", "r1": 10, "r2": 0, "h": 12}, 48 / 2 * math.sin(2 * math.pi / 48) * 12 * 100 / 3, 1e-9),
             ({"type": "cone", "r1": 0, "r2": 7, "h": 9}, 48 / 2 * math.sin(2 * math.pi / 48) * 9 * 49 / 3, 1e-9), ({"type": "prism", "n": 6, "r": 8, "h": 5}, 6 / 2 * 64 * math.sin(math.pi / 3) * 5, 1e-9)]
    for spec, vol, tol in cases:
        m = M(spec); assert wt(m) and m.volume() > 0 and abs(m.volume() - vol) / vol < max(tol, 1e-9), (spec, m.volume(), vol)
def test_sliced_boolean_part_has_the_holes():
    import math as _m
    from jcad import slicer
    d = model.resolve_doc({"format": "jcad/0.1", "name": "p", "parts": {"plate": {"type": "box", "size": [40, 30, 6]}, "hole": {"type": "cylinder", "r": 3, "h": 10},
        "ph": {"type": "boolean", "op": "cut", "base": "plate", "tools": [{"part": "hole", "pos": [-10, 0, 0]}, {"part": "hole", "pos": [10, 0, 0]}]}}, "assembly": [{"id": "P", "part": "ph"}]})
    g = slicer.slice_gcode(d); pos = (0.0, 0.0); pts = []
    for ln in g.splitlines():
        w = ln.split(";")[0].split()
        if w and w[0] in ("G0", "G1"):
            v = {t[0]: float(t[1:]) for t in w[1:] if t[0] in "XYE"}
            if "X" in v:
                if w[0] == "G1" and v.get("E", 0) > 0: pts.append((v["X"], v["Y"]))
                pos = (v["X"], v["Y"])
    inside = [p for p in pts if min(_m.dist(p, (90, 100)), _m.dist(p, (110, 100))) < 2.9]          # bed centre is (100,100): holes at x=90 and x=110, r=3
    assert pts and not inside, f"{len(inside)} print points inside the holes"
    assert any(2.9 < min(_m.dist(p, (90, 100)), _m.dist(p, (110, 100))) < 3.6 for p in pts)       # perimeters wrap each hole
def test_cadquery_backend_still_compiles_with_the_new_primitives():
    import py_compile; py_compile.compile(str(pathlib.Path(__file__).parent.parent / "jcad" / "backend_cq.py"), doraise=True)
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
