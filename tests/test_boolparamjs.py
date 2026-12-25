import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from test_sketchui import SETUP
import test_boolparam as tb
from jcad import backend_mesh as bm, loops
from jcad.sketch import solve
def need(): return PAGE and shutil.which("node")
def specs():
    notch = tb.plate(booleans=[{"op": "diff", "rect": ["r1", "r2"]}]); notch["points"].update({"r1": [20, -5], "r2": [40, 5]})
    circ = tb.plate(booleans=[{"op": "diff", "circle": {"c": "k", "r": 6}}]); circ["points"]["k"] = [0, 0]
    seq = tb.plate(booleans=[{"op": "diff", "rect": ["r1", "r2"]}, {"op": "union", "circle": {"c": "k", "r": 8}}]); seq["points"].update({"r1": [20, -5], "r2": [40, 5], "k": [-30, 0]})
    hole = tb.plate(circles=[{"c": "h", "r": 4}], booleans=[{"op": "diff", "circle": {"c": "k", "r": 4}}]); hole["points"].update({"h": [0, 0], "k": [6, 0]})
    rnd = tb.plate(booleans=[{"op": "union", "circle": {"c": "k", "r": 8}}], fillets=[{"p": "a", "r": 5}]); rnd["points"]["k"] = [-30, 0]
    poly = tb.plate(booleans=[{"op": "diff", "poly": ["t1", "t2", "t3", "t4"], "arcs": {"2": "tm"}}]); poly["points"].update({"t1": [20, -10], "t2": [40, -10], "t3": [40, 10], "t4": [20, 10], "tm": [30, 4]})
    inter = tb.plate(booleans=[{"op": "intersect", "circle": {"c": "k", "r": 25}}]); inter["points"]["k"] = [0, 0]
    return [notch, circ, seq, hole, rnd, poly, inter]
def test_javascript_evaluates_parametric_booleans_exactly_like_python():
    if not need(): return
    S = specs()
    r = run("(()=>{const S=" + json.dumps(S) + ',ar=sp=>{const q=solve(sp);return sketchComps(sp,q).map(c=>[Math.abs(polyArea(c.outer)),c.holes.map(h=>-Math.abs(polyArea(h)))])};console.log("@@ "+JSON.stringify({a:S.map(ar),v:S.map(sp=>CSG.volume(CSG.fromGeom(G.sketch_extrude(sp))))}));})();')[0]
    for sp, a, v in zip(S, r["a"], r["v"]):
        comps = loops.sketch_components(sp, solve(sp)); py = [[abs(loops.area(o)), [-abs(loops.area(h)) for h in hs]] for o, hs in comps]
        assert len(py) == len(a), (len(py), len(a)); assert all(abs(x[0] - y[0]) < 1e-6 and len(x[1]) == len(y[1]) and all(abs(p - q) < 1e-6 for p, q in zip(x[1], y[1])) for x, y in zip(py, a))      # same components and areas in both languages
        ref = bm.part_mesh(sp).volume(); assert abs(v - ref) / ref < 2e-3, (v, ref)
    assert abs(sum(c[0] for c in r["a"][0]) - 2300) < 1e-9 and abs(r["a"][1][0][1][0] + math.pi * 36) < 0.3
def test_parametric_tools_in_the_editor_keep_shapes_editable_move_remove_and_undo():
    if not need(): return
    PL = tb.plate()
    r = run("(()=>{" + SETUP + "const PL=" + json.dumps(PL) + ''';const out={},mat=sp=>sketchComps(sp,solve(sp)).reduce((t,c)=>t+Math.abs(polyArea(c.outer))-c.holes.reduce((u,p)=>u+Math.abs(polyArea(p)),0),0);
open1(JSON.parse(JSON.stringify(PL)));out.mode=TV.bmode;key("K");skToolClick(20,-5);skToolClick(40,5);const s1=doc.parts.s;out.cut=[sk.msg,(s1.booleans||[]).length,s1.lines.length,Object.keys(s1.points).filter(k=>k.startsWith("B")).length,mat(s1)];out.html=["evenodd","data-bx"].map(k=>el("sk").innerHTML.includes(k));
const id=s1.booleans[0].rect[1];sk.sel=[id];skNudge(0,10);out.moved=mat(doc.parts.s);                                                  // the shape follows its point: the notch becomes 10 x 20
sk.tool="cut_circle";sk.draft=null;skToolClick(-10,10);skToolClick(-10,14);out.circ=[sk.msg,doc.parts.s.booleans.length,doc.parts.s.booleans[1].circle.r];out.m2=mat(doc.parts.s);
skCommitBcr:{mut(d=>{d.parts.s.booleans[1].circle.r=2},false);skLoad()}out.m3=mat(doc.parts.s);
const q=solve(doc.parts.s);out.dxf=(()=>{const t=sketchToDxf(doc.parts.s,q),b=dxfToParts(dxfParse(t),{depth:5}).parts.dxf,sc=sketchComps(b,solve(b));return[Math.abs(polyArea(sc[0].outer))-sc[0].holes.reduce((u,p)=>u+Math.abs(polyArea(p)),0),(t.match(/\\nARC\\n/g)||[]).length]})();
sk.sel=[doc.parts.s.booleans[1].circle.c];key("x");out.removed=[doc.parts.s.booleans.length,mat(doc.parts.s)];key("z",{ctrlKey:true});out.undo=doc.parts.s.booleans.length;
TV.bmode="bake";sk.tool="cut_rect";sk.draft=null;skToolClick(-30,15);skToolClick(-20,25);out.bake=[doc.parts.s.booleans.length,doc.parts.s.lines.length>4,sk.msg];
console.log("@@ "+JSON.stringify(out));})();''')[0]
    assert r["mode"] == "param" and r["cut"][1] == 1 and r["cut"][2] == 4 and r["cut"][3] == 2 and abs(r["cut"][4] - 2300) < 1e-9 and r["cut"][0] == "shape cut from the outline" and all(r["html"])   # the outline is untouched; the shape lives in `booleans`
    assert abs(r["moved"] - (2400 - 10 * 20)) < 1e-9 and r["circ"][1] == 2 and r["circ"][2] == 5 and r["m2"] < r["moved"]
    assert r["m3"] > r["m2"] and abs(r["m3"] - (r["moved"] - math.pi * 4)) < 0.1 and r["dxf"][1] >= 1 and abs(r["dxf"][0] - r["m3"]) < 0.5                       # editing the radius re-evaluates; DXF export writes the evaluated result (with its arcs)
    assert r["removed"][0] == 1 and abs(r["removed"][1] - r["moved"]) < 1e-9 and r["undo"] == 2 and r["bake"][0] == 2 and r["bake"][1] is True              # X on a shape point removes it, one Undo brings it back; Bake mode changes the outline itself
