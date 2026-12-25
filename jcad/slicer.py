"""FDM slicer v0: mesh -> layers -> perimeters + rectilinear infill -> Marlin/Klipper-style G-code (relative extrusion, mm).
Bridging: where a layer is not carried by the layer below, solid lines are printed along the direction that is anchored on a supported side (extended into it by bridge_anchor), at bridge_speed with bridge_flow.
Support: simple raster-based columns (off by default: set print.support=true), optional dense interface layers under the overhang (support_interface). Limits: solid skin at the first/last N layers and under/over every exposed surface (roofs/floors found by comparing neighbouring layers),
no seam control, no arc moves. Check temperatures, retraction and bed size for YOUR printer and preview the G-code before printing."""
import math, collections
from . import cam, backend_mesh

DEFAULTS = dict(layer=0.2, nozzle=0.4, filament=1.75, perimeters=2, infill=20, bottom=4, top=4, speed=50, first_speed=20,
                travel=120, nozzle_temp=200, bed_temp=60, retract=1.0, retract_speed=40, bed_x=200, bed_y=200, fan_from=3, ids=None,
                support=False, overhang_angle=50, support_spacing=2.5, support_gap=0.4, support_zgap=1, support_interface=0,
                bridge=True, bridge_speed=25, bridge_flow=1.0, bridge_anchor=1.0)

CELL = 0.4   # mm, raster cell used for overhang/support detection

def _raster(loops, nx, ny):
    """Occupancy of a region on the CELL grid: one Python int (bit mask) per row; cell centres inside the outline (even-odd)."""
    rows = [0] * ny
    if not loops: return rows
    ys = [q[1] for l in loops for q in l]
    for r in range(max(0, int(min(ys) / CELL) - 1), min(ny - 1, int(max(ys) / CELL) + 1) + 1):
        y = (r + 0.5) * CELL
        xs = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1) for l in loops for (x1, y1), (x2, y2) in zip(l, l[1:] + l[:1]) if (y1 <= y < y2) or (y2 <= y < y1))
        for i in range(0, len(xs) - 1, 2):
            lo = max(0, math.ceil(xs[i] / CELL - 0.5)); hi = min(nx - 1, math.floor(xs[i + 1] / CELL - 0.5))
            if hi >= lo: rows[r] |= ((1 << (hi - lo + 1)) - 1) << lo
    return rows

def _dil(rows, n, nx):
    """Square dilation by n cells."""
    full = (1 << nx) - 1; h = []
    for m in rows:
        for _ in range(n): m |= (m << 1) | (m >> 1)
        h.append(m & full)
    for _ in range(n): h = [h[i] | (h[i - 1] if i else 0) | (h[i + 1] if i + 1 < len(h) else 0) for i in range(len(h))]
    return h

def _support_lines(rows, every, offset):
    """Horizontal fill lines (every `every` rows) over the runs of set cells; runs shorter than 2 cells are skipped."""
    out = []
    for r in range(offset % every, len(rows), every):
        m = rows[r]
        while m:
            low = (m & -m).bit_length() - 1; m2 = m >> low; run = (m2 ^ (m2 + 1)).bit_length() - 1
            if run >= 2: out.append((((low) * CELL, (r + 0.5) * CELL), ((low + run) * CELL, (r + 0.5) * CELL)))
            m &= ~(((1 << run) - 1) << low)
    return out

SIMPLIFY = 0.005   # mm, outline simplification tolerance (far below printer resolution)

def _chain(segs):
    key = lambda p: (round(p[0] * 1e4), round(p[1] * 1e4)); adj = {}
    for i, (p, q) in enumerate(segs): adj.setdefault(key(p), []).append((i, 0)); adj.setdefault(key(q), []).append((i, 1))
    used = [False] * len(segs); loops = []
    for i in range(len(segs)):
        if used[i]: continue
        used[i] = True; loop = [segs[i][0]]; cur = segs[i][1]; start = key(segs[i][0]); closed = True
        while key(cur) != start:
            loop.append(cur); nxt = [(j, e) for j, e in adj.get(key(cur), []) if not used[j]]
            if not nxt: closed = False; break
            j, e = nxt[0]; used[j] = True; cur = segs[j][1 - e]
        if closed and len(loop) >= 3 and abs(cam._area(loop)) > 1e-6: loops.append(loop)
    return loops

def _canon(l):  # start every loop at its lowest point so identical layers hash identically (offset cache)
    k = min(range(len(l)), key=lambda i: (round(l[i][0], 3), round(l[i][1], 3), i)); return l[k:] + l[:k]

