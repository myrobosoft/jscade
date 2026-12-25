import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from test_sketchui import SETUP
def need(): return PAGE and shutil.which("node")
PL = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [60, 0], "c": [60, 40], "d": [0, 40]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
def js(code): return run("(()=>{" + SETUP + "const PL=" + json.dumps(PL) + ",vol=sp=>CSG.volume(CSG.fromGeom(G.sketch_extrude(sp)));" + code + "})();")[0]
def test_hole_helpers_validate_before_changing_anything():
    if not need(): return
    r = js('''const out={},raw=JSON.parse(JSON.stringify(PL));
out.rect=skAddRectHole(raw,[10,10],[20,18]);out.v1=vol(raw);out.cons=raw.constraints.length;out.holes=raw.holes.length;
const before=JSON.stringify(raw);out.cross=skAddRectHole(raw,[50,10],[70,20]);out.outside=skAddRectHole(raw,[-20,-20],[-10,-10]);out.over=skAddRectHole(raw,[15,12],[30,25]);out.inner=skAddRectHole(raw,[12,12],[14,14]);out.tiny=skAddRectHole(raw,[5,5],[5,9]);out.unchanged=JSON.stringify(raw)==before;
out.tri=skAddPolyHole(raw,[[30,10],[40,10],[35,20]]);out.few=skAddPolyHole(raw,[[1,1],[2,2]]);out.bow=skAddPolyHole(raw,[[30,25],[45,35],[45,25],[30,35]]);
out.circ=skAddCircleHole(raw,[45,25],5);out.circBad=skAddCircleHole(raw,[58,20],5);out.circTiny=skAddCircleHole(raw,[5,30],0);
out.v2=vol(raw);out.n=[raw.holes.length,raw.circles.length];console.log("@@ "+JSON.stringify(out));''')
    assert r["rect"]["ok"] and r["rect"]["ids"] == ["h1_1", "h1_2", "h1_3", "h1_4"] and abs(r["v1"] - (2400 - 80) * 5) < 2e-3 * 11600 and r["cons"] == 5 and r["holes"] == 1
    assert r["cross"]["msg"] == "a hole touches or crosses the outline" and r["outside"]["msg"] == "a hole lies outside the outline" and r["over"]["msg"] == "a hole touches or crosses another hole" and r["inner"]["msg"] == "a hole lies inside another hole"
    assert r["tiny"]["msg"] == "hole is too small" and r["unchanged"] is True                                                   # a rejected hole never touches the sketch
    assert r["tri"]["ok"] and r["few"]["msg"] == "need at least 3 points" and r["bow"]["msg"] == "a loop of the sketch crosses itself"
    assert r["circ"]["ok"] and r["circBad"]["ok"] is False and r["circTiny"]["msg"] == "hole is too small" and r["n"] == [2, 1]
    assert abs(r["v2"] - (2400 - 80 - 50 - 24 * 25 * math.sin(2 * math.pi / 48)) * 5) < 2e-3 * 11000                     # rectangle 80 + triangle 50 + 48-gon circle r=5
def test_deleting_corners_whole_holes_and_inserting_on_hole_edges():
    if not need(): return
    r = js('''const out={},raw=JSON.parse(JSON.stringify(PL));skAddRectHole(raw,[10,10],[20,18]);skAddCircleHole(raw,[45,25],5);raw.fillets=[{p:"h1_1",r:1}];
out.near=skNearestLoopLine(raw,solve(raw),[15,10.4],1);const id=skInsertVertex(raw,out.near.i,out.near.p,out.near.lo);out.ins=[id,raw.holes[0].length,out.near.lo];
out.d1=skDeletePoint(raw,id);out.len=raw.holes[0].length;out.d2=skDeletePoint(raw,"h1_1");out.len2=raw.holes[0].length;out.fil=raw.fillets===undefined;
out.d3=skDeletePoint(raw,"h1_3");out.gone=[raw.holes===undefined,Object.keys(raw.points).some(k=>k.startsWith("h1_")),raw.constraints.some(c=>c.slice(1).some(x=>String(x).startsWith("h1_")))];
skAddRectHole(raw,[10,10],[20,18]);out.rm=skDeleteHole(raw,"h1_2");out.rmC=skDeleteHole(raw,"c1");out.none=skDeleteHole(raw,"zz");out.final=[raw.holes,raw.circles,Object.keys(raw.points).length];
const outerTri=JSON.parse(JSON.stringify(PL));out.outerOk=skDeletePoint(outerTri,"c").ok;out.outerRefuse=skDeletePoint(outerTri,"d");console.log("@@ "+JSON.stringify(out));''')
    assert r["near"]["lo"] == 1 and r["ins"] == ["p10", 5, 1] and r["d1"]["msg"] == "corner removed" and r["len"] == 4 and r["d2"]["msg"] == "corner removed" and r["len2"] == 3 and r["fil"] is True     # corners of a hole merge like the outline's
    assert r["d3"] == {"ok": True, "msg": "hole removed"} and r["gone"] == [True, False, False]                          # a 3-sided hole loses its last corner: the whole hole goes, with its points and constraints
    assert r["rm"]["msg"] == "hole removed" and r["rmC"]["msg"] == "circle deleted" and r["none"]["ok"] is False and r["final"][0] is None and r["final"][1] is None and r["final"][2] == 4
    assert r["outerOk"] is True and r["outerRefuse"]["msg"] == "a profile needs at least 3 sides"
