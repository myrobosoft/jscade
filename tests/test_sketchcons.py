import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from test_sketchui import SETUP
def need(): return PAGE and shutil.which("node")
QUAD = {"type": "sketch_extrude", "points": {"a": [0, 0], "b": [38, 4], "c": [44, 27], "d": [3, 22]}, "lines": [["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], "constraints": [["fix", "a"]], "depth": 5}
def js(code): return run("(()=>{" + SETUP + "const QUAD=" + json.dumps(QUAD) + ";" + code + "})();")[0]
def test_line_selection_and_constraints_turn_a_skewed_quad_into_a_rectangle():
    if not need(): return
    r = js('''const out={};open1(JSON.parse(JSON.stringify(QUAD)));
out.html=el("sk").innerHTML.includes('data-ln="0:0"');skSelectLine("0:0");skSelectLine("0:2");skSelectLine("0:1");out.sel=sk.selL.slice();skSelectLine("0:1");out.off=sk.selL.slice();
sk.selL=[];out.none=skAdd("parallel");out.m0=sk.msg;
sk.selL=["0:0","0:2"];out.par=skAdd("parallel");sk.sel=["a","b"];skAdd("horizontal");sk.selL=["0:0","0:1"];out.perp=skAdd("perpendicular");sk.selL=["0:1","0:2"];out.perp2=skAdd("perpendicular");sk.selL=["0:3","0:0"];skAdd("perpendicular");
sk.sel=["a","b"];skAdd("distance");commitD:{const i=doc.parts.s.constraints.length-1;skCommitDim(i,"40")}
sk.sel=["a","d"];skAdd("distance");{const i=doc.parts.s.constraints.length-1;skCommitDim(i,"20")}
out.cons=doc.parts.s.constraints.map(c=>c[0]);const q=solve(R(doc.parts.s,P));out.pts=Object.fromEntries(Object.entries(q).map(([k,v])=>[k,v.map(x=>+x.toFixed(3))]));out.dup=(sk.selL=["0:0","0:2"],skAdd("parallel"),sk.msg);
sk.selL=["0:0","0:1"];out.conf=skAdd("parallel");out.confMsg=sk.msg;out.n=doc.parts.s.constraints.length;console.log("@@ "+JSON.stringify(out));''')
    assert r["html"] and r["sel"] == ["0:2", "0:1"] and r["off"] == ["0:2"] and r["none"] is False and r["m0"] == "select 2 lines first (click on a line)"        # at most two lines stay selected; clicking again deselects
    assert r["par"] and r["perp"] and r["perp2"] and "parallel" in r["cons"]
    assert r["pts"] == {"a": [0, 0], "b": [40, 0], "c": [40, 20], "d": [0, 20]}                                                                          # parallel + perpendicular + horizontal + two dimensions = the 40 x 20 rectangle
    assert r["dup"] == "constraint already exists" and r["conf"] is False and r["confMsg"] == "this constraint conflicts with the others" and r["n"] == len(r["cons"])  # a conflicting constraint is refused before it is stored
def test_equal_midpoint_online_symmetric_and_the_digit_keys():
    if not need(): return
    r = js('''const out={};const sp=JSON.parse(JSON.stringify(QUAD));sp.points.m=[20,9];sp.points.p=[10,3];sp.points.e=[30,40];sp.points.f=[5,40];sp.constraints=[["fix","a"],["fix","b"]];open1(sp);
sk.selL=["0:0"];sk.sel=["m"];out.mid=key("4");sk.selL=["0:0"];sk.sel=["p"];out.on=key("5");out.onBad=(sk.sel=["a"],sk.selL=["0:0"],skAdd("online"),sk.msg);
sk.selL=["0:2"];sk.sel=["e","f"];out.sym=key("6");sk.sel=["e"];sk.selL=["0:0"];out.noSym=skAdd("symmetric");out.symMsg=sk.msg;
sk.selL=["0:0","0:2"];out.eq=key("3");sk.selL=["0:0","0:2"];out.par=key("1");sk.selL=["0:0","0:2"];out.perp=key("2");out.perpMsg=sk.msg;out.cons=doc.parts.s.constraints.map(c=>c.join(" "));console.log("@@ "+JSON.stringify(out));''')
    assert r["mid"] is True and r["on"] is True and r["sym"] is True and r["noSym"] is False and r["symMsg"] == "select 2 points and a line (the axis) first" and r["onBad"] == "the point is an end point of that line"
    cons = r["cons"]; assert "midpoint m a b" in cons and "online p a b" in cons and "symmetric e f c d" in cons and "equal a b c d" in cons and "parallel a b c d" in cons
    assert r["perpMsg"] == "this constraint conflicts with the others" and not any(c.startswith("perpendicular") for c in cons)               # perpendicular to a line that is already parallel is a conflict: refused (the key itself is still handled)
    assert len(cons) == len(set(cons))
def test_selection_cleared_by_escape_and_solver_failure_does_not_store_a_constraint():
    if not need(): return
    r = js('''const out={};open1(JSON.parse(JSON.stringify(QUAD)));sk.selL=["0:0"];sk.sel=["a"];out.esc=key("Escape");out.after=[sk.selL.length,sk.sel.length];
const sp=JSON.parse(JSON.stringify(QUAD));sp.constraints=[["fix","a"],["fix","b"],["fix","c"],["fix","d"]];open1(sp);sk.selL=["0:0","0:2"];out.refused=skAdd("equal");out.n=doc.parts.s.constraints.length;console.log("@@ "+JSON.stringify(out));''')
    assert r["esc"] is True and r["after"] == [0, 0] and r["refused"] is False and r["n"] == 4                                                    # |ab| = 38.2 but |cd| = 41.2 with every point fixed
def test_tangent_radius_and_concentric_from_the_selection_and_markers():
    if not need(): return
    r = js('''const out={};
const sp={type:"sketch_extrude",points:{a:[0,0],b:[40,0],c:[40,20],d:[0,20],m:[20,32],p:[10,8],q:[30,8]},lines:[["a","b"],["b","c"],["c","d","m"],["d","a"]],constraints:[["fix","a"],["horizontal","a","b"],["vertical","b","c"]],circles:[{c:"p",r:4},{c:"q",r:3}],depth:4};open1(sp);
out.hit=["0:2","c:0","c:1"].map(k=>el("sk").innerHTML.includes('data-ln="'+k+'"'));
sk.selL=["0:1","0:2"];out.t1=skAdd("tangent");out.c1=doc.parts.s.constraints.slice(-1)[0];                       // line b-c and the arc c-d (via m) touch at c
sk.selL=["0:2"];out.rad=skAdd("radius");const rc=doc.parts.s.constraints.slice(-1)[0];out.radC=[rc[0],rc[4]>0];out.edit=sk.editDim===doc.parts.s.constraints.length-1;skCommitDim(doc.parts.s.constraints.length-1,"30");out.radV=doc.parts.s.constraints.slice(-1)[0][4];
sk.selL=["c:0","c:1"];out.con=skAdd("concentric");out.c2=doc.parts.s.constraints.slice(-1)[0];
sk.selL=["0:0","c:0"];out.tl=skAdd("tangent");out.c3=doc.parts.s.constraints.slice(-1)[0];sk.selL=["c:0","c:1"];out.tc=skAdd("tangent");
sk.selL=["0:0","0:1"];out.bad=skAdd("tangent");out.badMsg=sk.msg;sk.selL=["0:0"];out.noArc=skAdd("radius");out.noArcMsg=sk.msg;sk.selL=["0:0"];out.one=skAdd("concentric");out.oneMsg=sk.msg;
const html=el("sk").innerHTML;out.marks=["H","V","T","⚓"].map(t=>html.includes(">"+t+"</text>"));out.rlabel=/>R30/.test(html);console.log("@@ "+JSON.stringify(out));''')
    assert all(r["hit"]) and r["t1"] is True and r["c1"][:2] == ["tangent_arc", "b"] and r["c1"][2] == "c"                                                              # line b->c ends at c, the arc c-d-m starts there
    assert r["rad"] is True and r["radC"] == ["radius", True] and r["edit"] and r["radV"] == 30
    assert r["con"] is True and r["c2"] == ["coincident", "p", "q"]
    assert r["tl"] is True and r["c3"] == ["tangent_line_circle", "a", "b", "p"] and r["tc"] is False                                                                       # the circle centre may move to y=4; two circles whose centres were made coincident can no longer touch: refused
    assert r["bad"] is False and r["badMsg"] == "select a line or arc and an arc or circle that touch first" and r["noArc"] is False and r["noArcMsg"] == "select an arc first" and r["one"] is False and r["oneMsg"] == "select 2 circles first"
    assert all(r["marks"]) and r["rlabel"]
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
