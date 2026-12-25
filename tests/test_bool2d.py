import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from test_sketchui import SETUP
from jcad import backend_mesh as bm
def need(): return PAGE and shutil.which("node")
def rect(x0, y0, x1, y1): return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
def js(code): return run("(()=>{" + SETUP + "TV.bmode='bake';const RC=(x0,y0,x1,y1)=>[[x0,y0],[x1,y0],[x1,y1],[x0,y1]];" + code + "})();")[0]
def test_clip_union_and_difference_have_exact_areas_in_every_configuration():
    if not need(): return
    r = js('''const out={},A=RC(0,0,20,10),f=(S,C,op)=>skClip(S,C,op),s=ls=>ls.map(l=>+polyArea(l).toFixed(6));
out.uni=s(f([A],RC(15,5,35,15),"union"));out.uniN=f([A],RC(15,5,35,15),"union")[0].length;out.dif=s(f([A],RC(15,5,35,15),"diff"));out.disj=s(f([A],RC(40,0,50,10),"union"));out.inside=s(f([A],RC(5,2,10,6),"union"));out.hole=s(f([A],RC(5,2,10,6),"diff"));
out.share=s(f([A],RC(20,0,40,10),"union"));out.shareN=f([A],RC(20,0,40,10),"union")[0].length;out.corner=s(f([A],RC(0,0,10,10),"diff"));out.split=s(f([RC(0,0,30,10)],RC(10,-5,20,15),"diff"));out.all=s(f([A],RC(-5,-5,30,20),"diff"));out.same=s(f([A],A,"union"));out.sameDiff=s(f([A],A,"diff"));
out.tri=s(f([A],[[10,5],[30,5],[20,25]],"diff"));console.log("@@ "+JSON.stringify(out));''')
    assert r["uni"] == [375] and r["uniN"] == 8 and r["dif"] == [175]                                                  # two overlapping rectangles
    assert r["disj"] == [200, 100] or sorted(r["disj"]) == [100, 200]                                                  # disjoint: two outlines
    assert r["inside"] == [200] and r["hole"] == [200, -20] or sorted(r["hole"]) == [-20, 200]                         # a shape inside: union unchanged; difference leaves a hole
    assert r["share"] == [400] and r["shareN"] == 4                                                                  # a shared edge disappears and the collinear vertices merge into one rectangle
    assert r["corner"] == [100] and sorted(r["split"]) == [100, 100] and r["all"] == [] and r["same"] == [200] and r["sameDiff"] == []   # L-shape, split in two, nothing left, identical
    assert r["tri"] == [156.25]                                                                                       # a triangular cutter that enters through the right edge: 200 - 43.75