def test_mouse_tools_draw_holes_with_snapping_cancel_and_undo():
    if not need(): return
    r = js('''const out={};open1(JSON.parse(JSON.stringify(PL)));const h0=hist.length;
key("r");out.tool=sk.tool;skToolClick(10.3,10.2);out.draft=sk.draft&&sk.draft.t;out.msg1=sk.msg;skToolClick(21.2,17.9);out.holes=doc.parts.s.holes.length;out.pts=[doc.parts.s.points.h1_1,doc.parts.s.points.h1_3];out.msg2=sk.msg;out.stay=sk.tool;
sk.hover=[30,30];sk.draft=null;skToolClick(0,0);skToolClick(1,1);out.badTri=doc.parts.s.holes.length;sk.draft=null;key("p");
skToolClick(30,10);skToolClick(40,10);skToolClick(35,22);const n1=doc.parts.s.holes.length;skToolClick(30.2,10.1);out.poly=[n1,doc.parts.s.holes.length];
out.tool2=sk.tool;key("o");out.tool3=sk.tool;skToolClick(48,28);skToolClick(48,32);out.circle=(doc.parts.s.circles||[]).map(c=>c.r);
sk.draft=null;sk.tool="rect";skToolClick(30,30);out.esc1=[key("Escape"),sk.draft,sk.tool];out.esc2=[key("Escape"),sk.tool];
sk.tool="poly";skToolClick(3,30);skToolClick(8,30);skToolClick(8,36);out.enter=[key("Enter"),doc.parts.s.holes.length];
out.html=el("sk").innerHTML.includes('id="skdraft"');sk.tool="rect";skToolClick(30,30);sk.hover=[40,36];out.draftSvg=skDraftSvg().includes("<rect");sk.tool=null;sk.draft=null;
const nH=doc.parts.s.holes.length;key("z",{ctrlKey:true});out.undo=[nH,doc.parts.s.holes.length,sk.s.holes.length];out.hist=hist.length-h0;console.log("@@ "+JSON.stringify(out));''')
    assert r["tool"] == "rect" and r["draft"] == "rect" and r["msg1"] == "click the opposite corner" and r["holes"] == 1 and r["pts"] == [[10, 10], [21, 18]] and r["msg2"] == "hole added" and r["stay"] == "rect"      # grid snapped, the tool stays active
    assert r["badTri"] == 1                                                                                                  # a failed placement (hole too small / not inside) adds nothing
    assert r["poly"] == [1, 2] and r["tool2"] == "poly" and r["tool3"] == "circle" and r["circle"] == [4]                      # polygon closed by clicking the first point; circle radius from the second click
    assert r["esc1"] == [True, None, "rect"] and r["esc2"] == [True, None]                                                    # Esc cancels the draft first, then the tool
    assert r["enter"][0] is True and r["enter"][1] == 3 and r["html"] and r["draftSvg"]
    assert r["undo"][1] == r["undo"][0] - 1 and r["undo"][2] == r["undo"][1]                                                  # Ctrl+Z removes the last hole and the sketch view follows
