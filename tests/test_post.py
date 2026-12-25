import pathlib, re, threading, urllib.request, urllib.error, http.server
from jcad import model, cam, post, server
ROOT = pathlib.Path(__file__).parent.parent
def res(**kw): return {**model.resolve_doc(model.load(ROOT / "examples" / "bracket_cam.jcad.json")), **kw}
def motion(g): return [re.sub(r"^N\d+ ", "", l) for l in g.splitlines() if re.match(r"^(N\d+ )?G0?[0-3]\b", l)]
def raises(f):
    try: f()
    except ValueError: return True
    return False
def test_motion_is_identical_in_every_dialect():
    d = res(cam=[j for j in res()["cam"] if j["op"] != "lathe"]); base = motion(cam.cam_gcode(d))
    assert len(base) > 100
    for dia in post.DIALECTS: assert motion(cam.cam_gcode(d, post=dia)) == base, dia
def test_grbl():
    d = res(cam=[j for j in res()["cam"] if j["op"] != "lathe"]); g = cam.cam_gcode(d, post="grbl")
    assert "T01" not in g and "M06" not in g and "manual tool change" in g and "M3" in g and "M03" not in g and g.rstrip().splitlines()[-1] == "M2"
    assert raises(lambda: cam.cam_gcode(res(), post="grbl"))                 # the example has a lathe job
def test_mach3_and_linuxcnc():
    d = res(cam=[j for j in res()["cam"] if j["op"] != "lathe"])
    m = cam.cam_gcode(d, post="mach3"); assert "T1 M6" in m and "G40 G49 G80" in m and "M03" not in m and "M05" not in m
    l = cam.cam_gcode(d, post="linuxcnc"); assert "G64 P0.01" in l and "M30" in l
def test_fanuc_programs():
    g = cam.cam_gcode(res(post={"dialect": "fanuc", "program": 100}))
    progs = g.split("%\n")                                        # three jobs -> three programs, each wrapped in % ... %
    assert g.startswith("%\nO0100 (") and "O0101 (" in g and "O0102 (" in g and g.count("M30") == 3
    nums = [int(m) for m in re.findall(r"^N(\d+) ", g, re.M)]; assert nums and all(n % 10 == 0 for n in nums)
    assert all(re.fullmatch(r"[A-Z0-9 .\-/+:,()]*", c) for c in re.findall(r"\(.*?\)", g)), "comments must be plain uppercase ASCII"
    assert "G91 G28 Z0" in g                                      # mill programs return Z home before the end
    assert "G91 G28 Z0" not in post.convert("G21 G18 G90 G95\nM05\nM30\n", "fanuc", "lathe")
def test_unknown_dialect_and_endpoint():
    assert raises(lambda: post.convert("G21\n", "heidenhain"))
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        body = (ROOT / "examples" / "gearbox.jcad.json").read_bytes()
        t = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/gcode?post=fanuc", body, {"X-JCAD": "1"})).read().decode()
        assert t.startswith("%\nO0001 (") and t.rstrip().endswith("%")
        try: urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/gcode?post=grbl", body, {"X-JCAD": "1"}))
        except urllib.error.HTTPError as e: assert e.code == 400 and b"GRBL" in e.read()
        else: raise AssertionError
    finally: s.shutdown()
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
