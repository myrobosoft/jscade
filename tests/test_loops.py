import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from jcad import backend_mesh as bm, cam, loops, model
from jcad.sketch import solve
def plate(w=40, h=20, depth=10, **kw):
    s = {"type": "sketch_extrude", "points": {"a": [-w / 2, -h / 2], "b": [w / 2, -h / 2], "c": [w / 2, h / 2], "d": [-w / 2, h / 2]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": depth}
    s.update(kw); return s
def rect_hole(x0, y0, x1, y1, tag):
    ids = [tag + str(i) for i in range(4)]; pts = {ids[0]: [x0, y0], ids[1]: [x1, y0], ids[2]: [x1, y1], ids[3]: [x0, y1]}
    return pts, [[ids[0], ids[1]], [ids[1], ids[2]], [ids[2], ids[3]], [ids[3], ids[0]]]
def with_holes(sp, *holes, **kw):
    sp = dict(sp); sp["points"] = dict(sp["points"]); sp["holes"] = []
    for pts, lines in holes: sp["points"].update(pts); sp["holes"].append(lines)
    sp.update(kw); return sp
def wt(m):
    E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]; S = set(E); return len(S) == len(E) and all((b, a) in S for a, b in S)
def tri_area(pts, tris): return sum(((pts[b][0] - pts[a][0]) * (pts[c][1] - pts[a][1]) - (pts[b][1] - pts[a][1]) * (pts[c][0] - pts[a][0])) / 2 for a, b, c in tris)
def test_rectangular_hole_loop_is_exact_closed_and_triangulated():
    sp = with_holes(plate(), rect_hole(-5, -3, 5, 3, "h")); m = bm.part_mesh(sp); assert wt(m) and abs(m.volume() - (800 - 60) * 10) < 1e-9
    outer, holes = loops.sketch_polygons(sp, solve(sp)); tr = loops.triangulate(outer, holes); pts = outer + [p for h in holes for p in h]
    assert abs(tri_area(pts, tr) - 740) < 1e-9 and len(tr) == len(outer) + sum(len(h) for h in holes) + 2 * len(holes) - 2                       # n + 2h - 2 triangles
def test_circle_holes_now_work_in_the_mesh_backend_and_mix_with_loops_and_concave_outlines():
    sp = plate(circles=[{"c": "k", "r": 3}]); sp["points"]["k"] = [10, 0]; m = bm.part_mesh(sp)
    assert wt(m) and abs(m.volume() - (800 - 24 * 9 * math.sin(2 * math.pi / 48)) * 10) < 1e-6                                                     # 48-gon circle
    L = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [40, 0], "c": [40, 15], "d": [15, 15], "e": [15, 30], "f": [0, 30]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "e"], ["e", "f"], ["f", "a"]], "constraints": [["fix", "a"]], "depth": 4}
    L2 = with_holes(L, rect_hole(3, 3, 12, 12, "p"), rect_hole(22, 3, 36, 10, "q"), rect_hole(2, 18, 8, 27, "r")); L2["circles"] = [{"c": "k", "r": 2}]
    L2["points"]["k"] = [30, 12.5]; m2 = bm.part_mesh(L2); a = 825 - 81 - 98 - 54 - 24 * 4 * math.sin(2 * math.pi / 48)
    assert wt(m2) and abs(m2.volume() - a * 4) < 1e-6                                                                                              # three holes + a circle in a concave outline
def test_arc_hole_loop_and_rounded_hole_corners():
    sp = with_holes(plate(), rect_hole(-6, -4, 6, 4, "h"), ) ; sp["fillets"] = [{"p": "h0", "r": 2}, {"p": "h2", "r": 2}]; m = bm.part_mesh(sp)
    assert wt(m) and abs((800 - m.volume() / 10) - (96 - 2 * (4 - math.pi) * 4 / 4)) < 0.02                                                    # two rounded corners of the hole
    arc = with_holes(plate(), ({"u": [-5, 0], "v": [5, 0], "w": [0, 4], "m": [0, -4]}, [["u", "w"], ["w", "v"], ["v", "m"], ["m", "u"]])); m2 = bm.part_mesh(arc); assert wt(m2) and 0 < 800 - m2.volume() / 10 < 80
