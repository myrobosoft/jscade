import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from jcad import backend_mesh as bm, boolops as bo, cam, loops, model
from jcad.sketch import solve
def plate(w=60, h=40, depth=5, **kw):
    s = {"type": "sketch_extrude", "points": {"a": [-w / 2, -h / 2], "b": [w / 2, -h / 2], "c": [w / 2, h / 2], "d": [-w / 2, h / 2]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": depth}
    s.update(kw); return s
def wt(m):
    E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]; S = set(E); return len(S) == len(E) and all((b, a) in S for a, b in S)
def mat_area(sp):
    comps = loops.sketch_components(sp, solve(sp)); return sum(loops.area(o) + sum(loops.area(h) for h in hs) for o, hs in comps)       # holes are negative (CW)
def test_arc_orientation_and_exact_areas_of_the_python_engine():
    q = {"a": (1, 0), "m": (0, 1), "b": (-1, 0)}; segs = bo.segs_from([((1, 0), (-1, 0), (0, 1))]); assert segs[0][5] == 1 and abs(segs[0][3][0]) < 1e-12 and abs(segs[0][4] - 1) < 1e-12          # (1,0) -> (0,1) -> (-1,0) is counter-clockwise
    assert bo.segs_from([((1, 0), (-1, 0), (0, -1))])[0][5] == -1
    rect = lambda x0, y0, x1, y1: [("l", p, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)][(i + 1) % 4]) for i, p in enumerate([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])]
    ar = lambda ls: [round(bo.loop_area(l), 6) for l in ls]; A = rect(0, 0, 20, 10); c = lambda x, y, r: bo.circle_loop((x, y), r)
    half = math.pi * 8; lens = 2 * 25 * math.acos(0.6) - 3 * math.sqrt(64)
    assert ar(bo.clip([A], rect(15, 5, 35, 15), "union")) == [375] and ar(bo.clip([A], rect(15, 5, 35, 15), "diff")) == [175] and ar(bo.clip([A], rect(15, 5, 35, 15), "intersect")) == [25]
    assert abs(ar(bo.clip([A], c(20, 5, 4), "diff"))[0] - (200 - half)) < 1e-6 and abs(ar(bo.clip([A], c(20, 5, 4), "intersect"))[0] - half) < 1e-6
    u, d, i = [ar(bo.clip([c(0, 0, 5)], c(6, 0, 5), op))[0] for op in ("union", "diff", "intersect")]; assert abs(i - lens) < 1e-6 and abs(u - (50 * math.pi - lens)) < 1e-6 and abs(d - (25 * math.pi - lens)) < 1e-6
def test_parametric_booleans_in_a_sketch_notch_circle_hole_and_follow_the_points():
    sp = plate(booleans=[{"op": "diff", "rect": ["r1", "r2"]}]); sp["points"].update({"r1": [20, -5], "r2": [40, 5]})              # a 10 x 10 notch over the right edge
    assert abs(mat_area(sp) - (2400 - 100)) < 1e-9 and wt(bm.part_mesh(sp)) and abs(bm.part_mesh(sp).volume() - 2300 * 5) < 1e-9
    sp["points"]["r2"] = [40, 15]; assert abs(mat_area(sp) - (2400 - 10 * 20)) < 1e-9                                                  # move one point: the notch is re-evaluated (10 x 20)
    cir = plate(booleans=[{"op": "diff", "circle": {"c": "k", "r": 6}}]); cir["points"]["k"] = [0, 0]; m = bm.part_mesh(cir)
    assert wt(m) and abs(m.volume() - (2400 - 64 * 36 * math.sin(2 * math.pi / 128)) * 5) < 1e-6                                  # a circular window through the plate (the engine tessellates a full circle with 128 segments)
    both = plate(booleans=[{"op": "diff", "rect": ["r1", "r2"]}, {"op": "union", "circle": {"c": "k", "r": 8}}]); both["points"].update({"r1": [20, -5], "r2": [40, 5], "k": [-30, 0]})
    assert abs(mat_area(both) - (2400 - 100 + math.pi * 32)) < 1.0                                                                       # operations apply in order: a notch, then a half disc added on the left edge
    far = plate(booleans=[{"op": "union", "rect": ["r1", "r2"]}]); far["points"].update({"r1": [40, -5], "r2": [50, 5]}); comps = loops.sketch_components(far, solve(far)); assert len(comps) == 2 and abs(mat_area(far) - 2500) < 1e-9
    for bad, msg in ((plate(booleans=[{"op": "diff", "rect": ["r1", "r2"]}]), "degenerate"), (plate(booleans=[{"op": "diff", "circle": {"c": "k", "r": 0}}]), "too small"), (plate(booleans=[{"op": "diff", "rect": ["r1", "r2"]}]), "")):
        bad["points"].update({"r1": [0, 0], "r2": [0, 5], "k": [0, 0]})
        try: bm.part_mesh(bad)
        except ValueError as e: assert msg in str(e)
        else: raise AssertionError
