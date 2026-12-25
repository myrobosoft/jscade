# JCAD roadmap

Current focus: **part design** (modelling tools, editing with mouse and keyboard). The printer/CAM side is parked and listed here for later.

## Part design (now)
- [x] Primitives, sketches with constraints, boolean engine, standard parts, STL/DXF in, DXF out
- [x] Create / extrude / combine / hole / array / mirror / transform tools, 2D corner fillets and chamfers, top/bottom edge fillets and chamfers
- [x] Gizmos: move, rotate, resize; navigation: orbit, pan, zoom, views, fit; keyboard shortcuts, double-click, drag-and-drop import
- [x] Sketch editor: snapping (points, alignment guides, grid), keys (H V C D S Delete, arrows, Esc), typed dimensions in place, double-click to add a corner, delete with outline repair
- [x] Hole loops (any shape) next to circle holes, drawn with the mouse (rectangle, polygon, circle), validated, in the mesh backend, editor and DXF
- [x] Draw the outline from scratch (New sketch, Outline tool) and slot holes
- [x] Arcs while drawing (three-point and tangent), slots as parametric features, sketch zoom / pan / fit
- [x] More constraints: parallel, perpendicular, equal, midpoint, point on line, symmetric (line selection in the sketch)
- [x] Tangent, concentric and radius constraints; constraint markers on the sketch
- [x] Offset (to hole / replace outline), mirror of holes with symmetric constraints, linear and circular patterns
- [x] Islands (several outer loops) in one sketch: mesh, slicer, editor, DXF, CAM (one program per outline)
- [x] One combined CAM program for the outlines of an island sketch (option combine=false for separate programs)
- [x] Extend/trim a line to another line; offset, mirror and patterns on islands
- [x] 2D union / difference of straight outlines (add shape, cut shape) - the basis of real trimming
- [x] Booleans with arcs (exact), circles as shapes, intersection, rounded corners baked in
- [x] Holes take part in the boolean (merge, fill, keep)
- [x] Islands inside holes (ring plates with a pin), nesting at any depth
- [x] Parametric booleans (re-evaluated when a point moves), Bake mode for the old behaviour
- [x] Feature list for booleans: reorder, enable/disable, Bake all (then offset / mirror / patterns act on the result)
- [ ] Offset / mirror / patterns directly on the evaluated result, boolean of two existing outlines/islands, boolean tools on nested islands, pinched (touching) regions, mirror of the outline, construction lines, project the outline of another part, circle radius as a solver variable (equal radius, radius dimension)
- [ ] Selection: box select, hover highlight, select by name list / filter, hide and isolate, lock
- [ ] Measure tool (distance, angle, radius), section view, wireframe/transparent toggle
- [ ] Parameters panel with named sliders and a part-table (variants), units switch (mm/inch)
- [ ] Assembly: align faces, mates (concentric, distance), exploded view
- [ ] Fillet / chamfer of arbitrary edges and shell (needs cadquery B-Rep, STEP backend)
- [ ] STEP import (cadquery -> mesh) and a bigger standard-parts library

## Printer and CNC (later)
- [x] Slicer v0: perimeters, infill, roofs/floors, supports, support interface layers, bridging; print settings card
- [ ] In-page G-code layer preview (perimeter / infill / bridge / support colours, layer slider)
- [ ] Travel speed, first-layer speed, filament profiles, seam control, arc moves, tree supports, adaptive layer height
- [ ] CAM: 3D toolpaths (adaptive clearing), tool library, feeds and speeds, simulation of material removal
- [ ] Test on real machines (printer, lathe, mill) and tune post-processors per controller

## Analysis (later)
- [ ] Shaft: torsion/keyways, fatigue; gears: ISO 6336 / AGMA checks; FEA hand-off

## 3D features (next big block, proposed)
- [ ] **Revolve** a sketch profile around an axis (shafts, pulleys, knobs) - sketch-based, parametric, with angle
- [ ] **Extrude options**: draft (taper) angle, two-sided / symmetric / offset start, stepped (counterbore) extrusions, cut-extrude into an existing solid
- [ ] **Several sketches on different planes** (front / top / right / offset planes) combined by union / cut, sketch on a face
- [ ] **Sweep and loft** (path and sections), thread / helix, shell with wall thickness
- [ ] Fillet / chamfer of arbitrary 3D edges and shell (B-Rep kernel: cadquery) and STEP import
