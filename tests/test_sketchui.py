import json, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
def need(): return PAGE and shutil.which("node")
SETUP = '''const load=d=>{el("j").value=JSON.stringify(d);build();sel=null;msel=new Set()},
key=(k,o)=>handleKey(Object.assign({key:k,target:{tagName:"BODY"},preventDefault(){}},o||{})),
area=s=>{const q=solve(s),pts=[];for(const g of cornerSegs(s.lines,q,s.fillets,s.chamfers)){pts.push(g[0]);if(g[2])pts.push(...arcPts(g[0],g[2],g[1],32).slice(0,-1))}let a=0;for(let i=0;i<pts.length;i++){const u=pts[i],v=pts[(i+1)%pts.length];a+=u[0]*v[1]-v[0]*u[1]}return Math.abs(a)/2},
RECT=()=>({type:"sketch_extrude",points:{a:[0,0],b:[40,0],c:[40,20],d:[0,20]},lines:[["a","b"],["b","c"],["c","d"],["d","a"]],constraints:[["fix","a"]],depth:5}),
open1=(sp)=>{load({format:"jcad/0.1",name:"t",params:{},parts:{s:sp||RECT()},assembly:[{id:"S",part:"s",pos:[0,0,0]}]});sel="S";msel=new Set(["S"]);openSk()};'''
def test_snap_points_alignment_and_grid():
    if not need(): return
    code = SETUP + '''const P={a:[0,0],b:[20.3,0],c:[20.3,15],d:[7,15]},out={};
out.grid=skSnap([10.4,5.6],P,{grid:1,tol:2});out.pt=skSnap([19.6,0.8],P,{grid:1,tol:2});out.align=skSnap([20.1,9.7],P,{grid:1,tol:1});out.alignY=skSnap([3.2,14.8],P,{grid:0,tol:1});
out.off=skSnap([10.4,5.6],P,{grid:1,tol:2,off:true});out.skip=skSnap([0.3,0.2],P,{grid:0,tol:2,skip:"a"});out.none=skSnap([10.4,5.6],P,{tol:2});console.log("@@ "+JSON.stringify(out));'''
    r = run("(()=>{" + code + "})();")[0]
    assert (r["grid"]["x"], r["grid"]["y"], r["grid"]["pt"]) == (10, 6, None)                                   # nothing near: plain grid
    assert (r["pt"]["x"], r["pt"]["y"], r["pt"]["pt"]) == (20.3, 0, "b")                                      # near a point: lands exactly on it
    assert r["align"]["x"] == 20.3 and r["align"]["y"] == 10 and r["align"]["guides"] == [{"x": 20.3}]        # x aligned with b/c, y on the grid
    assert r["alignY"]["y"] == 15 and r["alignY"]["x"] == 3.2 and r["alignY"]["guides"] == [{"y": 15}]
    assert (r["off"]["x"], r["off"]["y"]) == (10.4, 5.6) and r["skip"]["pt"] is None and (r["none"]["x"], r["none"]["y"]) == (10.4, 5.6)     # Shift/disabled and the dragged point itself never snap
def test_delete_insert_and_nearest_line_keep_a_valid_profile():
    if not need(): return
    code = SETUP + '''const out={};let raw=RECT();raw.constraints=[["fix","a"],["horizontal","a","b"],["distance","b","c",20]];raw.fillets=[{p:"c",r:2}];raw.points.m=[40,10];raw.lines=[["a","b"],["b","m"],["m","c"],["c","d"],["d","a"]];
const a0=area(raw);out.a0=a0;out.del=skDeletePoint(raw,"m");out.lines=raw.lines.length;out.noM=!("m" in raw.points);out.area=area(raw);
out.del2=skDeletePoint(raw,"c");out.cons=raw.constraints.length;out.fil=raw.fillets===undefined;out.lines2=raw.lines.length;out.refuse=skDeletePoint(raw,"d");out.tri=raw.lines.length;
let arc=RECT();arc.points.m=[20,-5];arc.lines[0]=["a","b","m"];out.arc=skDeletePoint(arc,"m");out.arcLine=arc.lines[0].length;
let ci=RECT();ci.points.k=[10,10];ci.circles=[{c:"k",r:3}];ci.constraints.push(["distance","a","k",12]);out.circ=skDeletePoint(ci,"k");out.circLeft=[ci.circles===undefined,ci.constraints.length];out.none=skDeletePoint(RECT(),"zz");
const R2=RECT();out.near=skNearestLine(R2.lines,R2.points,[20,0.8],2);out.far=skNearestLine(R2.lines,R2.points,[20,5],2);out.corner=skNearestLine(R2.lines,R2.points,[0.2,0.2],2);
const id=skInsertVertex(R2,0,[17.5,0]);out.ins=[id,R2.lines.length,R2.lines[0],R2.lines[1],area(R2)];console.log("@@ "+JSON.stringify(out));'''
    r = run("(()=>{" + code + "})();")[0]
    assert abs(r["a0"] - (800 - (1 - 3.141592653589793 / 4) * 4)) < 0.01 and r["del"] == {"ok": True, "msg": "corner removed"} and r["lines"] == 4 and r["noM"] and abs(r["area"] - r["a0"]) < 1e-9    # a collinear vertex removed: same outline (area with its one rounded corner)
    assert r["del2"]["ok"] and r["lines2"] == 3 and r["cons"] == 2 and r["fil"]                                  # removing c drops its distance constraint and its fillet
    assert r["refuse"] == {"ok": False, "msg": "a profile needs at least 3 sides"} and r["tri"] == 3
    assert r["arc"] == {"ok": True, "msg": "arc turned into a line"} and r["arcLine"] == 2
    assert r["circ"] == {"ok": True, "msg": "circle deleted"} and r["circLeft"] == [True, 1] and r["none"]["ok"] is False
    assert r["near"]["i"] == 0 and abs(r["near"]["t"] - 0.5) < 1e-9 and r["near"]["p"] == [20, 0] and r["far"] is None and r["corner"] is None     # ends are not insertion targets
    assert r["ins"][0] == "p5" and r["ins"][1] == 5 and r["ins"][2] == ["a", "p5"] and r["ins"][3] == ["p5", "b"] and abs(r["ins"][4] - 800) < 1e-9