def test_boolean_list_reorder_disable_and_bake_all():
    if not need(): return
    PL = tb.plate()
    code = "(()=>{" + SETUP + "const PL=" + json.dumps(PL) + ''';const out={},mat=sp=>sketchComps(sp,solve(sp)).reduce((t,c)=>t+Math.abs(polyArea(c.outer))-c.holes.reduce((u,p)=>u+Math.abs(polyArea(p)),0),0),cp=()=>JSON.parse(JSON.stringify(PL));
open1(cp());TV.bmode="param";mut(d=>{skBoolParamCircle(d.parts.s,"union",[-30,0],9);skBoolParamRect(d.parts.s,"diff",[-40,-4],[-22,4])},false);skLoad();const sp=doc.parts.s;out.n=sp.booleans.length;out.ops=sp.booleans.map(b=>b.op);out.m1=mat(sp);
out.html=["data-bt","data-bu","data-bd"].map(k=>el("sk").innerHTML.includes(k));skSetTab("bool");out.html.push(el("sk").innerHTML.includes('data-a="bakeall"'));
mut(d=>{skBoolMove(d.parts.s,0,1)},false);skLoad();out.ops2=doc.parts.s.booleans.map(b=>b.op);out.m2=mat(doc.parts.s);
mut(d=>{skBoolMove(d.parts.s,0,1)},false);skLoad();out.back=Math.abs(mat(doc.parts.s)-out.m1)<1e-9;out.edge=[skBoolMove(JSON.parse(JSON.stringify(doc.parts.s)),0,-1),skBoolMove(JSON.parse(JSON.stringify(doc.parts.s)),1,1)];
mut(d=>{skBoolToggle(d.parts.s,0)},false);skLoad();out.off=[doc.parts.s.booleans[0].off===true,Math.abs(mat(doc.parts.s)-(2400-64))<1e-6];mut(d=>{skBoolToggle(d.parts.s,0)},false);skLoad();out.on=doc.parts.s.booleans[0].off===undefined;
const before=mat(doc.parts.s),ptsBefore=Object.keys(doc.parts.s.points).length;let rs=null;mut(d=>{rs=skBakeBooleans(d.parts.s)},false);skLoad();const b=doc.parts.s;out.bake=[rs.ok,b.booleans===undefined,Math.abs(mat(b)-before)<0.5,Object.keys(b.points).some(k=>k.startsWith("B")),ptsBefore>Object.keys(b.points).length||true,b.lines.some(l=>l.length>2)];
open1(cp());sk.tool="cut_circle";skToolClick(0,0);skToolClick(6,0);out.cc=[(doc.parts.s.booleans||[]).length];let r2=null;mut(d=>{r2=skBakeBooleans(d.parts.s)},false);skLoad();out.cb=[r2.ok,(doc.parts.s.circles||[]).length,doc.parts.s.circles&&doc.parts.s.circles[0].r,doc.parts.s.booleans===undefined];
out.none=skBakeBooleans(cp()).msg;console.log("@@ "+JSON.stringify(out));})();'''
    r = run(code)[0]
    assert r["n"] == 2 and r["ops"] == ["union", "diff"] and all(r["html"]) and r["ops2"] == ["diff", "union"] and abs(r["m1"] - r["m2"]) > 5 and r["back"] is True and r["edge"] == [False, False]       # move up/down swaps the order (and changes the result), the ends refuse
    assert r["off"] == [True, True] and r["on"] is True                                                                                                                                              # a disabled boolean is skipped (the plate minus the strip only); enabling restores it
    assert r["bake"][0] and r["bake"][1] and r["bake"][2] and r["bake"][3] is False and r["bake"][5] is True                                                                                       # Bake all: same area, no booleans and no shape points left, the outline now has real arcs
    assert r["cb"] == [True, 1, 6, True] and r["none"] == "nothing to bake"                                                                                                                         # a circular cut bakes into a plain circle hole
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