def _simplify(l, tol):
    """Douglas-Peucker for a closed loop (removes slicing micro-edges; deviation <= tol mm)."""
    n = len(l)
    if n <= 4: return l
    far = max(range(n), key=lambda i: math.dist(l[0], l[i]))
    def dp(pts):
        keep = [False] * len(pts); keep[0] = keep[-1] = True; st = [(0, len(pts) - 1)]
        while st:
            a, b = st.pop(); mx, mi = 0.0, -1
            for i in range(a + 1, b):
                d = cam._dseg(pts[i], pts[a], pts[b])
                if d > mx: mx, mi = d, i
            if mx > tol: keep[mi] = True; st += [(a, mi), (mi, b)]
        return [p for p, k in zip(pts, keep) if k]
    return dp(l[:far + 1])[:-1] + dp(l[far:] + [l[0]])[:-1]

def _region(segs):
    # merge vertices closer than 2e-3 mm (slicing artefacts) and drop collinear points
    loops = [cam._clean(_simplify(cam._clean(l, 2e-3), SIMPLIFY)) for l in _chain(segs)]
    loops = [l for l in loops if len(l) >= 3 and abs(cam._area(l)) > 1e-6]; out = []
    for i, l in enumerate(loops):
        depth = sum(1 for j, m in enumerate(loops) if j != i and cam._inside([m], l[0]))
        out.append(_canon(l if (cam._area(l) > 0) == (depth % 2 == 0) else l[::-1]))
    return sorted(out, key=lambda l: (round(l[0][0], 3), round(l[0][1], 3)))

def _layer_segments(tris, h, zmin, n):
    buckets = collections.defaultdict(list)
    for t in tris:
        zs = [p[2] for p in t]
        for k in range(max(0, math.floor((min(zs) - zmin) / h - 0.5) + 1), min(n - 1, math.ceil((max(zs) - zmin) / h - 0.5) - 1) + 1): buckets[k].append(t)
    for k in range(n):
        z = zmin + (k + 0.5) * h + 1e-5; segs = []
        for a, b, c in buckets.get(k, []):
            pts = []
            for p, q in ((a, b), (b, c), (c, a)):
                if (p[2] - z) * (q[2] - z) < 0:
                    t = (z - p[2]) / (q[2] - p[2]); pts.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
            if len(pts) == 2 and math.dist(pts[0], pts[1]) > 1e-9: segs.append((pts[0], pts[1]))
        yield k, segs

def _rows(loops, spacing, rotate):
    """Rectilinear fill lines clipped to the region (even-odd); serpentine order. Returns [(a, b)]."""
    if rotate: loops = [[(y, x) for x, y in l] for l in loops]
    ys = [q[1] for l in loops for q in l]; out = []; i = 0
    for k in range(math.floor(min(ys) / spacing) + 1, math.floor(max(ys) / spacing) + 1):
        y = k * spacing
        xs = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1) for l in loops for (x1, y1), (x2, y2) in zip(l, l[1:] + l[:1]) if (y1 <= y < y2) or (y2 <= y < y1))
        sp = [(xs[j], xs[j + 1]) for j in range(0, len(xs) - 1, 2) if xs[j + 1] - xs[j] > 1e-3]
        for a, b in (sp if i % 2 == 0 else [(e, s) for s, e in reversed(sp)]): out.append(((a, y), (b, y)))
        i += 1
    return [tuple((p[1], p[0]) for p in seg) for seg in out] if rotate else out

def _sig(loops):
    return tuple((round(cam._area(l), 1), round(sum(math.dist(l[i], l[i - 1]) for i in range(len(l))) * 2), round(sum(p[0] for p in l) / len(l), 1), round(sum(p[1] for p in l) / len(l), 1)) for l in loops)

def _clip(rows, keep, step=0.4):
    """Cut fill lines into the pieces whose sample points satisfy keep(point)."""
    out = []
    for a, b in rows:
        m = max(1, math.ceil(math.dist(a, b) / step)); run = None
        for i in range(m):
            t0, t1 = i / m, (i + 1) / m; mid = (a[0] + (b[0] - a[0]) * (t0 + t1) / 2, a[1] + (b[1] - a[1]) * (t0 + t1) / 2)
            if keep(mid):
                if run is None: run = t0
            elif run is not None: out.append(((a[0] + (b[0] - a[0]) * run, a[1] + (b[1] - a[1]) * run), (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0))); run = None
        if run is not None: out.append(((a[0] + (b[0] - a[0]) * run, a[1] + (b[1] - a[1]) * run), b))
    return out