def test_sketch_keyboard_workflow_constraints_dimensions_delete_and_undo():
    if not need(): return
    code = SETUP + '''const out={};open1();
sk.sel=["a","b"];out.h=key("h");out.c1=doc.parts.s.constraints.map(c=>c[0]);sk.sel=["b","c"];key("v");out.dkey=key("d");out.editDim=sk.editDim;const ci=doc.parts.s.constraints.length-1;out.dcons=doc.parts.s.constraints[ci];
out.html=el("sk").innerHTML.includes("data-dimin")&&el("sk").innerHTML.includes('data-cv="'+ci+'"');skCommitDim(ci,"25");out.dim=doc.parts.s.constraints[ci][3];out.edit=sk.editDim;out.y=[sk.s.points.c[1]-sk.s.points.b[1]];
out.label=el("sk").innerHTML.includes('data-dim="'+ci+'"');key("z",{ctrlKey:true});out.afterUndo=doc.parts.s.constraints.length;out.skUndo=sk.s.constraints.length;
sk.sel=["d"];key("ArrowRight");out.nudgeC=JSON.parse(JSON.stringify(doc.parts.s.points.d));key("ArrowUp",{shiftKey:true});out.nudgeC2=doc.parts.s.points.d;
sk.sel=["d","c"];out.esc1=key("Escape");out.sel=sk.sel.length;out.snapOff=(key("s"),sk.snap);out.gridGone=!el("sk").innerHTML.includes('stroke-opacity=".12"');
sk.sel=["c"];out.delk=key("Delete");out.lines=doc.parts.s.lines.length;sk.sel=[];key("Delete");out.empty=sk.msg;out.noMeta=key("q");
const guard=(open1(),sk.sel=["a"],key("Delete"));out.three=[doc.parts.s.lines.length,sk.msg];console.log("@@ "+JSON.stringify(out));'''
    r = run("(()=>{" + code + "})();")[0]
    assert r["h"] is True and r["c1"] == ["fix", "horizontal"] and r["dkey"] is True and r["dcons"][:3] == ["distance", "b", "c"] and abs(r["dcons"][3] - 20) < 1e-9
    assert r["editDim"] == r["c1"].__len__() + 1 and r["html"] and r["dim"] == 25 and r["edit"] is None and r["label"]
    assert abs(r["y"][0] - 25) < 1e-3                                                                             # typed dimension drives the geometry (b-c vertical, 25 long)
    assert r["afterUndo"] == 4 and r["skUndo"] == 4                                                               # Ctrl+Z inside the sketch reverts the dimension AND refreshes the sketch view
    assert r["nudgeC"] == [1, 20] and r["nudgeC2"] == [1, 30]                                                       # free point d: grid step 1 mm, Shift = 10 mm (a point held by a dimension keeps it, as the solver decides)
    assert r["esc1"] is True and r["sel"] == 0 and r["snapOff"] is False and r["gridGone"]
    assert r["noMeta"] is False
