# JCAD core (v0.1)
JSON-native parametric CAD core: JSON -> resolved params -> CadQuery/OpenCascade B-Rep -> STEP/STL.

    pip install cadquery scipy jsonschema pytest
    python -m jcad validate examples/gearbox.jcad.json
    python -m jcad build examples/gearbox.jcad.json --step out.step --stl out.stl
    pytest

Status: expr / schema / model / gears are tested. `backend_cq.py` and `sketch.py` have NOT been run
(cadquery/scipy unavailable where this was written); expect small fixes on first run.

No cadquery / low disk space? The mesh backend needs only the Python standard library:

    python3 -m jcad build examples/gearbox.jcad.json --backend mesh --stl /tmp/out.stl

STEP export and fillets need the cadquery backend.

## Editor with local server

    python3 -m jcad serve            # then open http://127.0.0.1:8000

Put jcad.html (and optionally three.min.js) next to the jcad/ folder. Projects are saved in ./projects.
The server listens on 127.0.0.1 only; STL uses the mesh backend, STEP needs cadquery.

## Standard parts

    {"type":"std","std":"ISO4762","size":"M6","length":20}   // socket cap screw
    {"type":"std","std":"ISO4032","size":"M6"}                // hex nut
    {"type":"std","std":"ISO7089","size":"M6"}                // washer
    {"type":"std","std":"bearing","size":"6201"}              // deep groove bearing

Sizes M3-M12; bearings 623-6205. Tables are in jcad/stdparts.py (hand-typed: verify before manufacturing). Screw hex-socket and threads are not modelled.

Run the editor: `python3 serve.py [port]`.

## Boolean parts (needs cadquery)

    "plate_h": {"type":"boolean","op":"cut","base":"plate","tools":[{"part":"hole","pos":[15,10,0]}]}

op: cut | union | intersect. Tool poses are in the base part's local frame. The editor shows the real B-Rep result when the local server runs with cadquery; the mesh-only backend refuses boolean parts.

## Sketch arcs and circles

A line with a third entry is a 3-point arc (start, end, mid): `["c","d","m"]`. `"circles":[{"c":"pointId","r":3}]` are holes. Arcs work in all backends; circle holes need cadquery.

## CAM v0

`"cam":[{"op":"lathe","part":"shaft"},{"op":"contour","part":"bracket","tool":6,"ap":2},{"op":"pocket","part":"bracket","tool":6,"depth":4}]`
Without a `cam` list, every `turned` part gets a lathe job. Milling supports any simple outline: concave shapes, arcs and circular holes (arcs/circles are cut as true G02/G03 arcs where the offset path is circular, otherwise as short G01 segments; chord tolerance 0.01 mm; set `"arcs": false` for G01 only). Contour and pocket-wall passes get a lead-in/out on the safe side: a tangent quarter-circle arc (`"lead": 2` = radius in mm, `"lead_type": "arc"`, default) that falls back to a straight perpendicular line, then to none, when the arc would come closer than the tool radius to the part (`"lead_type": "line"` forces lines, `"lead": 0` disables). `contour` side `outside` = profile cut (tool outside the part, inside holes), `inside` = tool inside the outline. Pockets avoid islands/holes. Self-crossing outlines are not supported. Generic Fanuc-style G-code (mm): not a certified post-processor, always simulate first.
Editor button "CAM G-code" (server mode) or `POST /api/gcode`.

## Slicer v0 (FDM, `POST /api/slice`, editor button "Slice (3D print)")

Settings go in a top-level `"print"` object (defaults: layer 0.2, nozzle 0.4, perimeters 2, infill 20 %, 4 bottom/top solid layers, 200 degC / 60 degC, 200x200 bed):
`"print": {"layer": 0.2, "infill": 15, "ids": ["A"]}`. `ids` selects which assembly instances to print (default: all; overlapping instances are
warned about because the shared volume would be printed twice). The model is dropped on the bed centre; output is Marlin/Klipper-style G-code with relative extrusion.
Roofs/floors under and over exposed surfaces are detected by comparing neighbouring layers and filled solid. Supports (off by default): `"print": {"support": true}` adds simple columns under overhangs steeper than `overhang_angle` (50 deg), found on a 0.4 mm raster; settings `support_spacing` (2.5 mm), `support_gap` (0.4 mm sideways), `support_zgap` (1 layer). Bridging and support interface layers: see below. Not supported yet: tree/dissolvable supports, seam control, arc moves. Preview the G-code and check temperatures/retraction before printing.
Outlines are simplified by 0.005 mm. Boolean parts (holes, cuts) are sliced from the tessellated cadquery B-Rep, so they need cadquery installed.

## Post-processors

`"post": "fanuc"` (or `{"dialect": "fanuc", "program": 100, "number": true}`) at the top level, or the dropdown next to the editor's "CAM G-code" button, or `POST /api/gcode?post=grbl`.
Dialects: `generic`, `grbl` (mill/router only, M6 becomes a comment, ends with M2), `mach3`, `linuxcnc` (adds G64 P0.01), `fanuc` (% and O-number per program, N-numbers every 10,
plain uppercase comments, Z home before M30). The motion lines are identical in every dialect (checked by a test). Tool-length offsets (G43), work offsets (G54...)
and tool tables are NOT generated: add them for your machine, and run the program in your controller's simulator first.

