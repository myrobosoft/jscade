import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
def need(): return PAGE and shutil.which("node")
def pa(n, r): return n / 2 * r * r * math.sin(2 * math.pi / n)
SETUP = '''const D0={format:"jcad/0.1",name:"t",params:{},parts:{plate:{type:"box",size:[60,40,8]}},assembly:[{id:"P",part:"plate",pos:[0,0,0]}]};
const load=d=>{el("j").value=JSON.stringify(d);build();sel=null;msel=new Set()},vol=name=>{const lib=R(doc.parts,P);return CSG.volume(CSG.fromGeom(partGeom(name,lib,0)))},bparts=()=>Object.keys(doc.parts).filter(k=>doc.parts[k].type=="boolean");'''
def js(body): return SETUP + body
def test_create_tools_place_new_parts_side_by_side():
    if not need(): return
    r = run(js('''load(D0);TOOLS.box();TOOLS.cyl();TOOLS.sphere();TOOLS.tube();console.log("@@ "+JSON.stringify({a:doc.assembly.map(a=>[a.id,a.part,a.pos[0]]),parts:Object.keys(doc.parts),tube:doc.parts[bparts()[0]]}));'''))[0]
    xs = [a[2] for a in r["a"]]; assert xs == sorted(xs) and len(set(xs)) == 5 and xs[1] > 30                   # each new part lands to the right of everything that exists
    assert {"box1", "cylinder1", "sphere1", "tube_o1", "tube_i1", "tube1"} <= set(r["parts"]) and r["tube"]["op"] == "cut" and r["tube"]["base"] == "tube_o1"
def test_hole_tool_volumes_axes_counterbore_and_reuse():
    if not need(): return
    code = js('''load(D0);sel="P";TV.hd=6.6;TV.hdepth=0;TV.hx=10;TV.hy=5;TOOLS.hole();const b1=bparts()[0],t1=JSON.parse(JSON.stringify(doc.parts[b1])),v1=vol(b1);
TV.hx=-10;TV.hdepth=3;TOOLS.hole();const v2=vol(bparts()[0]),n2=bparts().length,tools=doc.parts[bparts()[0]].tools.length;
load(D0);sel="P";TV.hd=6.6;TV.hdepth=0;TV.hx=0;TV.hy=0;TV.haxis="X";TOOLS.hole();const vx=vol(bparts()[0]),tx=JSON.parse(JSON.stringify(doc.parts[bparts()[0]]));
load(D0);sel="P";TV.haxis="Z";TV.hd=6.6;TV.hdepth=0;TV.cb=12;TV.cbd=3;TOOLS.hole();const vc=vol(bparts()[0]);
load(D0);sel="P";TV.cb=0;TV.hd=6.6;TV.hdepth=3;TV.hface="-";TV.hx=5;TV.hy=5;TOOLS.hole();const vb=vol(bparts()[0]),tb=doc.parts[bparts()[0]].tools[0];
console.log("@@ "+JSON.stringify({t1,v1,v2,n2,tools,vx,tx,vc,vb,tb}));''')
    r = run(code)[0]; A = pa(48, 3.3); A6 = pa(48, 6); V = 60 * 40 * 8; tol = 0.5
    assert r["t1"]["tools"][0]["pos"] == [10, 5, 0] and abs(r["t1"]["tools"][0]["pos"][2]) == 0 and r["t1"]["op"] == "cut" and r["t1"]["base"] == "plate"
    tool = r["t1"]["tools"][0]; assert tool["part"].startswith("hole_d6.6_l12")                                         # through: 8 mm plate + 2 mm poking out on each side
    assert abs(r["v1"] - (V - A * 8)) < tol and abs(r["v2"] - (V - A * 8 - A * 3)) < tol and r["n2"] == 1 and r["tools"] == 2    # a second hole is added to the same boolean (no nesting)
    assert abs(r["vx"] - (V - A * 60)) < tol and r["tx"]["tools"][0]["rot"] == [0, 90, 0] and r["tx"]["tools"][0]["pos"] == [0, 0, 0]  # a hole along X through the whole 60 mm
    assert abs(r["vc"] - (V - A * 8 - (A6 - A) * 3)) < tol                                                             # counterbore: wide for the top 3 mm, narrow through
    assert abs(r["vb"] - (V - A * 3)) < tol and abs(r["tb"]["pos"][2] + 3.5) < 1e-9                                           # blind from the bottom face: spans z -6 .. -1 (2 mm outside the part, 3 mm in)
