"""CAM v0: generic Fanuc-style G-code (mm) for turning (rough + finish) and 2D milling (contour, pocket) of simple outlines (concave, arcs, holes).\nArcs/circles are output as short G01 segments (chord tolerance 0.01 mm).
Not a certified post-processor. Check tool, feeds, speeds and simulate the program before cutting anything."""
import math
from .sketch import solve
from .geom import arc_info, arc_pts

def _f(x, nd=3):
    s = f"{x:.{nd}f}".rstrip("0").rstrip("."); return "0" if s in ("-0", "") else s

# ---------------- turning ----------------
def _stop_z(pf, L, a):
    """z where the (profile + allowance) surface rises to radius L, walking from the free end toward the chuck."""
    if pf[-1][1] + a >= L: return None
    for i in range(len(pf) - 1, 0, -1):
        p0, p1 = pf[i - 1], pf[i]
        if p0[1] + a >= L > p1[1] + a:
            return p1[0] + (L - a - p1[1]) / (p0[1] - p1[1]) * (p0[0] - p1[0])
    return pf[0][0]

def lathe_gcode(profile, name="part", ap=1.0, allowance=0.3, margin=1.0, rpm=1200, feed_rough=0.25, feed_finish=0.1):
    pf = [tuple(map(float, p)) for p in profile]
    if len(pf) < 2: raise ValueError("profile needs at least 2 points")
    if min(ap, feed_rough, feed_finish, rpm) <= 0 or allowance < 0 or margin < 0: raise ValueError("ap, feeds, rpm must be > 0")
    if any(b[0] < a[0] for a, b in zip(pf, pf[1:])): raise ValueError("profile z must be non-decreasing")
    z1 = pf[-1][0]; Z = lambda z: z - z1
    rmax = max(r for _, r in pf); rmin = min(r for _, r in pf); stock = rmax + margin
    g = [f"( JCAD CAM v0 - turning - {name} - verify before cutting )", "G21 G18 G90 G95", "T0101", f"G97 S{_f(rpm)} M03"]
    L = stock - ap; levels = []
    while L > rmin + allowance: levels.append(L); L -= ap
    levels.append(rmin + allowance)
    for L in levels:
        zs = _stop_z(pf, L, allowance)
        if zs is None: continue
        g += [f"G00 X{_f(2 * L)} Z2", f"G01 Z{_f(Z(zs))} F{_f(feed_rough)}", f"G00 X{_f(2 * stock + 2)}", "G00 Z2"]
    r_end = pf[-1][1]
    g += [f"G00 X{_f(2 * r_end + 2)} Z0", f"G01 X{_f(2 * r_end)} Z0 F{_f(feed_finish)}"]
    g += [f"G01 X{_f(2 * r)} Z{_f(Z(z))}" for z, r in reversed(pf[:-1])]
    g += [f"G00 X{_f(2 * stock + 2)}", "G00 Z50", "M05", "M30"]
    return "\n".join(g) + "\n"

# ---------------- milling (any simple outline: concave, arcs, holes) ----------------
JOIN_TOL = 2e-3   # gaps up to this size between offset pieces (sliver artefacts) are bridged
TOL = 0.01   # chord tolerance (mm) for arcs, circles and rounded offset corners

def _area(p): return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2
def _clean(p, tol=1e-9):
    p = [q for i, q in enumerate(p) if math.dist(q, p[i - 1]) > tol]
    def keep(i):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]; u = (b[0] - a[0], b[1] - a[1]); v = (c[0] - b[0], c[1] - b[1])
        return abs(u[0] * v[1] - u[1] * v[0]) > 1e-7 * math.hypot(*u) * math.hypot(*v)   # drop (nearly) collinear points
    out = [q for i, q in enumerate(p) if keep(i)]
    return out if len(out) >= 3 else p
def _step(r): return 2 * math.acos(max(-1.0, 1 - TOL / r))
def _levels(depth, ap):
    n = max(1, math.ceil(depth / ap - 1e-9)); return [-min(depth, ap * (i + 1)) for i in range(n)]
def _check(depth, tool_d, ap, feed, plunge, rpm, safe):
    if min(depth, tool_d, ap, feed, plunge, rpm) <= 0 or safe <= 0: raise ValueError("depth, tool, ap, feeds, rpm, safe must be > 0")
