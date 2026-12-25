import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
def need(): return PAGE and shutil.which("node")
def dxf(*ents): return "0\nSECTION\n2\nHEADER\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n" + "".join(ents) + "0\nENDSEC\n0\nEOF\n"
def line(x1, y1, x2, y2): return f"0\nLINE\n8\n0\n10\n{x1}\n20\n{y1}\n30\n0\n11\n{x2}\n21\n{y2}\n31\n0\n"
def circle(x, y, r): return f"0\nCIRCLE\n8\n0\n10\n{x}\n20\n{y}\n30\n0\n40\n{r}\n"
def arc(x, y, r, a0, a1): return f"0\nARC\n8\n0\n10\n{x}\n20\n{y}\n30\n0\n40\n{r}\n50\n{a0}\n51\n{a1}\n"
def lw(pts, closed=True): return "0\nLWPOLYLINE\n8\n0\n90\n%d\n70\n%d\n" % (len(pts), 1 if closed else 0) + "".join(f"10\n{p[0]}\n20\n{p[1]}\n" + (f"42\n{p[2]}\n" if len(p) > 2 else "") for p in pts)
HELP = '''const area=(spec)=>{const q=solve(spec);let pts=[];for(const l of spec.lines){pts.push(q[l[0]]);if(l[2])pts.push(...arcPts(q[l[0]],q[l[2]],q[l[1]],64).slice(0,-1))}let a=0;for(let i=0;i<pts.length;i++){const u=pts[i],v=pts[(i+1)%pts.length];a+=u[0]*v[1]-v[0]*u[1]}return Math.abs(a)/2},
conv=(t,o)=>dxfToParts(dxfParse(t),o||{});'''
def go(body, texts): return run(HELP + f"const T_={json.dumps(texts)};" + body)[0]
def test_lines_circle_scale_and_centering():
    if not need(): return
    t = dxf(line(10, 5, 50, 5), line(50, 5, 50, 25), line(50, 25, 10, 25), line(10, 25, 10, 5), circle(30, 15, 4))
    r = go('const a=conv(T_[0]),b=conv(T_[0],{scale:25.4,depth:3});console.log("@@ "+JSON.stringify({a:a.parts.dxf,areaA:area(a.parts.dxf),areaB:area(b.parts.dxf),dB:b.parts.dxf.depth,warn:a.warn}));', [t])
    a = r["a"]; assert a["type"] == "sketch_extrude" and len(a["lines"]) == 4 and a["circles"] == [{"c": "c1", "r": 4}] and a["points"]["c1"] == [0, 0]       # hole at the centre after centring on the outline
    assert abs(r["areaA"] - 800) < 1e-6 and abs(r["areaB"] - 800 * 25.4 ** 2) < 1e-3 and r["dB"] == 3 and r["warn"] == []
    assert a["constraints"] == [["fix", "p1"]]
def test_arcs_lwpolyline_bulges_and_polyline():
    if not need(): return
    slot = dxf(lw([(0, 0, 0), (20, 0, 1), (20, 10, 0), (0, 10, 1)]))                                # slot: 20 x 10 with two bulge=1 semicircles
    old = "0\nPOLYLINE\n8\n0\n66\n1\n70\n1\n" + "".join(f"0\nVERTEX\n8\n0\n10\n{x}\n20\n{y}\n" + (f"42\n{b}\n" if b else "") for x, y, b in [(0, 0, 0), (20, 0, 1), (20, 10, 0), (0, 10, 1)]) + "0\nSEQEND\n"
    rr = dxf(line(5, 0, 25, 0), arc(25, 5, 5, 270, 360), line(30, 5, 30, 25), arc(25, 25, 5, 0, 90), line(25, 30, 5, 30), arc(5, 25, 5, 90, 180), line(0, 25, 0, 5), arc(5, 5, 5, 180, 270))
    shuffled = dxf(line(30, 5, 30, 25), arc(5, 25, 5, 90, 180), arc(25, 5, 5, 270, 360), line(0, 25, 0, 5), line(25, 30, 5, 30), arc(5, 5, 5, 180, 270), line(5, 0, 25, 0), arc(25, 25, 5, 0, 90))
    r = go('const o=T_.map(t=>conv(t)),out={};o.forEach((x,i)=>{out["a"+i]=x.parts?area(x.parts.dxf):null;out["n"+i]=x.parts?x.parts.dxf.lines.length:null;out["arcs"+i]=x.parts?x.parts.dxf.lines.filter(l=>l[2]).length:null});console.log("@@ "+JSON.stringify(out));', [slot, dxf(old), rr, shuffled])
    slot_area = 20 * 10 + math.pi * 25                                                                  # rectangle + two half discs of r=5
    for i in (0, 1): assert r[f"n{i}"] == 4 and r[f"arcs{i}"] == 2 and abs(r[f"a{i}"] - slot_area) < 0.05, (i, r)        # LWPOLYLINE and old POLYLINE/VERTEX give the same slot
    rr_area = 30 * 30 - (4 - math.pi) * 25
    for i in (2, 3): assert r[f"n{i}"] == 8 and r[f"arcs{i}"] == 4 and abs(r[f"a{i}"] - rr_area) < 0.05, (i, r)          # rounded rectangle from LINE + ARC entities, also when listed in random order
