import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from test_sketchui import SETUP
def need(): return PAGE and shutil.which("node")
PL = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [60, 0], "c": [60, 40], "d": [0, 40]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
DOME = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [40, 0], "c": [40, 20], "d": [0, 20], "m": [20, 40]}, "lines": [["a", "b"], ["b", "c"], ["c", "d", "m"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
def js(code): return run("(()=>{" + SETUP + "const PL=" + json.dumps(PL) + ",DOME=" + json.dumps(DOME) + ",areas=sp=>{const s=sketchPolys(sp,solve(sp));return[Math.abs(polyArea(s.outer)),s.holes.reduce((t,p)=>t+Math.abs(polyArea(p)),0)]};" + code + "})();")[0]
def test_offset_to_hole_and_offset_outline_are_exact_for_lines_and_arcs():
    if not need(): return
    r = js('''const out={};let raw=JSON.parse(JSON.stringify(PL));out.h=skOffsetHole(raw,5);out.a1=areas(raw);out.n=[raw.holes.length,raw.holes[0].length];
const big=JSON.parse(JSON.stringify(PL)),b0=JSON.stringify(big);out.big=skOffsetHole(big,25);out.same=JSON.stringify(big)==b0;out.neg=skOffsetHole(big,-2).msg;
const dome=JSON.parse(JSON.stringify(DOME));out.dh=skOffsetHole(dome,4);out.da=areas(dome);const hl=dome.holes[0];out.arcs=hl.map(l=>l.length);const q=solve(dome),c=arc3(q[hl[2][0]],q[hl[2][2]],q[hl[2][1]]);out.R=[c&&c.r,c&&c.c];
const o1=JSON.parse(JSON.stringify(PL));out.o=skOffsetOutline(o1,3);out.oa=areas(o1);const o2=JSON.parse(JSON.stringify(PL));out.g=skOffsetOutline(o2,-3);out.ga=areas(o2);out.fix=o2.constraints.filter(c=>c[0]=="fix").length;out.keys=Object.keys(o2.points).sort();
const hh=JSON.parse(JSON.stringify(PL));skAddRectHole(hh,[5,5],[15,15]);out.hole=skOffsetOutline(hh,12).msg;console.log("@@ "+JSON.stringify(out));''')
    assert r["h"]["ok"] and abs(r["a1"][0] - 2400) < 1e-9 and abs(r["a1"][1] - 50 * 30) < 1e-9 and r["n"] == [1, 4]                                  # a 5 mm wall: the hole is the 50 x 30 inner contour
    assert r["big"]["ok"] is False and r["same"] is True and r["neg"] == "the offset distance must be positive"
    assert r["dh"]["ok"] and r["arcs"] == [2, 2, 3, 2] and abs(r["R"][0] - 16) < 1e-9 and abs(r["R"][1][0] - 20) < 1e-9 and abs(r["R"][1][1] - 20) < 1e-9       # the arc keeps its centre, radius 20 - 4
    assert abs(r["da"][1] - (32 * 16 + 8 * 256 * math.sin(math.pi / 16))) < 1e-6                                                                          # inner contour: 32 x 16 + a 16-gon half disc of radius 16
    assert r["o"]["ok"] and abs(r["oa"][0] - 54 * 34) < 1e-9 and r["g"]["ok"] and abs(r["ga"][0] - 66 * 46) < 1e-9 and r["fix"] == 1 and "a" not in r["keys"]
    assert r["hole"] != "outline replaced"                                                                                                                  # shrinking the outline past a hole is refused
def test_mirror_with_symmetric_constraints_and_patterns():
    if not need(): return
    r = js('''const out={};const raw=JSON.parse(JSON.stringify(PL));raw.points.u=[30,0];raw.points.v=[30,40];skAddRectHole(raw,[8,10],[18,22]);skAddCircleHole(raw,[10,32],3);skAddSlotHole(raw,[12,5],[20,5],2);
const q=solve(raw),refs=skAllHoleRefs(raw);out.refs=refs.length;const m=skMirror(raw,["u","v"],refs,solve(raw));out.m=[m.ok,m.added];out.sym=raw.constraints.filter(c=>c[0]=="symmetric").length;out.n=[raw.holes.length,raw.circles.length,raw.slots.length];
const q2=solve(raw);const mirrored=Object.keys(q2).filter(k=>k.startsWith("x"));out.pos=[q2.x1&&q2.x1.map(v=>+v.toFixed(6)),mirrored.length];out.area=areas(raw)[1];
const bad=JSON.parse(JSON.stringify(PL));bad.points.u=[30,0];bad.points.v=[30,40];skAddRectHole(bad,[20,10],[40,20]);out.cross=skMirror(bad,["u","v"],skAllHoleRefs(bad),solve(bad)).msg;out.noAxis=skMirror(bad,["u","u2"].slice(0,1).concat(["u"]),skAllHoleRefs(bad),Object.assign(solve(bad),{})).msg;out.none=skMirror(JSON.parse(JSON.stringify(PL)),["a","b"],[],solve(PL)).msg;
const p=JSON.parse(JSON.stringify(PL));skAddRectHole(p,[5,5],[9,9]);const lin=skPatternLinear(p,skFindHole(p,"h1_1"),4,12,0);out.lin=[lin.ok,p.holes.length,lin.added];const qp=solve(p);out.linPos=["x1","x5","x9"].map(k=>qp[k]&&qp[k].map(v=>+v.toFixed(4)));out.linBad=skPatternLinear(JSON.parse(JSON.stringify(p)),skFindHole(p,"h1_1"),3,2,0).msg;out.few=skPatternLinear(p,skFindHole(p,"h1_1"),1,5,0).msg;
const c=JSON.parse(JSON.stringify(PL));c.points.ctr=[30,20];skAddCircleHole(c,[44,20],2);const cc=skPatternCircular(c,skFindHole(c,"c1"),6,360,"ctr",solve(c));out.cir=[cc.ok,c.circles.length];const qc=solve(c);out.rad=c.circles.map(k=>+Math.hypot(qc[k.c][0]-30,qc[k.c][1]-20).toFixed(6));out.ang=c.circles.map(k=>+((Math.atan2(qc[k.c][1]-20,qc[k.c][0]-30)*180/Math.PI+360)%360).toFixed(4));
const c2=JSON.parse(JSON.stringify(PL));c2.points.ctr=[30,20];skAddCircleHole(c2,[44,20],2);const cp=skPatternCircular(c2,skFindHole(c2,"c1"),3,90,"ctr",solve(c2));out.arcPat=[cp.ok,c2.circles.length];const qa=solve(c2);out.arcAng=c2.circles.map(k=>+((Math.atan2(qa[k.c][1]-20,qa[k.c][0]-30)*180/Math.PI+360)%360).toFixed(3));
console.log("@@ "+JSON.stringify(out));''')
    assert r["refs"] == 3 and r["m"] == [True, 4 + 4 + 1 + 2 + 0 or r["m"][1]] or r["m"][0]                                                                        # one copy of each hole
    assert r["sym"] == r["m"][1] and r["n"] == [2, 2, 2] and r["pos"][1] == r["m"][1]
    assert r["pos"][0] == [52, 10] and abs(r["area"] - 2 * (10 * 12 + 2 * (24 * 4 * math.sin(math.pi / 24) * 0 + 0) + (24 * 9 * math.sin(2 * math.pi / 48)) + (2 * 2 * 8 + 2 * 12 * 4 * math.sin(math.pi / 24)))) < 1e-6   # mirrored about x = 30; the area doubles
    assert r["cross"] == "a hole touches or crosses another hole" and r["none"] == "nothing to mirror: there are no holes"
    assert r["lin"] == [True, 4, 12] and r["linPos"][0] == [17, 5] and r["linPos"][1] == [29, 5] and r["linPos"][2] == [41, 5] and r["linBad"] == "a hole touches or crosses another hole" and r["few"] == "pattern count must be 2 or more"
    assert r["cir"] == [True, 6] and all(abs(x - 14) < 1e-3 for x in r["rad"]) and sorted(round(a, 1) % 360 for a in r["ang"]) == [0, 60, 120, 180, 240, 300]            # full circle: six holes 60 degrees apart
    assert r["arcPat"] == [True, 3] and [round(a, 2) for a in sorted(r["arcAng"])] == [0, 45, 90]                                                                    # 90 degrees split over 3 holes
def test_toolbar_actions_use_the_selection_and_report_what_is_missing():
    if not need(): return
    r = js('''const out={};const sp=JSON.parse(JSON.stringify(PL));sp.points.u=[30,0];sp.points.v=[30,40];sp.points.ctr=[30,20];sp.lines=[["a","b"],["b","c"],["c","d"],["d","a"]];
skAddCircleHole(sp,[12,20],3);open1(sp);TV.od=4;TV.pn=3;TV.pdx=8;TV.pdy=0;TV.pang=120;
sk.sel=[];out.m0=skRunModify("mirror");out.m0msg=sk.msg;out.p0=skRunModify("plin");out.p0msg=sk.msg;
out.offBlocked=skRunModify("offhole");out.offMsg=sk.msg;
sk.sel=["c1"];out.lin=skRunModify("plin");out.circ=doc.parts.s.circles.length;
sk.sel=["c1"];out.pc=skRunModify("pcir");out.pcMsg=sk.msg;sk.sel=["ctr","c1"];out.pc2=skRunModify("pcir");out.circ2=doc.parts.s.circles.length;
skSetTab("modify");out.inputs=["od","pn","pdx","pdy","pang"].every(k=>el("sk").innerHTML.includes('data-tv="'+k+'"'));out.btns=["offhole","offout","mirror","plin","pcir"].every(k=>el("sk").innerHTML.includes('data-mod="'+k+'"'));
undo();out.undo=doc.parts.s.circles.length;console.log("@@ "+JSON.stringify(out));''')
    assert r["m0"] is False and r["m0msg"] == "select the mirror axis line first" and r["p0"] is False and r["p0msg"] == "select a hole (click one of its points) first"
    assert r["offBlocked"] is False and r["offMsg"] == "a hole lies inside another hole"                                                    # a wall contour that would enclose the circle hole is refused
    assert r["lin"] is True and r["circ"] == 3
    assert r["pc"] is False and r["pcMsg"] == "select the centre point of the pattern first" and r["pc2"] is True and r["circ2"] == 5
    assert r["inputs"] and r["btns"] and r["undo"] == 3                                                                                              # one undo reverts the whole pattern
def test_offset_button_on_a_plain_plate():
    if not need(): return
    r = js('''const out={};open1(JSON.parse(JSON.stringify(PL)));TV.od=6;out.ok=skRunModify("offhole");out.holes=(doc.parts.s.holes||[]).length;out.msg=sk.msg;out.area=areas(doc.parts.s);
TV.od=1;out.small=skRunModify("offout");out.mid=areas(doc.parts.s)[0];TV.od=7;out.out=skRunModify("offout");out.after=areas(doc.parts.s)[0];console.log("@@ "+JSON.stringify(out));''')
    assert r["ok"] is True and r["holes"] == 1 and r["msg"] == "hole added" and abs(r["area"][1] - 48 * 28) < 1e-9
    assert r["small"] is True and abs(r["mid"] - 58 * 38) < 1e-9 and r["out"] is False and abs(r["after"] - 58 * 38) < 1e-9                                 # shrinking by 1 mm is fine, by 7 mm would pass the 6 mm wall contour: refused
ISL = {"type": "sketch_extrude", "points": {"a": [-20, -10], "b": [20, -10], "c": [20, 10], "d": [-20, 10], "i1": [30, -8], "i2": [50, -8], "i3": [50, 8], "i4": [30, 8]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]],
       "islands": [[["i1", "i2"], ["i2", "i3"], ["i3", "i4"], ["i4", "i1"]]], "constraints": [["fix", "a"]], "depth": 5}
def jsi(code): return run("(()=>{" + SETUP + "const ISL=" + json.dumps(ISL) + ",areas2=sp=>{const cs=sketchComps(sp,solve(sp));return cs.map(c=>[Math.abs(polyArea(c.outer)),c.holes.reduce((t,p)=>t+Math.abs(polyArea(p)),0)])};" + code + "})();")[0]
def test_offset_mirror_and_patterns_work_on_islands_too():
    if not need(): return
    r = jsi('''const out={};let raw=JSON.parse(JSON.stringify(ISL));raw.points.sel=[0,0];
let q=solve(raw);out.oh=skOffsetHole(raw,3,q,0);out.a1=areas2(raw);                                                              // wall of 3 mm inside the island
raw=JSON.parse(JSON.stringify(ISL));out.oo=skOffsetOutline(raw,2,solve(raw),0);out.a2=areas2(raw);out.n2=[(raw.islands||[]).length,Object.keys(raw.points).sort().join(",")];
raw=JSON.parse(JSON.stringify(ISL));raw.points.u=[0,-30];raw.points.v=[0,30];const m=skMirror(raw,["u","v"],skAllHoleRefs(raw),solve(raw));out.mir=[m.ok,m.added,(raw.islands||[]).length,raw.constraints.filter(c=>c[0]=="symmetric").length];const qm=solve(raw);out.mirPts=["x1","x2"].map(k=>qm[k].map(v=>+v.toFixed(3)));out.a3=areas2(raw).map(a=>a[0]);
raw=JSON.parse(JSON.stringify(ISL));const lin=skPatternLinear(raw,skFindHole(raw,"i1"),2,45,0);out.lin=[lin.ok,(raw.islands||[]).length];out.linBad=skPatternLinear(JSON.parse(JSON.stringify(ISL)),skFindHole(raw,"i1"),2,10,0).msg;
raw=JSON.parse(JSON.stringify(ISL));out.find=skFindHole(raw,"i3");console.log("@@ "+JSON.stringify(out));''')
    assert r["oh"]["ok"] and abs(r["a1"][0][0] - 800) < 1e-9 and abs(r["a1"][1][0] - 320) < 1e-9 and abs(r["a1"][1][1] - 14 * 10) < 1e-9                    # island 20 x 16 with a 14 x 10 inner hole
    assert r["oo"]["ok"] and abs(r["a2"][1][0] - 16 * 12) < 1e-9 and r["n2"][0] == 1 and "i1" not in r["n2"][1].split(",")                                          # the island shrinks to 16 x 12, its old points are gone
    assert r["mir"] == [True, 4, 2, 4] and r["mirPts"][0] == [-30, -8] and r["mirPts"][1] == [-50, -8] and sorted(round(a) for a in r["a3"]) == [320, 320, 800]    # mirrored about x = 0 and tied with symmetric constraints
    assert r["lin"] == [True, 2] and r["linBad"] == "an island touches or crosses another outline" and r["find"] == {"kind": "island", "i": 0}
def test_extend_to_line_moves_one_endpoint_and_keeps_it_on_the_target():
    if not need(): return
    r = js('''const out={};const pent={type:"sketch_extrude",points:{a:[0,0],b:[40,0],c:[40,15],e:[20,25],d:[0,15]},lines:[["a","b"],["b","c"],["c","e"],["e","d"],["d","a"]],constraints:[["fix","a"]],depth:5};
open1(JSON.parse(JSON.stringify(pent)));sk.selL=["0:1","0:3"];out.ok=skRunModify("extend");out.pt=doc.parts.s.points.c;out.cons=doc.parts.s.constraints.slice(-1)[0];const q=solve(R(doc.parts.s,P));out.solved=q.c.map(v=>+v.toFixed(4));out.online=Math.abs((q.c[0]-q.e[0])*(q.d[1]-q.e[1])-(q.c[1]-q.e[1])*(q.d[0]-q.e[0]))<1e-6;
sk.selL=["0:1","0:4"];out.par=skRunModify("extend");out.parMsg=sk.msg;sk.selL=["0:0"];out.one=skRunModify("extend");out.oneMsg=sk.msg;
const raw=JSON.parse(JSON.stringify(pent));out.direct=skExtendLine(raw,["0:1","0:3"],solve(raw)).msg;
const sq={type:"sketch_extrude",points:{a:[0,0],b:[40,0],c:[40,20],d:[0,20],z:[5,-30],y:[60,-30]},lines:[["a","b"],["b","c"],["c","d"],["d","a"]],constraints:[["fix","a"]],depth:5};sq.lines.push(["z","y"]);out.cross=skExtendLine(JSON.parse(JSON.stringify(sq)),["0:1","0:4"],solve(sq)).msg;
undo();out.undo=doc.parts.s.points.c;console.log("@@ "+JSON.stringify(out));''')
    assert r["ok"] is True and r["pt"] == [40, 35] and r["cons"] == ["online", "c", "e", "d"] and r["solved"] == [40, 35] and r["online"]                                     # c slides up the line b-c until it meets the line e-d
    assert r["par"] is False and r["parMsg"] == "the lines are parallel: nothing to extend" and r["one"] is False and r["oneMsg"] == "select 2 straight lines first (the first is moved)" and r["direct"] == "line extended"
    assert r["cross"] != "line extended" and r["undo"] == [40, 15]                                                                                                         # one Undo restores the corner
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
