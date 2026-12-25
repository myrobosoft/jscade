"""Parametric 2D booleans of a sketch (jcad/0.2): `booleans: [{"op": "union"|"diff"|"intersect", "rect": [a, b] | "circle": {"c": id, "r": r} | "poly": [ids], "arcs": {"i": midId}}]`.
The base geometry (outline, islands, holes, circles, slots, rounded corners) is turned into loops of segments (lines and circular arcs); every operation clips the whole material region with its shape
(every edge is split at all intersections, each piece is kept or dropped by its midpoint, the kept pieces are chained into loops), so the result keeps true arcs and re-evaluates whenever a point moves.
Same algorithm and tessellation as the editor page. Segments: ("l", A, B) and ("a", A, B, C, R, s) with s = +1 counter-clockwise, -1 clockwise."""
import math
from .geom import corner_segments

TAU = 2 * math.pi

def _sub(a, b): return (a[0] - b[0], a[1] - b[1])
def _dot(a, b): return a[0] * b[0] + a[1] * b[1]
def _cross(a, b): return a[0] * b[1] - a[1] * b[0]

def arc_sweep(s):
    _, A, B, C, R, sg = s; a0 = math.atan2(A[1] - C[1], A[0] - C[0]); a1 = math.atan2(B[1] - C[1], B[0] - C[0]); d = a1 - a0
    if sg > 0:
        d = ((d % TAU) + TAU) % TAU
        if d < 1e-12: d = TAU
    else:
        d = -((((-d) % TAU) + TAU) % TAU)
        if -d < 1e-12: d = -TAU
    return a0, d

def at(e, t):
    if e[0] == "l": return (e[1][0] + (e[2][0] - e[1][0]) * t, e[1][1] + (e[2][1] - e[1][1]) * t)
    a0, sw = arc_sweep(e); a = a0 + sw * t; return (e[3][0] + e[4] * math.cos(a), e[3][1] + e[4] * math.sin(a))

def dir_at(e, t):
    if e[0] == "l": return (e[2][0] - e[1][0], e[2][1] - e[1][1])
    a0, sw = arc_sweep(e); a = a0 + sw * t; sg = 1 if sw > 0 else -1; return (-math.sin(a) * sg, math.cos(a) * sg)

def param(e, P):
    a0, sw = arc_sweep(e); a = math.atan2(P[1] - e[3][1], P[0] - e[3][0]); d = a - a0
    if sw > 0:
        d = ((d % TAU) + TAU) % TAU
        if d > TAU - 1e-9: d -= TAU
    else:
        d = -((((-d) % TAU) + TAU) % TAU)
        if d < -TAU + 1e-9: d += TAU
    return d / sw

def rev(s): return ("l", s[2], s[1]) if s[0] == "l" else ("a", s[2], s[1], s[3], s[4], -s[5])

def loop_area(loop):
    a = 0.0
    for s in loop:
        if s[0] == "l": a += (s[1][0] * s[2][1] - s[2][0] * s[1][1]) / 2
        else: _, sw = arc_sweep(s); a += (s[4] * s[4] * sw + s[3][0] * (s[2][1] - s[1][1]) - s[3][1] * (s[2][0] - s[1][0])) / 2
    return a

def loop_poly(loop, n=128):
    out = []
    for s in loop:
        out.append(s[1])
        if s[0] == "a":
            k = max(6, math.ceil(abs(arc_sweep(s)[1]) / TAU * n))
            out += [at(s, i / k) for i in range(1, k)]
    return out

def _inter_ll(E1, E2):
    a, b = E1["s"], E2["s"]; d1 = _sub(a[2], a[1]); d2 = _sub(b[2], b[1]); den = _cross(d1, d2); w = _sub(b[1], a[1]); E = 1e-9; cl = lambda t: min(1.0, max(0.0, t))
    if abs(den) > 1e-12:
        t = _cross(w, d2) / den; u = _cross(w, d1) / den
        if -E <= t <= 1 + E and -E <= u <= 1 + E: E1["ts"].append(cl(t)); E2["ts"].append(cl(u))
        return
    if abs(_cross(w, d1)) > 1e-7 * math.hypot(*d1): return
    L1, L2 = _dot(d1, d1), _dot(d2, d2)
    for p in (b[1], b[2]):
        t = _dot(_sub(p, a[1]), d1) / L1
        if -E <= t <= 1 + E: E1["ts"].append(cl(t))
    for p in (a[1], a[2]):
        u = _dot(_sub(p, b[1]), d2) / L2
        if -E <= u <= 1 + E: E2["ts"].append(cl(u))