def test_boolean_shapes_in_the_sketch_notch_merge_split_and_validate():
    if not need(): return
    PL = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [60, 0], "c": [60, 40], "d": [0, 40]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
    r = js("const PL=" + json.dumps(PL) + ''';const out={},areas=sp=>sketchComps(sp,solve(sp)).map(c=>[Math.abs(polyArea(c.outer)),c.holes.reduce((t,p)=>t+Math.abs(polyArea(p)),0)]);
let raw=JSON.parse(JSON.stringify(PL));out.notch=skBoolRect(raw,"diff",[50,15],[70,25]);out.a1=areas(raw);out.n1=[raw.lines.length,Object.keys(raw.points).sort().join(",")];
raw=JSON.parse(JSON.stringify(PL));out.tab=skBoolRect(raw,"union",[50,15],[75,25]);out.a2=areas(raw);raw=JSON.parse(JSON.stringify(PL));out.sp=skBoolRect(raw,"diff",[25,-5],[35,45]);out.a3=areas(raw);out.isl=(raw.islands||[]).length;
raw=JSON.parse(JSON.stringify(PL));out.sep=skBoolRect(raw,"union",[70,5],[90,15]);out.a4=areas(raw).length;out.far=skBoolRect(JSON.parse(JSON.stringify(PL)),"diff",[100,0],[110,10]);out.fullCut=skBoolRect(JSON.parse(JSON.stringify(PL)),"diff",[-5,-5],[70,50]);
raw=JSON.parse(JSON.stringify(PL));skAddRectHole(raw,[20,15],[30,25]);out.onHole=skBoolRect(raw,"diff",[25,20],[45,35]);out.inHole=skBoolRect(raw,"union",[22,17],[28,23]);
const arc=JSON.parse(JSON.stringify(PL));arc.points.m=[30,50];arc.lines[2]=["c","d","m"];const arcA=skLoopArea(skLineLoopSegs(arc.lines,solve(arc)));out.arc=skBoolRect(arc,"diff",[50,15],[70,25]);out.arcA=[arcA-skLoopArea(skLineLoopSegs(arc.lines,solve(arc))),arc.lines.filter(l=>l.length>2).length];
raw=JSON.parse(JSON.stringify(PL));skAddRectHole(raw,[5,5],[10,10]);out.keepHole=skBoolRect(raw,"diff",[50,15],[70,25]);out.hole=[(raw.holes||[]).length,areas(raw)[0]];
raw=JSON.parse(JSON.stringify(PL));out.poly=skBoolShape(raw,"diff",[[40,-5],[70,-5],[70,20]]);out.a5=areas(raw)[0][0];
console.log("@@ "+JSON.stringify(out));''')
    assert r["notch"]["ok"] and abs(r["a1"][0][0] - (2400 - 10 * 10)) < 1e-9 and r["n1"][0] == 8 and "a" not in r["n1"][1].split(",")                      # a 20 x 10 cutter over the right edge removes 10 x 10; the outline gets 8 corners
    assert r["tab"]["ok"] and abs(r["a2"][0][0] - (2400 + 15 * 10)) < 1e-9
    assert r["sp"]["ok"] and sorted(a[0] for a in r["a3"]) == [1000, 1000]                                  # a vertical cut splits the plate into the main outline and an island
    assert r["sp"]["ok"] and r["isl"] == 1 and r["sep"]["ok"] and r["a4"] == 2
    assert r["far"]["msg"] == "the shape does not touch the outline" and r["fullCut"]["msg"] == "nothing would remain of the outline"
    assert r["onHole"]["ok"] and r["inHole"]["msg"] == "the shape lies inside a hole"
    assert r["arc"]["ok"] and abs(r["arcA"][0] - 100) < 1e-9 and r["arcA"][1] == 1 and r["keepHole"]["ok"] and r["hole"][0] == 1 and abs(r["hole"][1][0] - (2400 - 100)) < 1e-9
    assert r["poly"]["ok"] and abs(r["a5"] - (2400 - (-70 + 0.8333333333 * 182))) < 1e-3                                                                                  # a triangular cutter takes a corner off
def test_tools_agree_with_the_python_mesh_backend_and_work_with_the_mouse():
    if not need(): return
    PL = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [60, 0], "c": [60, 40], "d": [0, 40]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
    r = run("(()=>{" + SETUP + "TV.bmode='bake';const PL=" + json.dumps(PL) + ''';const out={};open1(JSON.parse(JSON.stringify(PL)));key("K");out.t1=sk.tool;skToolClick(50,15);skToolClick(70,25);out.msg1=sk.msg;out.l1=doc.parts.s.lines.length;
key("u");out.t2=sk.tool;skToolClick(-10,5);skToolClick(0,5);skToolClick(0,15);skToolClick(-10,15);skToolClick(-10.1,5.1);out.msg2=sk.msg;out.l2=doc.parts.s.lines.length;
out.none=(key("a"),sk.msg);sk.tool="uni";sk.draft=null;skToolClick(-30,-30);key("a");out.arcMsg=sk.msg;key("Escape");sk.tool="cut";sk.draft=null;skToolClick(25,-5);skToolClick(35,-5);skToolClick(35,45);skToolClick(25,45);skToolClick(25.1,-5.1);out.msg3=sk.msg;out.isl=(doc.parts.s.islands||[]).length;
const sp=JSON.parse(JSON.stringify(doc.parts.s));out.raw=sp;out.v=CSG.volume(CSG.fromGeom(G.sketch_extrude(R(sp,P))));key("z",{ctrlKey:true});out.undo=(doc.parts.s.islands||[]).length;console.log("@@ "+JSON.stringify(out));})();''')[0]
    assert r["t1"] == "cut_rect" and r["msg1"] == "shape cut from the outline" and r["l1"] == 8 and r["t2"] == "uni" and r["msg2"] == "shape added to the outline"
    assert r["none"] == "start the outline first" and "three-point arc" in r["arcMsg"] and r["msg3"] == "shape cut from the outline" and r["isl"] == 1 and r["undo"] == 0
    ref = bm.part_mesh(r["raw"]).volume(); assert abs(r["v"] - ref) / ref < 2e-3 and abs(ref - (2400 - 100 + 100 - 10 * 40) * 5) < 1e-6                         # 2400 - notch 100 + tab 100 - the 10 x 40 slit: Python and the page agree
