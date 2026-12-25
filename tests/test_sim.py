import json, math, os, pathlib, re, shutil, subprocess
from jcad.gears import spur_profile
ROOT = pathlib.Path(__file__).parent.parent
PAGE = next((p for p in (ROOT.parent / "jcad.html", ROOT / "jcad.html") if p.exists()), None)
def run(extra):
    js = re.findall(r"<script>(.*?)</script>", PAGE.read_text(encoding="utf-8"), re.S)[-1]
    code = (ROOT / "tests" / "js_stub.js").read_text() + js + "\n" + extra
    import tempfile                                                         # the page script is bigger than one command-line argument may be (128 KB): pass it as a file
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f: f.write(code); path = f.name
    try: out = subprocess.run(["node", path], capture_output=True, text=True, timeout=120)
    finally: os.unlink(path)
    assert out.returncode == 0, (out.stderr[:500] + " ... " + out.stderr[-300:])
    return [json.loads(l[3:]) for l in out.stdout.splitlines() if l.startswith("@@ ")]
def test_js_gear_profile_matches_python():
    if not PAGE or not shutil.which("node"): return
    cases = [(2, 16, 0), (2, 32, 0), (1.5, 20, 0.1), (3, 12, 0.3)]
    got = run("".join(f'console.log("@@ "+JSON.stringify(gearPts({m},{z},{b})));' for m, z, b in cases))
    for (m, z, b), pts in zip(cases, got):
        ref = spur_profile(m, z, backlash=b); assert len(pts) == len(ref) and all(abs(p[0] - q[0]) < 1e-9 and abs(p[1] - q[1]) < 1e-9 for p, q in zip(pts, ref)), (m, z, b)
def test_mesh_check_finds_real_interference_and_accepts_correct_phase():
    if not PAGE or not shutil.which("node"): return
    code = '''const base=JSON.parse(JSON.stringify(doc));
const chk=(z2,rot,bl)=>{const d=JSON.parse(JSON.stringify(base));d.params.z2=z2;if(rot)d.assembly[1].rot=[0,0,rot];if(bl){d.parts.gear1.backlash=bl;d.parts.gear2.backlash=bl}
 const r=meshCheck(d,d.params);console.log("@@ "+JSON.stringify(r.map(x=>x.pen)))};
chk(32);chk(31);chk(33);chk(31,"=180/z2");chk(32,"=0");chk(32,null,0.2);'''
    ok_even, ok_odd1, ok_odd2, bad_old_phase, bad_zero_phase, with_backlash = [x[0] for x in run(code)]
    assert ok_even < 0.01 and ok_odd1 < 0.01 and ok_odd2 < 0.01, (ok_even, ok_odd1, ok_odd2)       # phase formula 180/z2*(1-z2%2) works for even AND odd tooth counts
    assert bad_old_phase > 1.0 and bad_zero_phase > 1.0, (bad_old_phase, bad_zero_phase)           # the old hard-coded phase / a wrong phase really interferes
    assert with_backlash < 0.01
def test_simulation_clock_is_continuous_across_pause_and_scales_with_speed():
    if not PAGE or not shutil.which("node"): return
    code = '''const out=[];tick(1000);tick(1050);out.push(simT);play=false;tick(1100);tick(1150);out.push(simT);play=true;tick(1200);out.push(simT);speed=2;tick(1250);out.push(simT);tick(9000);out.push(simT);console.log("@@ "+JSON.stringify(out));'''
    t = run(code)[0]
    assert [round(x, 6) for x in t[:4]] == [0.05, 0.05, 0.10, 0.20], t       # no reset on pause/resume, speed multiplies
    assert abs(t[4] - 0.40) < 1e-9, t   # dt capped at 0.1 s of real time, then x speed (2)