def _inter_la(El, Ea):
    l, c = El["s"], Ea["s"]; dx, dy = l[2][0] - l[1][0], l[2][1] - l[1][1]; fx, fy = l[1][0] - c[3][0], l[1][1] - c[3][1]
    A = dx * dx + dy * dy; B = 2 * (fx * dx + fy * dy); Cc = fx * fx + fy * fy - c[4] * c[4]; D = B * B - 4 * A * Cc; cl = lambda t: min(1.0, max(0.0, t))
    if D < -1e-9 * max(1, A): return
    sq = math.sqrt(max(0.0, D)); roots = [-B / (2 * A)] if D < 1e-12 else [(-B - sq) / (2 * A), (-B + sq) / (2 * A)]
    for t in roots:
        if t < -1e-9 or t > 1 + 1e-9: continue
        P = (l[1][0] + dx * t, l[1][1] + dy * t); u = param(c, P)
        if u < -1e-9 or u > 1 + 1e-9: continue
        El["ts"].append(cl(t)); Ea["ts"].append(cl(u))

def _inter_aa(E1, E2):
    a, b = E1["s"], E2["s"]; dx, dy = b[3][0] - a[3][0], b[3][1] - a[3][1]; d = math.hypot(dx, dy); cl = lambda t: min(1.0, max(0.0, t))
    if d < 1e-9:
        if abs(a[4] - b[4]) > 1e-9: return
        for E, o in ((E1, b), (E2, a)):
            for P in (o[1], o[2]):
                u = param(E["s"], P)
                if -1e-9 <= u <= 1 + 1e-9: E["ts"].append(cl(u))
        return
    if d > a[4] + b[4] + 1e-9 or d < abs(a[4] - b[4]) - 1e-9: return
    al = (a[4] ** 2 - b[4] ** 2 + d * d) / (2 * d); hh = math.sqrt(max(0.0, a[4] ** 2 - al * al)); mx, my = a[3][0] + al * dx / d, a[3][1] + al * dy / d
    pts = [(mx, my)] if hh < 1e-9 else [(mx + hh * dy / d, my - hh * dx / d), (mx - hh * dy / d, my + hh * dx / d)]
    for P in pts:
        u, v = param(a, P), param(b, P)
        if u < -1e-9 or u > 1 + 1e-9 or v < -1e-9 or v > 1 + 1e-9: continue
        E1["ts"].append(cl(u)); E2["ts"].append(cl(v))

def _in_poly(pl, p):
    c = False; j = len(pl) - 1
    for i in range(len(pl)):
        if (pl[i][1] > p[1]) != (pl[j][1] > p[1]) and p[0] < (pl[j][0] - pl[i][0]) * (p[1] - pl[i][1]) / (pl[j][1] - pl[i][1]) + pl[i][0]: c = not c
        j = i
    return c

def _near(P, loops):
    best = None
    for lp in loops:
        for s in lp:
            if s[0] == "l":
                dx, dy = s[2][0] - s[1][0], s[2][1] - s[1][1]; L = dx * dx + dy * dy; t = max(0.0, min(1.0, ((P[0] - s[1][0]) * dx + (P[1] - s[1][1]) * dy) / L)); d = math.hypot(P[0] - s[1][0] - t * dx, P[1] - s[1][1] - t * dy); dr = (dx, dy)
            else:
                u = param(s, P)
                if -1e-9 <= u <= 1 + 1e-9: d = abs(math.hypot(P[0] - s[3][0], P[1] - s[3][1]) - s[4]); dr = dir_at(s, min(1.0, max(0.0, u)))
                else:
                    dA, dB = math.hypot(P[0] - s[1][0], P[1] - s[1][1]), math.hypot(P[0] - s[2][0], P[1] - s[2][1]); d = min(dA, dB); dr = dir_at(s, 0 if dA < dB else 1)
            if d < 1e-6 and (best is None or d < best[0]): best = (d, dr)
    return best