def _head(kind, name, rpm, safe): return [f"( JCAD CAM v0 - {kind} - {name} - verify before cutting )", "G21 G17 G90 G94", "T01 M06", f"S{_f(rpm)} M03", f"G00 Z{_f(safe)}"]

def _loops(poly):
    """Accept one polygon or a list of loops. First loop = outer (made CCW), others = holes (made CW)."""
    ls = [poly] if poly and isinstance(poly[0][0], (int, float)) else poly
    out = []
    for i, l in enumerate(ls):
        l = _clean([tuple(map(float, q)) for q in l])
        if len(l) < 3 or abs(_area(l)) < 1e-9: raise ValueError("degenerate outline")
        out.append(l if (_area(l) > 0) == (i == 0) else l[::-1])
    return out

def _seg_inter(p1, p2, p3, p4):
    d1 = (p2[0] - p1[0], p2[1] - p1[1]); d2 = (p4[0] - p3[0], p4[1] - p3[1]); den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-12: return None
    w = (p3[0] - p1[0], p3[1] - p1[1]); t = (w[0] * d2[1] - w[1] * d2[0]) / den; u = (w[0] * d1[1] - w[1] * d1[0]) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9: return t, u, (p1[0] + d1[0] * t, p1[1] + d1[1] * t)

def _dseg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
def _dist(p, loops): return min(_dseg(p, l[i], l[(i + 1) % len(l)]) for l in loops for i in range(len(l)))
def _far(p, E, thr):   # True if p is at least thr away from every edge (bbox pre-filter keeps this fast)
    for a, b, x0, x1, y0, y1 in E:
        if p[0] < x0 - thr or p[0] > x1 + thr or p[1] < y0 - thr or p[1] > y1 + thr: continue
        if _dseg(p, a, b) < thr: return False
    return True
def _inside(loops, p):
    c = False
    for l in loops:
        for i in range(len(l)):
            (x1, y1), (x2, y2) = l[i], l[(i + 1) % len(l)]
            if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1): c = not c
    return c

def _raw(loops, r, side):
    """Raw offset curve: every edge shifted by r (side +1 = left/into material, -1 = right), round joins where the gap opens."""
    segs = []
    for lp in loops:
        es = []
        for i in range(len(lp)):
            a, b = lp[i], lp[(i + 1) % len(lp)]; dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy)
            if L > 1e-12: es.append((a, b, (-dy / L * side, dx / L * side)))
        for i, (a, b, n1) in enumerate(es):
            a2, b2, n2 = es[(i + 1) % len(es)]
            s0 = (a[0] + n1[0] * r, a[1] + n1[1] * r); e0 = (b[0] + n1[0] * r, b[1] + n1[1] * r); segs.append((s0, e0, False))
            if ((b[0] - a[0]) * (b2[1] - a2[1]) - (b[1] - a[1]) * (b2[0] - a2[0])) * side < -1e-12:
                t0 = math.atan2(n1[1], n1[0]); dth = (math.atan2(n2[1], n2[0]) - t0 + math.pi) % (2 * math.pi) - math.pi
                k = max(1, math.ceil(abs(dth) / _step(r)))
                pts = [e0] + [(b[0] + r * math.cos(t0 + dth * j / k), b[1] + r * math.sin(t0 + dth * j / k)) for j in range(1, k)] + [(a2[0] + n2[0] * r, a2[1] + n2[1] * r)]
                segs += [(p, q, True) for p, q in zip(pts, pts[1:])]
    return segs

