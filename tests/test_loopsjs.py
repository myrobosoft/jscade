import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
import test_loops as tl
from jcad import backend_mesh as bm
def need(): return PAGE and shutil.which("node")
def specs():
    L = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [40, 0], "c": [40, 15], "d": [15, 15], "e": [15, 30], "f": [0, 30]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "e"], ["e", "f"], ["f", "a"]], "constraints": [["fix", "a"]], "depth": 4}
    L2 = tl.with_holes(L, tl.rect_hole(3, 3, 12, 12, "p"), tl.rect_hole(22, 3, 36, 10, "q"), tl.rect_hole(2, 18, 8, 27, "r")); L2["circles"] = [{"c": "k", "r": 2}]; L2["points"]["k"] = [30, 12.5]
    rr = tl.with_holes(tl.plate(), tl.rect_hole(-6, -4, 6, 4, "h")); rr["fillets"] = [{"p": "h0", "r": 2}, {"p": "h2", "r": 2}]
    arc = tl.with_holes(tl.plate(), ({"u": [-5, 0], "v": [5, 0], "w": [0, 4], "m": [0, -4]}, [["u", "w"], ["w", "v"], ["v", "m"], ["m", "u"]]))
    ed = tl.with_holes(tl.plate(), tl.rect_hole(-5, -3, 5, 3, "h"), edges={"top": {"kind": "chamfer", "size": 2}})
    ed2 = tl.plate(circles=[{"c": "k", "r": 4}], edges={"top": {"kind": "fillet", "size": 1.5}, "bottom": {"kind": "chamfer", "size": 1}}); ed2["points"]["k"] = [0, 0]
    return [tl.with_holes(tl.plate(), tl.rect_hole(-5, -3, 5, 3, "h")), L2, rr, arc, ed, ed2]
def test_javascript_hole_loops_match_the_python_volumes():
    if not need(): return
    S = specs(); r = run("(()=>{const S=" + json.dumps(S) + ';console.log("@@ "+JSON.stringify(S.map(sp=>CSG.volume(CSG.fromGeom(G.sketch_extrude(sp))))));})();')[0]
    for sp, v in zip(S, r):
        ref = bm.part_mesh(sp).volume(); assert abs(v - ref) / ref < 2e-3, (v, ref)
    assert abs(r[0] - 7400) < 7400 * 2e-3                                                                         # 40x20x10 with a 10x6 hole
def test_javascript_validation_and_dxf_round_trip_of_hole_loops():
    if not need(): return
    code = '''const out={},E=sp=>{try{G.sketch_extrude(sp);return null}catch(e){return e.message}};const S=''' + json.dumps([tl.with_holes(tl.plate(), b) for b in (tl.rect_hole(15, -3, 25, 3, "x"), tl.rect_hole(-30, -30, -25, -25, "y"))] + [tl.with_holes(tl.plate(), tl.rect_hole(-5, -3, 5, 3, "h"), tl.rect_hole(-1, -1, 1, 1, "g"))]) + ''';out.err=S.map(E);
const good=''' + json.dumps(tl.with_holes(tl.plate(circles=[{"c": "k", "r": 3}]), tl.rect_hole(-12, -5, -4, 5, "h"))) + ''';good.points.k=[10,0];const q=solve(good),txt=sketchToDxf(good,q),back=dxfToParts(dxfParse(txt),{depth:10});
const sp=back.parts.dxf;out.hl=(sp.holes||[]).length;out.circ=(sp.circles||[]).length;out.warn=back.warn;out.layers=(txt.match(/\\nHOLES\\n/g)||[]).length;out.vol=[CSG.volume(CSG.fromGeom(G.sketch_extrude(good))),CSG.volume(CSG.fromGeom(G.sketch_extrude(sp)))];
console.log("@@ "+JSON.stringify(out));'''
    r = run("(()=>{" + code + "})();")[0]
    assert "crosses the outline" in r["err"][0] and "outside the outline" in r["err"][1] and "inside another hole" in r["err"][2]
    assert r["hl"] == 1 and r["circ"] == 1 and r["warn"] == [] and r["layers"] == 5                                       # 4 hole-loop lines + 1 circle on layer HOLES; both come back
    assert abs(r["vol"][0] - r["vol"][1]) < 0.5 and abs(r["vol"][0] - bm.part_mesh(tl.with_holes(tl.plate(circles=[{"c": "k", "r": 3}]), tl.rect_hole(-12, -5, -4, 5, "h")) if False else tl.with_holes(dict(tl.plate(circles=[{"c": "k", "r": 3}]), points=dict(tl.plate()["points"], k=[10, 0])), tl.rect_hole(-12, -5, -4, 5, "h"))).volume()) < 0.5    # export -> import keeps the shape
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