def test_new_outline_and_slot_holes_agree_with_the_python_mesh_backend():
    if not need(): return
    from jcad import backend_mesh as bm
    r = js('''const out={},raw=JSON.parse(JSON.stringify(PL));skAddRectHole(raw,[10,10],[20,18]);skAddCircleHole(raw,[45,25],5);raw.fillets=[{p:"b",r:3}];
const bad=JSON.stringify(raw),tiny=skSetOutline(raw,[[8,8],[30,8],[30,20]]);out.tiny=tiny.msg;out.same=JSON.stringify(raw)==bad;out.few=skSetOutline(raw,[[0,0],[5,5]]).msg;
const ok=skSetOutline(raw,[[0,0],[70,0],[70,45],[35,52],[0,45]]);out.ok=[ok.ok,ok.ids];out.pts=Object.keys(raw.points).sort();out.fix=raw.constraints.filter(c=>c[0]=="fix").length;out.fil=raw.fillets===undefined;out.keep=[raw.holes.length,raw.circles.length];out.v1=vol(raw);out.raw1=raw;
const raw2=JSON.parse(JSON.stringify(PL));const sl=skAddSlotHole(raw2,[15,20],[40,20],5);out.sl=[sl.ok,sl.ids.length];out.v2=vol(raw2);out.raw2=raw2;
out.slBad=skAddSlotHole(JSON.parse(JSON.stringify(PL)),[5,20],[20,20],6).msg;out.slOver=skAddSlotHole(raw2,[20,22],[30,22],3).msg;out.slSmall=skAddSlotHole(raw2,[15,5],[15,5],3).msg;console.log("@@ "+JSON.stringify(out));''')
    assert r["tiny"] == "a hole lies outside the outline" and r["same"] is True and r["few"] == "need at least 3 points"                    # a refused outline leaves the sketch untouched
    assert r["ok"][0] and r["ok"][1] == ["o1", "o2", "o3", "o4", "o5"] and r["fix"] == 1 and r["fil"] is True and r["keep"] == [1, 1]
    assert not any(k in r["pts"] for k in ("a", "b", "c", "d")) and "h1_1" in r["pts"] and "c1" in r["pts"]                                 # the old outline points are gone, the holes' points stay
    for raw, v in ((r["raw1"], r["v1"]), (r["raw2"], r["v2"])):
        ref = bm.part_mesh(raw).volume(); assert abs(v - ref) / ref < 2e-3, (v, ref)                                                       # JS and Python build the same solid
    assert r["sl"] == [True, 2] and r["slBad"] == "a hole touches or crosses the outline" and r["slSmall"] == "hole is too small" and r["slOver"] == "a hole touches or crosses another hole"
    import math; area = 60 * 40 - (2 * 5 * 25 + math.pi * 25); assert abs(r["v2"] / 5 - area) < 0.6                                       # stadium: 2r x L + pi r^2 (arcs are 16-gons)
def test_outline_and_slot_tools_and_new_sketch_from_scratch():
    if not need(): return
    r = js('''const out={};open1(JSON.parse(JSON.stringify(PL)));key("t");out.t=sk.tool;skToolClick(15,20);skToolClick(40,20);out.d=sk.draft&&[sk.draft.t,!!sk.draft.b];skToolClick(40,24);out.holes=(doc.parts.s.slots||[]).length;
key("t");key("l");out.l=sk.tool;skToolClick(5,5);skToolClick(55,5);skToolClick(55,35);skToolClick(5,35);const before=JSON.stringify(doc.parts.s.lines);skToolClick(5.1,5.1);out.outline=[doc.parts.s.lines.length,doc.parts.s.points.o1,(doc.parts.s.slots||[]).length,sk.msg];out.moved=JSON.stringify(doc.parts.s.lines)!=before;
const nH=hist.length;key("z",{ctrlKey:true});out.undo=[doc.parts.s.lines.length,sk.s.lines.length];
sk=null;el("sk").style.display="none";load({format:"jcad/0.1",name:"t",params:{},parts:{},assembly:[]});TOOLS.newSketch();out.ns=[Object.keys(doc.parts).length,sk&&sk.tool,sk&&sk.msg];
skToolClick(0,0);skToolClick(30,0);skToolClick(40,20);skToolClick(15,35);skToolClick(-5,18);skToolClick(0.1,0.1);const pk=Object.keys(doc.parts)[0];out.pent=[doc.parts[pk].lines.length,doc.parts[pk].points.o1,Object.keys(doc.parts[pk].points).length];
console.log("@@ "+JSON.stringify(out));''')
    assert r["t"] == "slot" and r["d"] == ["slot", True] and r["holes"] == 1 and r["l"] == "outline"
    assert r["outline"] == [4, [5, 5], 1, "outline replaced"] and r["moved"] and r["undo"] == [4, 4]                                      # (undo restores the rectangle outline: still 4 lines, different points)
    assert r["ns"][0] == 1 and r["ns"][1] == "outline" and r["ns"][2].startswith("click the outline corners") and r["pent"] == [5, [0, 0], 5]    # New sketch -> draw a pentagon from scratch: the placeholder points are replaced
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