## Editor UI, languages and simulation

* **Languages:** English and Persian (right-to-left) via the `EN | فا` button; the choice is remembered. Theme: light/dark (`◐`).
  To add a language, extend the `FA` dictionary at the top of the page script (keys are the English strings).
* **Simulation bar:** play/pause (time keeps running from where it stopped), reset, speed x0.1..x4, and an angle slider to scrub one input-shaft revolution.
* **Meshing check** (button or sidebar card "Simulation"): for every pair of spur gears in the same plane it sweeps one tooth period and reports the centre-distance error and
  the deepest tooth overlap. Gears with an even tooth count must sit half a tooth out of phase: use `"rot":[0,0,"=180/z2*(1-z2%2)"]` (the `%` operator was added to expressions).
  The older fixed `=180/z2` interferes by ~1.8 mm as soon as a gear gets an odd tooth count. Optional `"backlash"` (mm, at the pitch circle) thins the teeth of a gear.

### Gear load analysis (Simulation card)

Top-level `"sim": {"input": "A", "torque": 2, "material": "Steel", "efficiency": 0.98}` (also editable in the card). Torque is propagated along the chain of meshing
gears (`T_out = F_t * r * efficiency` per mesh). For every mesh it reports the tangential/radial force (20 deg pressure angle), the contact ratio, and a Lewis tooth-bending
stress with the velocity factor `Kv = (3.05 + V) / 3.05` (Shigley), compared with a rough allowable stress per material (PLA 20, PETG 18, PA12 20, POM 28, Al6061 60, Steel 150, Brass 50 MPa;
a gear can override with its own `"material"`). This is a STATIC, SIMPLIFIED estimate: no surface (pitting) stress, no dynamic or misalignment factors, no fatigue life, no shaft/bearing loads.
Verify with ISO 6336 / AGMA before relying on it. Gears rigidly keyed to one shaft (compound gears) are not propagated yet.

## AI authoring (prompt -> JSON)

Everything is JSON, so an AI can build and edit models. Two ways, both in the editor's "AI assistant" card:
1. **Copy AI prompt** (works everywhere, no server): copies the full instructions (format, part types, ISO library, gear rules, schema, examples) plus your request and optionally the current model.
   Paste it into any chat AI, paste the JSON answer into the JSON box, press Apply. English or Persian requests both work.
2. **Generate (server)**: with `export ANTHROPIC_API_KEY=...` before `python3 serve.py`, the server calls the model, extracts the JSON, validates it (schema, references, expressions, real geometry) and
   feeds any errors back for up to 2 automatic repairs. The key stays on the server. `JCAD_AI_MODEL` / `JCAD_AI_URL` override the model name / endpoint.
Endpoints: `POST /api/ai {"prompt","doc"}`, `POST /api/validate <doc>`, `GET /api/prompt`. Nothing the model returns is executed: expressions use a safe evaluator.
If you change the format (new part types, schema), run the tests: one of them fails when the prompt embedded in `jcad.html` is out of date.

### Shaft and bearing analysis (Simulation card)

For every shaft (a `turned`/`cylinder` instance) that carries spur gears and sits on >= 2 `bearing` instances on the same axis (same x,y), with a `sim` block present:
bearing reactions in two planes (statically determinate: the OUTER two bearings are the supports), bending moment along the shaft, von Mises stress `sqrt(sb^2 + 3 tau^2)` with
`sb = 32 M / (pi d^3)`, `tau = 16 T / (pi d^3)` (T = largest net gear torque on the shaft, applied along the whole shaft: conservative), static safety factor against a yield value, the deflection
curve by numerical double integration of `M / (E I(z))` over the stepped diameters, the deflection under each gear (heuristic limit 0.01 x module), and the bearing life `L10h = (C/P)^3 * 1e6 / (60 n)` for
standard bearings with a known basic dynamic load rating. Gear forces: tangential `Ft`, radial `Fr` (separating), directions from the line of centres and the rotation senses, which are propagated through the gear train.
`sim.shaft_material` (Steel, Al6061, Brass, PLA, PETG, PA12, POM) sets yield and E; a shaft part can carry its own `"material"`.
Checked against textbook beam formulas (centre load, overhang tip deflection) and an independent statics calculation. Rough static estimate: no keyways/shoulder stress concentration, fatigue,
critical speed, axial loads or bearing preload; the bearing C values are approximate catalogue figures. Verify with the manufacturer's data and a proper shaft calculation before relying on it.

### Dynamics (start-up simulation, Dynamics card)

