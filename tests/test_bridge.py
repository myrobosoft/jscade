import math, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from jcad import model, slicer
from test_support import doc as turned_doc, MUSH, typed
def scene(parts, assembly, **pr): return model.resolve_doc({"format": "jcad/0.1", "name": "b", "parts": parts, "assembly": assembly, "print": pr})
def bridge_doc(axis="x", **pr):                                  # two 10x10x20 pillars 40 apart (centres) with a 50x10x4 plate on top: a 30 mm gap to bridge
    p = [20, 0] if axis == "x" else [0, 20]; plate = [50, 10, 4] if axis == "x" else [10, 50, 4]
    return scene({"pil": {"type": "box", "size": [10, 10, 20]}, "plate": {"type": "box", "size": plate}},
                 [{"id": "L", "part": "pil", "pos": [-p[0], -p[1], 10]}, {"id": "R", "part": "pil", "pos": [p[0], p[1], 10]}, {"id": "T", "part": "plate", "pos": [0, 0, 22]}], **pr)
def layer_lines(g, k):
    out = []; on = False
    for ln in g.splitlines():
        if ln.startswith(";LAYER:"): on = int(ln[7:]) == k; continue
        if on: out.append(ln)
    return out
def bridge_moves(g, k):
    """[(a, b, e, f)] of the extruding moves printed under ;TYPE:BRIDGE in layer k."""
    pos = None; typ = None; out = []; f = None
    for ln in layer_lines(g, k):
        if ln.startswith(";TYPE:"): typ = ln[6:]; continue
        w = ln.split(";")[0].split()
        if not w or w[0] not in ("G0", "G1"): continue
        v = {t[0]: float(t[1:]) for t in w[1:] if t[0] in "XYEF"}
        if "F" in v: f = v["F"]
        if "X" in v:
            if w[0] == "G1" and v.get("E", 0) > 0 and typ == "BRIDGE": out.append((pos, (v["X"], v["Y"]), v["E"], f))
            pos = (v["X"], v["Y"])
    return out
def test_bridge_between_pillars_runs_along_the_anchored_direction_slowly():
    g = slicer.slice_gcode(bridge_doc()); assert "bridge=on bridged_layers=1" in g
    mv = bridge_moves(g, 100); assert len(mv) > 10 and all(m[3] == 25 * 60 for m in mv[1:])                   # first move carries the F word, the rest keep bridge_speed
    assert all(abs(a[1] - b[1]) < 1e-6 for a, b, _, _ in mv)                                                   # lines along X: anchored on both pillars, not along the free Y direction
    xs = [p[0] for a, b, _, _ in mv for p in (a, b)]; assert abs(min(xs) - (100 - 16)) < 0.45 and abs(max(xs) - (100 + 16)) < 0.45          # the 30 mm gap plus 1 mm anchor into each pillar
    assert not bridge_moves(g, 101) and not bridge_moves(g, 99)                                                  # the layers above are carried by the bridge itself
    g0 = slicer.slice_gcode(bridge_doc(bridge=False)); assert ";TYPE:BRIDGE" not in g0 and "bridge=off" in g0
def test_direction_follows_the_pillars_and_cantilevers_anchor_on_one_side():
    mv = bridge_moves(slicer.slice_gcode(bridge_doc("y")), 100); assert len(mv) > 10 and all(abs(a[0] - b[0]) < 1e-6 for a, b, _, _ in mv)       # pillars along Y -> lines along Y
    cant = scene({"pil": {"type": "box", "size": [10, 10, 20]}, "plate": {"type": "box", "size": [40, 10, 4]}}, [{"id": "P", "part": "pil", "pos": [0, 0, 10]}, {"id": "T", "part": "plate", "pos": [15, 0, 22]}])
    g = slicer.slice_gcode(cant); mv = bridge_moves(g, 100); assert mv and all(abs(a[1] - b[1]) < 1e-6 for a, b, _, _ in mv)                # plate hangs 15 mm past the pillar along +X: the lines start on the pillar
    assert min(p[0] for a, b, _, _ in mv for p in (a, b)) < 100 + 5 + 0.5
def test_flow_anchor_and_no_bridging_on_supported_stacks():
    g = slicer.slice_gcode(bridge_doc(bridge_flow=0.8)); gn = slicer.slice_gcode(bridge_doc(bridge_flow=1.0))
    r = lambda gg: sum(e for *_, e, f in bridge_moves(gg, 100)) / sum(math.dist(a, b) for a, b, _, _ in bridge_moves(gg, 100)); assert abs(r(g) / r(gn) - 0.8) < 0.01
    narrow = bridge_moves(slicer.slice_gcode(bridge_doc(bridge_anchor=0)), 100); xs = [p[0] for a, b, _, _ in narrow for p in (a, b)]; assert abs(min(xs) - 85) < 0.45 and abs(max(xs) - 115) < 0.45   # no anchor: exactly the gap
    stack = scene({"a": {"type": "box", "size": [30, 20, 10]}, "b": {"type": "box", "size": [20, 10, 6]}}, [{"id": "A", "part": "a", "pos": [0, 0, 5]}, {"id": "B", "part": "b", "pos": [0, 0, 13]}])
    assert "bridged_layers=0" in slicer.slice_gcode(stack)
def test_settings_validated():
    for bad in ({"bridge_speed": 0}, {"bridge_flow": 2}, {"bridge_anchor": -1}, {"support_interface": 1.5}, {"support_interface": 11}):
        try: slicer.slice_gcode(bridge_doc(**bad))
        except ValueError as e: assert "invalid bridge/support settings" in str(e)
        else: raise AssertionError(bad)
def test_support_interface_layers_are_dense_and_only_under_the_overhang():
    g = slicer.slice_gcode(turned_doc(MUSH, support=True, support_interface=2)); L = typed(g)
    iface = sorted(k for k, ms in L.items() if any(m[0] == "SUPPORT-INTERFACE" for m in ms)); assert iface == [47, 48], iface                # overhang at layer 50, z-gap 1, two interface layers
    n_iface = sum(1 for m in L[48] if m[0] == "SUPPORT-INTERFACE"); n_norm = sum(1 for m in L[46] if m[0] == "SUPPORT"); assert n_iface > 3 * n_norm
    assert sum(1 for m in L[48] if m[0] == "SUPPORT") < sum(1 for m in L[46] if m[0] == "SUPPORT")             # the interface replaces the sparse lines there, not adds to them
    assert ";TYPE:SUPPORT-INTERFACE" not in slicer.slice_gcode(turned_doc(MUSH, support=True))
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
