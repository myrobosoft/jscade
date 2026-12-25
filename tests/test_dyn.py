import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE
def need(): return PAGE and shutil.which("node")
def sim(mods):
    code = f'''const d=JSON.parse(JSON.stringify(doc));{mods};const r=simulateDynamics(d,d.params);console.log("@@ "+JSON.stringify(r));'''
    return run(code)[0]
RHO = 7850e-9
def test_inertias_match_closed_forms():
    if not need(): return
    r = sim("d.dyn={stall_torque:2,no_load_rpm:3000,load_gear:'B',load_torque:0,t_end:1}")
    jA = 0.5 * RHO * math.pi * 12 * (16 ** 4 - 4 ** 4) * 1e-6; jB = 0.5 * RHO * math.pi * 12 * (32 ** 4 - 4 ** 4) * 1e-6
    pf = [(0, 4), (10, 4), (10, 5), (50, 5), (50, 4), (60, 4)]; i4 = sum((z1 - z0) * (r0 ** 4 + r0 ** 3 * r1 + r0 ** 2 * r1 ** 2 + r0 * r1 ** 3 + r1 ** 4) / 5 for (z0, r0), (z1, r1) in zip(pf, pf[1:]))
    jS = 0.5 * RHO * math.pi * i4 * 1e-6; b = {x["id"]: x for x in r["bodies"]}
    for k, v in (("A", jA), ("B", jB), ("S1", jS), ("S2", jS)): assert abs(b[k]["J"] - v) / v < 1e-12, (k, b[k]["J"], v)
    assert abs(r["Jeq"] - (jA + jS + 0.25 * (jB + jS))) < 1e-15 and abs(r["Jin"] - (jA + jS)) < 1e-15            # reflected through the 2:1 reduction (ratio^2 = 1/4)
def test_free_acceleration_follows_the_exponential_and_steady_state_formula():
    if not need(): return
    free = sim("d.dyn={stall_torque:2,no_load_rpm:3000,load_gear:'B',load_torque:0,friction:0,t_end:0.1}")
    w0 = 3000 * math.pi / 30; tau = free["Jeq"] * w0 / 2
    free = sim(f"d.dyn={{stall_torque:2,no_load_rpm:3000,load_gear:'B',load_torque:0,friction:0,t_end:{5 * tau}}}")
    k = free["t"].index(min(free["t"], key=lambda t: abs(t - tau)))                       # 400 samples over 5 tau: sample 80 is exactly tau
    assert abs(free["rpm"][k] / 3000 - (1 - math.exp(-free["t"][k] / tau))) < 1e-5, (free["rpm"][k], free["t"][k], tau)
    assert abs(free["rpm"][-1] / 3000 - (1 - math.exp(-5))) < 1e-4
    ld = sim("d.dyn={stall_torque:2,no_load_rpm:3000,load_gear:'B',load_torque:2,friction:0.002,t_end:2}")
    Tl = 2 * 0.5 / 0.98; wss = (2 - Tl) / (2 / w0 + 0.002)
    assert abs(ld["Tl"] - Tl) < 1e-12 and abs(ld["ssRpm"] - wss * 30 / math.pi) < 1e-9 and abs(ld["rpm"][-1] - ld["ssRpm"]) / ld["ssRpm"] < 1e-3
    assert abs(ld["rpmOut"][-1] - ld["rpm"][-1] / 2) < 1e-9                                  # output turns at half the input speed
    a0 = (2 - Tl) / ld["Jeq"]; assert abs(ld["Ft"][0] - (2 - ld["Jin"] * a0) / 0.016) < 1e-9 and ld["peakFt"] > 1.3 * ld["steadyFt"]      # start-up overshoot of the mesh force
    th = 0.0
    for i in range(1, len(ld["t"])): th += (ld["rpm"][i] + ld["rpm"][i - 1]) / 2 * math.pi / 30 * (ld["t"][i] - ld["t"][i - 1])
    assert abs(ld["th"][-1] - th) < 1e-9 and ld["t95"] is not None and ld["t95"] < 0.05
def test_stall_and_bad_setups_are_reported():
    if not need(): return
    st = sim("d.dyn={stall_torque:0.5,no_load_rpm:3000,load_gear:'B',load_torque:2,friction:0,t_end:1}")
    assert st["stalled"] and max(st["rpm"]) == 0 and st["t95"] is None
    far = sim("d.parts.g9={type:'spur_gear',module:2,teeth:20,width:5,bore:4};d.assembly.push({id:'Z',part:'g9',pos:[500,0,0]});d.dyn={stall_torque:2,no_load_rpm:3000,load_gear:'Z',load_torque:1,t_end:1}")
    assert "not connected" in far["error"]
    bad = sim("d.dyn={stall_torque:0,no_load_rpm:3000,load_gear:'B',load_torque:1,t_end:1}"); assert "positive" in bad["error"]
def test_3d_startup_angle_is_the_integral_of_the_simulated_speed():
    if not need(): return
    code = '''runDyn();const te=dynRes.t[dynRes.t.length-1];console.log("@@ "+JSON.stringify({a0:dynAngle(0),aEnd:dynAngle(te),after:dynAngle(te+1),th:dynRes.th[dynRes.th.length-1],wEnd:dynRes.wEnd,mid:[dynAngle(te*.25),dynAngle(te*.5),dynAngle(te*.75)]}));'''
    r = run(code)[0]
    assert r["a0"] == 0 and abs(r["aEnd"] - r["th"]) < 1e-9 and abs(r["after"] - (r["th"] + r["wEnd"])) < 1e-9 and r["mid"][0] < r["mid"][1] < r["mid"][2] < r["aEnd"]
def test_motor_and_load_inertia_are_reflected_to_the_input():
    if not need(): return
    a = sim("d.dyn={stall_torque:0.5,no_load_rpm:3000,load_gear:'B',load_torque:0.3,friction:0,t_end:4}"); b = sim("d.dyn={stall_torque:0.5,no_load_rpm:3000,load_gear:'B',load_torque:0.3,motor_inertia:1,load_inertia:20,friction:0,t_end:4}")
    assert abs(b["Jeq"] - a["Jeq"] - 1e-4 - 20e-4 * 0.25) < 1e-15 and abs(b["Jin"] - a["Jin"] - 1e-4) < 1e-15           # load inertia is divided by the squared ratio, rotor inertia is not
    assert abs(a["ssRpm"] - b["ssRpm"]) < 1e-9                                                                       # inertia changes the transient, never the steady state
    assert b["t95"] > 10 * a["t95"]                                                                                  # ...and slows the start-up a lot
    a0 = (0.5 - b["Tl"]) / b["Jeq"]; assert abs(b["Ft"][0] - (0.5 - b["Jin"] * a0) / 0.016) < 1e-9                 # the rotor's own inertia absorbs part of the starting torque
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