def clip(subj, cut, op):
    key = lambda p: (round(p[0] * 1e6), round(p[1] * 1e6)); E = []
    for lp, tag in [(l, 0) for l in subj] + [(cut, 1)]:
        for s in lp: E.append({"s": s, "tag": tag, "ts": [0.0, 1.0]})
    for i in range(len(E)):
        for j in range(i + 1, len(E)):
            if E[i]["tag"] == E[j]["tag"]: continue
            a, b = E[i], E[j]
            if a["s"][0] == "l" and b["s"][0] == "l": _inter_ll(a, b)
            elif a["s"][0] == "l": _inter_la(a, b)
            elif b["s"][0] == "l": _inter_la(b, a)
            else: _inter_aa(a, b)
    pieces = []
    for e in E:
        ts = sorted(set(round(t * 1e9) / 1e9 for t in e["ts"]))
        for k in range(len(ts) - 1):
            A, B = at(e["s"], ts[k]), at(e["s"], ts[k + 1])
            if math.hypot(B[0] - A[0], B[1] - A[1]) < 1e-7 and not (e["s"][0] == "a" and ts[k + 1] - ts[k] > 0.5): continue
            seg = ("l", A, B) if e["s"][0] == "l" else ("a", A, B, e["s"][3], e["s"][4], e["s"][5]); pieces.append((seg, e["tag"]))
    subjP = [loop_poly(l) for l in subj]; cutP = loop_poly(cut); kept = []
    in_subj = lambda P: sum(1 for pl in subjP if _in_poly(pl, P)) % 2 == 1
    for seg, tag in pieces:
        m = at(seg, 0.5)
        if tag == 0:
            nb = _near(m, [cut])
            if nb: rel, same = 0, _dot(nb[1], dir_at(seg, 0.5)) > 0
            else: rel, same = (1 if _in_poly(cutP, m) else -1), None
            if op == "union": keep = rel == -1 or (rel == 0 and same)
            elif op == "diff": keep = rel == -1 or (rel == 0 and not same)
            else: keep = rel == 1 or (rel == 0 and same)
            if keep: kept.append(seg)
        else:
            if _near(m, subj): continue
            ins = in_subj(m)
            if op == "union":
                if not ins: kept.append(seg)
            elif op == "diff":
                if ins: kept.append(rev(seg))
            elif ins: kept.append(seg)
    out = {}
    for s in kept: out.setdefault(key(s[1]), []).append([s, False])
    loops = []
    for k0, lst in list(out.items()):
        for first in lst:
            if first[1]: continue
            first[1] = True; loop = [first[0]]; cur = first[0]; guard = 0
            while guard < 100000:
                guard += 1; ek = key(cur[2])
                if ek == key(first[0][1]): break
                cands = [c for c in out.get(ek, []) if not c[1]]
                if not cands: raise ValueError("could not rebuild the outline")
                din = dir_at(cur, 1); best = None; bt = 1e9
                for c in cands:
                    dc = dir_at(c[0], 0); turn = math.atan2(din[0] * dc[1] - din[1] * dc[0], din[0] * dc[0] + din[1] * dc[1])
                    if turn < bt: bt = turn; best = c
                best[1] = True; cur = best[0]; loop.append(cur)
            if guard >= 100000: raise ValueError("could not rebuild the outline")
            loops.append(loop)
    res = [simplify(l) for l in loops]
    return [l for l in res if l and len(l) >= 2]

def simplify(loop):
    o = [s for s in loop if math.hypot(s[2][0] - s[1][0], s[2][1] - s[1][1]) > 1e-7 or (s[0] == "a" and abs(arc_sweep(s)[1]) > 0.5)]; ch = True
    def join(i, m):
        if i == len(o) - 1: o.pop(); o[0] = m
        else: o[i:i + 2] = [m]
    while ch and len(o) > 2:
        ch = False
        for i in range(len(o)):
            a, b = o[i], o[(i + 1) % len(o)]
            if a is b: continue
            if a[0] == "l" and b[0] == "l":
                da, db = _sub(a[2], a[1]), _sub(b[2], b[1])
                if abs(_cross(da, db)) <= 1e-9 * math.hypot(*da) * math.hypot(*db) + 1e-12 and _dot(da, db) > 0: join(i, ("l", a[1], b[2])); ch = True; break
            if a[0] == "a" and b[0] == "a" and a[5] == b[5] and math.hypot(a[3][0] - b[3][0], a[3][1] - b[3][1]) < 1e-6 and abs(a[4] - b[4]) < 1e-6: join(i, ("a", a[1], b[2], a[3], a[4], a[5])); ch = True; break
    return o if len(o) >= 2 else None