class _G:
    def __init__(s, S):
        s.S = S; s.l = []; s.pos = None; s.retracted = False; s.feed = None; s.print_len = 0.0; s.travel_len = 0.0; s.e = 0.0; s.time = 0.0
        w = S["nozzle"] * 1.1; h = S["layer"]; s.k = (h * (w - h) + math.pi * (h / 2) ** 2) / (math.pi * (S["filament"] / 2) ** 2)
    def travel(s, p):
        if s.pos and math.dist(s.pos, p) < 1e-6: return
        d = math.dist(s.pos, p) if s.pos else 1e9
        if d > 2 and not s.retracted and s.pos: s.l.append(f"G1 E{-s.S['retract']:g} F{s.S['retract_speed'] * 60:g}"); s.retracted = True
        s.l.append(f"G0 X{p[0]:.3f} Y{p[1]:.3f} F{s.S['travel'] * 60:g}"); s.feed = None
        if s.pos: s.travel_len += d; s.time += d / s.S["travel"]
        s.pos = p
    def line(s, p, speed, flow=1.0):
        if s.retracted: s.l.append(f"G1 E{s.S['retract']:g} F{s.S['retract_speed'] * 60:g}"); s.retracted = False
        d = math.dist(s.pos, p); e = d * s.k * flow; f = "" if s.feed == speed else f" F{speed * 60:g}"; s.feed = speed
        s.l.append(f"G1 X{p[0]:.3f} Y{p[1]:.3f} E{e:.5f}{f}"); s.print_len += d; s.e += e; s.time += d / speed; s.pos = p
    def path(s, pts, speed, close=False, flow=1.0):
        s.travel(pts[0])
        for p in (pts[1:] + pts[:1] if close else pts[1:]): s.line(p, speed, flow)