def test_booleans_work_with_holes_islands_rounded_corners_edges_and_cam():
    sp = plate(booleans=[{"op": "union", "circle": {"c": "k", "r": 8}}], fillets=[{"p": "a", "r": 5}]); sp["points"]["k"] = [-30, 0]; m = bm.part_mesh(sp)
    assert wt(m) and abs(m.volume() / 5 - (2400 - (25 - math.pi * 25 / 4) + math.pi * 32)) < 1.0                                         # a rounded corner is a real arc in the booleans; a half disc is added on the left
    hole = plate(circles=[{"c": "h", "r": 4}], booleans=[{"op": "diff", "circle": {"c": "k", "r": 4}}]); hole["points"].update({"h": [0, 0], "k": [6, 0]})
    lens = 2 * 16 * math.acos(0.75) - 3 * math.sqrt(64 - 36); assert abs(mat_area(hole) - (2400 - (2 * math.pi * 16 - lens))) < 0.5       # the old circle hole and the cutter merge into one window
    ed = plate(booleans=[{"op": "diff", "rect": ["r1", "r2"]}], edges={"top": {"kind": "chamfer", "size": 1}}); ed["points"].update({"r1": [10, -5], "r2": [40, 5]}); assert wt(bm.part_mesh(ed))
    cm = plate(booleans=[{"op": "diff", "rect": ["r1", "r2"]}]); cm["points"].update({"r1": [10, -5], "r2": [40, 5]})
    d = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"p": cm}, "assembly": [{"id": "P", "part": "p"}], "cam": [{"op": "contour", "part": "p", "tool": 4, "depth": 5, "ap": 2.5, "lead": 0}]}); g = cam.cam_gcode(d); assert "JCAD CAM" in g
    from jcad import slicer; g2 = slicer.slice_gcode(d); assert "size_mm=60.0x40.0x5.0" in g2
def test_disabled_booleans_are_skipped_and_the_order_of_operations_matters():
    sp = plate(booleans=[{"op": "union", "circle": {"c": "k", "r": 9}}, {"op": "diff", "rect": ["r1", "r2"]}]); sp["points"].update({"k": [-30, 0], "r1": [-40, -4], "r2": [-22, 4]})     # r = 9 (a disc of radius 8 would touch the strip corners at one point: a pinched hole, refused)
    rev = dict(sp, booleans=list(reversed(sp["booleans"]))); a, b = mat_area(sp), mat_area(rev)
    assert abs(a - b) > 5 and wt(bm.part_mesh(sp)) and wt(bm.part_mesh(rev))                                                   # add the disc and then cut a strip vs cut the strip and then add the disc
    off = dict(sp, booleans=[dict(sp["booleans"][0], off=True), sp["booleans"][1]]); only_cut = dict(sp, booleans=[sp["booleans"][1]])
    assert abs(mat_area(off) - mat_area(only_cut)) < 1e-9                                                                      # "off" skips the operation
    allout = dict(sp, booleans=[dict(b, off=True) for b in sp["booleans"]]); assert abs(mat_area(allout) - 2400) < 0.5 and abs(bm.part_mesh(allout).volume() / 5 - 2400) < 0.5
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