def test_arcs_circles_and_intersection_have_exact_areas():
    if not need(): return
    code = """const out={};const rect=(x0,y0,x1,y1)=>[[x0,y0],[x1,y0],[x1,y1],[x0,y1]].map((a,i,p)=>({t:"l",A:a,B:p[(i+1)%4]}));
const ar=ls=>ls.map(l=>+skLoopArea(l).toFixed(6)),circ=(x,y,r)=>skCircleLoop([x,y],r),A=rect(0,0,20,10);
out.cutHalf=ar(skClipS([A],circ(20,5,4),"diff"));out.addHalf=ar(skClipS([A],circ(20,5,4),"union"));out.intHalf=ar(skClipS([A],circ(20,5,4),"intersect"));
out.hole=ar(skClipS([A],circ(10,5,3),"diff"));out.holeKinds=skClipS([A],circ(10,5,3),"diff").map(l=>l.map(s=>s.t).join("")).sort();
out.lens=["union","diff","intersect"].map(op=>ar(skClipS([circ(0,0,5)],circ(6,0,5),op)));
out.inter=ar(skClipS([A],rect(10,-5,30,20),"intersect"));out.interInside=ar(skClipS([A],rect(5,2,10,6),"intersect"));out.interNone=skClipS([A],rect(40,0,50,10),"intersect").length;
out.arcKinds=skClipS([A],circ(20,5,4),"diff")[0].map(s=>s.t).join("");console.log("@@ "+JSON.stringify(out));"""
    r = js(code)
    half = math.pi * 16 / 2; lens = 2 * 25 * math.acos(0.6) - 3 * math.sqrt(100 - 36)
    assert abs(r["cutHalf"][0] - (200 - half)) < 1e-6 and abs(r["addHalf"][0] - (200 + half)) < 1e-6 and abs(r["intHalf"][0] - half) < 1e-6        # a circle centred on the edge: half a disc leaves / joins / remains (exact, arcs kept)
    assert sorted(r["hole"]) == [-math.pi * 9 + 0.0, 200] or (abs(sorted(r["hole"])[0] + math.pi * 9) < 1e-5 and abs(sorted(r["hole"])[1] - 200) < 1e-6)
    assert r["holeKinds"] == ["aa", "llll"]                                                                                                       # a circle inside: the outline and a circular hole loop (two arcs)
    u, d, i = r["lens"]; assert abs(u[0] - (2 * math.pi * 25 - lens)) < 1e-6 and abs(d[0] - (math.pi * 25 - lens)) < 1e-6 and abs(i[0] - lens) < 1e-6    # two circles: union, difference and the exact lens
    assert r["inter"] == [100] and r["interInside"] == [20] and r["interNone"] == 0 and "a" in r["arcKinds"]
