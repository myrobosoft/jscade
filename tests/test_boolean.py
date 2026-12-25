import math, pathlib, py_compile, threading, tempfile, urllib.request, urllib.error, http.server
from jcad import model, backend_mesh as bm, server
ROOT = pathlib.Path(__file__).parent.parent
EX = ROOT / "examples" / "housing.jcad.json"
def test_example_resolves():
    d = model.load(EX); model.validate(d); r = model.resolve_doc(d)
    assert r["parts"]["plate_h"]["tools"][1]["pos"] == [-15, 10, 0]
def test_cq_backend_compiles():
    py_compile.compile(str(ROOT / "jcad" / "backend_cq.py"), doraise=True)
def test_meshes_endpoint_without_cadquery():
    if server.has_cq(): return  # real tessellation is exercised on machines with cadquery
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/meshes", EX.read_bytes(), {"X-JCAD": "1"})
        try: urllib.request.urlopen(req)
        except urllib.error.HTTPError as e: assert e.code == 400 and b"cadquery" in e.read()
        else: raise AssertionError
    finally: s.shutdown()

def test_example_boolean_builds_without_cadquery():
    r = model.resolve_doc(model.load(EX)); m = bm.part_mesh(r["parts"]["plate_h"], r["parts"])      # 4 holes cut by the mesh boolean (no cadquery needed)
    A = 64 / 2 * 3.3 ** 2 * math.sin(2 * math.pi / 64); assert abs(m.volume() - (60 * 40 * 8 - 4 * A * 8)) < 1e-6
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
