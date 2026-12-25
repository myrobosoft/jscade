import json, math, pathlib, shutil, subprocess, sys, threading, urllib.request, http.server
from jcad import dxf, model, server
def parse_dxf(text):
    P = text.split("\n"); pairs = [(int(P[i]), P[i + 1]) for i in range(0, len(P) - 1, 2)]; ents = []; cur = None
    for c, v in pairs:
        if c == 0: cur = {"t": v, "d": []}; ents.append(cur)
        elif cur is not None: cur["d"].append((c, v))
    return ents
def area(poly): return abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))) / 2
def polylines(ents):
    out = []; cur = None
    for e in ents:
        if e["t"] == "POLYLINE": cur = []; out.append((dict(e["d"]).get(8), cur))
        elif e["t"] == "VERTEX": d = dict(e["d"]); cur.append((float(d[10]), float(d[20])))
    return out
DOC = {"format": "jcad/0.1", "name": "sec", "parts": {"plate": {"type": "box", "size": [40, 30, 8]}, "hole": {"type": "cylinder", "r": 4, "h": 14}, "slot": {"type": "box", "size": [10, 6, 14]},
       "p": {"type": "boolean", "op": "cut", "base": "plate", "tools": [{"part": "hole", "pos": [-10, 0, 0]}, {"part": "slot", "pos": [10, 0, 0]}]},
       "shaft": {"type": "turned", "profile": [[0, 5], [10, 5], [10, 8], [20, 8]]}}, "assembly": [{"id": "P", "part": "p"}, {"id": "S", "part": "shaft", "pos": [60, 0, 0]}]}
def test_section_of_a_plate_with_a_round_and_a_square_hole():
    d = model.resolve_doc(DOC); z, loops = dxf.section_loops(d, ["P"]); assert abs(z) < 1e-9 and len(loops) == 3 and sum(1 for _, h in loops if h) == 2
    text = dxf.dxf_text(loops); ents = parse_dxf(text)
    assert ents[-1]["t"] == "EOF" and text.startswith("0\nSECTION") and sum(1 for e in ents if e["t"] == "CIRCLE") == 1                     # the round hole became a CIRCLE
    circ = next(e for e in ents if e["t"] == "CIRCLE"); dd = dict(circ["d"]); assert abs(float(dd[40]) - 4) < 0.01 and abs(abs(float(dd[10])) - 10 + 0) < 0.01 and dd[8] == "HOLES"
    pl = polylines(ents); outer = [p for l, p in pl if l == "OUTER"]; holes = [p for l, p in pl if l == "HOLES"]
    assert len(outer) == 1 and abs(area(outer[0]) - 1200) < 0.01 and len(holes) == 1 and abs(area(holes[0]) - 60) < 0.01                 # 40x30 outline, 10x6 square hole
def test_section_height_selects_the_shaft_step_and_is_validated():
    d = model.resolve_doc(DOC)
    for z, r in ((5, 5), (15, 8)):
        _, loops = dxf.section_loops(d, ["S"], z); c = dxf._circle(loops[0][0]); assert len(loops) == 1 and abs(c[2] - r) < 0.02, (z, c)
    for bad in (-1, 99):
        try: dxf.section_loops(d, ["S"], bad)
        except ValueError as e: assert "outside the model" in str(e)
        else: raise AssertionError
def test_endpoint_and_javascript_reads_the_python_dxf():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        r = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/dxf?ids=P", json.dumps(DOC).encode(), {"X-JCAD": "1"})); text = r.read().decode()
        assert r.headers["Content-Disposition"].endswith('sec.dxf"') and "POLYLINE" in text
    finally: s.shutdown()
    page = next((p for p in (pathlib.Path(__file__).parent.parent.parent / "jcad.html", pathlib.Path(__file__).parent.parent / "jcad.html") if p.exists()), None)
    if not page or not shutil.which("node"): return
    sys.path.insert(0, str(pathlib.Path(__file__).parent)); from test_sim import run
    code = f'const r=dxfToParts(dxfParse({json.dumps(text)}),{{depth:8}});console.log("@@ "+JSON.stringify({{w:r.warn,lines:r.parts.dxf.lines.length,circles:r.parts.dxf.circles,holes:(r.parts.dxf.holes||[]).length}}));'
    out = run(code)[0]; assert out["circles"] == [{"c": "c1", "r": 4}] and out["lines"] >= 4 and out["holes"] == 1 and not out["w"]     # the round hole stays a circle and the square hole now comes back as a hole loop: a full Python -> DXF -> editor round trip
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
