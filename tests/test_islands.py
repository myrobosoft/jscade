import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
import test_loops as tl
from test_sketchui import SETUP
from jcad import backend_mesh as bm
def need(): return PAGE and shutil.which("node")
def island_spec(**kw):
    sp = tl.plate(); sp["points"].update({"i1": [30, -8], "i2": [50, -8], "i3": [50, 8], "i4": [30, 8]})
    sp["islands"] = [[["i1", "i2"], ["i2", "i3"], ["i3", "i4"], ["i4", "i1"]]]; sp.update(kw); return sp
def test_javascript_islands_match_python_volumes_and_validate():
    if not need(): return
    plain = island_spec(); withh = tl.with_holes(island_spec(), tl.rect_hole(35, -3, 45, 3, "q"), tl.rect_hole(-5, -3, 5, 3, "h")); ed = dict(withh, edges={"top": {"kind": "chamfer", "size": 1}})
    circ = island_spec(circles=[{"c": "k", "r": 3}]); circ["points"]["k"] = [40, 0]
    S = [plain, withh, ed, circ]; bads = [dict(plain, points=dict(plain["points"], i1=[15, -8], i4=[15, 8])), dict(plain, points=dict(plain["points"], i1=[-5, -3], i2=[5, -3], i3=[5, 3], i4=[-5, 3]))]
    r = run("(()=>{const S=" + json.dumps(S) + ",B=" + json.dumps(bads) + ',E=sp=>{try{G.sketch_extrude(sp);return null}catch(e){return e.message}};console.log("@@ "+JSON.stringify({v:S.map(sp=>CSG.volume(CSG.fromGeom(G.sketch_extrude(sp)))),e:B.map(E)}));})();')[0]
    for sp, v in zip(S, r["v"]):
        ref = bm.part_mesh(sp).volume(); assert abs(v - ref) / ref < 2e-3, (v, ref)
    assert abs(r["v"][0] - (800 + 320) * 10) < 2.5 and all("island" in e for e in r["e"])
def test_dxf_round_trip_keeps_islands_and_the_holes_inside_them():
    if not need(): return
    sp = tl.with_holes(island_spec(circles=[{"c": "k", "r": 3}]), tl.rect_hole(-6, -3, -2, 3, "h")); sp["points"]["k"] = [40, 0]
    r = run("(()=>{const sp=" + json.dumps(sp) + ';const q=solve(sp),txt=sketchToDxf(sp,q),back=dxfToParts(dxfParse(txt),{depth:10}),b=back.parts.dxf;console.log("@@ "+JSON.stringify({isl:(b.islands||[]).length,holes:(b.holes||[]).length,circ:(b.circles||[]).length,warn:back.warn,v:[CSG.volume(CSG.fromGeom(G.sketch_extrude(sp))),CSG.volume(CSG.fromGeom(G.sketch_extrude(b)))]}));})();')[0]
    assert r["isl"] == 1 and r["holes"] == 1 and r["circ"] == 1 and r["warn"] == [] and abs(r["v"][0] - r["v"][1]) / r["v"][0] < 2e-3          # two outlines, a hole in the plate, a circle in the island: all come back
def test_island_tool_delete_and_undo_in_the_editor():
    if not need(): return
    PL = tl.plate(); r = run("(()=>{" + SETUP + "const PL=" + json.dumps(PL) + ''';const out={};open1(JSON.parse(JSON.stringify(PL)));key("i");out.tool=sk.tool;out.tab=sk.tab;
skToolClick(30,-8);skToolClick(48,-8);skToolClick(48,8);skToolClick(30,8);skToolClick(30.1,-8.1);out.isl=(doc.parts.s.islands||[]).length;out.msg=sk.msg;
sk.tool="island";skToolClick(10,-3);skToolClick(35,-3);skToolClick(35,3);skToolClick(10,3);skToolClick(10.1,-3.1);out.bad=(doc.parts.s.islands||[]).length;out.badMsg=sk.msg;sk.draft=null;
const nPts=Object.keys(doc.parts.s.points).length;sk.sel=["i1_1"];key("x");out.del=[(doc.parts.s.islands||[]).length,Object.keys(doc.parts.s.points).length,nPts];
key("z",{ctrlKey:true});out.undo=(doc.parts.s.islands||[]).length;
const tri=skAddIsland(doc.parts.s,[[55,-8],[62,-8],[58,6]]);out.tri=tri.ok;out.corner=skDeletePoint(JSON.parse(JSON.stringify(doc.parts.s)),"i2_1").msg;out.rect=skDeletePoint(JSON.parse(JSON.stringify(doc.parts.s)),"i1_1").msg;
let raw=JSON.parse(JSON.stringify(doc.parts.s));out.off=skOffsetOutline(raw,2).msg;out.kept=(raw.islands||[]).length;console.log("@@ "+JSON.stringify(out));})();''')[0]
    assert r["tool"] == "island" and r["tab"] == "draw" and r["isl"] == 1 and r["msg"] == "island added"
    assert r["bad"] == 1 and "island" in r["badMsg"]                                                                       # an island overlapping the plate is refused, nothing is added
    assert r["del"][0] == 0 and r["del"][1] == r["del"][2] - 4 and r["undo"] == 1                                         # X removes the island with its points; one Undo brings it back
    assert r["tri"] and r["corner"] == "island removed" and r["rect"] == "corner removed" and r["off"] == "outline replaced" and r["kept"] == 2                          # deleting a corner of a triangle island removes the island; replacing the outline keeps the islands
