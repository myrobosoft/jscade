import json, math, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from jcad.sketch import solve
from test_sim import run, PAGE
def need(): return PAGE and shutil.which("node")
CASES = {
 "rectangle": {"points": {"a": [0, 0], "b": [38, 3], "c": [45, 24], "d": [4, 18]}, "constraints": [["fix", "a"], ["horizontal", "a", "b"], ["distance", "a", "b", 40], ["vertical", "a", "d"], ["distance", "a", "d", 20], ["parallel", "a", "b", "d", "c"], ["parallel", "b", "c", "a", "d"]]},
 "square": {"points": {"a": [0, 0], "b": [28, 1], "c": [30, 27], "d": [2, 29]}, "constraints": [["fix", "a"], ["horizontal", "a", "b"], ["distance", "a", "b", 30], ["perpendicular", "a", "b", "b", "c"], ["equal", "a", "b", "b", "c"], ["perpendicular", "b", "c", "c", "d"], ["perpendicular", "c", "d", "d", "a"]]},
 "symmetric": {"points": {"a": [10, 5], "b": [-7, 4], "p": [0, 0], "q": [0, 10]}, "constraints": [["fix", "p"], ["fix", "q"], ["fix", "a"], ["symmetric", "a", "b", "p", "q"]]},
 "midpoint_online": {"points": {"a": [0, 0], "b": [20, 10], "m": [9, 4], "p": [5, 3]}, "constraints": [["fix", "a"], ["fix", "b"], ["midpoint", "m", "a", "b"], ["online", "p", "a", "b"], ["distance", "a", "p", 5]]},
 "slanted_mirror": {"points": {"c": [0, 0], "d": [10, 10], "a": [8, 2], "b": [1, 9]}, "constraints": [["fix", "c"], ["fix", "d"], ["fix", "a"], ["symmetric", "a", "b", "c", "d"]]},
}
EXPECT = {"rectangle": {"b": (40, 0), "c": (40, 20), "d": (0, 20)}, "square": {"b": (30, 0), "c": (30, 30), "d": (0, 30)}, "symmetric": {"b": (-10, 5)}, "midpoint_online": {"m": (10, 5), "p": (4.472136, 2.236068)}, "slanted_mirror": {"b": (2, 8)}}
CASES.update({
 "tangent_arc": {"points": {"x": [0, 0], "e": [20, 0], "f": [30, 10], "m": [27, 3]}, "constraints": [["fix", "x"], ["fix", "e"], ["fix", "f"], ["tangent_arc", "x", "e", "f", "m"], ["distance", "e", "m", 7.653669]]},
 "radius": {"points": {"a": [0, 0], "b": [20, 0], "m": [10, 4]}, "constraints": [["fix", "a"], ["fix", "b"], ["radius", "a", "b", "m", 15], ["vertical", "m", "p0"]], "extra": 0},
 "tangent_arcs": {"points": {"e": [0, 0], "f1": [-10, 10], "m1": [-8, 3], "f2": [10, -10], "m2": [8, -3]}, "constraints": [["fix", "e"], ["fix", "f1"], ["fix", "f2"], ["radius", "e", "f1", "m1", 10], ["radius", "e", "f2", "m2", 10], ["tangent_arcs", "e", "f1", "m1", "f2", "m2"], ["distance", "e", "m1", 5], ["distance", "e", "m2", 5]]},
 "tangent_line_circle": {"points": {"a": [0, 0], "b": [40, 0], "c": [12, 9], "p": [12, 0]}, "circles": [{"c": "c", "r": 5}], "constraints": [["fix", "a"], ["fix", "b"], ["fix", "p"], ["vertical", "c", "p"], ["tangent_line_circle", "a", "b", "c"]]},
 "tangent_circles": {"points": {"c1": [0, 0], "c2": [9, 1], "c3": [-1, 2]}, "circles": [{"c": "c1", "r": 5}, {"c": "c2", "r": 3}, {"c": "c3", "r": 2}], "constraints": [["fix", "c1"], ["horizontal", "c1", "c2"], ["tangent_circles", "c1", "c2", "ext"], ["horizontal", "c1", "c3"], ["tangent_circles", "c1", "c3", "int"]]},
})
CASES["radius"]["points"]["p0"] = [10, 0]; CASES["radius"]["constraints"][-1] = ["vertical", "m", "p0"]; CASES["radius"]["constraints"].insert(0, ["fix", "p0"]); del CASES["radius"]["extra"]
EXPECT.update({"tangent_arc": {"m": (27.0710678, 2.9289322)}, "radius": {"m": (10, 3.8196601)}, "tangent_circles": {"c2": (8, 0), "c3": (-3, 0)}, "tangent_line_circle": {"c": (12, 5)}})
def _circ(a, b, c):
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1])); a2, b2, c2 = a[0] ** 2 + a[1] ** 2, b[0] ** 2 + b[1] ** 2, c[0] ** 2 + c[1] ** 2
    return ((a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d, (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d)
def test_arc_and_circle_constraints_hold_exactly():
    q = solve(CASES["radius"]); assert abs(math.dist(q["a"], _circ(q["a"], q["b"], q["m"])) - 15) < 1e-6
    q = solve(CASES["tangent_arc"]); c = _circ(q["e"], q["f"], q["m"]); assert abs((q["e"][0] - q["x"][0]) * (q["e"][0] - c[0]) + (q["e"][1] - q["x"][1]) * (q["e"][1] - c[1])) < 1e-6      # the radius at e is perpendicular to the line
    q = solve(CASES["tangent_arcs"]); c1 = _circ(q["e"], q["f1"], q["m1"]); c2 = _circ(q["e"], q["f2"], q["m2"]); cross = (c1[0] - q["e"][0]) * (c2[1] - q["e"][1]) - (c1[1] - q["e"][1]) * (c2[0] - q["e"][0]); assert abs(cross) < 1e-5     # the two centres and e are collinear
    assert abs(math.dist(q["e"], c1) - 10) < 1e-6 and abs(math.dist(q["e"], c2) - 10) < 1e-6
    try: solve({"points": {"a": [0, 0], "b": [1, 0], "c": [0, 1]}, "constraints": [["tangent_line_circle", "a", "b", "c"]]}); raise AssertionError
    except ValueError as e: assert "not the centre of a circle" in str(e)

def test_python_solver_reaches_the_exact_constrained_shapes():
    for name, sp in CASES.items():
        q = solve(sp)
        for k, v in EXPECT.get(name, {}).items(): assert math.dist(q[k], v) < 1e-4, (name, k, q[k], v)
def test_javascript_solver_matches_python_on_the_same_sketches():
    if not need(): return
    r = run("(()=>{const C=" + json.dumps(CASES) + ';const o={};for(const k in C){try{o[k]=solve(C[k])}catch(e){o[k]="ERR "+e.message}}console.log("@@ "+JSON.stringify(o));})();')[0]
    for name, sp in CASES.items():
        py = solve(sp); assert isinstance(r[name], dict), (name, r[name])
        for k in sp["points"]: assert math.dist(r[name][k], py[k]) < 1e-3, (name, k, r[name][k], py[k])
def test_conflicting_constraints_are_reported_and_unknown_ones_rejected():
    bad = {"points": {"a": [0, 0], "b": [10, 0], "c": [10, 5]}, "constraints": [["fix", "a"], ["fix", "b"], ["fix", "c"], ["perpendicular", "a", "b", "b", "c"], ["distance", "b", "c", 9]]}
    try: solve(bad); raise AssertionError("accepted conflicting constraints")
    except ValueError as e: assert "not solved" in str(e)
    try: solve({"points": {"a": [0, 0], "b": [1, 1]}, "constraints": [["frobnicate", "a", "b"]]}); raise AssertionError
    except ValueError as e: assert "unknown constraint" in str(e)
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
