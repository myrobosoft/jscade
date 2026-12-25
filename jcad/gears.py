"""Involute spur gear profile (pure Python, backend-independent)."""
import math

def spur_profile(m, z, pa=20.0, n=8, backlash=0.0):
    if z < 8: raise ValueError("teeth must be >= 8 (no undercut handling yet)")
    rp = m * z / 2; rb = rp * math.cos(math.radians(pa)); ra = rp + m; rr = rp - 1.25 * m
    ta = math.sqrt((ra / rb) ** 2 - 1); tp = math.sqrt((rp / rb) ** 2 - 1)
    off = math.pi / (2 * z) + tp - math.atan(tp) - backlash / (4 * rp); r0 = min(rr, rb)
    pol = lambda r, a: (r * math.cos(a), r * math.sin(a))
    fl = [(rb * math.sqrt(1 + (ta * i / n) ** 2), ta * i / n - math.atan(ta * i / n)) for i in range(n + 1)]
    pts = []
    for k in range(z):
        b = 2 * math.pi * k / z
        pts.append(pol(r0, b - off)); pts += [pol(r, b + a - off) for r, a in fl]
        pts += [pol(r, b - a + off) for r, a in reversed(fl)]; pts.append(pol(r0, b + off))
    return pts