def lewis_y(z):
    tab = [(12, .245), (13, .261), (14, .277), (15, .29), (16, .296), (17, .303), (18, .309), (19, .314), (20, .322), (21, .328), (22, .331), (24, .337), (26, .346), (28, .353), (30, .359), (34, .371), (38, .384), (43, .397), (50, .409), (60, .422), (75, .435), (100, .447), (150, .46), (300, .472)]
    for (z0, y0), (z1, y1) in zip(tab, tab[1:]):
        if z <= z1: return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
def test_load_analysis_matches_independent_hand_calculation():
    if not PAGE or not shutil.which("node"): return
    r = run('console.log("@@ "+JSON.stringify(meshCheck(doc,P)));')[0][0]; L = r["load"]
    m, z1, z2, b, T, rpm = 2, 16, 32, 12, 2.0, 60
    Ft = T / (m * z1 / 2 / 1000); V = rpm * math.pi / 30 * (m * z1 / 2) / 1000; Kv = (3.05 + V) / 3.05
    assert abs(L["Ft"] - Ft) < 1e-9 and abs(L["Fr"] - Ft * math.tan(math.radians(20))) < 1e-9 and abs(L["Tout"] - T * z2 / z1 * 0.98) < 1e-9
    for g, z in zip(L["g"], (z1, z2)):
        sg = Kv * Ft / (b * m * lewis_y(z)); assert abs(g["sigma"] - sg) < 1e-6 and abs(g["sf"] - 150 / sg) < 1e-6          # Steel: 150 MPa allowable
    al = math.radians(20); ra = lambda z: m * z / 2 + m; rb = lambda z: m * z / 2 * math.cos(al)
    eps = (math.sqrt(ra(z1) ** 2 - rb(z1) ** 2) + math.sqrt(ra(z2) ** 2 - rb(z2) ** 2) - 48 * math.sin(al)) / (math.pi * m * math.cos(al))
    assert abs(r["eps"] - eps) < 1e-9 and 1.5 < eps < 1.7
def test_torque_propagates_through_a_three_gear_train_and_material_matters():
    if not PAGE or not shutil.which("node"): return
    code = '''const d=JSON.parse(JSON.stringify(doc));
d.parts.gear3={type:"spur_gear",module:"=m",teeth:24,width:"=w",bore:8};d.assembly.push({id:"C",part:"gear3",pos:["=m*(z1+z2)/2+m*(z2+24)/2",0,0],color:"#27ae60"});
d.animations=[{target:["A"],rpm:"=rpm"}];d.sim={input:"A",torque:2,material:"PLA"};
const r=meshCheck(d,d.params);console.log("@@ "+JSON.stringify(r));
d.sim.material="Steel";const s=meshCheck(d,d.params);console.log("@@ "+JSON.stringify(s));
d.sim={input:"A",torque:2,material:"Unobtainium"};console.log("@@ "+JSON.stringify(meshCheck(d,d.params)));'''
    pla, steel, unknown = run(code)
    assert len(pla) == 2 and pla[1]["load"]["driver"] == "B" and abs(pla[1]["load"]["Tout"] - 2 * 24 / 16 * 0.98 ** 2) < 1e-9     # A->B->C: T_C = T_A * zC/zA * eta^2
    assert abs(steel[0]["load"]["g"][0]["sf"] / pla[0]["load"]["g"][0]["sf"] - 150 / 20) < 1e-9        # same stress, steel 150 MPa vs PLA 20 MPa allowable
    assert unknown[0]["load"]["g"][0]["sf"] == steel[0]["load"]["g"][0]["sf"]                     # unknown material falls back to Steel
    assert all(x["pen"] < 0.02 for x in pla)                                                      # the third gear meshes without interference (24 is even: phase formula works)
def test_schema_and_server_accept_a_sim_block():
    import tempfile, threading, urllib.request, http.server
    from jcad import server
    server.H.projects = pathlib.Path(tempfile.mkdtemp()); s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        body = (ROOT / "examples" / "gearbox.jcad.json").read_bytes(); assert b'"sim"' in body
        out = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/save?name=gb", body, {"X-JCAD": "1"})).read(); assert b"saved" in out
    finally: s.shutdown()
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
