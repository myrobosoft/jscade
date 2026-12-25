import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from jcad import model, slicer
def doc(prof, **pr): return model.resolve_doc({"format": "jcad/0.1", "name": "m", "parts": {"s": {"type": "turned", "profile": prof}}, "assembly": [{"id": "s", "part": "s"}], "print": pr})
MUSH = [[0, 5], [10, 5], [10, 15], [14, 15]]          # mushroom: stem r=5 up to z=10, cap r=15 above -> a 10 mm wide overhang ring
def typed(g):
    out = {}; k = -1; typ = "MODEL"; pos = (0.0, 0.0)
    for ln in g.splitlines():
        if ln.startswith(";LAYER:"): k = int(ln[7:]); out[k] = []; typ = "MODEL"; continue
        if ln.startswith(";TYPE:"): typ = ln[6:]; continue
        w = ln.split(";")[0].split()
        if not w or w[0] not in ("G0", "G1"): continue
        v = {t[0]: float(t[1:]) for t in w[1:] if t[0] in "XYE"}
        if "X" in v:
            if w[0] == "G1" and v.get("E", 0) > 0: out[k].append((typ, pos, (v["X"], v["Y"])))
            pos = (v["X"], v["Y"])
    return out
def test_support_is_off_by_default():
    g = slicer.slice_gcode(doc(MUSH)); assert ";TYPE:SUPPORT" not in g and "support=off" in g
def test_support_under_the_overhang_only():
    g = slicer.slice_gcode(doc(MUSH, support=True)); L = typed(g); assert "support=on" in g
    sup = {k: [m for m in ms if m[0] == "SUPPORT"] for k, ms in L.items()}
    layers = [k for k, v in sup.items() if v]; assert layers and min(layers) == 0
    assert max(layers) == 48, max(layers)                        # overhang starts at layer 50, one layer of z-gap -> last support layer is 48
    for k in layers:
        for _, a, b in sup[k]:
            for p in (a, b):
                r = math.dist(p, (100, 100)); assert 5.3 <= r <= 15.2, (k, r)    # clears the stem (gap) and stays under the cap
    assert sum(math.dist(a, b) for _, a, b in sup[10]) > 20           # actually fills the ring
    assert all(m[0] == "MODEL" for m in L[60])                        # nothing above the overhang
def test_no_support_for_gentle_slopes():
    cone = [[0, 10], [10, 6]]                              # 4 mm over 10 mm height: steep wall, not an overhang
    assert ";TYPE:SUPPORT" not in slicer.slice_gcode(doc(cone, support=True))
def test_support_settings_validated():
    try: slicer.slice_gcode(doc(MUSH, support=True, overhang_angle=95))
    except ValueError: return
    raise AssertionError
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
