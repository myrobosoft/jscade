"""Top/bottom edge chamfers and fillets of a sketch extrusion (kept as a thin module: the geometry now lives in jcad.loops, which also handles hole loops).
spec["edges"] = {"top": {"kind": "chamfer"|"fillet", "size": 2}, "bottom": {...}}."""
from .loops import inset, ear_clip, rings, extrude_mesh as edges_mesh, loop_polygon, sketch_polygons

def outline_polygon(spec, q, n_arc=16):
    from .loops import area
    p = loop_polygon(spec["lines"], q, spec.get("fillets"), spec.get("chamfers"), n_arc)
    return p if area(p) > 0 else p[::-1]