def test_circles_arcs_and_rounded_corners_in_the_sketch_tools():
    if not need(): return
    PL = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [60, 0], "c": [60, 40], "d": [0, 40]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
    code = """const PL=%s;const out={},ol=raw=>skLoopArea(skLineLoopSegs(raw.lines,solve(raw))),cnt=raw=>[raw.lines.filter(l=>l.length>2).length,(raw.circles||[]).length,(raw.holes||[]).length,(raw.islands||[]).length],cp=()=>JSON.parse(JSON.stringify(PL));
let raw=cp();out.cut=skBoolCircle(raw,"diff",[60,20],8);out.a1=2400-ol(raw);out.k1=cnt(raw);
raw=cp();out.add=skBoolCircle(raw,"union",[0,20],8);out.a2=ol(raw)-2400;
raw=cp();out.int=skBoolCircle(raw,"intersect",[30,20],25);out.a3=ol(raw);
raw=cp();out.hole=skBoolCircle(raw,"diff",[30,20],6);out.k4=cnt(raw);out.r4=raw.circles&&raw.circles[0].r;
raw=cp();skAddCircleHole(raw,[30,20],4);out.swallow=skBoolCircle(raw,"diff",[30,20],10);out.k5=cnt(raw);
raw=cp();skAddCircleHole(raw,[30,20],4);out.cross=skBoolCircle(raw,"diff",[36,20],4).msg;
raw=cp();raw.fillets=[{p:"a",r:5},{p:"c",r:5}];out.baked=skBoolRect(raw,"diff",[55,15],[70,25]);out.fil=raw.fillets===undefined;out.k6=cnt(raw);out.a6=2400-2*(25-Math.PI*25/4)-50;out.ar6=ol(raw);
raw=cp();out.shapeArc=skBoolPoly(raw,"diff",[[50,10],[70,10],[70,30],[50,30]],[null,null,[60,36]],null);out.k7=cnt(raw);
raw=cp();out.bad=skBoolPoly(raw,"diff",[[50,10],[70,10],[70,30]],[[60,10]],null).msg;out.far=skBoolCircle(cp(),"diff",[200,200],5).msg;
console.log("@@ "+JSON.stringify(out));""" % json.dumps(PL)
    r = js(code)
    assert r["cut"]["ok"] and abs(r["a1"] - math.pi * 64 / 2) < 0.2 and r["k1"][0] >= 1 and r["add"]["ok"] and abs(r["a2"] - math.pi * 64 / 2) < 0.2 and r["int"]["ok"] and r["a3"] < 2400      # half discs cut / added at the edges (the outline gets real arcs)
    assert r["hole"]["ok"] and r["k4"] == [0, 1, 0, 0] and r["r4"] == 6                                                                                                  # a circle fully inside becomes a CIRCLE hole, not a polygon loop
    assert r["swallow"]["ok"] and r["k5"] == [0, 1, 0, 0] and r["cross"] == "shape cut from the outline"                              # a cutter that swallows a hole removes it (only the new r=10 circle hole is left); one that crosses it is refused
    assert r["baked"]["ok"] and r["fil"] and r["k6"][0] >= 2 and abs(r["ar6"] - r["a6"]) < 0.5                                                                           # rounded corners are baked into real arcs before the boolean
    assert r["shapeArc"]["ok"] and r["k7"][0] >= 1 and r["bad"] == "arc points are collinear" and r["far"] == "the shape does not touch the outline"
def test_python_builds_the_same_solid_from_boolean_results_with_arcs():
    if not need(): return
    PL = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [60, 0], "c": [60, 40], "d": [0, 40]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
    code = """const PL=%s;const out={},cp=()=>JSON.parse(JSON.stringify(PL)),res=[];
let r1=cp();skBoolCircle(r1,"diff",[60,20],8);res.push(r1);let r2=cp();skBoolCircle(r2,"union",[0,20],8);res.push(r2);let r3=cp();skBoolCircle(r3,"intersect",[30,20],25);res.push(r3);
let r4=cp();skBoolCircle(r4,"diff",[30,20],6);res.push(r4);let r5=cp();skBoolPoly(r5,"diff",[[50,10],[70,10],[70,30],[50,30]],[null,null,[60,36]],null);res.push(r5);
let r6=cp();skBoolCircle(r6,"diff",[60,20],8);skBoolRect(r6,"union",[0,-10],[30,5]);res.push(r6);
out.res=res;out.area=res.map(sp=>sketchComps(sp,solve(sp)).reduce((t,c)=>t+Math.abs(polyArea(c.outer))-c.holes.reduce((s,p)=>s+Math.abs(polyArea(p)),0),0));console.log("@@ "+JSON.stringify(out));""" % json.dumps(PL)
    r = js(code)
    for sp, a in zip(r["res"], r["area"]):
        v = bm.part_mesh(sp).volume(); assert abs(v - a * 5) < 1e-3 * v, (v, a * 5)                      # the same solid: Python volume = page area x depth (sketches without holes tessellate arcs with 24 segments in the plain Python path and 16 in the page/loops path: < 0.1 % apart)
    assert len(r["res"]) == 6
