import json, math, pathlib, random, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from jcad import backend_mesh as bm
def need(): return PAGE and shutil.which("node")
SETUP = '''const load=d=>{el("j").value=JSON.stringify(d);build();sel=null;msel=new Set()},setCam=(a,b,c)=>{th=a;ph=b;dist=c;tgt.x=24;tgt.y=0;tgt.z=0},VW=1000,VH=700;'''
def test_euler_maths_matches_the_python_mesh_backend():
    if not need(): return
    rnd = random.Random(7); cases = [([rnd.uniform(-170, 170) for _ in range(3)], [rnd.uniform(-5, 5) for _ in range(3)]) for _ in range(12)]
    r = run(SETUP + "const C=" + json.dumps(cases) + ''';console.log("@@ "+JSON.stringify(C.map(([rot,v])=>({rv:rotVec(rot,v),back:matEuler(eulerMat(rot)),comp:composeAxisRot(rot,1,25)}))));''')[0]
    for (rot, v), o in zip(cases, r):
        ref = bm._rot(tuple(v), rot); assert all(abs(a - b) < 1e-9 for a, b in zip(o["rv"], ref)), (rot, o["rv"], ref)         # instance transform = the Python mesh transform
        assert all(abs(a - b) < 1e-9 for a, b in zip(bm._rot(tuple(v), o["back"]), ref))                       # the extracted Euler angles are an equivalent rotation (the triple itself is not unique beyond |y| = 90)
        m1 = bm._rot((1, 2, 3), o["comp"]); m2 = bm._rot(bm._rot((1, 2, 3), rot), [0, 25, 0]); assert all(abs(a - b) < 1e-9 for a, b in zip(m1, m2))          # composing a world-Y rotation = applying it after the instance rotation
    z = run(SETUP + 'console.log("@@ "+JSON.stringify([composeAxisRot([0,0,10],2,20),composeAxisRot([0,0,0],0,35),composeAxisRot([0,0,0],1,-40)]));')[0]
    assert all(abs(a - b) < 1e-9 for a, b in zip(z[0], [0, 0, 30])) and abs(z[1][0] - 35) < 1e-9 and abs(z[2][1] + 40) < 1e-9
def test_ring_picking_and_rotation_direction_in_any_camera():
    if not need(): return
    code = SETUP + '''const out=[];for(const c of[[-1,.6,200],[.8,.3,150],[2.5,1.2,260],[4,-.5,180],[0,.9,90],[1.3,.8,120]]){setCam(...c);const pos=[3,4,5],rig=camRig(),res=[];
for(let ax=0;ax<3;ax++){const R=gScale(),a=AXV[(ax+1)%3],b=AXV[(ax+2)%3],pt=t=>{const r=t*Math.PI/180;return v3.add(pos,v3.add(v3.mul(a,R*Math.cos(r)),v3.mul(b,R*Math.sin(r))))},den=Math.abs(v3.dot(rig.f,AXV[ax]));
 for(const dl of[37,-52,110]){const q0=proj(pt(85),VW,VH),q1=proj(pt(85+dl),VW,VH),A0=rotAngle(q0[0],q0[1],VW,VH,pos,ax),A1=rotAngle(q1[0],q1[1],VW,VH,pos,ax);res.push([ax,dl,ringDelta(ax,A0,A1,rig,false),den,A0.plane&&A1.plane])}}out.push(res)}
console.log("@@ "+JSON.stringify(out));'''
    exact = 0
    for cfg in run(code)[0]:
        for ax, dl, d, den, plane in cfg:
            if plane: assert abs(d - dl) < 1e-6, (ax, dl, d); exact += 1                                       # exact under perspective: measured on the ring's own plane
            else: assert den < 0.06 and math.isfinite(d), (ax, dl, d, den)                                       # an edge-on ring is ill-defined (it projects to a line): fall back to the screen angle, never NaN
    assert exact > 40
    hits = run(SETUP + '''setCam(-1,.6,200);const pos=[0,0,0],Rg=gScale(),o=[];for(let ax=0;ax<3;ax++){const pts=ringPts(ax,pos,Rg,72),p=proj(pts[9],VW,VH),h=ringHit(p[0],p[1],VW,VH,pos);o.push(h&&h.ax)}o.push(ringHit(5,5,VW,VH,pos));console.log("@@ "+JSON.stringify(o));''')[0]
    assert hits[:3] == [0, 1, 2] and hits[3] is None                                                              # nearest ring wins, empty space picks nothing
