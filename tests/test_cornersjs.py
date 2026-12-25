import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from jcad.geom import corner_segments
def need(): return PAGE and shutil.which("node")
L = {"a": [0, 0], "b": [40, 0], "c": [40, 15], "d": [15, 15], "e": [15, 30], "f": [0, 30]}
LL = [["a", "b"], ["b", "c"], ["c", "d"], ["d", "e"], ["e", "f"], ["f", "a"]]
CASES = [
    ([["a", "b"], ["b", "c"], ["c", "d"], ["d", "a"]], {"a": [-20, -10], "b": [20, -10], "c": [20, 10], "d": [-20, 10]}, [{"p": "a", "r": 4}, {"p": "c", "r": 6}], [{"p": "b", "d": 3}]),
    (LL, L, [{"p": p, "r": 2} for p in "abcdef"], []),
    (LL, L, [{"p": "d", "r": 3}, {"p": "e", "r": 100}], [{"p": "a", "d": 4}, {"p": "c", "d": 50}]),
    ([["a", "b"], ["b", "c", "m"], ["c", "d"], ["d", "a"]], {"a": [0, 0], "b": [20, 0], "c": [20, 10], "d": [0, 10], "m": [26, 5]}, [{"p": p, "r": 2} for p in "abcd"], []),
    ([["a", "b"], ["b", "c"], ["c", "a"]], {"a": [0, 0], "b": [30, 0], "c": [10, 25]}, [{"p": p, "r": 3} for p in "abc"], []),
]
def test_javascript_corner_geometry_matches_python_exactly():
    if not need(): return
    out = run("const C=" + json.dumps([[l, q, f, c] for l, q, f, c in CASES]) + ';console.log("@@ "+JSON.stringify(C.map(c=>cornerSegs(c[0],c[1],c[2],c[3]))));')[0]
    for (lines, pts, fl, ch), js in zip(CASES, out):
        py = corner_segments(lines, {k: tuple(v) for k, v in pts.items()}, fl, ch); assert len(py) == len(js), (len(py), len(js))
        for (a, b, m), (ja, jb, jm) in zip(py, js):
            assert math.dist(a, ja) < 1e-9 and math.dist(b, jb) < 1e-9 and ((m is None) == (jm is None)) and (m is None or math.dist(m, jm) < 1e-9)
def test_rounded_l_shape_area_and_dxf_round_trip():
    if not need(): return
    code = '''const spec={type:"sketch_extrude",points:%s,lines:%s,constraints:[["fix","a"]],depth:5,fillets:["a","b","c","d","e","f"].map(p=>({p,r:2}))},
area=sp=>{const q=solve(sp);let pts=[];for(const g of cornerSegs(sp.lines,q,sp.fillets,sp.chamfers)){pts.push(g[0]);if(g[2])pts.push(...arcPts(g[0],g[2],g[1],64).slice(0,-1))}let a=0;for(let i=0;i<pts.length;i++){const u=pts[i],v=pts[(i+1)%%pts.length];a+=u[0]*v[1]-v[0]*u[1]}return Math.abs(a)/2},
txt=sketchToDxf(spec,solve(spec)),back=dxfToParts(dxfParse(txt),{depth:5}).parts.dxf;console.log("@@ "+JSON.stringify({a0:area(spec),a1:area(back),arcs:(txt.match(/\\nARC\\n/g)||[]).length,lines:(txt.match(/\\nLINE\\n/g)||[]).length,n:back.lines.length}));''' % (json.dumps(L), json.dumps(LL))
    r = run(code)[0]; expect = 825 - 4 * (1 - math.pi / 4) * 4                                                      # 5 convex corners remove, the concave one adds: net 4 x (1 - pi/4) r^2
    assert abs(r["a0"] - expect) < 0.02 and abs(r["a1"] - r["a0"]) < 0.02 and r["arcs"] == 6 and r["lines"] == 6 and r["n"] == 12       # the exported/imported outline keeps the rounding
def test_corner_tools_round_all_chamfer_unround_and_round_box():
    if not need(): return
    code = '''const load=d=>{el("j").value=JSON.stringify(d);build();sel=null;msel=new Set()};load({format:"jcad/0.1",name:"t",params:{},parts:{plate:{type:"box",size:[60,40,8]}},assembly:[{id:"P",part:"plate"}]});const out={};
sel="P";msel=new Set(["P"]);TV.cr=5;TOOLS.roundBox();out.box={parts:Object.keys(doc.parts),type:doc.parts[doc.assembly[0].part].type,f:doc.parts[doc.assembly[0].part].fillets,depth:doc.parts[doc.assembly[0].part].depth};
TOOLS.round("c");out.c={f:doc.parts[doc.assembly[0].part].fillets||null,c:doc.parts[doc.assembly[0].part].chamfers.length};TOOLS.unround();out.u=[doc.parts[doc.assembly[0].part].fillets||null,doc.parts[doc.assembly[0].part].chamfers||null];
TV.cr=4;TOOLS.round("f");const sp=R(doc.parts[doc.assembly[0].part],P),q=solve(sp);let pts=[];for(const g of cornerSegs(sp.lines,q,sp.fillets,sp.chamfers)){pts.push(g[0]);if(g[2])pts.push(...arcPts(g[0],g[2],g[1],64).slice(0,-1))}let a=0;for(let i=0;i<pts.length;i++){const u=pts[i],v=pts[(i+1)%pts.length];a+=u[0]*v[1]-v[0]*u[1]}out.area=Math.abs(a)/2;
load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[10,10,10]}},assembly:[{id:"A",part:"a"}]});sel="A";msel=new Set(["A"]);TOOLS.round("f");out.noSketch=Object.keys(doc.parts).length;
console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]
    assert r["box"]["type"] == "sketch_extrude" and r["box"]["parts"] == ["rbox1"] and r["box"]["depth"] == 8 and [f["p"] for f in r["box"]["f"]] == list("abcd") and all(f["r"] == 5 for f in r["box"]["f"])   # the unused box part was removed
    assert r["c"]["f"] is None and r["c"]["c"] == 4 and r["u"] == [None, None] and abs(r["area"] - (2400 - (4 - math.pi) * 16)) < 0.1
    assert r["noSketch"] == 1                                                                                              # round-all on a plain box does nothing (needs a sketch part)
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
