"""DXF section export (R12 ASCII, mm): the cross-section of selected instances at a height z -> closed polylines (layers OUTER / HOLES),
circular loops become CIRCLE entities. For laser, waterjet and CNC profiles of any part, including boolean and imported ones."""
import math
from . import backend_mesh, slicer

def _segments(tris, z):
    segs = []
    for a, b, c in tris:
        pts = []
        for p, q in ((a, b), (b, c), (c, a)):
            if (p[2] - z) * (q[2] - z) < 0:
                t = (z - p[2]) / (q[2] - p[2]); pts.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        if len(pts) == 2 and math.dist(pts[0], pts[1]) > 1e-9: segs.append((pts[0], pts[1]))
    return segs

def section_loops(doc, ids=None, z=None):
    """doc must be resolved. Returns (z, [(loop, is_hole)]) with loops in world coordinates."""
    inst = [(i, t) for i, t in backend_mesh.instance_triangles(doc) if ids is None or i in ids]
    if not inst: raise ValueError("no instances to section")
    zs = [p[2] for _, ts in inst for t in ts for p in t]
    z = (min(zs) + max(zs)) / 2 if z is None else float(z)
    if not min(zs) < z < max(zs): raise ValueError(f"section height {z:g} is outside the model (z from {min(zs):g} to {max(zs):g})")
    out = []
    for _, ts in inst:
        for loop in slicer._region(_segments(ts, z + 1e-6)): out.append((loop, slicer.cam._area(loop) < 0))
    return z, out

def _circle(loop):
    n = len(loop)
    if n < 8: return None
    cx = sum(p[0] for p in loop) / n; cy = sum(p[1] for p in loop) / n; r = [math.hypot(p[0] - cx, p[1] - cy) for p in loop]; m = sum(r) / n
    return (cx, cy, m) if max(abs(v - m) for v in r) < 0.004 * m + 1e-3 else None

def dxf_text(loops):
    f = lambda x: f"{x:.6f}"; out = ["0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1009\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n0\nSECTION\n2\nENTITIES"]
    for loop, hole in loops:
        layer = "HOLES" if hole else "OUTER"; c = _circle(loop)
        if c: out.append(f"0\nCIRCLE\n8\n{layer}\n10\n{f(c[0])}\n20\n{f(c[1])}\n30\n0\n40\n{f(c[2])}"); continue
        out.append(f"0\nPOLYLINE\n8\n{layer}\n66\n1\n70\n1")
        for x, y in loop: out.append(f"0\nVERTEX\n8\n{layer}\n10\n{f(x)}\n20\n{f(y)}\n30\n0")
        out.append(f"0\nSEQEND\n8\n{layer}")
    return "\n".join(out) + "\n0\nENDSEC\n0\nEOF\n"

def section_dxf(doc, ids=None, z=None):
    z, loops = section_loops(doc, ids, z); return dxf_text(loops)
