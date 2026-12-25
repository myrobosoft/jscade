import json, math, os, pathlib, struct, tempfile, threading, urllib.request, urllib.error, http.server
from jcad import backend_mesh as bm, model, server, stl
def cube_bytes(size=10.0, ascii_=False):
    m = bm.part_mesh({"type": "box", "size": [size, size, size]}); tmp = pathlib.Path(tempfile.mkdtemp()) / "c.stl"
    if not ascii_: bm.write_stl([tuple(m.v[i] for i in t) for t in m.t], str(tmp)); return tmp.read_bytes()
    out = "solid c\n"
    for t in m.t:
        out += "facet normal 0 0 0\n outer loop\n" + "".join(f"  vertex {m.v[i][0]} {m.v[i][1]} {m.v[i][2]}\n" for i in t) + " endloop\nendfacet\n"
    return (out + "endsolid c\n").encode()
def wt(m):
    E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]; S = set(E); return len(S) == len(E) and all((b, a) in S for a, b in S)
def test_binary_and_ascii_parse_to_the_same_closed_cube():
    ms = [stl.parse(cube_bytes(10, a)) for a in (False, True)]
    for m in ms: assert wt(m) and abs(m.volume() - 1000) < 1e-6 and len(m.t) == 16 and len(m.v) == 10          # our box: 8 corners + 2 cap centres
    assert len(ms[0].v) == len(ms[1].v) and len(ms[0].t) == len(ms[1].t)                                          # binary and ASCII agree
    assert abs(stl.parse(cube_bytes(10), scale=2.5).volume() - 1000 * 2.5 ** 3) < 1e-6
    try: stl.parse(b"solid x\nendsolid x\n")
    except ValueError as e: assert "no triangles" in str(e)
    else: raise AssertionError
def test_stl_part_works_in_assemblies_booleans_and_slicing():
    from jcad import slicer
    d = pathlib.Path(tempfile.mkdtemp()); stl.FILES = d; (d / "cube20.stl").write_bytes(cube_bytes(20))
    doc = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"c": {"type": "stl", "file": "cube20.stl"}, "hole": {"type": "cylinder", "r": 4, "h": 30},
        "ch": {"type": "boolean", "op": "cut", "base": "c", "tools": [{"part": "hole"}]}}, "assembly": [{"id": "A", "part": "ch", "pos": [5, 0, 0]}]})
    m = bm.part_mesh(doc["parts"]["ch"], doc["parts"]); A = 64 / 2 * 16 * math.sin(2 * math.pi / 64)
    assert wt(m) and abs(m.volume() - (8000 - A * 20)) < 1e-4                           # imported mesh minus a drilled hole
    g = slicer.slice_gcode(doc); assert "layers=100" in g and "size_mm=20.0x20.0x20.0" in g
    try: bm.part_mesh({"type": "stl", "file": "../etc/passwd"})
    except ValueError as e: assert "bad STL file name" in str(e)
    else: raise AssertionError
    try: bm.part_mesh({"type": "stl", "file": "missing.stl"})
    except ValueError as e: assert "not found" in str(e)
    else: raise AssertionError
def test_upload_and_download_endpoints_are_safe():
    stl.FILES = pathlib.Path(tempfile.mkdtemp()) / "files"; s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{s.server_port}"
    def call(path, data=None, hdr=None):
        h = {"X-JCAD": "1"} if data is not None else {}; h.update(hdr or {})
        try:
            with urllib.request.urlopen(urllib.request.Request(base + path, data, h)) as r: return r.status, r.read()
        except urllib.error.HTTPError as e: return e.code, e.read()
    try:
        c, b = call("/api/upload?name=my%20part.stl", cube_bytes(10)); r = json.loads(b); assert c == 200 and r["triangles"] == 16 and r["bbox"] == [[-5, -5, -5], [5, 5, 5]]
        assert call("/api/stls")[0] == 200 and json.loads(call("/api/stls")[1]) == ["my part.stl"]
        assert call("/api/file?name=my%20part.stl")[1] == cube_bytes(10)
        for bad in ("../x.stl", "a.txt", "a/b.stl", ".hidden.stl"): assert call("/api/upload?name=" + urllib.request.quote(bad), cube_bytes(10))[0] == 400, bad
        assert call("/api/upload?name=junk.stl", b"not an stl")[0] == 400 and not (stl.FILES / "junk.stl").exists()           # validated before saving
        assert call("/api/upload?name=ok.stl", cube_bytes(10), {"X-JCAD": "0"})[0] == 403
        assert call("/api/file?name=..%2Fserver.py")[0] == 400
    finally: s.shutdown()
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