Top-level `"dyn": {"stall_torque": 0.5, "no_load_rpm": 3000, "load_gear": "B", "load_torque": 0.3, "motor_inertia": 1, "load_inertia": 20, "friction": 0.002, "t_end": 1.5}` (torques N*m, inertias kg*cm2, friction N*m*s/rad; input gear = `sim.input`).
Rigid-body model reduced to the input shaft: `J_eq = sum(J_i * ratio_i^2)` over gears and shafts (inertias from geometry and density: `J = 1/2 rho pi w (R^4 - r^4)` for gears from the pitch circle, exact integral over the stepped profile for shafts),
plus the motor rotor inertia and the load inertia (divided by the squared ratio). DC motor `T_m = T_stall (1 - w/w0)`, load torque reflected with the mesh efficiency, viscous friction, static stall check, RK4 integration.
Reports equivalent inertia, steady speed, start-up time (95%), and the tooth force at the input mesh including the inertia torque (start-up peak vs steady). "Show in 3D" replays the simulated start-up on the model (needs an `rpm` animation on the input gear).
Checked against the analytic exponential response, the steady-state formula and the inertia closed forms. No backlash, shaft elasticity, torsional vibration or varying load.

## Modeling tools and mesh booleans

New primitives: `sphere {r}`, `cone {r1,r2,h}`, `torus {R,r}`, `prism {n,r,h}`. Booleans (`union` / `cut` / `intersect`) now run on meshes in BOTH the editor (JavaScript) and the Python mesh backend, so
holes, merges and pockets show up, print and export STL without cadquery (cadquery stays the exact B-Rep path for STEP). Algorithm: BSP cutting (after csg.js) but local: big faces are tiled only around the tool,
tool fragments are classified inside/outside the WHOLE solid by ray parity (a partial BSP is not a closed boundary), flush faces are resolved by nudging the tool 1e-5 relative, and the Python result is
welded, T-junction-repaired and ear-clipped into a closed mesh. Rule of thumb: let cutting tools poke out of the part.
Editor tool cards (Tools / Extrude / Combine / Hole / Copy & array / Transform; Ctrl/Shift-click selects several parts): create primitives and tubes, extrude rectangle/circle/polygon/slot profiles, drill through/blind/counterbored holes on any axis,
merge/cut/intersect several parts, duplicate, linear and circular arrays, mirror, rotate +-90, centre, drop to ground. Every tool just edits the JSON, so it can also be written by hand or by an AI.
Not yet: fillet / chamfer / shell (they need a B-Rep kernel: cadquery).

## Real data: STL and DXF

* **STL import** (`{"type":"stl","file":"motor.stl","scale":1}`): binary or ASCII, uploaded in the editor (server mode, `POST /api/upload`, files kept in `projects/files`, names restricted, content validated before saving).
  Imported meshes take part in assemblies, boolean cuts (holes in a scanned bracket), the mesh checks and the slicer like any other part. Exact STEP import needs a B-Rep kernel and is not included.
* **DXF import** (editor, works offline): LINE, ARC, CIRCLE, LWPOLYLINE (with bulges) and old POLYLINE/VERTEX entities are chained into closed loops (gap tolerance 0.01 mm after scaling); the largest loop becomes a `sketch_extrude`
  (arcs preserved), circles inside it become holes, circle-only drawings become a cylinder with holes. Open chains and non-circular inner loops are reported and ignored. Scale (e.g. 25.4 for inches) and extrusion depth are in the Real data card.
* **DXF export**: any sketch (LINE/ARC/CIRCLE on layers OUTLINE/HOLES) from the sketch editor or the Real data card; and `POST /api/dxf?ids=A,B&z=3.5` (editor button "Section DXF", server mode) writes the cross-section of any instances at a height as
  closed polylines on layers OUTER/HOLES (circular loops become CIRCLE entities): laser, waterjet and CNC profiles of any part, including boolean and imported ones.

## Corner fillets and chamfers (sketch extrusions)

`sketch_extrude` accepts `"fillets": [{"p": "b", "r": 4}]` and `"chamfers": [{"p": "c", "d": 3}]` (point ids of corners). They are applied AFTER the constraint solver, so the part stays parametric
(change the width and the rounded corners follow). Both adjacent lines must be straight; the cut-back is clamped to half of the shorter neighbouring edge (a radius that is too big gives a stadium,
never a broken outline), and edges eaten up by their corner cut-backs disappear. Concave corners are filleted too (material is added). The same geometry feeds the viewer, the mesh/STL/slicer backend,
the cadquery STEP backend, CAM (rounded outlines are cut with G02/G03 arcs) and DXF export. Editor: sketch toolbar (select a corner point, then Fillet / Chamfer / Unround, radius field next to them) and the Extrude card
(Round all corners / Chamfer all corners / Remove rounding / Round box edges, which turns a box into a rounded sketch extrusion). Fillets on the top and bottom edges of a solid, and shells, need a B-Rep kernel (cadquery) and are not included.

## Top/bottom edge chamfers and fillets (sketch extrusions)

