import math

def arc_info(A, M, B):
    """Circle through A, M, B traversed A -> M -> B: (cx, cy, r, start_angle, signed_sweep), or None if collinear."""
    ax, ay = A; mx, my = M; bx, by = B
    d = 2 * (ax * (my - by) + mx * (by - ay) + bx * (ay - my))
    if abs(d) < 1e-9: return None
    a2, m2, b2 = ax * ax + ay * ay, mx * mx + my * my, bx * bx + by * by
    ux = (a2 * (my - by) + m2 * (by - ay) + b2 * (ay - my)) / d
    uy = (a2 * (bx - mx) + m2 * (ax - bx) + b2 * (mx - ax)) / d
    ang = lambda p: math.atan2(p[1] - uy, p[0] - ux); nm = lambda x: x % (2 * math.pi)
    a0, am, a1 = ang(A), ang(M), ang(B)
    sw = nm(a1 - a0) if nm(am - a0) < nm(a1 - a0) else -nm(a0 - a1)
    return ux, uy, math.hypot(ax - ux, ay - uy), a0, sw

def arc_pts(A, M, B, n=24):
    """Points along the 3-point arc, excluding A, including ~B."""
    i = arc_info(A, M, B)
    if not i: return [tuple(B)]
    ux, uy, r, a0, sw = i
    return [(ux + r * math.cos(a0 + sw * (k + 1) / n), uy + r * math.sin(a0 + sw * (k + 1) / n)) for k in range(n)]

def corner_segments(lines, q, fillets=None, chamfers=None):
    """Outline of a sketch as segments [(A, B, M|None)], after rounding corners.
    lines: sketch lines (closed loop, ["a","b"] or ["a","b","mid"]); q: solved points. fillets: [{"p": id, "r": radius}], chamfers: [{"p": id, "d": distance}].
    A corner is rounded only where both adjacent lines are straight; the cut-back is clamped to half of the shorter neighbouring edge."""
    n = len(lines); P = lambda i: tuple(q[i]); rule = {}
    for f in fillets or []: rule[f["p"]] = ("f", float(f["r"]))
    for c in chamfers or []: rule[c["p"]] = ("c", float(c["d"]))
    segs = [[P(l[0]), P(l[1]), P(l[2]) if len(l) > 2 else None] for l in lines]; new_a = [s[0] for s in segs]; new_b = [s[1] for s in segs]; corner = [None] * n
    for i in range(n):
        j = (i + 1) % n; vid = lines[i][1]
        if vid not in rule or len(lines[i]) > 2 or len(lines[j]) > 2: continue
        kind, val = rule[vid]; A, Pp, B = segs[i][0], segs[i][1], segs[j][1]
        lu = math.dist(A, Pp); lv = math.dist(B, Pp)
        if lu < 1e-9 or lv < 1e-9: continue
        u = ((A[0] - Pp[0]) / lu, (A[1] - Pp[1]) / lu); v = ((B[0] - Pp[0]) / lv, (B[1] - Pp[1]) / lv)
        c = max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1])); th = math.acos(c)
        if th < 1e-3 or th > math.pi - 1e-3: continue                      # degenerate or straight: nothing to round
        half = th / 2; t = val / math.tan(half) if kind == "f" else val
        t = min(t, 0.5 * min(lu, lv))
        if t <= 1e-9: continue
        T1 = (Pp[0] + u[0] * t, Pp[1] + u[1] * t); T2 = (Pp[0] + v[0] * t, Pp[1] + v[1] * t); new_b[i] = T1; new_a[j] = T2
        if kind == "c": corner[i] = (T1, T2, None)
        else:
            r = t * math.tan(half); w = (u[0] + v[0], u[1] + v[1]); wl = math.hypot(*w); w = (w[0] / wl, w[1] / wl); d = r * (1 / math.sin(half) - 1)
            corner[i] = (T1, T2, (Pp[0] + w[0] * d, Pp[1] + w[1] * d))
    out = []
    for i in range(n):
        if segs[i][2] or math.dist(new_a[i], new_b[i]) > 1e-9: out.append((new_a[i], new_b[i], segs[i][2]))      # an edge eaten up by its two corner cut-backs disappears
        if corner[i]: out.append(corner[i])
    return out
