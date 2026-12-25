import json, math, pathlib, re, shutil, subprocess
from jcad import backend_mesh as bm
from jcad.geom import arc_pts
ROOT = pathlib.Path(__file__).parent.parent
ARC = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [30, 0], "c": [30, 20], "d": [0, 20], "m": [15, 25]},
       "lines": [["a", "b"], ["b", "c"], ["c", "d", "m"], ["d", "a"]],
       "constraints": [["fix", "a"], ["horizontal", "a", "b"], ["vertical", "b", "c"], ["vertical", "d", "a"], ["distance", "a", "b", 30], ["distance", "b", "c", 20], ["distance", "d", "a", 20]], "depth": 10}
def test_arc_extrusion_volume_and_watertight():
    m = bm.part_mesh(ARC); E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]
    S = set(E); assert len(S) == len(E) and all((b, a) in S for a, b in S)
    exp = (30 * 20 + (25 ** 2 * math.acos(20 / 25) - 20 * math.sqrt(2 * 25 * 5 - 25))) * 10   # rectangle + circular segment (r=25, sagitta=5)
    assert abs(m.volume() - exp) / exp < 0.02, (m.volume(), exp)
def test_circles_are_supported_and_validated_by_the_mesh_backend():
    ok = dict(ARC, points=dict(ARC["points"], k=[15, 8]), circles=[{"c": "k", "r": 3}]); full = bm.part_mesh(ARC).volume(); m = bm.part_mesh(ok)
    assert abs((full - m.volume()) - 24 * 9 * math.sin(2 * math.pi / 48) * 10) < 6                                # a 48-gon hole through the arc-topped plate (the two paths tessellate the arc with 24 / 16 segments)
    try: bm.part_mesh(dict(ARC, circles=[{"c": "m", "r": 2}]))                                                    # a circle centred on the outline is not a valid hole
    except ValueError as e: assert "hole" in str(e)
    else: raise AssertionError
def test_js_arc_matches_python():
    f = ROOT.parent / "jcad.html"; f = f if f.exists() else ROOT / "jcad.html"
    if not f.exists() or not shutil.which("node"): return
    fn = re.search(r"function arcPts\(.*?\n?\}\n", f.read_text(encoding="utf-8"), re.S).group(0)
    cases = [((30, 20), (15, 25), (0, 20)), ((0, 0), (5, -3), (10, 0)), ((10, 0), (0, 10), (-10, 0)), ((0, 0), (3, 4), (8, 1))]
    js = json.loads(subprocess.check_output(["node", "-e", fn + f"console.log(JSON.stringify({json.dumps(cases)}.map(c=>arcPts(c[0],c[1],c[2],12))))"]))
    for c, got in zip(cases, js):
        exp = arc_pts(*c, 12); assert all(abs(p[0] - q[0]) < 1e-9 and abs(p[1] - q[1]) < 1e-9 for p, q in zip(got, exp)), c
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