`"edges": {"top": {"kind": "chamfer", "size": 2}, "bottom": {"kind": "fillet", "size": 3}}` on a `sketch_extrude`. The outline (with its 2D corner fillets/chamfers and arcs) is inset step by step with mitred offsets
(vertex count preserved), the rings are joined by strips and the top/bottom caps are ear-clipped, so the result is a closed mesh without any B-Rep kernel; the volume of a chamfered rectangle or of a concave
L-shape matches the closed forms exactly (`(w+h)c^2 - 4c^3/3`, `P c^2/2 - 4c^3/3`), fillets use 16 rings of the quarter circle (within 1 %). Errors are explicit: "sizes overlap" (top + bottom larger than the depth) and
"too large for this outline" (the inset would collapse). Not combined with circle holes (drill them afterwards with a boolean). The STEP backend applies the same edges with cadquery's `.chamfer()`/`.fillet()` on the top/bottom faces (untested here).
Editor: Extrude card (Edge size, Edges: both/top/bottom, Chamfer edges / Fillet edges / Remove edge rounding). Combine with "Round box edges" to get a fully rounded plate.

## Mouse gizmos: move, rotate, resize

Toolbar at the top of the 3D view (or keys W / E / R): **Move** (axis arrows), **Rotate** (three rings, 5 degree snapping, hold Shift for free angles) and **Resize** (yellow handles on the faces/radii of the selected part).
Rotation is measured where the pointer ray meets the ring's own plane, so it is exact under perspective; the world-axis rotation is composed with the instance rotation (Euler XYZ as used by the viewer and the mesh backend), so rotating
an already tilted part about a world axis does what you see. Edge-on rings fall back to the screen angle. Rotations given as expressions are not dragged (edit them in the JSON).
Resize handles: box (6 faces, the opposite face stays put), cylinder/prism (radius, height), cone, sphere, torus, sketch extrusion depth and gear width. A part used by several instances is copied first (`name_u1`), so only the dragged one changes.
Numbers written as expressions (`"=w"`) become plain numbers for the dragged parameter. One drag = one Undo step (0.5 mm steps, Shift for free).

## Slicer: bridging and support interface layers

* **Bridging** (`print.bridge`, default on): where a layer hangs in the air (inner region not carried by the layer below, at least 1.6 mm wide) its solid lines are printed along the direction that is anchored on a supported side
  (the candidate direction with the fewest free line ends, then the shortest span), extended `bridge_anchor` mm (default 1) into the supported area wherever that stays inside the part, at `bridge_speed` (25 mm/s) and `bridge_flow`
  (extrusion multiplier, 1.0), marked `;TYPE:BRIDGE`; the fan is switched on for bridges in the first layers. The header shows `bridge=on bridged_layers=N`. Layers above a bridge are carried by it and print normally.
  Pillars 30 mm apart: lines run across the gap along the pillar axis, never along the free direction; a cantilever gets lines starting on its one support.
* **Support interface** (`print.support_interface`, 0..10 layers, default 0): the top layers of every support column under an overhang are printed as dense lines (`;TYPE:SUPPORT-INTERFACE`) instead of the sparse pattern, for a smoother underside.
Bridging is geometry-driven and untested on a real printer: check speed, flow and cooling for your material.

Editor: the **Print settings** card (layer height, nozzle, perimeters, infill, speed, support on/off, support interface layers, overhang angle, bridging on/off, bridge speed/flow/anchor) writes the `print` block of the JSON;
an empty or invalid field removes the key (back to the slicer default). The Slice button in that card is the same as the toolbar's (server mode).

## Mouse and keyboard (3D view)

Press `?` (or the keyboard button at the top right of the view) for the in-app list. Mouse: left-drag orbits, right/middle-drag or Alt+drag pans, wheel zooms (clamped 5..3000), click selects, Shift/Ctrl+click adds to the selection,
double-click opens the sketch of a sketch part or frames the part, and dropping an `.stl` or `.dxf` file on the view imports it. Keyboard: W/E/R tool modes, arrows (X/Y) and PgUp/PgDn (Z) nudge 1 mm (Shift 10, Alt 0.1, one undo step for a burst),
Delete, Ctrl+D duplicate, Ctrl+A select all, Esc deselect or close the sketch, Ctrl+Z / Ctrl+Y (or Ctrl+Shift+Z) undo/redo, F frame selection, Home frame all, 1/3/7/0/9 front/right/top/iso/back, Space play/pause.
Shortcuts are ignored while typing in a field. Deleting an instance also removes it from animation targets (a hand-edited animation naming a missing instance is ignored). See `ROADMAP.md` for what comes next.

## Sketch editor: snapping, keys, typed dimensions

* **Snap** (toolbar toggle, key `S`, grid size field): while dragging a point the pointer position snaps to an existing point, then to the x/y of another point (orange dashed guide lines), then to the grid (default 1 mm). Hold Shift to drag freely.
  The grid is drawn when it has at most 90 lines per axis; the cursor coordinates are shown in the toolbar.
* **Keys** (sketch open, 1-2 points selected): `H` horizontal, `V` vertical, `C` coincident, `D` distance (opens the typed dimension at once), `Delete` removes the selected points, arrows nudge the selected point by the grid step (Shift x10, Alt x0.1),
  `Esc` clears the selection, then closes the sketch; Ctrl+Z / Ctrl+Y also refresh the sketch.
