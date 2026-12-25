import math, pathlib
from jcad import backend_mesh as bm, cam, model
from jcad.geom import corner_segments
RECT = {"type": "sketch_extrude", "points": {"a": [-20, -10], "b": [20, -10], "c": [20, 10], "d": [-20, 10]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]],
        "constraints": [["fix", "a"], ["horizontal", "a", "b"], ["vertical", "b", "c"], ["horizontal", "c", "d"], ["vertical", "d", "a"], ["distance", "a", "b", 40], ["distance", "b", "c", 20]], "depth": 8}
def wt(m):
    E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]; S = set(E); return len(S) == len(E) and all((b, a) in S for a, b in S)
def test_corner_arcs_are_tangent_and_have_the_right_radius():
    q = {k: tuple(v) for k, v in RECT["points"].items()}; segs = corner_segments(RECT["lines"], q, [{"p": "b", "r": 5}])
    arcs = [s for s in segs if s[2]]; assert len(segs) == 5 and len(arcs) == 1
    A, B, M = arcs[0]; assert math.dist(A, (15, -10)) < 1e-9 and math.dist(B, (20, -5)) < 1e-9                                    # tangent points sit r from the corner on both edges
    from jcad.geom import arc_info
    cx, cy, r, a0, sw = arc_info(A, M, B); assert abs(r - 5) < 1e-9 and abs(cx - 15) < 1e-9 and abs(cy + 5) < 1e-9 and abs(abs(sw) - math.pi / 2) < 1e-9
def test_rounded_and_chamfered_extrusion_volumes():
    r = 4.0; rr = dict(RECT, fillets=[{"p": p, "r": r} for p in "abcd"]); m = bm.part_mesh(rr)
    assert wt(m) and abs(m.volume() - (800 - (4 - math.pi) * r * r) * 8) < 0.5                         # rounded rectangle: w*h - (4 - pi) r^2 (16-gon-ish arcs, so a tiny deficit)
    ch = dict(RECT, chamfers=[{"p": p, "d": 3} for p in "abcd"]); m2 = bm.part_mesh(ch); assert wt(m2) and abs(m2.volume() - (800 - 4 * 3 * 3 / 2) * 8) < 1e-6
    mix = dict(RECT, fillets=[{"p": "a", "r": 3}], chamfers=[{"p": "c", "d": 2}]); m3 = bm.part_mesh(mix); assert wt(m3) and abs(m3.volume() - (800 - (4 - math.pi) * 9 / 4 - 2) * 8) < 0.3
def test_clamping_and_parametric_behaviour():
    q = {k: tuple(v) for k, v in RECT["points"].items()}
    big = corner_segments(RECT["lines"], q, [{"p": p, "r": 100} for p in "abcd"]); assert len(big) == 6 and all(math.dist(s[0], s[1]) > 1e-6 for s in big)    # clamped to half the short edge: a stadium (2 straight edges + 4 quarter arcs), no zero-length pieces
    m = bm.part_mesh(dict(RECT, fillets=[{"p": p, "r": 100} for p in "abcd"])); assert wt(m) and abs(m.volume() - (800 - (4 - math.pi) * 100) * 8) < 3.0
    wide = dict(RECT, constraints=[c if c[0] != "distance" or c[2] != "b" else ["distance", "a", "b", 60] for c in RECT["constraints"]], fillets=[{"p": "b", "r": 5}])
    from jcad.sketch import solve
    assert abs(solve(wide)["b"][0] - solve(wide)["a"][0] - 60) < 1e-6                                    # rounding is a post-process: the constraints still drive the size
    arcs = dict(RECT, points=dict(RECT["points"], m=[0, 14]), lines=[["a", "b"], ["b", "c"], ["c", "d", "m"], ["d", "a"]], fillets=[{"p": "c", "r": 3}, {"p": "a", "r": 3}])
    seg = corner_segments(arcs["lines"], {k: tuple(v) for k, v in arcs["points"].items()}, arcs["fillets"]); assert sum(1 for s in seg if s[2]) == 2 and len(seg) == 5    # corner c touches an arc: skipped; only a is rounded (+ the existing arc)
def test_cam_follows_the_rounded_outline():
    d = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"p": dict(RECT, fillets=[{"p": q, "r": 4} for q in "abcd"])}, "assembly": [{"id": "P", "part": "p"}], "cam": [{"op": "contour", "part": "p", "tool": 2, "depth": 8, "ap": 4, "lead": 0}]})
    loops, depth = cam.region(d["parts"]["p"]); from jcad import cam as c; assert abs(abs(c._area(loops[0])) - (800 - (4 - math.pi) * 16)) < 0.5 and depth == 8
    g = cam.cam_gcode(d); assert "G03" in g or "G02" in g                                                # the corners are cut as arcs
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
