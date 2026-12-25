import json, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
from jcad import model, slicer
def need(): return PAGE and shutil.which("node")
def test_print_card_shows_defaults_and_writes_valid_print_settings():
    if not need(): return
    code = '''const load=d=>{el("j").value=JSON.stringify(d);build();sel=null;msel=new Set()};load({format:"jcad/0.1",name:"t",params:{},parts:{a:{type:"box",size:[20,20,10]}},assembly:[{id:"A",part:"a",pos:[0,0,5]}]});
ui();const html0=el("ed").innerHTML,out={card:html0.includes("data-prslice"),fields:[...html0.matchAll(/data-pr="(\\w+)"/g)].map(m=>m[1])};
setPrint("infill","35");setPrint("support","1");setPrint("support_interface","2");setPrint("bridge","0");setPrint("bridge_speed","30");setPrint("layer","0.15");setPrint("nozzle_temp","215");setPrint("bed_x","180");out.p=JSON.parse(el("j").value).print;
setPrint("bridge_speed","");setPrint("layer","abc");out.after=JSON.parse(el("j").value).print;ui();const html1=el("ed").innerHTML;out.shown=/data-pr="infill" value="35"/.test(html1)&&/data-pr="bridge"[^>]*><option value="1" >/.test(html1);
for(const k of Object.keys(out.after))setPrint(k,"");out.cleared=JSON.parse(el("j").value).print;console.log("@@ "+JSON.stringify(out));'''
    r = run(code)[0]
    assert r["card"] and r["fields"] == ["layer", "nozzle", "perimeters", "infill", "speed", "nozzle_temp", "bed_temp", "retract", "bed_x", "bed_y", "support", "support_interface", "overhang_angle", "bridge", "bridge_speed", "bridge_flow", "bridge_anchor"]
    assert r["p"] == {"infill": 35, "support": True, "support_interface": 2, "bridge": False, "bridge_speed": 30, "layer": 0.15, "nozzle_temp": 215, "bed_x": 180}                    # booleans are real booleans, numbers real numbers
    assert r["after"] == {"infill": 35, "nozzle_temp": 215, "bed_x": 180, "support": True, "support_interface": 2, "bridge": False} and r["shown"] and r["cleared"] == {"support": False, "bridge": False}                      # an empty or invalid field removes the key (back to the default)
    d = model.resolve_doc({"format": "jcad/0.1", "name": "t", "parts": {"a": {"type": "box", "size": [20, 20, 10]}}, "assembly": [{"id": "A", "part": "a", "pos": [0, 0, 5]}], "print": r["after"]})
    g = slicer.slice_gcode(d); assert "bridge=off" in g and "support=on" in g and "infill=35%" in g and "M104 S215" in g and "M109 S215" in g               # the Python slicer accepts exactly what the card writes
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