def test_combine_union_cut_intersect_with_multi_select():
    if not need(): return
    code = js('''const fresh=()=>{load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[40,30,10]},b:{type:"box",size:[20,20,10]}},assembly:[{id:"A",part:"a",pos:[0,0,0]},{id:"B",part:"b",pos:[15,5,0]}]});sel="A";msel=new Set(["A","B"])},out={};
for(const op of["union","cut","intersect"]){fresh();TOOLS.combine(op);out[op]={v:vol(bparts()[0]),n:doc.assembly.length,tool:doc.parts[bparts()[0]].tools[0].pos}}
fresh();msel=new Set(["A"]);TOOLS.combine("union");out.warn=doc.assembly.length;console.log("@@ "+JSON.stringify(out));''')
    r = run(code)[0]; ov = 15 * 20 * 10
    assert abs(r["union"]["v"] - (12000 + 4000 - ov)) < 1 and abs(r["cut"]["v"] - (12000 - ov)) < 1 and abs(r["intersect"]["v"] - ov) < 1
    assert all(r[o]["n"] == 1 for o in ("union", "cut", "intersect")) and r["union"]["tool"] == [15, 5, 0] and r["warn"] == 2          # one instance left; a single selection does nothing
def test_copy_array_mirror_and_transform_tools():
    if not need(): return
    code = js('''load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a",pos:[30,0,5],rot:[0,0,10]}]});const out={};sel="A";msel=new Set(["A"]);
TV.dx=20;TV.dy=0;TV.dz=0;TV.cnt=4;TOOLS.lin();out.lin=doc.assembly.map(a=>a.pos);
load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a",pos:[30,0,5],rot:[0,0,10]}]});sel="A";msel=new Set(["A"]);TV.cnt=6;TV.cx=0;TV.cy=0;TOOLS.circ();out.circ=doc.assembly.map(a=>[a.pos,a.rot]);
load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a",pos:[30,10,5],rot:[0,0,10]}]});sel="A";msel=new Set(["A"]);TOOLS.mirror("X");out.mir=doc.assembly.map(a=>[a.id,a.pos,a.rot]);
sel="A";msel=new Set(["A"]);TOOLS.rot("Z",90);out.rot=doc.assembly[0].rot;TOOLS.ground();out.ground=doc.assembly[0].pos;TOOLS.center();out.center=doc.assembly[0].pos;
load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a",pos:[0,0,0],rot:[0,0,"=45"]}]});sel="A";msel=new Set(["A"]);TOOLS.rot("Z",90);out.exprRot=doc.assembly[0].rot;
console.log("@@ "+JSON.stringify(out));''')
    r = run(code)[0]
    assert [p[0] for p in r["lin"]] == [30, 50, 70, 90] and all(p[1:] == [0, 5] for p in r["lin"])
    for k, (pos, rot) in enumerate(r["circ"]):
        a = 60 * k; assert abs(math.hypot(*pos[:2]) - 30) < 1e-3 and abs(pos[2] - 5) < 1e-9 and abs(rot[2] - (10 + a)) < 1e-9 and abs(math.degrees(math.atan2(pos[1], pos[0])) % 360 - a % 360) < 1e-2
    assert r["mir"][1][1] == [-30, 10, 5] and r["mir"][1][2] == [0, 0, 170]
    assert r["rot"][2] == 100 and r["ground"] == [30, 10, 5] and r["center"] == [0, 0, 0] and r["exprRot"][2] == "=45+90"
def test_extrude_profiles_are_valid_sketches():
    if not need(): return
    code = js('''load(D0);const out={};for(const s of["rect","slot","circle","polygon"]){load(D0);TV.shape=s;TV.w=40;TV.h=16;TV.r=9;TV.n=5;TV.depth=7;TOOLS.extrude();const k=Object.keys(doc.parts).pop(),sp=R(doc.parts[k],P);out[s]={type:sp.type,solved:sp.type=="sketch_extrude"?solve(sp):null,depth:sp.depth||sp.h}}
console.log("@@ "+JSON.stringify(out));''')
    r = run(code)[0]
    q = r["rect"]["solved"]; assert abs(q["b"][0] - q["a"][0] - 40) < 1e-3 and abs(q["c"][1] - q["b"][1] - 16) < 1e-3
    s = r["slot"]["solved"]; assert abs(s["b"][0] - s["a"][0] - 24) < 1e-3 and abs(s["c"][1] - s["b"][1] - 16) < 1e-3                  # slot: 40 total = 24 between centres + 2 x 8
    assert r["circle"]["type"] == "cylinder" and r["polygon"]["type"] == "prism" and r["rect"]["depth"] == 7
def test_multi_select_helpers_and_delete():
    if not need(): return
    code = js('''load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a"},{id:"B",part:"a",pos:[20,0,0]},{id:"C",part:"a",pos:[40,0,0]}]});
sel="A";msel=new Set(["A","B"]);const out={isB:isSel("B"),isC:isSel("C")};ui();out.pruned=[...msel];el("j").value=JSON.stringify(doc);const d=JSON.parse(el("j").value);console.log("@@ "+JSON.stringify(out));''')
    r = run(code)[0]; assert r["isB"] and not r["isC"] and sorted(r["pruned"]) == ["A", "B"]
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