# ---------------- building loops from a sketch ----------------
def _arc3(A, M, B):
    d = 2 * (A[0] * (M[1] - B[1]) + M[0] * (B[1] - A[1]) + B[0] * (A[1] - M[1]))
    if abs(d) < 1e-12: raise ValueError("arc points are collinear")
    a2, m2, b2 = A[0] ** 2 + A[1] ** 2, M[0] ** 2 + M[1] ** 2, B[0] ** 2 + B[1] ** 2
    C = ((a2 * (M[1] - B[1]) + m2 * (B[1] - A[1]) + b2 * (A[1] - M[1])) / d, (a2 * (B[0] - M[0]) + m2 * (A[0] - B[0]) + b2 * (M[0] - A[0])) / d)
    cr = (M[0] - A[0]) * (B[1] - A[1]) - (M[1] - A[1]) * (B[0] - A[0])              # a left turn A -> M -> B means counter-clockwise travel
    return C, math.hypot(A[0] - C[0], A[1] - C[1]), (1 if cr > 0 else -1)

def segs_from(triples):
    out = []
    for A, B, M in triples:
        A, B = tuple(A), tuple(B)
        if M: C, R, s = _arc3(A, tuple(M), B); out.append(("a", A, B, C, R, s))
        else: out.append(("l", A, B))
    return out

def circle_loop(c, r): A, B = (c[0] + r, c[1]), (c[0] - r, c[1]); return [("a", A, B, tuple(c), r, 1), ("a", B, A, tuple(c), r, 1)]

def slot_loop(a, b, r):
    dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy); nx, ny = -dy / L * r, dx / L * r
    P1, P2, P3, P4 = (a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)
    ccw = [("l", P1, P2), ("a", P2, P3, tuple(b), r, 1), ("l", P3, P4), ("a", P4, P1, tuple(a), r, 1)]; return [rev(s) for s in reversed(ccw)]

def shape_loop(b, q):
    if "rect" in b:
        A, B = q[b["rect"][0]], q[b["rect"][1]]; x0, x1, y0, y1 = min(A[0], B[0]), max(A[0], B[0]), min(A[1], B[1]), max(A[1], B[1])
        if x1 - x0 < 1e-6 or y1 - y0 < 1e-6: raise ValueError("a boolean rectangle is degenerate")
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; return [("l", pts[i], pts[(i + 1) % 4]) for i in range(4)]
    if "circle" in b:
        r = float(b["circle"]["r"])
        if r < 1e-3: raise ValueError("a boolean circle is too small")
        return circle_loop(q[b["circle"]["c"]], r)
    if "poly" in b:
        ids = b["poly"]; pts = [tuple(q[i]) for i in ids]; arcs = b.get("arcs") or {}; n = len(pts); tr = []
        for i in range(n): tr.append((pts[i], pts[(i + 1) % n], q[arcs[str(i)]] if str(i) in arcs else None))
        loop = segs_from(tr); return loop if loop_area(loop) > 0 else [rev(s) for s in reversed(loop)]
    raise ValueError("a boolean needs a rect, circle or poly shape")

def base_loops(spec, q):
    """(outers CCW, holes CW) of the sketch before any boolean, as segment loops (rounded corners become real arcs)."""
    def lp(lines): return segs_from(corner_segments(lines, q, spec.get("fillets"), spec.get("chamfers")))
    def ccw(l): return l if loop_area(l) > 0 else [rev(s) for s in reversed(l)]
    def cw(l): return l if loop_area(l) < 0 else [rev(s) for s in reversed(l)]
    outers = [ccw(lp(spec["lines"]))] + [ccw(lp(l)) for l in spec.get("islands") or []]
    holes = [cw(lp(h)) for h in spec.get("holes") or []]
    holes += [cw(circle_loop(q[c["c"]], float(c["r"]))) for c in spec.get("circles") or []]
    holes += [slot_loop(q[s["a"]], q[s["b"]], float(s["r"])) for s in spec.get("slots") or []]
    return outers, holes

def evaluate(spec, q):
    """(outer polygons CCW, hole polygons CW) after applying every boolean in order to the whole material region."""
    outers, holes = base_loops(spec, q); loops = outers + holes
    for b in spec["booleans"]:
        if b.get("off"): continue                                     # a disabled boolean is skipped
        loops = clip(loops, shape_loop(b, q), b["op"])
        if not loops: raise ValueError("nothing would remain of the outline")
    polys_o, polys_h = [], []
    for l in loops:
        a = loop_area(l); p = loop_poly(l)
        if a > 1e-9: polys_o.append(p)
        elif a < -1e-9: polys_h.append(p)
    if not polys_o: raise ValueError("nothing would remain of the outline")
    polys_o.sort(key=lambda p: -abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2))
    return polys_o, polys_h