def test_holes_take_part_in_the_boolean_merge_fill_and_stay():
    if not need(): return
    PL = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [60, 0], "c": [60, 40], "d": [0, 40]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
    code = """const PL=%s;const out={},cp=()=>JSON.parse(JSON.stringify(PL)),
mat=raw=>{const q=solve(raw);let a=skLoopArea(skLineLoopSegs(raw.lines,q));for(const il of raw.islands||[])a+=skLoopArea(skLineLoopSegs(il,q));for(const h of raw.holes||[]){let s=skLineLoopSegs(h,q);a-=Math.abs(skLoopArea(s))}for(const c of raw.circles||[])a-=Math.PI*c.r*c.r;for(const s of raw.slots||[]){const L=Math.hypot(q[s.b][0]-q[s.a][0],q[s.b][1]-q[s.a][1]);a-=2*s.r*L+Math.PI*s.r*s.r}return a},
cnt=raw=>[(raw.holes||[]).length,(raw.circles||[]).length,(raw.slots||[]).length,(raw.islands||[]).length];
let raw=cp();skAddRectHole(raw,[20,15],[30,25]);out.rect=skBoolRect(raw,"diff",[25,20],[45,35]);out.m1=mat(raw);out.c1=cnt(raw);                                   // the cutter overlaps a rectangular hole: ONE merged hole
raw=cp();skAddCircleHole(raw,[30,20],4);out.circ=skBoolCircle(raw,"diff",[36,20],4);out.m2=mat(raw);out.c2=cnt(raw);
raw=cp();skAddCircleHole(raw,[30,20],4);out.fill=skBoolRect(raw,"union",[20,10],[40,30]);out.m3=mat(raw);out.c3=cnt(raw);                                      // a union that covers the hole fills it
raw=cp();skAddCircleHole(raw,[30,20],4);out.keep=skBoolRect(raw,"intersect",[10,5],[50,35]);out.m4=mat(raw);out.c4=cnt(raw);                                    // an intersection keeps the hole inside the shape
raw=cp();skAddCircleHole(raw,[30,20],4);out.inside=skBoolRect(raw,"union",[28,18],[32,22]).msg;out.inside2=skBoolRect(cp(),"diff",[1,1],[2,2]).ok;
raw=cp();skAddSlotHole(raw,[15,20],[30,20],3);out.slotCut=skBoolRect(raw,"diff",[28,10],[45,30]);out.m5=mat(raw);out.c5=cnt(raw);                                        // a slot hole crossed by the cutter becomes part of the merged hole
raw=cp();skAddCircleHole(raw,[10,10],3);skAddCircleHole(raw,[50,30],3);out.far=skBoolRect(raw,"diff",[28,18],[40,30]);out.m6=mat(raw);out.c6=cnt(raw);                    // holes that the shape does not touch keep their parametric form
console.log("@@ "+JSON.stringify(out));""" % json.dumps(PL)
    r = js(code)
    assert r["rect"]["ok"] and abs(r["m1"] - (2400 - (100 + 300 - 25))) < 1e-6 and r["c1"] == [1, 0, 0, 0]
    lens = 2 * 16 * math.acos(0.75) - 3 * math.sqrt(64 - 36)
    assert r["circ"]["ok"] and abs(r["m2"] - (2400 - (2 * math.pi * 16 - lens))) < 2e-3 and r["c2"] == [1, 0, 0, 0]                                                      # two overlapping circles: the union as one loop
    assert r["fill"]["ok"] and abs(r["m3"] - 2400) < 1e-9 and r["c3"] == [0, 0, 0, 0]
    assert r["keep"]["ok"] and abs(r["m4"] - (1200 - math.pi * 16)) < 1e-6 and r["c4"] == [0, 1, 0, 0]
    assert r["inside"] == "the shape lies inside a hole"
    assert r["slotCut"]["ok"] and r["c5"][0] == 1 and r["c5"][2] == 0 and abs(r["m5"] - (2400 - (90 + 9 * math.pi + 340 - (12 + 4.5 * math.pi)))) < 2e-3
    assert r["far"]["ok"] and r["c6"] == [1, 2, 0, 0] and abs(r["m6"] - (2400 - 12 * 12 - 2 * math.pi * 9)) < 2e-3                                                         # the two far circles stay circle entries
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