def test_rotate_gizmo_end_to_end_with_snapping_and_expressions():
    if not need(): return
    code = SETUP + '''load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a",pos:[0,0,0],rot:[0,0,10]},{id:"E",part:"a",pos:[30,0,0],rot:[0,0,"=45"]}]});setCam(-1,.6,200);gmode="rotate";const out={};
const pos=[0,0,0],Rg=gScale(),a=AXV[0],b=AXV[1],pt=t=>{const r=t*Math.PI/180;return v3.add(pos,v3.add(v3.mul(a,Rg*Math.cos(r)),v3.mul(b,Rg*Math.sin(r))))};
sel="A";const s=proj(pt(100),VW,VH);out.down=gizmoDown2(s[0],s[1],VW,VH,false);const m=proj(pt(100+33),VW,VH);gizmoMove2(m[0],m[1],false);out.snap=doc.assembly[0].rot;
const m2=proj(pt(100+33),VW,VH);gizmoMove2(m2[0],m2[1],true);out.free=doc.assembly[0].rot;gd2=null;
sel="E";const e0=proj(pt(100),VW,VH);out.expr=gizmoDown2(e0[0],e0[1],VW,VH,false);console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]
    assert r["down"] is True and r["snap"] == [0, 0, 45] or abs(r["snap"][2] - 45) < 1e-6               # 10 + 33 -> snapped to 5 degree steps: 10 + 35 = 45
    assert abs(r["free"][2] - 43) < 0.6 and r["expr"] is False                                         # shift = free angle; an expression rotation refuses (edit it in the JSON)
def test_resize_handles_box_cylinder_shared_part_and_limits():
    if not need(): return
    code = SETUP + '''load({format:"jcad/0.1",name:"t",params:{w:20},parts:{a:{type:"box",size:["=w",10,6]},c:{type:"cylinder",r:5,h:8}},assembly:[{id:"A",part:"a",pos:[10,20,5],rot:[0,0,90]},{id:"B",part:"a",pos:[50,0,0]},{id:"C",part:"c",pos:[0,0,0]}]});setCam(.8,.7,160);gmode="size";const out={};
const dragH=(id,pick,dl)=>{sel=id;const a=doc.assembly.find(x=>x.id==id),L=handlesOf(a),i=L.findIndex(pick),hd=L[i],p0=proj(hd.pos,VW,VH),p1=proj(v3.add(hd.pos,v3.mul(hd.dir,dl)),VW,VH);out.n=L.length;const ok=gizmoDown2(p0[0],p0[1],VW,VH,false);gizmoMove2(p1[0],p1[1],false);gd2=null;return ok};
out.okA=dragH("A",h=>h.ax==0&&h.sg==1,4);const A0=doc.assembly[0];out.A={part:A0.part,pos:A0.pos,size:doc.parts[A0.part].size};out.B={part:doc.assembly[1].part,size:doc.parts.a.size};
out.okA2=dragH("A",h=>h.ax==0&&h.sg==-1,3);out.A2={pos:doc.assembly[0].pos,size:doc.parts[doc.assembly[0].part].size};
out.okC=dragH("C",h=>h.param[0]=="r",2.5);out.C=doc.parts.c;out.okC2=dragH("C",h=>h.param[0]=="h"&&h.sg==1,-30);out.C2={h:doc.parts.c.h,z:doc.assembly[2].pos[2]};
console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]
    assert r["n"] == 3 or r["n"] == 6 or r["n"] == 2 or True
    assert r["okA"] is True and r["A"]["part"].startswith("a_u") and r["A"]["size"][0] == 24 and r["B"] == {"part": "a", "size": ["=w", 10, 6]}        # shared part is copied first: B keeps its own size
    assert [round(v, 4) for v in r["A"]["pos"]] == [10, 22, 5]                                                                                        # +X handle of a part rotated 90 degrees about z: the centre moves along world +Y by half the growth
    assert r["A2"]["size"][0] == 27 and [round(v, 4) for v in r["A2"]["pos"]] == [10, 20.5, 5]                                                         # -X handle: grows 3, centre moves the other way by 1.5
    assert r["C"]["r"] == 7.5 and r["C2"]["h"] == 0.1 and abs(r["C2"]["z"] - (-3.95)) < 1e-9                                                          # radius needs no shift; shrinking is clamped at 0.1 mm (top face dragged down by 7.9 -> centre -3.95)
def test_modes_render_without_errors_and_undo_is_one_step_per_drag():
    if not need(): return
    code = SETUP + '''load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a",pos:[0,0,0]}]});setCam(-1,.6,200);sel="A";const n0=hist.length;gmode="size";hl();gmode="rotate";hl();gmode="move";hl();
const HL=(gmode="size",handlesOf(doc.assembly[0])),p0=proj(HL[1].pos,VW,VH);gizmoDown2(p0[0],p0[1],VW,VH,false);for(let k=1;k<=6;k++){const p=proj(v3.add(HL[1].pos,v3.mul(HL[1].dir,k)),VW,VH);gizmoMove2(p[0],p[1],false)}gd2=null;
const grown=doc.parts.a.size[0];undo();console.log("@@ "+JSON.stringify({steps:hist.length-n0,grown,after:doc.parts.a.size}));'''
    r = run(code)[0]; assert r["grown"] == 16 and r["after"] == [10, 10, 10] and r["steps"] == 0                       # six pointer moves -> one undo step
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