def test_drag_snaps_with_guides_and_double_click_adds_a_corner():
    if not need(): return
    code = SETUP + '''const out={};open1(Object.assign(RECT(),{constraints:[["fix","a"]]}));sk.drag="c";const o=skDragTo(33.4,15.6,false);out.snap=o.c;out.guides0=sk.guides;const oa=skDragTo(33.4,19.6,false);out.align=oa.c;out.guides=sk.guides;
const o2=skDragTo(33.4,15.6,true);out.free=o2.c;sk.guides=null;sk.drag=null;sk.snap=false;sk.drag="c";const o3=skDragTo(33.4,15.6,false);out.off=o3.c;sk.drag=null;
sk.snap=true;const id=skInsertAt(20,0.4);out.id=id;out.lines=doc.parts.s.lines.length;out.sel=sk.sel;out.miss=skInsertAt(20,10);out.hint=sk.msg;
sk.sel=[id];key("Delete");out.back=[doc.parts.s.lines.length,doc.parts.s.points[id]===undefined];console.log("@@ "+JSON.stringify(out));'''
    r = run("(()=>{" + code + "})();")[0]
    assert r["snap"] == [33, 16] and r["guides0"] == [] and r["free"] == [33.4, 15.6] and r["off"] == [33.4, 15.6]                      # grid 1 mm; Shift and the Snap toggle give the exact pointer position
    assert r["align"] == [33, 20] and r["guides"] == [{"y": 20}]                                                  # 0.4 mm from the top edge of d: the guide wins over the grid (it reaches a third of the point-snap distance)
    assert r["id"] == "p5" and r["lines"] == 5 and r["sel"] == ["p5"] and r["miss"] is None and r["hint"] == "double-click on a straight line to add a corner" and r["back"] == [4, True]
def test_existing_constraints_are_reused_not_duplicated():
    if not need(): return
    code = SETUP + '''const out={};open1(Object.assign(RECT(),{constraints:[["fix","a"],["horizontal","a","b"],["distance","a","b",40]]}));sk.sel=["b","a"];
out.dist=key("d");out.n1=doc.parts.s.constraints.length;out.edit=sk.editDim;out.h=key("h");out.n2=doc.parts.s.constraints.length;out.msg=sk.msg;
sk.sel=["b","c"];key("v");key("v");out.n3=doc.parts.s.constraints.length;skCommitDim(2,"55");out.len=+Math.hypot(sk.s.points.b[0]-sk.s.points.a[0],sk.s.points.b[1]-sk.s.points.a[1]).toFixed(3);
console.log("@@ "+JSON.stringify(out));'''
    r = run("(()=>{" + code + "})();")[0]
    assert r["n1"] == 3 and r["edit"] == 2 and r["n2"] == 3 and r["msg"] == "constraint already exists" and r["n3"] == 4 and r["len"] == 55            # D on a dimensioned pair edits it (no conflicting duplicate); H/V twice adds one
def test_sketch_view_zoom_pan_fit_and_new_sketch_room():
    if not need(): return
    code = SETUP + '''const out={};open1();const v0=sk.vb.slice(),r0=sk.r;
const q=[10,-5],z=skZoom(0.5,q[0],q[1]);out.fix=[(q[0]-z[0])/z[2],(q[1]-z[1])/z[3],(q[0]-v0[0])/v0[2],(q[1]-v0[1])/v0[3]];out.size=[z[2]/v0[2],z[3]/v0[3]];out.r=sk.r/r0;
skZoom(1e-9,0,0);out.min=Math.max(sk.vb[2],sk.vb[3]);skZoom(1e9,0,0);out.max=Math.max(sk.vb[2],sk.vb[3]);
open1();const w=sk.vb.slice(),p=skPanBy(40,-20,800,600);out.pan=[p[0]-w[0],p[1]-w[1],p[2]==w[2],p[3]==w[3]];out.panScale=Math.max(w[2]/800,w[3]/600)*40;
skZoom(3,0,0);skPanBy(100,100,800,600);key("f");out.fit=[sk.vb[0],sk.vb[1],sk.vb[2],sk.vb[3]];out.fitOrig=w;out.rFit=sk.r;
load({format:"jcad/0.1",name:"t",params:{},parts:{},assembly:[]});TOOLS.newSketch();out.ns=[sk.vb,sk.r,sk.tool];
console.log("@@ "+JSON.stringify(out));'''
    r = run("(()=>{" + code + "})();")[0]
    assert abs(r["fix"][0] - r["fix"][2]) < 1e-9 and abs(r["fix"][1] - r["fix"][3]) < 1e-9 and r["size"] == [0.5, 0.5] and abs(r["r"] - 0.5) < 1e-9        # the point under the pointer stays put; the marker size follows the zoom
    assert r["min"] == 5 and r["max"] == 4000
    assert abs(r["pan"][0] + r["panScale"]) < 1e-9 and abs(r["pan"][1] - r["panScale"] / 40 * 20) < 1e-9 and r["pan"][2] and r["pan"][3]            # dragging right/down moves the drawing right/down (the view window the other way)
    assert all(abs(a - b) < 1e-9 for a, b in zip(r["fit"], r["fitOrig"]))                                                                            # F returns to the fitted view
    assert r["ns"] == [[-100, -75, 200, 150], 200 / 60, "outline"]
