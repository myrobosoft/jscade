import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from test_sketchui import SETUP
from test_draw import PL
def need(): return PAGE and shutil.which("node")
def js(code): return run("(()=>{" + SETUP + "const PL=" + json.dumps(PL) + ",vol=sp=>CSG.volume(CSG.fromGeom(G.sketch_extrude(sp))),oarea=sp=>Math.abs(polyArea(sketchPolys(sp,solve(sp)).outer));" + code + "})();")[0]
def test_tangent_arc_maths_in_many_cases():
    if not need(): return
    r = js('''const out=[];let seed=11;const rnd=()=>{seed=(seed*16807)%2147483647;return seed/2147483647};
for(let i=0;i<40;i++){const th=rnd()*6.28,t=[Math.cos(th),Math.sin(th)],S=[rnd()*20-10,rnd()*20-10],E=[S[0]+rnd()*40-20,S[1]+rnd()*40-20],M=skTangentArcMid(t,S,E);if(!M){out.push(null);continue}
const c=arc3(S,M,E);const n=[-t[1],t[0]],toC=[c.c[0]-S[0],c.c[1]-S[1]],along=toC[0]*t[0]+toC[1]*t[1],perp=Math.hypot(toC[0]*n[0]+toC[1]*n[1])-c.r;
const a0=c.a0,tan=[-Math.sin(a0)*(c.sw>0?1:-1),Math.cos(a0)*(c.sw>0?1:-1)];out.push([Math.abs(along),Math.abs(perp),Math.hypot(tan[0]-t[0],tan[1]-t[1])])}
out.push(skTangentArcMid([1,0],[0,0],[10,0]));console.log("@@ "+JSON.stringify(out));''')
    good = [x for x in r[:-1] if x]; assert len(good) >= 38 and r[-1] is None                                                         # E on the tangent line: no arc
    for along, perp, dtan in good: assert along < 1e-9 and perp < 1e-9 and dtan < 1e-9, (along, perp, dtan)                              # the centre lies on the normal at S, and the arc leaves S along the given direction
def test_outline_with_three_point_and_tangent_arcs_drawn_by_clicks():
    if not need(): return
    r = js('''const out={};open1(JSON.parse(JSON.stringify(PL)));key("l");skToolClick(10,10);skToolClick(50,10);skToolClick(50,30);
key("a");out.m1=sk.msg;skToolClick(10,30);out.wait=!!sk.draft.wait;out.msg2=sk.msg;skToolClick(30,50);out.afterArc=[sk.draft.pts.length,sk.draft.segs.length,sk.draft.mode];skToolClick(10.1,10.1);
const sp=doc.parts.s;out.lines=sp.lines;out.area=oarea(sp);out.msg3=sk.msg;console.log("@@ "+JSON.stringify(out));''')
    assert "three-point arc" in r["m1"] and r["wait"] and r["msg2"] == "click a point on the arc" and r["afterArc"] == [4, 3, None]
    assert [len(l) for l in r["lines"]] == [2, 2, 3, 2] and r["msg3"] == "outline replaced"
    assert abs(r["area"] - (800 + 8 * 400 * math.sin(math.pi / 16))) < 1e-6                                                                          # rectangle + a semicircle (radius 20) on top
    t = js('''const out={};open1(JSON.parse(JSON.stringify(PL)));key("l");skToolClick(10,10);key("g");skToolClick(40,25);out.noPrev=sk.msg;out.n1=sk.draft.pts.length;''' + '''sk.draft=null;sk.tool="outline";skToolClick(5,5);skToolClick(35,5);key("g");skToolClick(55,25);out.tan=[sk.draft.pts.length,sk.draft.segs[0],sk.draft.segs[1]];skToolClick(55,40);skToolClick(5,40);skToolClick(5.1,5.1);
out.lines=doc.parts.s.lines.map(l=>l.length);out.area=oarea(doc.parts.s);out.bad=(sk.draft=null,sk.tool="outline",skToolClick(5,5),skToolClick(35,5),key("g"),skToolClick(60,5),sk.msg);console.log("@@ "+JSON.stringify(out));''')
    assert t["noPrev"] == "tangent arc needs a previous segment" and t["n1"] == 1                                                         # the first segment has no direction to be tangent to; nothing was added
    assert t["lines"] == [2, 3, 2, 2, 2] and t["tan"][0] == 3 and t["tan"][1] is None and t["tan"][2] is not None
    assert t["bad"] == "the tangent arc cannot reach that point"                                                                            # the end point on the tangent line
def test_slots_are_features_with_centres_radius_and_dxf():
    if not need(): return
    r = js('''const out={},raw=JSON.parse(JSON.stringify(PL)),s=skAddSlotHole(raw,[15,20],[40,20],5);out.s=[s.ok,s.ids,JSON.stringify(raw.slots),Object.keys(raw.points).length];out.v=vol(raw);
const q=solve(raw),txt=sketchToDxf(raw,q);out.dxf=[(txt.match(/\\nARC\\n/g)||[]).length,(txt.match(/\\nLINE\\n/g)||[]).length];const back=dxfToParts(dxfParse(txt),{depth:5}).parts.dxf;out.back=[(back.holes||[]).length,back.lines.length];
open1(raw);sk.sel=["s1a"];skCommitSlotR(0,"3");out.r=doc.parts.s.slots[0].r;out.html=el("sk").innerHTML.includes("<polygon");key("x");out.gone=[doc.parts.s.slots===undefined,Object.keys(doc.parts.s.points).length];
skAddSlotHole(doc.parts.s,[15,20],[40,20],5);sk.sel=["s1b"];key("Delete");out.del=[doc.parts.s.slots===undefined];console.log("@@ "+JSON.stringify(out));''')
    assert r["s"][0] and r["s"][1] == ["s1a", "s1b"] and json.loads(r["s"][2]) == [{"a": "s1a", "b": "s1b", "r": 5}] and r["s"][3] == 6
    assert abs(r["v"] / 5 - (2400 - (250 + 2 * 12 * 25 * math.sin(math.pi / 24)))) < 0.5 and r["dxf"] == [2, 4 + 2] and r["back"][0] == 1                                          # 2 semicircles + 2 sides on layer HOLES (+ the 4 outline lines); the slot comes back as a hole loop
    assert r["r"] == 3 and r["html"] and r["gone"] == [True, 4] and r["del"] == [True]
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