def test_edge_chamfers_follow_the_hole_edges_too_and_volume_is_exact():
    sp = with_holes(plate(), rect_hole(-5, -3, 5, 3, "h"), edges={"top": {"kind": "chamfer", "size": 2}}); m = bm.part_mesh(sp)
    assert wt(m) and abs(m.volume() - ((800 - 60) * 10 - (120 + 32) * 4 / 2)) < 1e-6                                                                  # removed = (P_outer + P_hole) c^2 / 2 for rectilinear loops
    both = with_holes(plate(), rect_hole(-5, -3, 5, 3, "h"), edges={"top": {"kind": "fillet", "size": 1.5}, "bottom": {"kind": "chamfer", "size": 1}}); assert wt(bm.part_mesh(both))
    cir = plate(circles=[{"c": "k", "r": 4}], edges={"top": {"kind": "chamfer", "size": 1}}); cir["points"]["k"] = [0, 0]; assert wt(bm.part_mesh(cir))
def test_invalid_holes_are_reported_and_cam_sees_every_loop():
    for bad in (rect_hole(15, -3, 25, 3, "x"), rect_hole(-30, -30, -25, -25, "y")):                      # crossing the outline / entirely outside
        try: bm.part_mesh(with_holes(plate(), bad)); raise AssertionError("accepted a bad hole")
        except ValueError as e: assert "hole" in str(e)
    two = with_holes(plate(), rect_hole(-5, -3, 5, 3, "h"), rect_hole(-1, -1, 1, 1, "g"))               # a hole inside a hole
    try: bm.part_mesh(two); raise AssertionError("accepted overlapping holes")
    except ValueError: pass
    sp = with_holes(plate(), rect_hole(-5, -3, 5, 3, "h"), rect_hole(10, -4, 14, 4, "g")); loops_, depth = cam.region(sp)
    assert len(loops_) == 3 and abs(sum(abs(cam._area(l)) * (1 if i == 0 else -1) for i, l in enumerate(loops_)) - (800 - 60 - 32)) < 1e-9 and depth == 10
    from jcad import slicer
    d = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"p": sp}, "assembly": [{"id": "P", "part": "p"}]}); g = slicer.slice_gcode(d); assert "size_mm=40.0x20.0x10.0" in g
def test_slot_holes_are_parametric_stadiums_that_validate_and_follow_the_centres():
    sp = plate(slots=[{"a": "s1", "b": "s2", "r": 4}]); sp["points"].update({"s1": [-10, 0], "s2": [10, 0]}); m = bm.part_mesh(sp)
    st = 20 * 8 + 2 * (12 * 16 * math.sin(math.pi / 24))                                  # 2rL + two 24-segment semicircle polygons
    assert wt(m) and abs((800 - m.volume() / 10) - st) < 1e-9 and abs(st - (160 + math.pi * 16)) < 0.2
    sp["points"]["s2"] = [10, 4]; m2 = bm.part_mesh(sp); assert wt(m2)                                                    # slanted slot: the same stadium, rotated
    assert abs((800 - m2.volume() / 10) - (math.hypot(20, 4) * 8 + 2 * 12 * 16 * math.sin(math.pi / 24))) < 1e-9
    for bad in ({"s1": [-18, 0]}, {"s2": [10, 25]}):
        t = dict(sp, points=dict(sp["points"], **bad))
        try: bm.part_mesh(t); raise AssertionError("accepted a slot outside the plate")
        except ValueError as e: assert "hole" in str(e)
    ed = dict(sp, edges={"top": {"kind": "chamfer", "size": 1}}); ed["points"] = dict(sp["points"], s2=[10, 0]); assert wt(bm.part_mesh(ed))
    loops_, depth = cam.region(sp); assert len(loops_) == 2 and depth == 10
