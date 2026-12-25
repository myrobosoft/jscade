import json, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
def need(): return PAGE and shutil.which("node")
SETUP = '''const load=d=>{el("j").value=JSON.stringify(d);build();sel=null;msel=new Set()},setCam=(a,b,c)=>{th=a;ph=b;dist=c;tgt.x=24;tgt.y=0;tgt.z=0},VW=1000,VH=700,
key=(k,o)=>handleKey(Object.assign({key:k,target:{tagName:"BODY"},preventDefault(){}},o||{})),
DOC=()=>({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[20,10,6]},c:{type:"cylinder",r:5,h:30}},assembly:[{id:"A",part:"a",pos:[0,0,0]},{id:"C",part:"c",pos:[100,40,0]}]});'''
def test_pan_zoom_and_view_presets_in_any_camera():
    if not need(): return
    code = SETUP + '''const out=[];for(const c of[[-1,.6,200],[2.5,1.2,260],[4,-.5,90]]){setCam(...c);const t0=[tgt.x,tgt.y,tgt.z],p0=proj(t0,VW,VH);panBy(60,-35,VH);const p1=proj(t0,VW,VH);out.push([p1[0]-p0[0],p1[1]-p0[1],proj([tgt.x,tgt.y,tgt.z],VW,VH)])}
setCam(0,0,200);zoomBy(1e-6);const dmin=dist;zoomBy(1e9);const dmax=dist;const f={};for(const v of["front","back","right","top","iso"]){setView(v);const r=camRig();f[v]=r.f.map(x=>+x.toFixed(3))}
console.log("@@ "+JSON.stringify({out,dmin,dmax,f}));'''
    r = run(code)[0]
    for dx, dy, centre in r["out"]:
        assert abs(dx - 60) < 1e-6 and abs(dy + 35) < 1e-6, (dx, dy)                                              # the scene follows the pointer exactly, in every view
        assert abs(centre[0] - 500) < 1e-6 and abs(centre[1] - 350) < 1e-6                                          # the new target sits at the centre of the view
    assert r["dmin"] == 5 and r["dmax"] == 3000                                                                   # zoom is clamped
    f = r["f"]; assert f["front"][1] == 1 and f["back"][1] == -1 and f["right"][0] == -1 and f["top"][2] < -0.99 and f["iso"][2] < 0         # looking along +Y / -Y / -X / down / from above
def test_fit_view_frames_everything_or_the_selection():
    if not need(): return
    code = SETUP + '''load(DOC());setCam(-1,.6,200);const out={};fitView(false,VW/VH);out.all=[tgt.x,tgt.y,tgt.z,dist];
const inside=ids=>{let ok=true;for(const a of doc.assembly.filter(x=>ids.includes(x.id))){const b=instBox(a);for(let i=0;i<8;i++){const p=proj([i&1?b[1][0]:b[0][0],i&2?b[1][1]:b[0][1],i&4?b[1][2]:b[0][2]],VW,VH);if(!p||p[0]<0||p[0]>VW||p[1]<0||p[1]>VH)ok=false}}return ok};
out.allIn=inside(["A","C"]);sel="A";msel=new Set(["A"]);fitView(true,VW/VH);out.sel=[tgt.x,tgt.y,tgt.z,dist];out.selIn=inside(["A"]);out.aBox=instBox(doc.assembly[0]);
load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[20,10,6]}},assembly:[{id:"A",part:"a",pos:[0,0,0],rot:[0,0,90]}]});out.rot=instBox(doc.assembly[0]);out.empty=(load({format:"jcad/0.1",name:"t",params:{},parts:{},assembly:[]}),fitView(false,1.5));
console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]
    assert r["allIn"] and r["selIn"] and r["empty"] is False
    assert abs(r["all"][0] - 47.5) < 1e-6 and abs(r["all"][1] - 20) < 1e-6                                          # centre of the union: x -10..105, y -5..45
    assert r["sel"][:3] == [0, 0, 0] and r["sel"][3] < r["all"][3]                                                # selection: closer
    assert r["aBox"] == [[-10, -5, -3], [10, 5, 3]] and [round(v, 6) for v in r["rot"][0]] == [-5, -10, -3] and [round(v, 6) for v in r["rot"][1]] == [5, 10, 3]   # rotated 90 degrees about z: x and y extents swap
def test_keyboard_shortcuts_edit_the_model():
    if not need(): return
    code = SETUP + '''load(DOC());const out={};sel="A";msel=new Set(["A"]);
