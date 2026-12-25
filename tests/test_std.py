import math, pathlib, re, json
from jcad import model, backend_mesh as bm, stdparts
ROOT = pathlib.Path(__file__).parent.parent
def raises(f):
    try: f()
    except ValueError: return True
    return False
def test_expand_and_errors():
    assert stdparts.expand({"type": "std", "std": "ISO4762", "size": "M6", "length": 20})["profile"] == [[-20, 3.0], [0, 3.0], [0, 5.0], [6, 5.0]]
    assert raises(lambda: stdparts.expand({"type": "std", "std": "ISO4762", "size": "M7", "length": 20}))
    assert raises(lambda: stdparts.expand({"type": "std", "std": "nope", "size": "M6"}))
def test_fasteners_example():
    d = model.load(ROOT / "examples" / "fasteners.jcad.json"); model.validate(d); r = model.resolve_doc(d)
    for k, s in r["parts"].items():
        m = bm.part_mesh(s); E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]
        S = set(E); assert len(S) == len(E) and all((b, a) in S for a, b in S), k
        assert m.volume() > 0, k
    v = bm.part_mesh(r["parts"]["nut"]).volume(); ex = (math.sqrt(3) / 2 * 10 ** 2 - math.pi * 3 ** 2) * 5.2
    assert abs(v - ex) / ex < 0.03, (v, ex)
def test_js_table_matches_python():
    f = ROOT.parent / "jcad.html"
    if not f.exists(): f = ROOT / "jcad.html"
    if not f.exists(): return
    js = json.loads(re.search(r"const STD=(\{.*?\});\n", f.read_text(encoding="utf-8"), re.S).group(1))
    assert js == {"ISO4762": stdparts.ISO4762, "ISO4032": stdparts.ISO4032, "ISO7089": stdparts.ISO7089, "bearing": stdparts.BEARING}
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