def ring_specs():
    sp = tl.plate(60, 40, 5); sp["points"].update({"p1": [-5, -3], "p2": [5, -3], "p3": [5, 3], "p4": [-5, 3]}); sp["islands"] = [[["p1", "p2"], ["p2", "p3"], ["p3", "p4"], ["p4", "p1"]]]
    ring = tl.with_holes(sp, tl.rect_hole(-15, -10, 15, 10, "h")); pin_hole = dict(ring, circles=[{"c": "k", "r": 1}]); pin_hole["points"] = dict(ring["points"], k=[0, 0])
    deep = tl.with_holes(pin_hole, tl.rect_hole(-15, -10, 15, 10, "h"), tl.rect_hole(-4, -2, 4, 2, "w")); deep["points"] = dict(deep["points"]); deep["points"].update({"q1": [-1, -1], "q2": [1, -1], "q3": [1, 1], "q4": [-1, 1]})
    deep["circles"] = []; deep["islands"] = deep["islands"] + [[["q1", "q2"], ["q2", "q3"], ["q3", "q4"], ["q4", "q1"]]]
    return sp, ring, pin_hole, deep
def test_nested_islands_match_python_validate_and_round_trip_through_dxf():
    if not need(): return
    sp, ring, pin_hole, deep = ring_specs(); S = [ring, pin_hole, deep]
    bads = [dict(ring, points=dict(ring["points"], p1=[-5, -3], p2=[20, -3], p3=[20, 3], p4=[-5, 3])), dict(ring, points=dict(ring["points"], p1=[-35, -3], p2=[-25, -3], p3=[-25, 3], p4=[-35, 3])), sp]
    code = "(()=>{const S=" + json.dumps(S) + ",B=" + json.dumps(bads) + ',E=sp=>{try{G.sketch_extrude(sp);return null}catch(e){return e.message}},rt=sp=>{const q=solve(sp),b=dxfToParts(dxfParse(sketchToDxf(sp,q)),{depth:5});return{isl:(b.parts.dxf.islands||[]).length,holes:(b.parts.dxf.holes||[]).length,circ:(b.parts.dxf.circles||[]).length,v:CSG.volume(CSG.fromGeom(G.sketch_extrude(b.parts.dxf)))}};console.log("@@ "+JSON.stringify({v:S.map(sp=>CSG.volume(CSG.fromGeom(G.sketch_extrude(sp)))),e:B.map(E),rt:S.map(rt)}));})();'
    r = run(code)[0]
    for sp_, v in zip(S, r["v"]):
        ref = bm.part_mesh(sp_).volume(); assert abs(v - ref) / ref < 2e-3, (v, ref)                                                          # the page and Python build the same ring plate with its pin
    assert all("island" in e for e in r["e"])
    for (isl, holes, circ, v), sp_ in zip([(x["isl"], x["holes"], x["circ"], x["v"]) for x in r["rt"]], S):
        ref = bm.part_mesh(sp_).volume(); assert abs(v - ref) / ref < 2e-3, (v, ref)                                                          # DXF export/import keeps the nesting (depth parity decides outline or hole)
    assert [x["isl"] for x in r["rt"]] == [1, 1, 2] and [x["holes"] for x in r["rt"]] == [1, 1, 2]
def test_dxf_circle_inside_a_hole_becomes_a_round_island_and_the_editor_draws_islands_in_holes():
    if not need(): return
    def poly(pts, layer="0"): return "".join(f"0\nLINE\n8\n{layer}\n10\n{a[0]}\n20\n{a[1]}\n11\n{pts[(i+1)%len(pts)][0]}\n21\n{pts[(i+1)%len(pts)][1]}\n" for i, a in enumerate(pts))
    txt = "0\nSECTION\n2\nENTITIES\n" + poly([(0, 0), (60, 0), (60, 40), (0, 40)]) + poly([(10, 10), (50, 10), (50, 30), (10, 30)]) + "0\nCIRCLE\n8\n0\n10\n30\n20\n20\n40\n5\n0\nENDSEC\n0\nEOF\n"
    PL = tl.plate(60, 40, 5)
    code = "(()=>{" + SETUP + "const PL=" + json.dumps(PL) + ";const out={};const b=dxfToParts(dxfParse(" + json.dumps(txt) + '),{depth:5}),s=b.parts.dxf;out.isl=(s.islands||[]).length;out.arcs=s.islands?s.islands[0].map(l=>l.length):[];out.holes=(s.holes||[]).length;out.circ=(s.circles||[]).length;out.warn=b.warn;out.v=CSG.volume(CSG.fromGeom(G.sketch_extrude(s)));' \
           + 'let raw=JSON.parse(JSON.stringify(PL));skAddRectHole(raw,[-15,-10],[15,10]);open1(raw);key("i");skToolClick(-5,-3);skToolClick(5,-3);skToolClick(5,3);skToolClick(-5,3);skToolClick(-5.1,-3.1);out.inHole=[sk.msg,(doc.parts.s.islands||[]).length];' \
           + 'sk.tool="island";sk.draft=null;skToolClick(-28,-18);skToolClick(-25,-18);skToolClick(-25,-15);skToolClick(-28,-15);skToolClick(-28.1,-18.1);out.inMat=[sk.msg,(doc.parts.s.islands||[]).length];out.undo=(key("z",{ctrlKey:true}),(doc.parts.s.islands||[]).length);console.log("@@ "+JSON.stringify(out));})();'
    r = run(code)[0]
    assert r["isl"] == 1 and r["arcs"] == [3, 3] and r["holes"] == 1 and r["circ"] == 0 and r["warn"] == []                                           # the circle sits in the hole region: a round island (two arcs), not a hole
    assert abs(r["v"] - (2400 - 800 + math.pi * 25) * 5) < 2e-3 * 8000                                                                              # plate - window + disc
    assert r["inHole"] == ["island added", 1] and r["inMat"][1] == 1 and "island" in r["inMat"][0] and r["undo"] == 0                                    # an island may be drawn in the window, not in the plate material
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