def test_toolbar_tabs_group_the_buttons_and_follow_the_shortcut_keys():
    if not need(): return
    code = SETUP + '''const out={};open1();const has=(k)=>el("sk").innerHTML.includes(k),count=(re)=>(el("sk").innerHTML.match(re)||[]).length;
const tabs={};for(const n of["draw","bool","constrain","modify"]){skSetTab(n);tabs[n]={a:count(/data-a="/g),tool:count(/data-sktool="/g),mod:count(/data-mod="/g),tv:count(/data-tv="/g),active:has('data-sktab="'+n+'" class="p"'),head:["dxf","snap","close"].every(k=>has('data-a="'+k+'"')),tabsBtn:count(/data-sktab="/g)}}
out.tabs=tabs;out.def=(open1(),sk.tab);out.bad=skSetTab("nope");out.keyH=(key("h"),sk.tab);out.par=(skSetTab("draw"),key("1"),sk.tab);out.keyR=(key("r"),sk.tab);out.tool=sk.tool;
skSetTab("constrain");out.titles=["H","V","C","D","1","2","3","4","5","6","7","8","9"].every(k=>has('title="'+k+'"'));skSetTab("draw");out.titles2=["R","P","O","T","L","I"].every(k=>has('title="'+k+'"'));out.fa=["Draw","Constrain","Modify"].every(k=>typeof FA[k]=="string");
console.log("@@ "+JSON.stringify(out));'''
    r = run("(()=>{" + code + "})();")[0]; t = r["tabs"]
    assert all(t[n]["active"] and t[n]["head"] and t[n]["tabsBtn"] == 4 for n in t)                                                      # tab bar and the always-visible header buttons in every tab
    assert t["draw"]["tool"] == 6 and t["bool"]["tool"] == 8 and t["bool"]["a"] == 5 and t["draw"]["mod"] == 0 and t["constrain"]["tool"] == 0 and t["constrain"]["mod"] == 0 and t["modify"]["mod"] == 6 and t["modify"]["tv"] == 5   # draw: 6 tools (incl. Island); Boolean tab: 3 add + 3 cut + 2 intersect tools , the Parametric toggle and Bake all; modify: 6 operations (incl. Extend to line) + 5 inputs
    assert (t["draw"]["a"], t["constrain"]["a"], t["modify"]["a"]) == (3 + 5, 3 + 13, 3 + 3)                                           # header (DXF, Snap, Close) + split/arc/line/+circle/remove hole | 13 constraints | fillet/chamfer/unround
    assert r["def"] == "draw" and r["bad"] is False and r["keyH"] == "constrain" and r["par"] == "constrain" and r["keyR"] == "draw" and r["tool"] == "rect"        # the shortcut keys open the tab that owns them
    assert r["titles"] and r["titles2"] and r["fa"]                                                                                      # every shortcut is shown as a tooltip; the tab names are translated
def test_dragging_a_point_is_not_held_back_by_points_that_move_with_it():
    if not need(): return
    code = SETUP + """const out={};const sp=RECT();sp.points.h1=[10,5];sp.points.h2=[20,5];sp.points.h3=[20,12];sp.points.h4=[10,12];sp.holes=[[["h1","h2"],["h2","h3"],["h3","h4"],["h4","h1"]]];
sp.constraints=[["fix","a"],["horizontal","h1","h2"],["vertical","h2","h3"],["horizontal","h3","h4"],["vertical","h4","h1"]];open1(sp);sk.snap=true;sk.grid=1;
sk.drag="h3";sk.dragBase=JSON.parse(JSON.stringify(sk.s.points));let last=null;for(const y of[12.4,12.8,13.2,13.6,14.0,14.4,14.8,15.2,15.6,16.0]){last=skDragTo(24,y,false)}
out.final=last.h3.map(v=>+v.toFixed(3));out.partner=last.h4.map(v=>+v.toFixed(3));sk.dragBase=null;
sk.drag="h3";sk.dragBase=JSON.parse(JSON.stringify(sk.s.points));out.base=Object.keys(sk.dragBase).length;sk.dragBase=null;console.log("@@ "+JSON.stringify(out));"""
    r = run("(()=>{" + code + "})();")[0]
    assert r["final"] == [24, 16] and r["partner"][1] == 16                                                           # with the old live-point snapping the corner stuck at y = 13: the partner corner (same row) attracted it
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
