import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
import test_edges as te
from jcad import backend_mesh as bm
def need(): return PAGE and shutil.which("node")
VOL = "const vol=sp=>{const g=G.sketch_extrude(sp);return CSG.volume(CSG.fromGeom(g))};"
def test_javascript_edge_geometry_matches_python_volumes():
    if not need(): return
    specs = [te.rect(40, 20, 10, edges={"top": {"kind": "chamfer", "size": 2}}), te.rect(40, 20, 10, edges={"top": {"kind": "chamfer", "size": 2}, "bottom": {"kind": "chamfer", "size": 3}}),
             te.lshape(10, edges={"bottom": {"kind": "chamfer", "size": 2}}), te.rect(40, 20, 10, edges={"top": {"kind": "fillet", "size": 3}}),
             te.rect(40, 20, 10, fillets=[{"p": p, "r": 5} for p in "abcd"], edges={"top": {"kind": "fillet", "size": 2}, "bottom": {"kind": "chamfer", "size": 2}})]
    r = run(VOL + "const S=" + json.dumps(specs) + ';console.log("@@ "+JSON.stringify(S.map(vol)));')[0]
    for sp, v in zip(specs, r):
        ref = bm.part_mesh(sp).volume(); assert abs(v - ref) / ref < 2e-3, (v, ref)                                  # float32 vertices in the JS geometry
    w, h, c = 40, 20, 2; assert abs(r[0] - (8000 - ((w + h) * c ** 2 - 4 / 3 * c ** 3))) < 0.03 * 8000 / 1000 * 10     # and the analytic chamfer volume
def test_javascript_validation_and_tools():
    if not need(): return
    code = '''const load=d=>{el("j").value=JSON.stringify(d);build();sel=null;msel=new Set()},out={};
const mkS=(extra)=>Object.assign({type:"sketch_extrude",points:{a:[-20,-10],b:[20,-10],c:[20,10],d:[-20,10],k:[0,0]},lines:[["a","b"],["b","c"],["c","d"],["d","a"]],constraints:[["fix","a"]],depth:10},extra),
err=sp=>{try{G.sketch_extrude(sp);return null}catch(e){return e.message}};
out.over=err(mkS({edges:{top:{kind:"chamfer",size:6},bottom:{kind:"chamfer",size:6}}}));out.big=err(mkS({depth:30,edges:{top:{kind:"chamfer",size:12}}}));out.circ=err(mkS({circles:[{c:"k",r:1}],edges:{top:{kind:"chamfer",size:1}}}));
load({format:"jcad/0.1",name:"t",params:{},parts:{s:mkS({})},assembly:[{id:"S",part:"s"}]});sel="S";msel=new Set(["S"]);TV.es=1.5;TV.eside="top";TOOLS.edge("fillet");out.top=doc.parts.s.edges;
TV.eside="both";TOOLS.edge("chamfer");out.both=doc.parts.s.edges;TOOLS.edgeClear();out.cleared=doc.parts.s.edges===undefined;
load({format:"jcad/0.1",name:"t",params:{},parts:{s:mkS({circles:[{c:"k",r:1}]})},assembly:[{id:"S",part:"s"}]});sel="S";msel=new Set(["S"]);TOOLS.edge("chamfer");out.blocked=doc.parts.s.edges===undefined;
console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]
    assert "overlap" in r["over"] and "too large" in r["big"] and r["circ"] is None                        # circle holes and rounded edges now combine
    assert r["top"] == {"top": {"kind": "fillet", "size": 1.5}} and set(r["both"]) == {"top", "bottom"} and r["both"]["bottom"]["kind"] == "chamfer" and r["cleared"] and r["blocked"] is False
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
