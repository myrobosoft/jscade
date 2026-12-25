import pathlib, struct, tempfile, os
from jcad import model, backend_mesh as bm
EX = pathlib.Path(__file__).parent.parent / "examples" / "gearbox.jcad.json"

def test_parts_watertight_and_positive():
    r = model.resolve_doc(model.load(EX))
    for name, s in r["parts"].items():
        m = bm.part_mesh(s); E = [(a, b) for t in m.t for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))]
        S = set(E); assert len(S) == len(E), f"{name}: duplicate directed edge"
        assert all((b, a) in S for a, b in S), f"{name}: open or inconsistent edge"
        assert m.volume() > 0, name
def test_gear_volume_sane():
    r = model.resolve_doc(model.load(EX)); v = bm.part_mesh(r["parts"]["gear1"]).volume()
    import math; assert 0.5 * math.pi * 16 ** 2 * 12 < v < math.pi * 18 ** 2 * 12  # between root disc and tip disc
def test_stl_roundtrip():
    r = model.resolve_doc(model.load(EX)); t = bm.triangles(r); p = os.path.join(tempfile.mkdtemp(), "o.stl"); bm.write_stl(t, p)
    d = open(p, "rb").read(); assert struct.unpack("<I", d[80:84])[0] == len(t) and len(d) == 84 + 50 * len(t)
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
