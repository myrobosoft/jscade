import math, pathlib, threading, urllib.request, http.server
from jcad import cam, model, server
ROOT = pathlib.Path(__file__).parent.parent
def raises(f):
    try: f()
    except ValueError: return True
    return False
def moves(g):
    """Parse G00/G01/G02/G03 into straight moves (arcs are sampled), as (kind, start, end) dicts."""
    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}; out = []
    for ln in g.splitlines():
        w = ln.split("(")[0].split()
        if not w or w[0] not in ("G00", "G01", "G02", "G03"): continue
        v = {t[0]: float(t[1:]) for t in w[1:] if t[0] in "XYZIJ"}; a = dict(pos)
        for k in "XYZ":
            if k in v: a[k] = v[k]
        if w[0] in ("G02", "G03"):
            cx, cy = pos["X"] + v["I"], pos["Y"] + v["J"]; a0 = math.atan2(pos["Y"] - cy, pos["X"] - cx); a1 = math.atan2(a["Y"] - cy, a["X"] - cx)
            sw = (a1 - a0) % (2 * math.pi) if w[0] == "G03" else -((a0 - a1) % (2 * math.pi)); sw = sw or (2 * math.pi if w[0] == "G03" else -2 * math.pi)
            r = math.hypot(v["I"], v["J"]); prev = dict(pos); N = max(12, math.ceil(abs(sw) / 0.05))   # fine sampling: chord dip < 2 microns
            for i in range(1, N + 1):
                t = a0 + sw * i / N; nxt = {"X": cx + r * math.cos(t), "Y": cy + r * math.sin(t), "Z": a["Z"]}
                if i == N: nxt = dict(a)
                out.append(("G01", prev, nxt)); prev = nxt
        else: out.append((w[0], dict(pos), a))
        pos = a
    return out
def arc_radius_errors(g):
    pos = (0.0, 0.0); errs = []
    for ln in g.splitlines():
        w = ln.split("(")[0].split()
        if w and w[0] in ("G02", "G03"):
            v = {t[0]: float(t[1:]) for t in w[1:] if t[0] in "XYIJ"}; c = (pos[0] + v["I"], pos[1] + v["J"])
            errs.append(abs(math.dist(c, (v["X"], v["Y"])) - math.hypot(v["I"], v["J"])))
        if w and w[0] in ("G00", "G01", "G02", "G03") and "X" in ln: v = {t[0]: float(t[1:]) for t in w[1:] if t[0] in "XY"}; pos = (v["X"], v["Y"])
    return errs
PF = [[0, 4], [10, 4], [10, 5], [50, 5], [50, 4], [60, 4]]
def test_lathe_never_gouges_and_traces_profile():
    g = cam.lathe_gcode(PF, "shaft"); z1 = 60
    def rmin_at(z):  # permissive: smallest finished radius at this z (shoulders have two)
        c = [PF[0][1]] if False else []
        for (za, ra), (zb, rb) in zip(PF, PF[1:]):
            if za - 1e-9 <= z <= zb + 1e-9: c.append(ra if zb == za else ra + (rb - ra) * (z - za) / (zb - za)); c.append(rb if zb == za else c[-1])
        return min(c) if c else 0
    n = 0
    for kind, a, b in moves(g):
        if kind != "G01": continue
        for i in range(21):
            t = i / 20; X = a["X"] + (b["X"] - a["X"]) * t; Z = a["Z"] + (b["Z"] - a["Z"]) * t
            assert X / 2 >= rmin_at(Z + z1) - 1e-6, (X, Z); n += 1
    assert n > 40
    pts = {(round(b["X"], 3), round(b["Z"], 3)) for _, _, b in moves(g)}
    assert all((2 * r, z - z1) in pts for z, r in PF[:-1])
    assert g.rstrip().endswith("M30")
def test_lathe_bad_inputs():
    assert raises(lambda: cam.lathe_gcode(PF, ap=0)); assert raises(lambda: cam.lathe_gcode([[5, 1], [0, 1]]))
RECT = [(0, 0), (40, 0), (40, 25), (0, 25)]
def test_contour_outside_and_depth():
    g = cam.contour_gcode(RECT, 10, tool_d=6, ap=2, lead=0); m = moves(g)
    xs = [b["X"] for k, _, b in m if k == "G01" and "X" in str(b)]
    cut = [b for k, _, b in m if k == "G01" and b["Z"] < 0 and (b["X"], b["Y"]) != (0, 0)]
    assert min(b["X"] for b in cut) == -3 and max(b["X"] for b in cut) == 43 and min(b["Y"] for b in cut) == -3 and max(b["Y"] for b in cut) == 28
    assert min(b["Z"] for _, _, b in m) == -10 and max(b["Z"] for _, _, b in m) == 5