def slice_gcode(doc):
    S = dict(DEFAULTS); S.update(doc.get("print", {}))
    bad = [k for k in S if k not in DEFAULTS]
    if bad: raise ValueError(f"unknown print setting(s): {bad}")
    if not 0 < S["overhang_angle"] < 89 or S["support_spacing"] < 1 or S["support_gap"] < 0 or S["support_zgap"] < 0: raise ValueError("invalid support settings (0<overhang_angle<89, support_spacing>=1, gaps>=0)")
    if min(S["layer"], S["nozzle"], S["filament"], S["speed"], S["first_speed"], S["travel"], S["bed_x"], S["bed_y"]) <= 0 or not 0 <= S["infill"] <= 100 or S["perimeters"] < 0 or S["layer"] > S["nozzle"] * 0.9:
        raise ValueError("invalid print settings (layer <= 0.9*nozzle, 0<=infill<=100, perimeters>=0, speeds > 0)")
    if S["bridge_speed"] <= 0 or not 0.5 <= S["bridge_flow"] <= 1.5 or not 0 <= S["bridge_anchor"] <= 5 or int(S["support_interface"]) != S["support_interface"] or not 0 <= S["support_interface"] <= 10:
        raise ValueError("invalid bridge/support settings (bridge_speed>0, 0.5<=bridge_flow<=1.5, 0<=bridge_anchor<=5, support_interface 0..10 layers)")
    inst = [(i, t) for i, t in backend_mesh.instance_triangles(doc) if S["ids"] is None or i in S["ids"]]
    if not inst: raise ValueError("no instances to slice")
    allp = [p for _, ts in inst for t in ts for p in t]
    mn = [min(p[i] for p in allp) for i in range(3)]; mx = [max(p[i] for p in allp) for i in range(3)]
    dx, dy = S["bed_x"] / 2 - (mn[0] + mx[0]) / 2, S["bed_y"] / 2 - (mn[1] + mx[1]) / 2
    if mx[0] - mn[0] > S["bed_x"] or mx[1] - mn[1] > S["bed_y"]: raise ValueError("model is larger than the bed")
    inst = [(i, [tuple((p[0] + dx, p[1] + dy, p[2]) for p in t) for t in ts]) for i, ts in inst]
    h = S["layer"]; n = max(1, math.ceil((mx[2] - mn[2]) / h - 1e-9)); zmin = mn[2]
    warn = []
    bb = {i: ([min(p[k] for t in ts for p in t) for k in range(3)], [max(p[k] for t in ts for p in t) for k in range(3)]) for i, ts in inst}
    ids = [i for i, _ in inst]
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            (l1, h1), (l2, h2) = bb[ids[a]], bb[ids[b]]
            if all(min(h1[k], h2[k]) - max(l1[k], l2[k]) > 1e-6 for k in range(3)): warn.append(f"{ids[a]}/{ids[b]}")
    per = [[_region(segs) for _, segs in _layer_segments(ts, h, zmin, n)] for _, ts in inst]   # per instance, per layer: region loops
    sigs = [[_sig(r) for r in layers] for layers in per]
    G = _G(S); w = S["nozzle"] * 1.1; cache = {}
    sparse_sp = w / (S["infill"] / 100) if 0 < S["infill"] < 100 else (w * 0.95 if S["infill"] >= 100 else None); solid_sp = w * 0.95
    def offs(loops, r):
        # layers of a prismatic part differ only by micron-level vertex jitter: reuse the offset for layers with the same shape signature
        key = (r, _sig(loops))
        if key not in cache: cache[key] = cam.offset_loops(loops, r, 1)
        return cache[key]
    nx = int(S["bed_x"] / CELL) + 2; ny = int(S["bed_y"] / CELL) + 2; rcache = {}; ocache = {}
    def occ_inst(ii, k):
        key = (ii, sigs[ii][k])
        if key not in rcache: rcache[key] = _raster(per[ii][k], nx, ny)
        return rcache[key]
    def occ_of(k):
        if k not in ocache:
            rows = [0] * ny
            for ii in range(len(per)): rows = [a | b for a, b in zip(rows, occ_inst(ii, k))]
            ocache[k] = rows
        return ocache[k]
    sup = None; iface = None
    if S["support"]:
        occ = [occ_of(k) for k in range(n)]
        dc = math.ceil(h * math.tan(math.radians(S["overhang_angle"])) / CELL) + 1       # reach of the layer below that still carries the layer above
        oh = [[0] * ny] + [[a & ~b for a, b in zip(occ[k], _dil(occ[k - 1], dc, nx))] for k in range(1, n)]
        gap = max(1, round(S["support_gap"] / CELL)); col = [0] * ny; sup = [None] * n
        for j in range(n - 1, -1, -1):          # columns of support run down from every overhang (minus the z-gap) until they hit the part or the bed
            if j + 1 + S["support_zgap"] < n: col = [a | b for a, b in zip(col, oh[j + 1 + S["support_zgap"]])]
            col = [a & ~b for a, b in zip(col, occ[j])]
            sup[j] = [a & ~b for a, b in zip(col, _dil(occ[j], gap, nx))]
        sp_rows = max(2, round(S["support_spacing"] / CELL))
        if S["support_interface"]:       # the top support_interface layers under every overhang become dense lines
            NI = int(S["support_interface"]); iface = []
            for j in range(n):
                acc = [0] * ny
                for t in range(1, NI + 1):
                    o = j + S["support_zgap"] + t
                    if o < n: acc = [a | b for a, b in zip(acc, oh[o])]
                iface.append([a & b for a, b in zip(sup[j], _dil(acc, 1, nx))])
    def roof_tests(ii, k):
        """None: whole layer solid (first/last layers). Else the distinct neighbouring-layer regions that must cover a point for it to stay sparse
        (points not covered by every neighbour within `top` layers above / `bottom` layers below are roofs/floors -> solid)."""
        if k < S["bottom"] or k >= n - S["top"]: return None
        seen = {sigs[ii][k]}; tests = []
        for d in [*range(1, S["top"] + 1), *range(-S["bottom"], 0)]:
            sg = sigs[ii][k + d]
            if sg not in seen: seen.add(sg); tests.append(per[ii][k + d])
        return tests
    bridged = set()
    for k in range(n):
        G.l.append(f";LAYER:{k}"); G.l.append(f"G1 Z{(k + 1) * h:.3f} F600"); G.feed = None
        if k == S["fan_from"]: G.l.append("M106 S255")
        speed = S["first_speed"] if k == 0 else S["speed"]
        if sup and any(sup[k]):
            G.l.append(";TYPE:SUPPORT")
            body = [a & ~b for a, b in zip(sup[k], iface[k])] if iface else sup[k]
            for a, b in _support_lines(body, sp_rows, (k % 2) * (sp_rows // 2)): G.path([a, b], speed)
            if iface and any(iface[k]):
                G.l.append(";TYPE:SUPPORT-INTERFACE")
                for a, b in _support_lines(iface[k], max(1, round(w / CELL)), 0): G.path([a, b], speed)
            G.l.append(";TYPE:MODEL")
        for ii in range(len(per)):
            region = per[ii][k]
            if not region: continue
            for j in range(S["perimeters"]):
                for loop in offs(region, S["nozzle"] * (j + 0.5)): G.path(loop, speed, close=True)
            inner = offs(region, S["nozzle"] * S["perimeters"]) if S["perimeters"] else region
            if not inner: continue
            tests = roof_tests(ii, k); rot = k % 2 == 1; is_bridge = None; bridge_rows = []
            if S["bridge"] and k >= 1:
                bz = [a & ~b for a, b in zip(occ_inst(ii, k), _dil(occ_of(k - 1), 1, nx))]
                if any(m & (m >> 1) & (m >> 2) & (m >> 3) for m in bz):          # a run of >= 4 cells (1.6 mm) hangs in the air
                    below = [l for jj in range(len(per)) for l in per[jj][k - 1]]
                    is_bridge = lambda p: not cam._inside(below, p)
                    probe = 0.6; best = None
                    for r_ in (False, True):          # choose the direction whose lines are anchored on a supported side (fewest free ends, then shortest span)
                        cand = []; free = 0.0
                        for a, b in _clip(_rows(inner, solid_sp, r_), is_bridge):
                            L_ = math.dist(a, b)
                            if L_ < 0.8: continue
                            d_ = ((b[0] - a[0]) / L_, (b[1] - a[1]) / L_)
                            an_a = cam._inside(below, (a[0] - d_[0] * probe, a[1] - d_[1] * probe)); an_b = cam._inside(below, (b[0] + d_[0] * probe, b[1] + d_[1] * probe))
                            free += L_ * (2 - an_a - an_b); cand.append((a, b, d_, an_a, an_b, L_))
                        key = (free, max((c[5] for c in cand), default=0))
                        if cand and (best is None or key < best[0]): best = (key, r_, cand)
                    if best:
                        for a, b, d_, an_a, an_b, L_ in best[2]:
                            def ext(p, sgn, anchored):
                                if not anchored: return p
                                for e_ in (S["bridge_anchor"], S["bridge_anchor"] / 2):
                                    q = (p[0] + sgn * d_[0] * e_, p[1] + sgn * d_[1] * e_)
                                    if cam._inside(inner, q): return q
                                return p
                            bridge_rows.append((ext(a, -1, an_a), ext(b, 1, an_b)))
                        if not bridge_rows: is_bridge = None
            if tests is None: rows = _clip(_rows(inner, solid_sp, rot), lambda p: not is_bridge(p)) if is_bridge else _rows(inner, solid_sp, rot)
            elif not tests: rows = _rows(inner, sparse_sp, rot) if sparse_sp else []
            else:
                covered = lambda p: all(cam._inside(t, p) for t in tests)
                solid_keep = (lambda p: not covered(p) and not is_bridge(p)) if is_bridge else (lambda p: not covered(p))
                rows = _clip(_rows(inner, solid_sp, rot), solid_keep) + (_clip(_rows(inner, sparse_sp, rot), covered) if sparse_sp else [])
            for a, b in rows: G.path([a, b], speed)
            if bridge_rows:
                if k < S["fan_from"] and not bridged: G.l.append("M106 S255")
                G.l.append(";TYPE:BRIDGE"); bridged.add(k)
                for a, b in bridge_rows: G.path([a, b], S["bridge_speed"], flow=S["bridge_flow"])
                G.l.append(";TYPE:MODEL"); G.feed = None
    head = [f"; JCAD slicer v0 - {doc.get('name', 'model')}", f"; layers={n} layer_height={h} nozzle={S['nozzle']} perimeters={S['perimeters']} infill={S['infill']}% support={'on' if S['support'] else 'off'} bridge={'on' if S['bridge'] else 'off'} bridged_layers={len(bridged)}",
            f"; filament_used_mm={G.e:.1f} estimated_time_min={G.time / 60:.1f}", f"; size_mm={mx[0] - mn[0]:.1f}x{mx[1] - mn[1]:.1f}x{mx[2] - mn[2]:.1f}"]
    if warn: head.append(f"; WARNING: overlapping instances {', '.join(warn)} - overlapping volume is printed twice; select parts with print.ids")
    head += ["; verify temperatures/retraction for your printer and preview before printing", "G21", "G90", "M83", f"M140 S{S['bed_temp']:g}", f"M104 S{S['nozzle_temp']:g}",
             "G28", f"M190 S{S['bed_temp']:g}", f"M109 S{S['nozzle_temp']:g}", "G92 E0", "M106 S0"]
    tail = ["M107", f"G1 E{-S['retract']:g} F{S['retract_speed'] * 60:g}", "G91", "G1 Z10 F600", "G90", "M104 S0", "M140 S0", "M84"]
    return "\n".join(head + G.l + tail) + "\n"