def offset_loops(loops, r, side):
    """Offset a region (outer CCW + holes CW) by r. Raw curve -> split at self-intersections -> keep only parts >= r from the outline."""
    segs = _raw(loops, r, side); m = len(segs); splits = [[] for _ in segs]
    bb = [(min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1])) for p, q, _ in segs]
    for i in range(m):
        for j in range(i + 1, m):
            if bb[i][1] < bb[j][0] or bb[j][1] < bb[i][0] or bb[i][3] < bb[j][2] or bb[j][3] < bb[i][2]: continue
            x = _seg_inter(segs[i][0], segs[i][1], segs[j][0], segs[j][1])
            if x:
                t, u, pt = x
                if 1e-9 < t < 1 - 1e-9: splits[i].append((t, pt))
                if 1e-9 < u < 1 - 1e-9: splits[j].append((u, pt))
    E = [(l[i], l[(i + 1) % len(l)], min(l[i][0], l[(i + 1) % len(l)][0]), max(l[i][0], l[(i + 1) % len(l)][0]), min(l[i][1], l[(i + 1) % len(l)][1]), max(l[i][1], l[(i + 1) % len(l)][1])) for l in loops for i in range(len(l))]
    pieces = []
    for i, (p, q, join) in enumerate(segs):
        eps = (1.05 * TOL if join else 0) + 1e-6   # true offset lines are exactly r from their edge; join chords may dip by the chord tolerance
        pts = [p] + [pt for _, pt in sorted(splits[i])] + [q]
        for a, b in zip(pts, pts[1:]):
            if math.dist(a, b) > 1e-9 and _far(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), E, r - eps): pieces.append((a, b))
    used = [False] * len(pieces); out = []
    for s in range(len(pieces)):
        if used[s]: continue
        used[s] = True; chain = [pieces[s][0], pieces[s][1]]
        while math.dist(chain[-1], chain[0]) > JOIN_TOL:
            d, k = min(((math.dist(pieces[k][0], chain[-1]), k) for k in range(len(pieces)) if not used[k]), default=(1.0, None))
            if k is None or d > JOIN_TOL: raise ValueError("offset failed: toolpath loop did not close (outline too small for this tool?)")
            used[k] = True; chain.append(pieces[k][1])
        chain.pop()
        if abs(_area(chain)) > 1e-6: out.append(chain)
    return out