def test_pocket_stays_inside_tool_path_bounds():
    g = cam.pocket_gcode(RECT, 4, tool_d=6, ap=2); cut = [b for k, _, b in moves(g) if k == "G01" and b["Z"] < 0]
    assert cut and all(3 - 1e-6 <= b["X"] <= 37 + 1e-6 and 3 - 1e-6 <= b["Y"] <= 22 + 1e-6 for b in cut)
    ys = sorted({round(b["Y"], 3) for b in cut}); assert max(b - a for a, b in zip(ys, ys[1:])) <= 0.4 * 6 + 1e-6   # no uncut strips
def test_cam_limits():
    assert raises(lambda: cam.pocket_gcode(RECT, 4, tool_d=30))
    assert cam.contour_gcode([(0, 0), (10, 0), (5, 2), (10, 10), (0, 10)], 2)        # concave outline is supported now
LSH = [(0, 0), (40, 0), (40, 15), (15, 15), (15, 30), (0, 30)]
def _grid_check(loops, off, r, side):
    L = cam._loops(loops); bad = 0
    for i in range(60):
        for j in range(70):
            p = (-10 + i, -10 + j * 0.8); d = cam._dist(p, L)
            if abs(d - r) < 0.05: continue
            near = d < r; inside = cam._inside(L, p)
            want = (inside or near) if side == -1 else (inside and not near)   # outward: part grown by r; inward: part shrunk by r
            got = any(cam._inside([o], p) for o in off) if len(off) == 1 else cam._inside(off, p)
            bad += got != want
    return bad
def test_offset_concave_matches_distance_field():
    out = cam.offset_loops(cam._loops(LSH), 3, -1); inn = cam.offset_loops(cam._loops(LSH), 2, 1)
    assert len(out) == 1 and len(inn) == 1 and _grid_check(LSH, out, 3, -1) == 0 and _grid_check(LSH, inn, 2, 1) == 0
    for l in out + inn:
        assert all(abs(cam._dist(p, cam._loops(LSH)) - (3 if l in out else 2)) < 0.03 for p in l)
def test_offset_area_matches_steiner_formula():
    A, P, d = 1000.0, 130.0, 3.0
    o = cam.offset_loops(cam._loops(RECT), d, -1); assert abs(abs(cam._area(o[0])) - (A + P * d + math.pi * d * d)) < 1.5
def test_fit_arcs_and_radius_consistency():
    circle = [(5 * math.cos(2 * math.pi * i / 64), 5 * math.sin(2 * math.pi * i / 64)) for i in range(64)]
    segs = cam._fit(circle); assert len(segs) <= 4 and all(s[0] == "A" for s in segs), segs
    g = cam.contour_gcode([circle], 2, tool_d=2, lead=0); assert g.count("G02") + g.count("G03") >= 2 and not arc_radius_errors(g) == [] and max(arc_radius_errors(g)) < 5e-4
    g2 = cam.contour_gcode(RECT, 4, tool_d=6, lead=0)       # a rectangle has straight edges and rounded corners: arcs only at the corners
    assert g2.count("G03") + g2.count("G02") == 4 * 2 and max(arc_radius_errors(g2)) < 5e-4              # 4 corners x 2 depth passes
    g3 = cam.contour_gcode(RECT, 4, tool_d=6, lead=0, arcs=False); assert "G02" not in g3 and "G03" not in g3
def test_lead_in_starts_on_the_safe_side():
    g = cam.contour_gcode(RECT, 2, tool_d=6, ap=2, lead=3, lead_type="line"); m = [x for x in moves(g) if x[0] == "G01" and x[2]["Z"] < 0]
    first = m[0][1]; loops = cam._loops(RECT)
    assert not cam._inside(loops, (first["X"], first["Y"])) and cam._dist((first["X"], first["Y"]), loops) >= 3 + 2.9   # plunge happens 3 mm further out than the cutting line
    first_cut = m[1][2]; assert abs(cam._dist((first_cut["X"], first_cut["Y"]), loops) - 3) < 1e-3
    pk = cam.pocket_gcode(RECT, 2, tool_d=6, lead=2); assert "G03" in pk or "G02" in pk or "G01" in pk