* **Delete** semantics: a corner between two straight lines is merged into one line (at least 3 sides remain; arcs must be turned into lines first), an arc midpoint turns the arc into a line, a circle centre removes the circle; constraints and rounded corners that referred to the point are dropped.
* **Typed dimensions**: click a blue dimension (or a circle's `R..` label) to edit it in place (Enter commits, Esc cancels).
* **Add a corner**: double-click a straight line (not within 2 % of its ends) to insert a vertex there.
Limits: a sketch is one outer loop plus circle holes; several loops, mirror/offset/trim need a multi-loop sketch format (see ROADMAP.md).

## Multi-loop sketches: hole loops and drawing with the mouse

A `sketch_extrude` now takes any number of **hole loops**: `"holes": [[["h1_1","h1_2"],["h1_2","h1_3"],...], ...]` (same line/arc syntax as `lines`; the points live in `points` and can be dimensioned and constrained like any other) next to the circle holes (`circles`).
Corner fillets/chamfers (`fillets`, `chamfers`) apply to every loop, top/bottom `edges` follow the hole edges too (they grow), and all of it works in the mesh backend (STL, slicer, CAM), the editor, DXF export/import and, best effort, the cadquery STEP backend.
Circle holes were cadquery-only before; they are 48-gons in the mesh backend. Holes are validated: they must lie inside the outline, stay simple and neither touch nor contain each other (`a hole touches or crosses the outline`, `... lies outside ...`, `... inside another hole`, `a loop of the sketch crosses itself`).
Under the hood (`jcad/loops.py`, same maths in the page): every loop is a stack of mitred insets, the caps are triangulated by bridging each hole into the outline and ear clipping; the volumes of plates with rectangular, rounded, arc, circular and chamfered holes match the closed forms.

Editor: in the sketch toolbar the buttons **Rect hole / Polygon hole / Circle hole** (keys `R` / `P` / `O`) draw with the mouse: rectangle = two corners (kept rectangular by horizontal/vertical constraints), polygon = click points and close by clicking the first one or pressing Enter, circle = centre and a point on it.
Points snap to the grid, to points and to alignment guides (Shift = free), an orange dashed preview follows the pointer, an invalid hole is refused with a message and changes nothing, `Esc` cancels the draft, then the tool. `X` or "Remove hole" deletes the whole hole of the selected point;
deleting a corner of a 3-sided hole removes the hole, double-click on a hole edge adds a corner. DXF: non-circular inner loops are now imported as `holes` (they used to be ignored); the sketch DXF export writes them on layer HOLES.
Alignment guides reach a third of the point-snap distance. Not yet: several outer loops (islands), mirror, offset and trim, construction lines, drawing the outline itself (see ROADMAP.md).

## Drawing the outline and slot holes with the mouse

* **New sketch** (Extrude card): creates a placeholder sketch, opens the sketch editor and starts the **Outline** tool (also toolbar button / key `L`): click the corners, close by clicking the first point or pressing Enter. The new outline
  replaces the old one (its points, constraints and rounded corners are dropped); holes and circles are kept and must still lie inside, otherwise the change is refused and nothing is modified. Turn a side into an arc with the existing arc button.
* **Slot hole** (button / key `T`): first centre, second centre, then a click that sets the width (distance of the click from the centre line). The hole is two lines and two semicircles (arcs), checked like every other hole.
* Keys in the sketch: `R` rectangle hole, `P` polygon hole, `O` circle hole, `T` slot hole, `L` outline, `X` remove the hole of the selected point, `Enter` closes a polygon/outline, `Esc` cancels the draft, then the tool.

## Slots as features, arcs while drawing, sketch zoom and pan

* **Slot holes** are now parametric features like circles: `"slots": [{"a": "s1a", "b": "s1b", "r": 4}]` (two centre points in `points`, a radius); the hole is the stadium around the segment between the centres
  (two straight sides and two 24-segment semicircles in the mesh backend). The centres are ordinary points, so they can be dimensioned and constrained, and dragging a centre moves or stretches the slot; the radius is edited in place (click the `R..` label)
  or in the list. Works in the mesh backend, CAM, editor, the cadquery backend (`slot2D`, untested here) and DXF (two ARCs + two LINEs on layer HOLES; they come back as a hole loop).
* **Arcs while drawing** (Outline `L` and Polygon `P` tools): press `A` and the next segment is a **three-point arc** (click its end, then a point on the arc); press `G` and it is a **tangent arc** (continues the direction of the previous segment, click the end point; refused when the end lies on the tangent line or there is no previous segment).
  Press the key again to go back to straight; the preview follows the pointer. The arc midpoints become ordinary points (`om..`, `hm..`).
* **Sketch view**: the wheel zooms around the pointer (marker and snap sizes follow), right/middle-drag or Alt+drag pans, `F` fits all points. New sketches start with a 200 x 150 mm view.
Not yet: islands (several outer loops), mirror/offset/trim, construction lines, symmetry/parallel/equal constraints (the solver knows horizontal, vertical, coincident, distance and fix).

## More sketch constraints (parametric design)

Besides `fix`, `horizontal`, `vertical`, `coincident` and `distance` the solver (Python `jcad.sketch`, and the same equations in the page) knows, for lines given by their end points:
`["parallel",a,b,c,d]`, `["perpendicular",a,b,c,d]`, `["equal",a,b,c,d]` (equal length), `["midpoint",m,a,b]`, `["online",p,a,b]` (p on the line through a and b) and `["symmetric",a,b,c,d]` (a and b mirror images about the line through c and d).
Angles are handled as sin/cos x 10 so lines of any length behave; the Python and JavaScript solvers agree to 1e-3 mm on five reference sketches.
Editor: click a **line** to select it (orange; at most two, click again to deselect, Esc clears; arcs are not selectable), pick the points as before, then use the buttons or keys: `1` parallel (2 lines), `2` perpendicular (2 lines), `3` equal (2 lines),
`4` midpoint (1 point + 1 line), `5` point on line (1 point + 1 line), `6` symmetric (2 points + the axis line). Every new constraint is trial-solved first: a conflicting one is refused with a message and nothing is stored; an identical one is not added twice.
The rectangle that the "Rect hole" tool draws stays rectangular because it carries horizontal/vertical constraints; add `distance` or `equal` constraints to freeze its size.

## Arc, circle and tangent constraints, constraint markers

New constraints (solvers in Python and in the page agree on ten reference sketches): `["radius",a,b,m,value]` (radius of the arc through a, b and its middle point m), `["tangent_arc",x,e,f,m]` (the line x-e is tangent at e to the arc through e, f, m),
`["tangent_arcs",e,f1,m1,f2,m2]` (two arcs touching at the shared end point e), `["tangent_line_circle",a,b,centre]` and `["tangent_circles",c1,c2,"ext"|"int"]` (circles are the `circles` entries, referred to by their centre point; the radius is the circle's current radius, so
editing it keeps the tangency); concentric circles are simply `["coincident",centre1,centre2]`.
Editor: arcs (their curve) and circles (their ring) are selectable like lines, then `7` / button Tangent (line+arc, arc+arc, line+circle or circle+circle; the shared end point is found automatically, ext/int for two circles is chosen from the current distance),
`8` / Radius (one arc; the current radius is stored and its label `R..` opens for editing), `9` / Concentric (two circles). Constraints are drawn on the sketch as small purple marks (H, V, fix anchor, parallel, perpendicular, equal, midpoint, point on line, symmetric, T for tangent), radius and distance labels are blue and clickable.

## Sketch modify tools: offset, mirror, patterns

Toolbar row of the sketch editor (inputs next to the buttons: Offset distance, Count, Step X/Y, Angle):
* **Offset to hole**: the outline offset inwards by the distance becomes a new hole loop, i.e. a wall of that thickness (a frame/pocket outline). Exact for lines and arcs (arcs keep their centre, radius +/- d; joints are line/line, line/circle or circle/circle intersections nearest to the old corner).
* **Offset outline**: replaces the outline by its offset (positive = smaller, negative = larger); holes must still fit inside; the old outline points and their constraints are dropped.
* **Mirror**: select an axis line (or any line of the sketch), optionally a point of one hole; the hole (or all holes, circles and slots when no point is selected) is copied to the other side and every pair of points is tied with a `symmetric` constraint, so the copy follows when the original is edited.
* **Linear pattern**: the hole of the selected point is copied Count - 1 times, step X/Y apart. **Circular pattern**: select the pattern centre first, then a point of the hole; Count copies spread over Angle degrees (360 = full circle, otherwise first and last copy at the ends).
Every operation is validated on a copy first (new holes must stay inside the outline and not touch or contain each other; an offset that would invert an edge is "offset too large") and one Undo reverts it. Coordinates created by these tools are rounded to 0.1 micrometre.
Not included: trim/extend (the sketch model is one outline plus holes, so there is nothing to trim yet) and outline mirroring; see ROADMAP.md.

## Sketch toolbar tabs

The sketch toolbar is grouped into three tabs under an always-visible header (Snap, Grid, cursor position, DXF, Close, status message):
**Draw** (split line, arc/line, add circle, rectangle / polygon / circle / slot hole, outline, remove hole), **Constrain** (horizontal, vertical, coincident, distance, parallel, perpendicular, equal, midpoint, point on line, symmetric, tangent, radius, concentric)
and **Modify** (offset to hole / offset outline, mirror, linear and circular pattern with their Count / Step / Angle inputs, corner radius with fillet, chamfer, unround). The keyboard shortcuts open the tab that owns them (R P O T L -> Draw, H V C D and 1..9 -> Constrain) and every button shows its key as a tooltip.

## Islands: several outer loops in one sketch

`"islands": [[["i1_1","i1_2"],...], ...]` are extra outer loops of a `sketch_extrude` (same line/arc syntax as `lines`): the part is the main outline plus its islands, extruded together (they are separate bodies of the same part).
Holes, circles and slots belong to the outline that contains them; outlines must not touch, cross or contain each other (`an island touches or crosses another outline`, `an island cannot lie inside another outline`). Corner fillets/chamfers and the top/bottom `edges` apply to every outline.
The mesh backend (STL, slicer), editor, DXF (islands are exported on layer OUTLINE; separate non-nested closed loops of an imported DXF become islands, loops inside an island become its holes) and cadquery (best effort) support them.
**CAM milling** cuts every outline in ONE program by default (header, tool change and spindle start once, a comment `( outline n of N )` before each outline, the tool retracts to safe Z and rapids across, one `M05 M30` at the end; holes of each outline are respected); the job option `"combine": false` gives one program per outline (`<part>_outline1`, `<part>_outline2`, ...) instead; all post-processor dialects keep the combined program; the sketch is validated first exactly like for the mesh backend. `cam.regions(s)` returns the outlines, `cam.region(s)` is kept for single-outline parts and refuses islands. Editor: key `I` / "Island" (Draw tab) draws one like a polygon (corner clicks, `A` / `G` for arcs, Enter or the first point closes);
`X` on a point of an island removes the whole island, deleting a corner of a 3-sided island removes it too; replacing the outline (Outline tool or Offset outline) keeps the islands. Offset to hole, mirror and the patterns work on the main outline and the holes only.

## Extend / trim to a line, and the modify tools on islands

* **Extend to line** (Modify tab): select two straight lines, the FIRST is moved: its endpoint nearer to the intersection of the two (infinite) lines slides along the line to that intersection and is tied to the target line with an `online` constraint, so it stays there when the sketch changes.
  This extends a line that is too short and trims one that is too long (the intersection can lie before or beyond the end). Parallel lines are refused, and so is a result that would make the sketch invalid (crossing loops, holes outside); one Undo restores the corner.
* **Offset / Mirror / Patterns on islands**: select a point of an island first. *Offset to hole* then makes the inner wall contour of that island, *Offset outline* shrinks or grows that island, *Mirror* and *Linear/Circular pattern* copy the island (mirror ties every point pair with a `symmetric` constraint) and
  copies are validated like islands (they must not touch the plate or another island: `an island touches or crosses another outline`). Mirror without a selected point mirrors all holes AND all islands.

## Add / cut shapes: 2D union and difference of outlines

Draw tab: **Add rect** (`Shift+U`), **Add shape** (`U`), **Cut rect** (`Shift+K`), **Cut shape** (`K`): draw a rectangle (two corners) or a polygon (click the corners, close with the first point or Enter) and it is merged into the outline (union) or taken out of it (difference).
Overlapping outlines become one outline, a cut across an edge makes a notch, a cut through the whole plate splits it into the main outline plus islands, a cutter that lies fully inside leaves a hole loop, a shape that does not touch the plate is added as an island, and a shared edge disappears (collinear vertices merge).
How: every edge of the outlines and of the shape is split at all intersections, each piece is kept or dropped by testing its midpoint (inside/outside the other region; coincident pieces by direction), and the kept pieces are chained into loops (right-most turn at touching vertices); exact for straight edges, results are validated like any sketch.
Rules: the outlines must be straight without rounded corners (`fillets`/`chamfers`) and the shape straight too (arcs `A`/`G` are refused while drawing it); the shape must not touch a hole (circle, slot, hole loop): move it or delete the hole first (`the shape overlaps a hole...`); a cut that would remove everything or touches nothing is refused.
The old outline points and their constraints are replaced (a `fix` is added), holes, circles, slots stay, one Undo reverts. Python and the page build the same solid from the result (checked by volume).

## Boolean shapes with arcs, circles and intersection (Boolean tab)

The add / cut tools moved to their own **Boolean** tab and now handle arcs: outlines may contain arcs, shapes may contain arcs (`A` three-point / `G` tangent while drawing), circles are shapes too, and a third operation exists:
**Add** (union), **Cut** (difference) and **Intersect** (keep only what lies inside the shape; `Y`, `Shift+Y` for a rectangle) with *rect*, *shape* (polygon with optional arcs) and *circle* variants (`U`/`K`/`Y` polygon, `Shift+U/K/Y` rectangle, circles by their buttons).
The engine works on segments (lines and circular arcs): all edges are split at every intersection (line-line, line-arc, arc-arc, tangent touches, collinear / concentric overlaps), each piece is kept or dropped by its midpoint, coincident pieces by direction, and the kept pieces are chained into loops; consecutive collinear lines and consecutive arcs of the same circle are merged,
so the result keeps true arcs (areas are exact: half discs, the lens of two circles `2r²acos(d/2r) - d/2 sqrt(4r²-d²)`, ...). Loops that are a full circle inside the outline become `circles` entries (parametric circle holes) instead of arc loops.
Rounded corners (`fillets`/`chamfers`) are *baked* into real arcs before the operation (the rounding stops being parametric). Holes: a hole swallowed by the shape (or lying outside the new outline) is removed, a hole whose edge crosses the shape is refused (`the shape overlaps a hole: ...`);
a cut that touches nothing, removes everything or an intersection that is empty is refused. Python and the page build the same solid from the result.

## Holes take part in the boolean

The add / cut / intersect tools act on the *material* (outlines minus holes). A hole (circle, slot or hole loop) that the shape's edge crosses, or that the shape fully covers, becomes part of the operation: a cut overlapping a hole produces ONE merged hole
(two overlapping circles become the exact union loop), an add that covers a hole fills it, an intersect keeps a hole that lies inside the shape, a slot crossed by a cutter merges into the cut. Holes the shape does not touch stay exactly as they were (circles stay circles, slots stay slots, loops stay loops).
A shape that lies entirely inside a hole is refused (`the shape lies inside a hole`: it would be an island inside a hole). Merged holes come back as hole loops with true arcs; a merged result that is a single full circle becomes a `circles` entry again.

## Islands inside holes (ring plates with a pin)

An island may now stand inside a hole of the outline it is nested in (a plate with a window and a pin in the window, or a pin with its own hole and an even smaller island inside, any depth). Rules: every hole belongs to the INNERMOST outline that contains it, a nested outline must lie fully inside one hole of its parent
(otherwise `an island cannot lie inside another outline`), and nothing may touch or cross. The mesh/STL/slicer backend, the page, DXF (the nesting depth decides: even depth = outline, odd = hole; a DXF circle that sits in a hole region becomes a round island of two arcs),
the editor (the Island tool accepts a spot inside a window, refuses plate material) and CAM (the pin is its own outline: contour around it, pocket handled per outline, all in the combined program) support it. Boolean shapes may not lie inside a hole (`the shape lies inside a hole`), so a nested island cannot be cut with the boolean tools; edit or redraw it.

## Parametric booleans (`booleans`)

Add / Cut / Intersect no longer have to rewrite the outline: with **Parametric** on (Boolean tab, default) the operation is stored as `"booleans": [{"op": "diff", "rect": ["B1_1", "B1_2"]}, {"op": "union", "circle": {"c": "B2_c", "r": 8}}, {"op": "intersect", "poly": ["B3_1", "B3_2", "B3_3"], "arcs": {"1": "B3_m2"}}]`;
the shape's corners / centre / arc midpoints are ordinary points in `points` (they appear on the sketch, can be dragged, nudged with the arrow keys, dimensioned and constrained, the radius is edited in the list or by typing) and the base outline, islands, holes, circles, slots and rounded corners stay untouched.
Every build evaluates the base geometry and then the booleans IN ORDER on the whole material region with the same engine as the baked tools (lines and arcs, exact areas; rounded corners become real arcs for the evaluation): `jcad/boolops.py` in Python and the page produce identical components and areas (checked on seven sketches), STL / slicer / CAM (one program per evaluated outline, arcs tessellated) / DXF (the evaluated result with its true arcs) all use the result.
On the sketch the result is drawn as a green outline with a light fill, the shapes as orange dashed outlines, and the list at the bottom shows every boolean with a delete button (X on a shape point removes the boolean too). **Bake** mode (click the Parametric button again) applies the operation to the outline itself as before (holes merge into real loops, islands appear, ...).
Limits: a boolean that changes nothing is refused (`the shape does not touch the outline`), nested islands cannot be edited by a boolean, the order of operations matters and cannot be rearranged in the UI yet, and offset / mirror / patterns act on the base geometry, not on the evaluated result.

## Boolean list: order, enable/disable, Bake all

The list at the bottom of the sketch (one row per entry of `booleans`) has a checkbox (enable / disable: a disabled operation gets `"off": true` and is skipped by the evaluation in Python and in the page), ▲ / ▼ (change the order, the result changes because the operations are applied one after the other:
add a disc and then cut a strip is not the same as cut the strip and then add the disc), the radius field of circle shapes and ✕ (remove). The Boolean tab has **Bake all**: it evaluates all ENABLED booleans, replaces the outline, islands, holes, circles and slots by the result (full circles become `circles` again, slots become hole loops),
deletes the booleans and their shape points and discards the disabled ones; after baking, offset / mirror / patterns act on the result. A combination that would pinch a region into a figure-eight (a hole touching itself at one point) is refused with `a loop of the sketch crosses itself`.

## Using the drawing tools with a real mouse

* **Two-point tools** (rectangle, circle, slot centres, and their add / cut / intersect versions): click-click works, and so does **press, drag, release** (the release finishes the shape). While the first point is placed the preview follows the pointer.
* **Typed radius**: after placing a circle centre a small `Radius` field appears next to it; type a number and press Enter (Esc cancels). Useful when precision matters.
* **Cancel**: `Esc`, the **right mouse button** or any toolbar button / tab cancels the half-drawn shape (the tool itself stays selected until you click its button again or press Esc a second time).
* **Errors** (a hole crossing the outline, a shape that touches nothing, ...) show in a red status line under the toolbar and the half-drawn shape is kept, so you can click again somewhere else. The status line has a fixed height: the canvas no longer jumps when a message appears.
* **Dragging points** snaps against the geometry as it was when you grabbed the point (points that move together with it no longer attract it; before, a corner of a rectangle hole stuck to its partner corner).
`python3 tests/e2e_browser.py` replays 27 human-like flows (press-drag-release, click-click, typed radius, cancel, zoom/pan then draw, typed dimensions, ...) in a real Chromium with Playwright; it is not part of the offline node/python suite.
