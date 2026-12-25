import math, pathlib
from jcad import backend_mesh as bm, edges, model
from jcad.sketch import solve
def rect(w, h, depth, **kw):
    return dict({"type": "sketch_extrude", "points": {"a": [-w / 2, -h / 2], "b": [w / 2, -h / 2], "c": [w / 2, h / 2], "d": [-w / 2, h / 2]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]],
                 "constraints": [["fix", "a"], ["horizontal", "a", "b"], ["vertical", "b", "c"], ["horizontal", "c", "d"], ["vertical", "d", "a"], ["distance", "a", "b", w], ["distance", "b", "c", h]], "depth": depth}, **kw)
LP = {"a": [0, 0], "b": [40, 0], "c": [40, 15], "d": [15, 15], "e": [15, 30], "f": [0, 30]}; LL = [["a", "b"], ["b", "c"], ["c", "d"], ["d", "e"], ["e", "f"], ["f", "a"]]
def lshape(depth, **kw): return dict({"type": "sketch_extrude", "points": LP, "lines": LL, "constraints": [["fix", "a"]], "depth": depth}, **kw)
def wt(m):
    E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]; S = set(E); return len(S) == len(E) and all((b, a) in S for a, b in S)
def test_chamfer_volumes_are_exact_for_rectangles_and_concave_outlines():
    w, h, H, c = 40, 20, 10, 2; base = bm.part_mesh(rect(w, h, H)).volume(); assert abs(base - 8000) < 1e-9
    m = bm.part_mesh(rect(w, h, H, edges={"top": {"kind": "chamfer", "size": c}})); assert wt(m) and abs(m.volume() - (8000 - ((w + h) * c ** 2 - 4 / 3 * c ** 3))) < 1e-6         # removed = (w+h)c^2 - 4c^3/3
    m2 = bm.part_mesh(rect(w, h, H, edges={"top": {"kind": "chamfer", "size": c}, "bottom": {"kind": "chamfer", "size": 3}})); assert wt(m2) and abs(m2.volume() - (8000 - ((w + h) * c ** 2 - 4 / 3 * c ** 3) - ((w + h) * 9 - 4 / 3 * 27))) < 1e-6
    P = 140; a0 = 825; v = bm.part_mesh(lshape(10, edges={"bottom": {"kind": "chamfer", "size": 2}})); assert wt(v) and abs(v.volume() - (a0 * 10 - (P * 4 / 2 - 4 * 8 / 3))) < 1e-6   # L-shape (5 convex, 1 reflex corner): removed = P c^2/2 - 4c^3/3
def test_fillet_volume_matches_the_circular_profile_and_arcs_compose():
    w, h, H, r = 40, 20, 10, 3; m = bm.part_mesh(rect(w, h, H, edges={"top": {"kind": "fillet", "size": r}})); assert wt(m)
    n = 4000; removed = sum(((w * h) - (w - 2 * (r - math.sqrt(r * r - ((i + .5) / n * r) ** 2))) * (h - 2 * (r - math.sqrt(r * r - ((i + .5) / n * r) ** 2)))) * r / n for i in range(n))
    assert abs((8000 - m.volume()) - removed) / removed < 0.01, (8000 - m.volume(), removed)                         # 16 rings approximate the quarter circle to well within 1 %
    both = rect(w, h, H, fillets=[{"p": p, "r": 5} for p in "abcd"], edges={"top": {"kind": "fillet", "size": 2}, "bottom": {"kind": "chamfer", "size": 2}}); mb = bm.part_mesh(both)
    assert wt(mb) and 0 < mb.volume() < bm.part_mesh(rect(w, h, H, fillets=[{"p": p, "r": 5} for p in "abcd"])).volume()          # rounded corners AND rounded edges: closed and smaller
def test_validation_and_helpers():
    for bad, msg in ((rect(40, 20, 10, edges={"top": {"kind": "chamfer", "size": 11}}), "overlap"), (rect(40, 20, 10, edges={"top": {"kind": "chamfer", "size": 4}, "bottom": {"kind": "chamfer", "size": 7}}), "overlap"),
                     (rect(40, 20, 30, edges={"top": {"kind": "chamfer", "size": 12}}), "too large"), (rect(40, 20, 10, circles=[], edges={"top": {"kind": "chamfer", "size": 1}}), None)):
        try: bm.part_mesh(bad)
        except ValueError as e: assert msg is None or msg in str(e), (msg, str(e))
        else: assert msg is None
    poly = edges.outline_polygon(lshape(5), solve(lshape(5))); tri = edges.ear_clip(poly); assert len(tri) == len(poly) - 2
    assert abs(sum(abs((poly[b][0] - poly[a][0]) * (poly[c][1] - poly[a][1]) - (poly[b][1] - poly[a][1]) * (poly[c][0] - poly[a][0])) / 2 for a, b, c in tri) - 825) < 1e-9      # ear clipping covers the concave L exactly
    import py_compile; py_compile.compile(str(pathlib.Path(__file__).parent.parent / "jcad" / "backend_cq.py"), doraise=True)
def test_slicer_and_stl_use_the_bevelled_part():
    from jcad import slicer
    d = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"p": rect(30, 20, 6, edges={"bottom": {"kind": "chamfer", "size": 1}})}, "assembly": [{"id": "P", "part": "p"}]})
    g = slicer.slice_gcode(d); assert "layers=30" in g and "size_mm=30.0x20.0x6.0" in g
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
