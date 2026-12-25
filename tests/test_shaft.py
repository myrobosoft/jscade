import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_sim import run, PAGE, ROOT
def need(): return PAGE and shutil.which("node")
def test_beam_matches_textbook_cases():
    if not need(): return
    code = '''const d=z=>20,zs=Array.from({length:241},(_,i)=>i*100/240),out=[];
let b=beam(zs,[{z:50,F:-1000}],[0,100],d,200000);out.push({R:b.R,M:Math.max(...b.M),y:Math.min(...b.y)});
zs.length=0;for(let i=0;i<=300;i++)zs.push(i*150/300);b=beam(zs,[{z:150,F:-1000}],[0,100],d,200000);out.push({R:b.R,Msup:b.M[200],yTip:b.y[300]});console.log("@@ "+JSON.stringify(out));'''
    a, c = run(code)[0]; E, I = 200000, math.pi * 20 ** 4 / 64
    assert abs(a["R"][0] - 500) < 1e-9 and abs(a["R"][1] - 500) < 1e-9 and abs(a["M"] - 25000) < 1e-6          # P/2 each, M = P L / 4
    assert abs(-a["y"] - 1000 * 100 ** 3 / (48 * E * I)) / (1000 * 100 ** 3 / (48 * E * I)) < 0.005          # delta = P L^3 / (48 E I)
    assert abs(c["R"][0] + 500) < 1e-9 and abs(c["R"][1] - 1500) < 1e-9 and abs(c["Msup"] + 50000) < 1e-6     # overhang: reactions -P*a/L and P(1+a/L), M = -P a at the support
    a_, L_ = 50, 100; tip = -1000 * a_ ** 2 * (L_ + a_) / (3 * E * I)                                         # textbook overhang tip deflection P a^2 (L + a) / (3 E I)
    assert abs(c["yTip"] - tip) / abs(tip) < 0.01, (c["yTip"], tip)
def test_gearbox_shafts_match_independent_statics():
    if not need(): return
    r = run('const r=meshCheck(doc,P);console.log("@@ "+JSON.stringify({pairs:r,shafts:r.shafts}));')[0]; s1, s2 = r["shafts"]
    Ft = 2.0 / 0.016; Fr = Ft * math.tan(math.radians(20)); T1 = Ft * 16            # N, N, N*mm
    # force on gear A (driver, rotating +): radial pushes away from B, tangential opposes its rotation: (-Fr, -Ft); gear B gets the opposite force
    z, zA, zB = 0.0, -23.5, 32.0; L = zB - zA
    for sh, sign, T in ((s1, 1, T1), (s2, -1, Ft * 32)):
        fx, fy = -Fr * sign, -Ft * sign
        RBx, RBy = -fx * (z - zA) / L, -fy * (z - zA) / L; RAx, RAy = -fx - RBx, -fy - RBy
        assert abs(sh["brgs"][0]["rx"] + RAx) < 1e-9 and abs(sh["brgs"][0]["ry"] + RAy) < 1e-9 and abs(sh["brgs"][1]["rx"] + RBx) < 1e-9 and abs(sh["brgs"][1]["ry"] + RBy) < 1e-9
        pf = [(-24, 4), (-14, 4), (-14, 5), (26, 5), (26, 4), (36, 4)]
        def d(zz):
            rs = [a[1] + (b[1] - a[1]) * (zz - a[0]) / (b[0] - a[0]) for a, b in zip(pf, pf[1:]) if b[0] > a[0] and a[0] - 1e-9 <= zz <= b[0] + 1e-9]; return 2 * min(rs)
        zs = sorted(set([p[0] for p in pf] + [-24 + 60 * i / 240 for i in range(241)] + [zA, zB])); best = 0
        for zz in zs:
            M = math.hypot(*[sum(Fv * (zz - zi) for zi, Fv in ((zA, R_), (zB, RB_), (z, F_)) if zi <= zz) for R_, RB_, F_ in ((RAx, RBx, fx), (RAy, RBy, fy))])
            dd = d(zz); best = max(best, math.sqrt((32 * M / (math.pi * dd ** 3)) ** 2 + 3 * (16 * T / (math.pi * dd ** 3)) ** 2))
        assert abs(sh["stress"]["vm"] - best) / best < 1e-9, (sh["stress"]["vm"], best) and abs(sh["T"] - T) < 1e-9
        assert abs(sh["stress"]["sf"] - 300 / best) < 1e-9
    assert abs(s1["brgs"][0]["rx"] + s2["brgs"][0]["rx"]) < 1e-9 and abs(s1["brgs"][0]["ry"] + s2["brgs"][0]["ry"]) < 1e-9          # Newton's third law across the mesh
    P_ = s1["brgs"][0]["P"]; assert s1["brgs"][0]["C"] == 3.45 and s1["brgs"][0]["L10h"] > 1e6 and abs(P_ - 76.697) < 1e-3          # 608 bearing: C = 3.45 kN, very long life at this load
    uniform = math.hypot(Fr, Ft) * (23.5 ** 2 * 32 ** 2) / (3 * 200000 * math.pi * 10 ** 4 / 64 * L)                              # simply supported, load off-centre, Ø10 everywhere
    assert 0.9 * uniform < s1["defl"]["gears"][0]["d"] < 1.15 * uniform, (s1["defl"]["gears"][0]["d"], uniform)
def test_idler_shaft_carries_almost_no_torque_and_limits_are_reported():
    if not need(): return
    code = '''const d=JSON.parse(JSON.stringify(doc));d.parts.gear3={type:"spur_gear",module:"=m",teeth:24,width:"=w",bore:8};
d.assembly.push({id:"C",part:"gear3",pos:["=m*(z1+z2)/2+m*(z2+24)/2",0,0]});d.animations=[{target:["A","S1"],rpm:"=rpm"}];
const r=meshCheck(d,d.params);console.log("@@ "+JSON.stringify(r.shafts.map(s=>({id:s.id,T:s.T}))));
const e=JSON.parse(JSON.stringify(doc));e.assembly=e.assembly.filter(a=>a.id!="R3");const q=meshCheck(e,e.params).shafts.find(s=>s.id=="S1");console.log("@@ "+JSON.stringify(q));
const n=JSON.parse(JSON.stringify(doc));delete n.sim;console.log("@@ "+JSON.stringify(meshCheck(n,n.params).shafts));'''
    three, one, none = run(code)
    t = {s["id"]: s["T"] for s in three}; Ft = 125.0
    assert abs(t["S2"] - (Ft * 32 - Ft * 0.98 * 32)) < 1e-6 and t["S2"] < 0.03 * Ft * 32                                         # idler: only the efficiency loss remains
    assert one["warn"] and "2 bearings" in one["warn"][0] and "stress" not in one and none == []
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
