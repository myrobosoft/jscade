import math, pathlib, re, threading, time, urllib.request, http.server
from jcad import model, slicer, server
ROOT = pathlib.Path(__file__).parent.parent
def doc(parts, asm, **kw): return model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": parts, "assembly": asm, **kw})
def raises(f):
    try: f()
    except ValueError: return True
    return False
def parse(g):
    pos = (0.0, 0.0); z = 0.0; pr = []; zs = []
    for ln in g.splitlines():
        w = ln.split(";")[0].split()
        if not w: continue
        v = {t[0]: float(t[1:]) for t in w[1:] if t[0] in "XYZEF"}
        if w[0] == "G1" and "Z" in v and "X" not in v: z = v["Z"]; zs.append(z)
        elif w[0] in ("G0", "G1") and "X" in v:
            new = (v["X"], v["Y"])
            if w[0] == "G1" and v.get("E", 0) > 0: pr.append((pos, new, v["E"], z, v.get("F")))
            pos = new
    return pr, zs
FIL = math.pi * (1.75 / 2) ** 2
def test_cube():
    d = doc({"b": {"type": "box", "size": [20, 20, 10]}}, [{"id": "b", "part": "b"}]); g = slicer.slice_gcode(d); pr, zs = parse(g)
    layers = zs[:-1]                                                                      # last Z move is the end-of-print lift
    assert len(layers) == 50 and abs(layers[-1] - 10.0) < 1e-9 and layers == sorted(layers) and abs(layers[0] - 0.2) < 1e-9
    assert all(90.19 <= c <= 109.81 for a, b, *_ in pr for c in (*a, *b))                 # perimeter centre-lines stay inside the 20 mm cube
    vol = sum(p[2] for p in pr) * FIL
    assert 0.3 * 4000 < vol < 0.7 * 4000, vol
    assert any(p[4] == 1200 for p in pr) and "M109 S200" in g and "M30" not in g and g.rstrip().endswith("M84")
def test_hole_is_respected():
    d = doc({"r": {"type": "bearing", "id": 8, "od": 22, "w": 7}}, [{"id": "r", "part": "r"}]); pr, _ = parse(slicer.slice_gcode(d))
    rs = [math.dist(p, (100, 100)) for a, b, *_ in pr for p in (a, b)]
    assert min(rs) > 4.15 and max(rs) < 10.85 and len(pr) > 500, (min(rs), max(rs))
def test_gear_single_instance_and_overlap_warning():
    d = model.resolve_doc(model.load(ROOT / "examples" / "gearbox.jcad.json"))
    assert "WARNING: overlapping" in slicer.slice_gcode(d)
    t = time.time(); g = slicer.slice_gcode(dict(d, print={"ids": ["A"]})); assert "WARNING" not in g and "layers=60" in g; print("gear slice %.1fs" % (time.time() - t))
def test_bad_settings():
    d = doc({"b": {"type": "box", "size": [10, 10, 5]}}, [{"id": "b", "part": "b"}])
    assert raises(lambda: slicer.slice_gcode(dict(d, print={"layer": 0.5}))) and raises(lambda: slicer.slice_gcode(dict(d, print={"nozle": 1})))
    assert raises(lambda: slicer.slice_gcode(doc({"b": {"type": "box", "size": [300, 10, 5]}}, [{"id": "b", "part": "b"}])))
def test_endpoint():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        body = b'{"format":"jcad/0.1","name":"c","parts":{"b":{"type":"box","size":[10,10,4]}},"assembly":[{"id":"b","part":"b"}]}'
        t = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/slice", body, {"X-JCAD": "1"})).read().decode()
        assert t.startswith("; JCAD slicer v0") and ";LAYER:19" in t
    finally: s.shutdown()

def _layer_moves(g):
    out = {}; k = -1; pos = (0.0, 0.0)
    for ln in g.splitlines():
        if ln.startswith(";LAYER:"): k = int(ln[7:]); out[k] = []; continue
        w = ln.split(";")[0].split()
        if not w or w[0] not in ("G0", "G1"): continue
        v = {t[0]: float(t[1:]) for t in w[1:] if t[0] in "XYE"}
        if "X" in v:
            if w[0] == "G1" and v.get("E", 0) > 0: out[k].append((pos, (v["X"], v["Y"])))
            pos = (v["X"], v["Y"])
    return out
def test_roofs_under_a_step_are_solid_but_core_stays_sparse():
    prof = [[0, 10], [5, 10], [5, 5], [10, 5]]            # stepped shaft: r=10 for z<5, r=5 above (an exposed 'roof' ring at z=5)
    d = doc({"s": {"type": "turned", "profile": prof}}, [{"id": "s", "part": "s"}]); L = _layer_moves(slicer.slice_gcode(d))
    def length(k, lo, hi): return sum(math.dist(a, b) for a, b in L[k] if lo < math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (100, 100)) < hi)
    ring_mid, ring_roof = length(10, 6.5, 8.5), length(24, 6.5, 8.5)     # annulus between the core and the wall
    core_mid, core_roof = length(10, 0, 3.5), length(24, 0, 3.5)         # directly under the upper cylinder
    assert ring_roof > 3 * ring_mid, (ring_mid, ring_roof)
    assert core_roof < 1.5 * core_mid + 1, (core_mid, core_roof)

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
