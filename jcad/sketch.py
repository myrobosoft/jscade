"""2D geometric constraint solver (least squares). Requires numpy + scipy."""
import numpy as np
from scipy.optimize import least_squares

def _circum(A, B, C):
    d = 2 * (A[0] * (B[1] - C[1]) + B[0] * (C[1] - A[1]) + C[0] * (A[1] - B[1])) + 1e-12
    a2, b2, c2 = A @ A, B @ B, C @ C
    return np.array([(a2 * (B[1] - C[1]) + b2 * (C[1] - A[1]) + c2 * (A[1] - B[1])) / d, (a2 * (C[0] - B[0]) + b2 * (A[0] - C[0]) + c2 * (B[0] - A[0])) / d])

def _crad(p, cid):
    for c in p.get("circles") or []:
        if c["c"] == cid: return float(c["r"])
    raise ValueError(f"constraint refers to '{cid}', which is not the centre of a circle")

def solve(p):
    ids = list(p["points"]); ix = {k: 2 * i for i, k in enumerate(ids)}
    x0 = np.array([c for k in ids for c in p["points"][k]], float)
    def F(x):
        P = lambda k: x[ix[k]:ix[k] + 2]; r = []
        for c, *a in p["constraints"]:
            if c == "fix": r += list(P(a[0]) - x0[ix[a[0]]:ix[a[0]] + 2])
            elif c == "horizontal": r.append(P(a[0])[1] - P(a[1])[1])
            elif c == "vertical": r.append(P(a[0])[0] - P(a[1])[0])
            elif c == "coincident": r += list(P(a[0]) - P(a[1]))
            elif c == "distance": r.append(np.linalg.norm(P(a[0]) - P(a[1])) - a[2])
            elif c == "perp": r.append(np.dot(P(a[1]) - P(a[0]), P(a[3]) - P(a[2])) / 100)
            elif c == "parallel": u, v = P(a[1]) - P(a[0]), P(a[3]) - P(a[2]); r.append(10 * (u[0] * v[1] - u[1] * v[0]) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9))      # sin(angle) x 10
            elif c == "perpendicular": u, v = P(a[1]) - P(a[0]), P(a[3]) - P(a[2]); r.append(10 * np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9))                # cos(angle) x 10
            elif c == "equal": r.append(np.linalg.norm(P(a[1]) - P(a[0])) - np.linalg.norm(P(a[3]) - P(a[2])))
            elif c == "midpoint": r += list(P(a[0]) - (P(a[1]) + P(a[2])) / 2)
            elif c == "online": u, v = P(a[0]) - P(a[1]), P(a[2]) - P(a[1]); r.append((u[0] * v[1] - u[1] * v[0]) / (np.linalg.norm(v) + 1e-9))
            elif c == "radius": r.append(np.linalg.norm(P(a[0]) - _circum(P(a[0]), P(a[1]), P(a[2]))) - a[3])          # radius of the arc through three points
            elif c == "tangent_arc":        # line x->e tangent to the arc through e, f, m at e: the radius e-C is perpendicular to the line
                u = P(a[1]) - P(a[0]); C = _circum(P(a[1]), P(a[2]), P(a[3])); r.append(np.dot(u, P(a[1]) - C) / (np.linalg.norm(u) + 1e-9))
            elif c == "tangent_arcs":       # two arcs sharing the end point e touch there: both centres lie on one line through e
                C1 = _circum(P(a[0]), P(a[1]), P(a[2])) - P(a[0]); C2 = _circum(P(a[0]), P(a[3]), P(a[4])) - P(a[0]); r.append(10 * (C1[0] * C2[1] - C1[1] * C2[0]) / (np.linalg.norm(C1) * np.linalg.norm(C2) + 1e-9))
            elif c == "tangent_line_circle": u, v = P(a[2]) - P(a[0]), P(a[1]) - P(a[0]); r.append(abs(u[0] * v[1] - u[1] * v[0]) / (np.linalg.norm(v) + 1e-9) - _crad(p, a[2]))
            elif c == "tangent_circles":
                d = np.linalg.norm(P(a[0]) - P(a[1])); r1, r2 = _crad(p, a[0]), _crad(p, a[1]); r.append(d - (r1 + r2 if a[2] == "ext" else abs(r1 - r2)))
            elif c == "symmetric":          # a and b mirror images about the line through c and d
                u = P(a[3]) - P(a[2]); n = np.linalg.norm(u) + 1e-9; w = P(a[1]) - P(a[0]); m = (P(a[0]) + P(a[1])) / 2 - P(a[2]); r += [np.dot(w, u) / n, (m[0] * u[1] - m[1] * u[0]) / n]
            else: raise ValueError(f"unknown constraint '{c}'")
        return np.array(r)
    s = least_squares(F, x0, xtol=1e-12, ftol=1e-12)
    if np.linalg.norm(F(s.x)) > 1e-3: raise ValueError("sketch not solved (over-constrained or conflicting)")
    return {k: tuple(s.x[ix[k]:ix[k] + 2]) for k in ids}