def test_islands_are_separate_bodies_with_their_own_holes_and_exact_volumes():
    sp = plate(); isl = {"i1": [30, -8], "i2": [50, -8], "i3": [50, 8], "i4": [30, 8]}; sp["points"].update(isl)
    sp["islands"] = [[["i1", "i2"], ["i2", "i3"], ["i3", "i4"], ["i4", "i1"]]]; m = bm.part_mesh(sp)
    assert wt(m) and abs(m.volume() - (800 + 20 * 16) * 10) < 1e-9                                   # 40x20 plate plus a 20x16 island, depth 10
    h2 = with_holes(sp, rect_hole(35, -3, 45, 3, "q"), rect_hole(-5, -3, 5, 3, "h")); m2 = bm.part_mesh(h2)
    assert wt(m2) and abs(m2.volume() - (800 + 320 - 60 - 60) * 10) < 1e-9                           # each hole is cut from the outline that contains it
    comps = loops.sketch_components(h2, solve(h2)); assert len(comps) == 2 and [len(c[1]) for c in comps] == [1, 1]
    ed = dict(h2, edges={"top": {"kind": "chamfer", "size": 1}}); m3 = bm.part_mesh(ed); assert wt(m3) and m3.volume() < m2.volume()     # edge rounding applies to every component
    for bad, msg in (({"i1": [15, -8], "i4": [15, 8]}, "island"), ({"i1": [-5, -3], "i2": [5, -3], "i3": [5, 3], "i4": [-5, 3]}, "island")):
        t = dict(sp, points=dict(sp["points"], **bad))
        try: bm.part_mesh(t); raise AssertionError("accepted a bad island")
        except ValueError as e: assert msg in str(e)
    try: cam.region(sp); raise AssertionError
    except ValueError as e: assert "use regions()" in str(e)
    regs = cam.regions(sp); assert len(regs) == 2 and all(len(l) == 1 for l, _ in regs) and regs[0][1] == 10                              # CAM sees two separate outlines
    from jcad import slicer
    d = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"p": sp}, "assembly": [{"id": "P", "part": "p"}]}); g = slicer.slice_gcode(d); assert "size_mm=70.0x20.0x10.0" in g
def test_islands_inside_holes_make_ring_plates_with_a_pin_and_validate():
    sp = plate(60, 40, 5); sp["points"].update({"p1": [-5, -3], "p2": [5, -3], "p3": [5, 3], "p4": [-5, 3]}); sp["islands"] = [[["p1", "p2"], ["p2", "p3"], ["p3", "p4"], ["p4", "p1"]]]
    ring = with_holes(sp, rect_hole(-15, -10, 15, 10, "h")); m = bm.part_mesh(ring)
    assert wt(m) and abs(m.volume() - (2400 - 600 + 60) * 5) < 1e-9                                                              # a 60x40 plate, a 30x20 window and a 10x6 pin standing in it
    comps = loops.sketch_components(ring, solve(ring)); assert len(comps) == 2 and [len(c[1]) for c in comps] == [1, 0]
    pin_hole = dict(ring, circles=[{"c": "k", "r": 1}]); pin_hole["points"] = dict(ring["points"], k=[0, 0]); m2 = bm.part_mesh(pin_hole)
    assert wt(m2) and abs(m2.volume() - (2400 - 600 + 60 - 24 * math.sin(2 * math.pi / 48)) * 5) < 1e-9                              # a hole inside the pin belongs to the pin (innermost outline)
    deep = with_holes(pin_hole, rect_hole(-15, -10, 15, 10, "h"), rect_hole(-4, -2, 4, 2, "w")); deep["points"] = dict(deep["points"]); deep["points"].update({"q1": [-1, -1], "q2": [1, -1], "q3": [1, 1], "q4": [-1, 1]})
    deep["circles"] = []; deep["islands"] = deep["islands"] + [[["q1", "q2"], ["q2", "q3"], ["q3", "q4"], ["q4", "q1"]]]; m3 = bm.part_mesh(deep)
    assert wt(m3) and abs(m3.volume() - (2400 - 600 + 60 - 32 + 4) * 5) < 1e-9                                                       # island in a hole in an island in a hole: three levels
    for bad, msg in (({"p1": [-5, -3], "p2": [20, -3], "p3": [20, 3], "p4": [-5, 3]}, "island"), ({"p1": [-35, -3], "p2": [-25, -3], "p3": [-25, 3], "p4": [-35, 3]}, "island"), ({"p1": [-15, -3], "p2": [-5, -3], "p3": [-5, 3], "p4": [-15, 3]}, "island")):
        t = dict(ring, points=dict(ring["points"], **bad))
        try: bm.part_mesh(t); raise AssertionError("accepted a bad nested island")
        except ValueError as e: assert msg in str(e), (bad, str(e))
    plain = dict(sp)                                                                                                                      # without the window the pin would lie inside the plate material: refused
    try: bm.part_mesh(plain); raise AssertionError
    except ValueError as e: assert "island cannot lie inside" in str(e)
    from jcad import slicer, model
    d = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"p": ring}, "assembly": [{"id": "P", "part": "p"}]}); g = slicer.slice_gcode(d); assert "size_mm=60.0x40.0x5.0" in g
    regs = cam.regions(ring); assert len(regs) == 2 and len(regs[0][0]) == 2 and len(regs[1][0]) == 1                                  # main outline with its window, and the pin as a second region
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
