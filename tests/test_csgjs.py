import json, math, pathlib, shutil, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
def need(): return PAGE and shutil.which("node")
def pa(n, r): return n / 2 * r * r * math.sin(2 * math.pi / n)
def test_js_mesh_booleans_match_closed_forms():
    if not need(): return
    code = '''const vol=g=>CSG.volume(CSG.fromGeom(g)),out={},B=(a,b,c)=>CSG.fromGeom(new THREE.BoxGeometry(a,b,c)),C=(r,h)=>CSG.fromGeom(new THREE.CylinderGeometry(r,r,h,64).rotateX(Math.PI/2));
const box=B(40,30,10),cyl=C(4,20),b2=CSG.xf(B(20,20,10),[15,5,0],[0,0,0]);
out.cut=CSG.volume(CSG.apply("cut",box,cyl));out.union=CSG.volume(CSG.apply("union",box,b2));out.inter=CSG.volume(CSG.apply("intersect",box,b2));out.box=CSG.volume(box);
const lib={plate:{type:"box",size:[60,40,8]},hole:{type:"cylinder",r:3.3,h:14},cb:{type:"cylinder",r:6,h:8}};
lib.p4={type:"boolean",op:"cut",base:"plate",tools:[[-20,-10],[20,-10],[-20,10],[20,10]].map(p=>({part:"hole",pos:[p[0],p[1],0]}))};
lib.cbh={type:"boolean",op:"cut",base:"p4",tools:[{part:"cb",pos:[0,0,4]},{part:"hole",pos:[0,0,0]}]};
let t=Date.now();out.p4=vol(boolGeom(lib.p4,lib,0));out.cbh=vol(boolGeom(lib.cbh,lib,0));out.ms=Date.now()-t;
lib.many={type:"boolean",op:"cut",base:"plate",tools:Array.from({length:8},(_,i)=>({part:"hole",pos:[-25+7*i,-12+8*(i%4),0]}))};t=Date.now();out.many=vol(boolGeom(lib.many,lib,0));out.msMany=Date.now()-t;
out.nested=vol(boolGeom({type:"boolean",op:"union",base:"p4",tools:[{part:"cb",pos:[0,25,0]}]},lib,0));
console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]; A33 = pa(64, 3.3); A6 = pa(64, 6)
    tol = 2e-3                                                                         # float32 vertices
    assert abs(r["box"] - 12000) < tol * 12000
    assert abs(r["cut"] - (12000 - pa(64, 4) * 10)) < tol * 12000
    ov = 15 * 20 * 10; assert abs(r["union"] - (16000 - ov)) < tol * 16000 and abs(r["inter"] - ov) < tol * 4000
    assert abs(r["p4"] - (60 * 40 * 8 - 4 * A33 * 8)) < tol * 19200
    assert abs(r["cbh"] - (r["p4"] - A6 * 4 - A33 * 4)) < tol * 19200                  # counterbore through a nested boolean
    assert abs(r["many"] - (60 * 40 * 8 - 8 * A33 * 8)) < tol * 19200 and r["msMany"] < 8000, r
    assert abs(r["nested"] - (r["p4"] + A6 * 8)) < tol * 19200                         # union of a free-standing cylinder with the plate (cylinder sticks out at y=25: partly outside)
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