def _circ3(a, b, c):
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-12: return None
    a2, b2, c2 = a[0] ** 2 + a[1] ** 2, b[0] ** 2 + b[1] ** 2, c[0] ** 2 + c[1] ** 2
    ux = (a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d; uy = (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d
    return ux, uy, math.hypot(a[0] - ux, a[1] - uy)

def _fit(loop, tol=0.003, rmax=2000.0):
    """Closed polyline -> segments [('L', end) | ('A', end, centre, ccw)] (runs of >= 3 chords on one circle become arcs for G02/G03)."""
    pts = loop + [loop[0]]; n = len(pts); out = []; i = 0
    turn = lambda a, b, c: (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
    while i < n - 1:
        best = None
        for j in range(i + 3, min(n, i + 250)):
            c = _circ3(pts[i], pts[(i + j) // 2], pts[j])
            if not c or c[2] > rmax or any(abs(math.hypot(p[0] - c[0], p[1] - c[1]) - c[2]) > tol for p in pts[i:j + 1]): break
            sg = [turn(pts[k], pts[k + 1], pts[k + 2]) > 0 for k in range(i, j - 1)]
            ang = [math.atan2(pts[k + 1][1] - c[1], pts[k + 1][0] - c[0]) - math.atan2(pts[k][1] - c[1], pts[k][0] - c[0]) for k in range(i, j)]
            ang = [(a + math.pi) % (2 * math.pi) - math.pi for a in ang]
            if len(set(sg)) != 1 or abs(sum(ang)) > 1.8 * math.pi or any((a > 0) != sg[0] or abs(a) > 0.6 for a in ang): break   # chords of a tessellated arc subtend small angles (rectangle corners are concyclic but are NOT an arc)
            best = (j, c, sg[0])
        if best: out.append(("A", pts[best[0]], best[1][:2], best[2])); i = best[0]
        else: out.append(("L", pts[i + 1])); i += 1
    return out

def _lead(loop, loops, r, inside, length):
    """Lead-in point: perpendicular to the first edge, `length` away from the cutting line, on the safe side (outside material for
    profile cuts, inside the cleared pocket for wall finishing). None if no safe point exists."""
    if length <= 0: return None
    p0, p1 = loop[0], loop[1]; dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy)
    for s in (1, -1):
        q = (p0[0] - s * dy / L * length, p0[1] + s * dx / L * length); mid = ((p0[0] + q[0]) / 2, (p0[1] + q[1]) / 2)
        if all(_inside(loops, x) == inside and _dist(x, loops) >= r - 1e-6 for x in (q, mid)): return q
    return None

def _polyline(g, loop, feed, arcs=False):
    if not arcs: return g + [f"G01 X{_f(x)} Y{_f(y)} F{_f(feed)}" for x, y in loop[1:] + loop[:1]]
    cur = loop[0]
    for seg in _fit(loop):
        if seg[0] == "L": g.append(f"G01 X{_f(seg[1][0], 4)} Y{_f(seg[1][1], 4)} F{_f(feed)}")
        else: g.append(f"G0{3 if seg[3] else 2} X{_f(seg[1][0], 4)} Y{_f(seg[1][1], 4)} I{_f(seg[2][0] - cur[0], 4)} J{_f(seg[2][1] - cur[1], 4)} F{_f(feed)}")
        cur = seg[1]
    return g

def _lead_arc(loop, loops, r, inside, R):
    """Tangent lead-in/out: quarter-circle arcs of radius R that meet the cutting path at loop[0] smoothly (no dwell mark).
    Returns (start, d, n, ccw, end) or None when the arcs would leave the safe side or come closer than the tool radius."""
    if R <= 0: return None
    p0, p1 = loop[0], loop[1]; dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy); d = (dx / L, dy / L)
    for sg in (1, -1):
        n = (-sg * d[1], sg * d[0]); c = (p0[0] + n[0] * R, p0[1] + n[1] * R)
        s0 = (c[0] - d[0] * R, c[1] - d[1] * R); e = (c[0] + d[0] * R, c[1] + d[1] * R); ccw = (n[0] * d[1] - n[1] * d[0]) < 0
        a = lambda v: math.atan2(v[1], v[0]); sw = lambda a0, a1: (a1 - a0) % (2 * math.pi) if ccw else -((a0 - a1) % (2 * math.pi))
        s_in = sw(a((-d[0], -d[1])), a((-n[0], -n[1]))); s_out = sw(a((-n[0], -n[1])), a(d))
        pts = [(c[0] + R * math.cos(a((-d[0], -d[1])) + s_in * t / 8), c[1] + R * math.sin(a((-d[0], -d[1])) + s_in * t / 8)) for t in range(9)]
        pts += [(c[0] + R * math.cos(a((-n[0], -n[1])) + s_out * t / 8), c[1] + R * math.sin(a((-n[0], -n[1])) + s_out * t / 8)) for t in range(9)]
        if all(_inside(loops, x) == inside and _dist(x, loops) >= r - 1e-6 for x in pts): return s0, d, n, ccw, e
    return None

def _cut_loop(g, l, orig, r, inside, lead, lead_type, feed, plunge, z, safe, arcs):
    """One closed toolpath loop at depth z with the chosen lead-in/out (tangent arc, straight line, or none)."""
    la = _lead_arc(l, orig, r, inside, lead) if lead_type == "arc" else None
    if la:
        s0, d, n, ccw, e = la; G = "G03" if ccw else "G02"
        g += [f"G00 X{_f(s0[0], 4)} Y{_f(s0[1], 4)}", f"G01 Z{_f(z)} F{_f(plunge)}",
              f"{G} X{_f(l[0][0], 4)} Y{_f(l[0][1], 4)} I{_f(lead * d[0], 4)} J{_f(lead * d[1], 4)} F{_f(feed)}"]
        g = _polyline(g, l, feed, arcs)
        g += [f"{G} X{_f(e[0], 4)} Y{_f(e[1], 4)} I{_f(lead * n[0], 4)} J{_f(lead * n[1], 4)} F{_f(feed)}", f"G00 Z{_f(safe)}"]
        return g
    q = _lead(l, orig, r, inside, lead) or l[0]
    g += [f"G00 X{_f(q[0])} Y{_f(q[1])}", f"G01 Z{_f(z)} F{_f(plunge)}"]
    if q != l[0]: g.append(f"G01 X{_f(l[0][0], 4)} Y{_f(l[0][1], 4)} F{_f(feed)}")
    g = _polyline(g, l, feed, arcs)
    if q != l[0]: g.append(f"G01 X{_f(q[0], 4)} Y{_f(q[1], 4)} F{_f(feed)}")
    g.append(f"G00 Z{_f(safe)}")
    return g

def contour_gcode(poly, depth, name="part", tool_d=6.0, ap=2.0, feed=300.0, plunge=100.0, rpm=8000, safe=5.0, side="outside", lead=2.0, arcs=True, lead_type="arc"):
    """side 'outside': tool outside the part and inside holes (profile cut). 'inside': tool inside the outline, toward the material."""
    _check(depth, tool_d, ap, feed, plunge, rpm, safe)
    orig = _loops(poly); paths = offset_loops(orig, tool_d / 2, -1 if side == "outside" else 1)
    if not paths: raise ValueError("tool too large for this outline")
    paths.sort(key=lambda l: abs(_area(l)))              # small loops (holes) first, outer profile last
    g = _head("contour", name, rpm, safe)
    for z in _levels(depth, ap):
        for l in paths:
            g = _cut_loop(g, l, orig, tool_d / 2, side != "outside", lead, lead_type, feed, plunge, z, safe, arcs)
    return "\n".join(g + ["M05", "M30"]) + "\n"

def pocket_gcode(poly, depth, name="part", tool_d=6.0, ap=2.0, feed=300.0, plunge=100.0, rpm=8000, safe=5.0, stepover=None, lead=2.0, arcs=True, lead_type="arc"):
    _check(depth, tool_d, ap, feed, plunge, rpm, safe)
    orig = _loops(poly); ins = offset_loops(orig, tool_d / 2, 1)
    if not ins: raise ValueError("tool too large for this pocket")
    step = stepover or 0.4 * tool_d; ys = [q[1] for l in ins for q in l]; y0, y1 = min(ys), max(ys)
    rows = [min(y0 + k * step, y1 - 1e-6) for k in range(int((y1 - y0) / step) + 1)]
    if rows[-1] < y1 - 1e-6 - 1e-9: rows.append(y1 - 1e-6)
    def spans(y):
        xs = sorted(x1 + (y - y1_) * (x2 - x1) / (y2 - y1_) for l in ins for (x1, y1_), (x2, y2) in zip(l, l[1:] + l[:1]) if (y1_ <= y < y2) or (y2 <= y < y1_))
        return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2) if xs[i + 1] - xs[i] > 1e-6]
    def linkable(a, b):  # can the tool stay down and move a -> b without leaving the cuttable region?
        return all(_inside(ins, (a[0] + (b[0] - a[0]) * t / 6, a[1] + (b[1] - a[1]) * t / 6)) or _dist((a[0] + (b[0] - a[0]) * t / 6, a[1] + (b[1] - a[1]) * t / 6), ins) < 1e-6 for t in range(7))
    g = _head("pocket", name, rpm, safe)
    for z in _levels(depth, ap):
        cur = None
        for i, y in enumerate(rows):
            sp = spans(y)
            for a, b in (sp if i % 2 == 0 else [(e, s) for s, e in reversed(sp)]):
                if cur is not None and math.dist(cur, (a, y)) <= 2 * step + 1e-6 and linkable(cur, (a, y)): g.append(f"G01 X{_f(a)} Y{_f(y)} F{_f(feed)}")
                else:
                    if cur is not None: g.append(f"G00 Z{_f(safe)}")
                    g += [f"G00 X{_f(a)} Y{_f(y)}", f"G01 Z{_f(z)} F{_f(plunge)}"]
                g.append(f"G01 X{_f(b)} Y{_f(y)} F{_f(feed)}"); cur = (b, y)
        g.append(f"G00 Z{_f(safe)}")
        for l in ins:  # finish pass along the pocket wall
            g = _cut_loop(g, l, orig, tool_d / 2, True, lead, lead_type, feed, plunge, z, safe, arcs)
    return "\n".join(g + ["M05", "M30"]) + "\n"

# ---------------- jobs from a resolved JCAD document ----------------
def _arc_tol(A, M, B):
    i = arc_info(A, M, B)
    if not i: return []
    return arc_pts(A, M, B, max(4, math.ceil(abs(i[4]) / _step(i[2]))))[:-1]

def _tol_loop(lines, q, s):
    from .geom import corner_segments
    loop = []
    for a_, b_, m_ in corner_segments(lines, q, s.get("fillets"), s.get("chamfers")):
        A = tuple(a_); loop.append(A)
        if m_: loop += _arc_tol(A, tuple(m_), tuple(b_))
    return loop

def regions(s):
    """Cuttable regions of a part: a list of (loops [outer, hole, ...], depth), one per outline (a sketch with islands has several). Supports box and sketch_extrude (arcs, circles, slots, holes)."""
    if s["type"] == "box": x, y, z = s["size"]; return [([[(-x / 2, -y / 2), (x / 2, -y / 2), (x / 2, y / 2), (-x / 2, y / 2)]], z)]
    if s["type"] != "sketch_extrude": raise ValueError(f"CAM milling needs a 'box' or 'sketch_extrude' part, got '{s['type']}'")
    from .loops import sketch_components, slot_polygon
    q = solve(s); comps0 = sketch_components(s, q)
    if s.get("booleans"):                                    # booleans: cut the evaluated outlines (arcs are tessellated by the boolean engine)
        return [(_loops([[(float(x), float(y)) for x, y in o]] + [[(float(x), float(y)) for x, y in h_] for h_ in hs]), s["depth"]) for o, hs in comps0]                       # same validation as the mesh backend (islands, holes inside outlines, no crossings)
    outers = [_tol_loop(s["lines"], q, s)] + [_tol_loop(l, q, s) for l in s.get("islands") or []]
    holes = [_tol_loop(h_, q, s) for h_ in s.get("holes") or []]
    holes += [slot_polygon(q[sl["a"]], q[sl["b"]], float(sl["r"]))[::-1] for sl in s.get("slots") or []]
    for c in s.get("circles", []):
        cx, cy = q[c["c"]]; r = c["r"]; n = max(12, math.ceil(2 * math.pi / _step(r)))
        holes.append([(cx + r * math.cos(-2 * math.pi * i / n), cy + r * math.sin(-2 * math.pi * i / n)) for i in range(n)])
    groups = [[] for _ in outers]
    for hp in holes: groups[min((k for k, o in enumerate(outers) if _inside([o], hp[0])), key=lambda k: abs(_area(outers[k])))].append(hp)
    return [(_loops([o] + g), s["depth"]) for o, g in zip(outers, groups)]

def region(s):
    """The cuttable region of a part with ONE outline as loops [outer, hole, ...] plus its depth (use regions() for sketches with islands)."""
    r = regions(s)
    if len(r) > 1: raise ValueError("CAM region(): this sketch has islands, use regions() or one part per outline")
    return r[0]

_LATHE = ("ap", "allowance", "margin", "rpm", "feed_rough", "feed_finish")
_MILL = ("ap", "feed", "plunge", "rpm", "safe", "lead", "arcs", "lead_type")

def cam_gcode(doc, post=None):
    from . import post as post_mod
    jobs = doc.get("cam") or [{"op": "lathe", "part": k} for k, s in doc["parts"].items() if s["type"] == "turned"]
    if not jobs: raise ValueError("no CAM jobs: add a 'cam' list or a 'turned' part")
    out = []; spec = post or doc.get("post") or "generic"
    dialect = spec if isinstance(spec, str) else spec.get("dialect", "generic"); opt = {} if isinstance(spec, str) else spec
    def emit(kind, txt): out.append(post_mod.convert(txt, dialect, kind, program=int(opt.get("program", 1)) + len(out), number=opt.get("number")))
    for j in jobs:
        k, op = j["part"], j["op"]
        if k not in doc["parts"]: raise ValueError(f"cam job refers to unknown part '{k}'")
        s = doc["parts"][k]
        if op == "lathe":
            if s["type"] != "turned": raise ValueError(f"lathe needs a 'turned' part, '{k}' is '{s['type']}'")
            emit("lathe", lathe_gcode(s["profile"], k, **{a: j[a] for a in _LATHE if a in j}))
        elif op in ("contour", "pocket"):
            kw = {a: j[a] for a in _MILL if a in j}
            if "tool" in j: kw["tool_d"] = j["tool"]
            comps = regions(s); combine = j.get("combine", True) and len(comps) > 1; progs = []
            for n_, (poly, depth) in enumerate(comps, 1):           # a sketch with islands has several outlines
                nm = k if (len(comps) == 1 or combine) else f"{k}_outline{n_}"; depth = j.get("depth", depth)
                progs.append(contour_gcode(poly, depth, nm, side=j.get("side", "outside"), **kw) if op == "contour" else pocket_gcode(poly, depth, nm, stepover=j.get("stepover"), **kw))
            if combine:                                              # ONE program: header and spindle start once, every outline cut in turn (the tool retracts to safe Z and rapids across), end once
                L0 = progs[0].rstrip("\n").split("\n"); merged = L0[:-2] + ["( outline 1 of %d )" % len(comps)] if False else [L0[0].replace(" - " + k + " - ", " - " + k + " (%d outlines) - " % len(comps))] + L0[1:-2]
                for n_, p in enumerate(progs[1:], 2): merged += ["( outline %d of %d )" % (n_, len(comps))] + p.rstrip("\n").split("\n")[5:-2]
                emit("mill", "\n".join(merged + ["M05", "M30"]) + "\n")
            else:
                for p in progs: emit("mill", p)
        else: raise ValueError(f"unknown CAM op '{op}'")
    return "\n".join(out)
