"""CadQuery/OpenCascade backend: JCAD JSON -> B-Rep -> STEP/STL. (needs `pip install cadquery`)"""
import math
import cadquery as cq
from .gears import spur_profile
from .sketch import solve

def part(s, lib=None, _d=0):
    t = s["type"]; W = lambda: cq.Workplane("XY")
    if t == "boolean":
        if _d > 16: raise ValueError("boolean nesting too deep (cycle?)")
        lib = lib or {}; base = part(lib[s["base"]], lib, _d + 1)
        for tl in s["tools"]:
            sh = part(lib[tl["part"]], lib, _d + 1).val().moved(_loc(tl.get("pos", [0, 0, 0]), tl.get("rot", [0, 0, 0])))
            base = {"cut": base.cut, "union": base.union, "intersect": base.intersect}[s["op"]](sh)
        return base
    if t == "box": return W().box(*s["size"])
    if t == "cylinder": return W().circle(s["r"]).extrude(s["h"] / 2, both=True)
    if t == "bearing": return W().circle(s["od"] / 2).circle(s["id"] / 2).extrude(s["w"] / 2, both=True)
    if t == "spur_gear":
        w = W().polyline(spur_profile(s["module"], int(s["teeth"]), backlash=s.get("backlash", 0.0))).close()
        if s.get("bore"): w = w.circle(s["bore"] / 2)
        return w.extrude(s["width"] / 2, both=True)
    if t == "sphere": return W().sphere(s["r"])
    if t == "cone": return W().add(cq.Solid.makeCone(s["r1"], s["r2"], s["h"], cq.Vector(0, 0, -s["h"] / 2), cq.Vector(0, 0, 1)))
    if t == "torus": return W().add(cq.Solid.makeTorus(s["R"], s["r"], cq.Vector(0, 0, 0), cq.Vector(0, 0, 1)))
    if t == "prism": return W().polygon(int(s["n"]), 2 * s["r"]).extrude(s["h"] / 2, both=True)
    if t == "hex_nut": return W().polygon(6, 2 * s["s"] / math.sqrt(3)).circle(s["hole"] / 2).extrude(s["h"] / 2, both=True)
    if t == "turned":
        pf = s["profile"]; pts = [(r, z) for z, r in pf] + [(0, pf[-1][0]), (0, pf[0][0])]
        return W().polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0)).rotate((0, 0, 0), (1, 0, 0), 90)
    if t == "sketch_extrude":
        from .geom import corner_segments
        q = solve(s); sg = corner_segments(s["lines"], q, s.get("fillets"), s.get("chamfers")); w = W().moveTo(*sg[0][0])
        for a_, b_, m_ in sg: w = w.threePointArc(m_, b_) if m_ else w.lineTo(*b_)
        w = w.close()
        for i_ in s.get("islands") or []:                # further outer loops (islands): separate closed wires
            ic = corner_segments(i_, q, s.get("fillets"), s.get("chamfers")); w = w.moveTo(*ic[0][0])
            for a_, b_, m_ in ic: w = w.threePointArc(m_, b_) if m_ else w.lineTo(*b_)
            w = w.close()
        for h_ in s.get("holes") or []:                 # hole loops: each one a closed wire inside the outline
            hs = corner_segments(h_, q, s.get("fillets"), s.get("chamfers")); w = w.moveTo(*hs[0][0])
            for a_, b_, m_ in hs: w = w.threePointArc(m_, b_) if m_ else w.lineTo(*b_)
            w = w.close()
        for sl in s.get("slots") or []:                 # slot hole: two centres and a radius
            a_, b_, r_ = q[sl["a"]], q[sl["b"]], float(sl["r"]); L_ = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
            w = w.moveTo((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2).slot2D(L_ + 2 * r_, 2 * r_, math.degrees(math.atan2(b_[1] - a_[1], b_[0] - a_[0])))
        for c in s.get("circles", []): w = w.moveTo(*q[c["c"]]).circle(c["r"])
        w = w.extrude(s["depth"] / 2, both=True)
        for side, sel in (("top", ">Z"), ("bottom", "<Z")):                      # exact B-Rep edge rounding for STEP (the mesh backends use jcad.edges)
            e = (s.get("edges") or {}).get(side)
            if e and e.get("size", 0) > 0: w = getattr(w.faces(sel).edges(), "fillet" if e.get("kind") == "fillet" else "chamfer")(e["size"])
        return w
    raise ValueError(f"unknown part type '{t}'")

def _loc(pos, rot):
    L = lambda ax, a: cq.Location(cq.Vector(), cq.Vector(*ax), a)
    return cq.Location(cq.Vector(*pos)) * L((1, 0, 0), rot[0]) * L((0, 1, 0), rot[1]) * L((0, 0, 1), rot[2])

def assemble(doc):  # doc must be resolved
    asm = cq.Assembly(name=doc.get("name", "jcad")); cache = {}
    for a in doc["assembly"]:
        cache.setdefault(a["part"], part(doc["parts"][a["part"]], doc["parts"]))
        asm.add(cache[a["part"]], name=a["id"], loc=_loc(a.get("pos", [0, 0, 0]), a.get("rot", [0, 0, 0])))
    return asm

def export(asm, step=None, stl=None):
    if step: asm.save(step)
    if stl: cq.exporters.export(asm.toCompound(), stl)