def test_arc_and_leads_never_gouge_on_lbracket():
    r = model.resolve_doc(model.load(ROOT / "examples" / "lbracket_cam.jcad.json")); loops, depth = cam.region(r["parts"]["lb"]); g = cam.cam_gcode(r)
    assert "G02" in g and "G03" in g and max(arc_radius_errors(g)) < 5e-4
    for kind, a, b in moves(g):
        if a["Z"] >= 0 or b["Z"] >= 0: continue
        for t in range(5):
            p = (a["X"] + (b["X"] - a["X"]) * t / 4, a["Y"] + (b["Y"] - a["Y"]) * t / 4)
            assert cam._dist(p, loops) >= 2 - 0.02, p
def test_tangent_arc_lead_in_out():
    r = model.resolve_doc(model.load(ROOT / "examples" / "lbracket_cam.jcad.json")); loops, _ = cam.region(r["parts"]["lb"])
    paths = cam.offset_loops(loops, 2, -1)                      # profile cut: tool outside the part, inside the hole
    for l in paths:
        la = cam._lead_arc(l, loops, 2, False, 2.0)
        if la is None: continue
        s0, d, n, ccw, e = la; p0 = l[0]; c = (p0[0] + n[0] * 2, p0[1] + n[1] * 2)
        assert abs(math.dist(s0, c) - 2) < 1e-9 and abs(math.dist(p0, c) - 2) < 1e-9 and abs(math.dist(e, c) - 2) < 1e-9
        assert abs((p0[0] - c[0]) * d[0] + (p0[1] - c[1]) * d[1]) < 1e-9     # radius at p0 is perpendicular to the path direction => tangent
    assert any(cam._lead_arc(l, loops, 2, False, 2.0) for l in paths)
    g = cam.contour_gcode(loops, 4, tool_d=4, ap=4, lead=2, lead_type="arc").splitlines()
    i = next(i for i, ln in enumerate(g) if ln.startswith("G01 Z-")); assert g[i + 1].startswith(("G02", "G03"))   # plunge, then straight into a tangent arc
    j = next(i for i in range(len(g) - 1, 0, -1) if g[i].startswith("G00 Z")); assert g[j - 1].startswith(("G02", "G03"))   # tangent arc out, then retract

def test_nonconcave_arcs_and_holes_never_gouge():
    r = model.resolve_doc(model.load(ROOT / "examples" / "lbracket_cam.jcad.json")); loops, depth = cam.region(r["parts"]["lb"])
    assert len(loops) == 2 and depth == 8
    for job, want_inside in (("contour", False), ("pocket", True)):
        g = cam.cam_gcode(dict(r, cam=[j for j in r["cam"] if j["op"] == job])); n = 0
        for kind, a, b in moves(g):
            if kind != "G01" or b["Z"] >= 0 or a["Z"] >= 0: continue
            for t in range(9):
                p = (a["X"] + (b["X"] - a["X"]) * t / 8, a["Y"] + (b["Y"] - a["Y"]) * t / 8)
                assert cam._dist(p, loops) >= 2 - 0.02, (job, p)       # tool centre never closer than the tool radius to the outline
                if want_inside: assert cam._inside(loops, p) or cam._dist(p, loops) < 2.01, (job, p)
                else: assert not cam._inside(loops, p), (job, p)
                n += 1
        assert n > 200, job
def test_example_and_endpoint():
    r = model.resolve_doc(model.load(ROOT / "examples" / "bracket_cam.jcad.json")); g = cam.cam_gcode(r)
    assert g.count("M30") == 3 and "pocket" in g and "turning" in g and g.count("G01") > 60
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        d = (ROOT / "examples" / "gearbox.jcad.json").read_bytes()   # no 'cam' key -> automatic lathe job for the turned shafts
        t = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/gcode", d, {"X-JCAD": "1"})).read().decode()
        assert t.startswith("( JCAD CAM v0 - turning - shaft") and "G21" in t
    finally: s.shutdown()