def test_open_chains_nested_loops_and_circle_only_drawings():
    if not need(): return
    openc = dxf(line(0, 0, 10, 0), line(10, 0, 10, 10), line(10, 10, 0, 10))
    nested = dxf(line(0, 0, 40, 0), line(40, 0, 40, 40), line(40, 40, 0, 40), line(0, 40, 0, 0), line(10, 10, 20, 10), line(20, 10, 20, 20), line(20, 20, 10, 20), line(10, 20, 10, 10))
    ring = dxf(circle(0, 0, 20), circle(8, 0, 3), circle(-8, 0, 3), circle(0, 12, 5))
    r = go('const a=conv(T_[0]),b=conv(T_[1]),c=conv(T_[2],{depth:6}),lib=c.parts,L=R(lib,{}),vol=CSG.volume(CSG.fromGeom(partGeom(c.main,L,0)));const bg=partGeom(b.main,R(b.parts,{}),0);console.log("@@ "+JSON.stringify({a:a,b:b.warn,bh:(b.parts.dxf.holes||[]).length,bvol:CSG.volume(CSG.fromGeom(Object.assign(partGeom("dxf",R(Object.assign({},b.parts),{}),0)))),c:c.main,ck:Object.keys(c.parts),vol}));', [openc, nested, ring])
    assert r["a"]["parts"] is None and any("closed outline" in w for w in r["a"]["warn"]) and any("open chains" in w for w in r["a"]["warn"])
    assert not r["b"] and r["bh"] == 1 and abs(r["bvol"] - 10 * (1600 - 100)) < 1e-3                                  # the square inner loop is imported as a hole loop (not ignored any more)
    A48 = lambda rad: 24 * rad * rad * math.sin(2 * math.pi / 48)
    assert r["c"] == "dxf_cut" and abs(r["vol"] - 6 * (A48(20) - 2 * A48(3) - A48(5))) < 0.5 and {"dxf", "dxf_cut"} <= set(r["ck"])
def test_round_trip_export_import_and_dxf_structure():
    if not need(): return
    code = '''const spec={type:"sketch_extrude",points:{a:[-12,-5],b:[12,-5],c:[12,5],d:[-12,5],m:[17,0],n:[-17,0],k:[0,0]},lines:[["a","b"],["b","c","m"],["c","d"],["d","a","n"]],constraints:[["fix","a"]],circles:[{c:"k",r:2}],depth:4},
q=solve(spec),txt=sketchToDxf(spec,q),back=conv(txt),b=back.parts.dxf;console.log("@@ "+JSON.stringify({txt,area0:area(spec),area1:area(b),circ:b.circles,arcs:b.lines.filter(l=>l[2]).length,n:b.lines.length}));'''
    r = go(code, [""]); txt = r["txt"]
    assert txt.startswith("0\nSECTION\n2\nHEADER") and txt.endswith("0\nENDSEC\n0\nEOF\n") and txt.count("\nARC\n") == 2 and txt.count("\nLINE\n") == 2 and txt.count("\nCIRCLE\n") == 1
    pairs = txt.split("\n"); assert len(pairs) % 2 == 1 and all(pairs[i].strip().lstrip("-").isdigit() for i in range(0, len(pairs) - 1, 2)), "group codes must alternate with values"
    assert abs(r["area0"] - r["area1"]) < 1e-3 and r["circ"] == [{"c": "c1", "r": 2}] and r["arcs"] == 2 and r["n"] == 4
def test_tools_import_dxf_and_stl_parts():
    if not need(): return
    sq = dxf(line(0, 0, 30, 0), line(30, 0, 30, 20), line(30, 20, 0, 20), line(0, 20, 0, 0))
    code = '''const load=d=>{el("j").value=JSON.stringify(d);build();sel=null;msel=new Set()};load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a",pos:[0,0,0]}]});TV.depth=5;TOOLS.dxfIn(T_[0]);
const cube=[[-5,-5,-5],[5,-5,-5],[5,5,-5],[-5,5,-5],[-5,-5,5],[5,-5,5],[5,5,5],[-5,5,5]],F=[[0,3,2],[0,2,1],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[3,7,6],[3,6,2],[0,4,7],[0,7,3],[1,2,6],[1,6,5]],buf=new ArrayBuffer(84+50*12),dv=new DataView(buf);dv.setUint32(80,12,true);
F.forEach((t,i)=>{let o=84+50*i+12;for(const k of t)for(const c of cube[k]){dv.setFloat32(o,c,true);o+=4}});const arr=parseSTL(buf),vol=CSG.volume(CSG.fromGeom({attributes:{position:{array:Float32Array.from(arr)}}}));
const asc="solid x\\n"+F.map(t=>"facet normal 0 0 0\\n outer loop\\n"+t.map(k=>"  vertex "+cube[k].join(" ")+"\\n").join("")+" endloop\\nendfacet\\n").join("")+"endsolid x\\n",arr2=parseSTL(new TextEncoder().encode(asc).buffer);
STLC["c.stl"]=arr;TOOLS.stl("c.stl");const lib=R(doc.parts,P),spec=lib[doc.assembly[doc.assembly.length-1].part];
console.log("@@ "+JSON.stringify({ids:doc.assembly.map(a=>a.id),types:Object.values(doc.parts).map(p=>p.type),vol,n1:arr.length/9,n2:arr2.length/9,x:doc.assembly.map(a=>a.pos[0]),spec,rg:ranges(spec,lib)}));'''
    r = go(code, [sq])
    assert r["ids"][1:] == ["dxf1", "stl1"] and r["types"] == ["box", "sketch_extrude", "stl"] and r["x"] == sorted(r["x"]) and len(set(r["x"])) == 3         # imported parts are placed to the right of existing ones
    assert abs(r["vol"] - 1000) < 1e-3 and r["n1"] == 12 and r["n2"] == 12 and r["spec"] == {"type": "stl", "file": "c.stl"} and r["rg"] == [[-5, 5], [-5, 5], [-5, 5]]
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