out.handled=[key("ArrowRight"),key("ArrowUp",{shiftKey:true}),key("PageUp",{altKey:true})];out.pos=doc.assembly[0].pos;out.hist=hist.length;
key("z",{ctrlKey:true});out.undoOnce=doc.assembly[0].pos;key("y",{ctrlKey:true});out.redo=doc.assembly[0].pos;
key("d",{ctrlKey:true});out.dup=[doc.assembly.length,sel,doc.assembly.find(a=>a.id==sel).pos];key("a",{ctrlKey:true});out.all=[...msel].sort();
sel="C";msel=new Set(["C"]);key("Delete");out.del=doc.assembly.map(a=>a.id);key("Escape");out.esc=[sel,msel.size];
out.ignored=key("Delete",{target:{tagName:"INPUT"}});out.nothing=key("Delete");
for(const [k,m] of[["w","move"],["e","rotate"],["r","size"]]){key(k);out[k]=gmode}
key("1");out.v1=[th,ph];key("0");out.v0=[th,ph];const p0=play;key(" ");out.play=play!==p0;
load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[2,2,2]}},assembly:[{id:"E",part:"a",pos:["=5",0,0]}]});sel="E";msel=new Set(["E"]);key("ArrowRight");out.expr=doc.assembly[0].pos;
console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]
    assert r["handled"] == [True, True, True] and r["pos"] == [1, 10, 0.1]                                          # 1 mm, Shift = 10 mm, Alt = 0.1 mm; arrows are X/Y, PgUp is Z
    assert r["undoOnce"] == [0, 0, 0] and r["redo"] == [1, 10, 0.1]                                                 # three quick nudges coalesce into ONE undo step
    assert r["dup"][0] == 3 and r["dup"][1] == "A_c1" and r["all"] == ["A", "A_c1", "C"]
    assert r["del"] == ["A", "A_c1"] and r["esc"] == [None, 0] and r["ignored"] is False and r["nothing"] is False   # typing in a field never deletes parts; nothing selected -> not handled
    assert (r["w"], r["e"], r["r"]) == ("move", "rotate", "size") and r["v1"][0] == -1.5707963267948966 and r["v0"] == [-1, 0.6] and r["play"]
    assert r["expr"] == ["=5", 0, 0]                                                                                # expressions are never overwritten by a nudge
def test_double_click_and_file_drop_dispatch():
    if not need(): return
    code = SETUP + '''load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[20,10,6]},s:{type:"sketch_extrude",points:{a:[0,0],b:[10,0],c:[10,10],d:[0,10]},lines:[["a","b"],["b","c"],["c","d"],["d","a"]],constraints:[["fix","a"]],depth:4}},assembly:[{id:"A",part:"a",pos:[0,0,0]},{id:"S",part:"s",pos:[50,0,0]}]});
const out={};sel="A";out.box=dblAction();sel="S";out.sk=dblAction();sk=null;sel=null;out.none=dblAction();
out.stl=dropFile({name:"Part.STL"});out.dxf=dropFile({name:"plate.dxf"});out.bad=dropFile({name:"model.step"});out.nofile=dropFile(null);
console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]; assert r["box"] == "fit" and r["sk"] == "sketch" and r["none"] is None
    assert r["stl"] == "stl" and r["dxf"] == "dxf" and r["bad"] is None and r["nofile"] is None
def test_deleting_an_animated_instance_cleans_the_animation_and_never_breaks_the_view():
    if not need(): return
    code = SETUP + '''load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[2,2,2]}},assembly:[{id:"G1",part:"a"},{id:"G2",part:"a",pos:[10,0,0]},{id:"G3",part:"a",pos:[20,0,0]}],animations:[{target:["G1","G2"],rpm:60},{target:["G2"],rpm:10}]});
const out={};out.before=spin.length;sel="G2";msel=new Set(["G2"]);key("Delete");out.anim=doc.animations;out.spin=spin.length;out.allDefined=spin.every(s=>!!s[0]);
sel="G1";msel=new Set(["G1"]);key("Delete");out.noAnim=doc.animations===undefined;
el("j").value=JSON.stringify({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[2,2,2]}},assembly:[{id:"X",part:"a"}],animations:[{target:["GONE","X"],rpm:5}]});build();out.hand=[spin.length,spin.every(s=>!!s[0])];
console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]; assert r["before"] == 3 and r["anim"] == [{"target": ["G1"], "rpm": 60}] and r["spin"] == 1 and r["allDefined"] and r["noAnim"]
    assert r["hand"] == [1, True]                                                                                     # a hand-edited animation that names a missing instance is ignored, not fatal
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