def test_islands_are_cut_in_one_combined_program_or_one_program_per_outline():
    import re
    from jcad import model
    sp = {"type": "sketch_extrude", "points": {"a": [-20, -10], "b": [20, -10], "c": [20, 10], "d": [-20, 10], "i1": [30, -8], "i2": [50, -8], "i3": [50, 8], "i4": [30, 8], "k": [40, 0]},
          "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "islands": [[["i1", "i2"], ["i2", "i3"], ["i3", "i4"], ["i4", "i1"]]], "circles": [{"c": "k", "r": 3}], "constraints": [["fix", "a"]], "depth": 6}
    base = {"format": "jcad/0.1", "name": "t", "parts": {"p": sp}, "assembly": [{"id": "P", "part": "p"}]}
    job = {"op": "contour", "part": "p", "tool": 4, "depth": 6, "ap": 3, "lead": 0}
    xs = lambda p: [float(x) for x in re.findall(r"G0?[123]\s[^\n]*?X(-?\d+\.?\d*)", p)]
    g = cam.cam_gcode(model.resolve_doc(dict(base, cam=[job])))                                                                          # default: ONE program
    assert g.count("JCAD CAM") == 1 and g.count("M06") == 1 and g.count("M03") == 1 and g.count("M30") == 1 and "( outline 2 of 2 )" in g and "(2 outlines)" in g
    first, second = g.split("( outline 2 of 2 )"); x0, x1 = xs(first), xs(second)
    assert min(x0) < -21.9 and max(x0) < 24.5 and min(x1) > 27.5 and max(x1) > 51.9                                                       # each part of the program stays around its own outline
    assert "G00 Z5.000" in second.split("\n")[1] or "G00" in second.split("\n")[1]                                                       # the second outline starts with a rapid move at safe height
    sep = cam.cam_gcode(model.resolve_doc(dict(base, cam=[dict(job, combine=False)])))
    progs = [p for p in re.split(r"\n(?=\( JCAD CAM)", sep) if "JCAD CAM" in p]; assert len(progs) == 2 and "p_outline1" in progs[0] and "p_outline2" in progs[1] and sep.count("M06") == 2
    inner = cam.cam_gcode(model.resolve_doc(dict(base, cam=[dict(job, op="pocket", tool=3)]))); assert inner.count("JCAD CAM") == 1 and "( outline 2 of 2 )" in inner
    one = dict(base, cam=[job]); one["parts"] = {"p": {k: v for k, v in sp.items() if k not in ("islands", "circles")}}; g1 = cam.cam_gcode(model.resolve_doc(one)); assert g1.count("JCAD CAM") == 1 and "outline" not in g1      # no islands: unchanged
    for dialect in ("fanuc", "grbl", "mach3", "linuxcnc"):
        gg = cam.cam_gcode(model.resolve_doc(dict(base, cam=[job])), post=dialect); assert "OUTLINE 2 OF 2" in gg.upper() and gg.upper().count("OUTLINE 2 OF 2") == 1, dialect         # the dialect post-processors keep the combined program
def test_island_inside_a_hole_is_milled_as_its_own_outline():
    import re
    from jcad import model
    sp = {"type": "sketch_extrude", "points": {"a": [-30, -20], "b": [30, -20], "c": [30, 20], "d": [-30, 20], "h1": [-15, -10], "h2": [15, -10], "h3": [15, 10], "h4": [-15, 10], "p1": [-5, -3], "p2": [5, -3], "p3": [5, 3], "p4": [-5, 3]},
          "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "holes": [[["h1", "h2"], ["h2", "h3"], ["h3", "h4"], ["h4", "h1"]]], "islands": [[["p1", "p2"], ["p2", "p3"], ["p3", "p4"], ["p4", "p1"]]], "constraints": [["fix", "a"]], "depth": 5}
    d = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"p": sp}, "assembly": [{"id": "P", "part": "p"}], "cam": [{"op": "contour", "part": "p", "tool": 4, "depth": 5, "ap": 2.5, "lead": 0}]})
    g = cam.cam_gcode(d); assert "( outline 2 of 2 )" in g and g.count("M30") == 1
    first, second = g.split("( outline 2 of 2 )"); xs = lambda p: [float(x) for x in re.findall(r"G0?[123]\s[^\n]*?X(-?\d+\.?\d*)", p)]
    assert min(xs(first)) < -31.9 and max(xs(second)) < 7.5 and min(xs(second)) > -7.5 and max(xs(second)) > 6.9                      # the pin is cut around its own 10 mm outline, inside the window
    pock = cam.cam_gcode(model.resolve_doc(dict(d, cam=[{"op": "pocket", "part": "p", "tool": 3, "depth": 5, "ap": 2.5, "lead": 0}]))); assert pock.count("JCAD CAM") == 1 and "( outline 2 of 2 )" in pock
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
