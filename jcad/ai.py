"""AI authoring: natural-language request -> validated JCAD JSON.
The model only ever returns JSON: it is parsed, checked against the schema, references, expressions and real geometry, and errors are fed back for repair.
Nothing the model writes is executed (expressions go through the safe evaluator). Needs ANTHROPIC_API_KEY (env) for in-app generation;
JCAD_AI_URL / JCAD_AI_MODEL override the endpoint and model. `system_prompt()` also works with any other chat AI (copy/paste)."""
import json, os, pathlib, re, urllib.request, urllib.error
from . import model, stdparts, backend_mesh

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_MODEL = "claude-sonnet-5-5"

RULES = """You design mechanical parts and assemblies as ONE JSON document in the JCAD format ("jcad/0.1"). Reply with that JSON object ONLY: no prose, no markdown fences.
The user may write in English or Persian; keep identifiers in English ASCII, the "name" may be in the user's language.

CONVENTIONS: millimetres, degrees, rpm. Z is up. Every primitive is centred on its own origin (box, cylinder, gear, bearing, sketch_extrude are centred in Z; turned parts run along Z with profile [[z, radius], ...], z non-decreasing).
Rotation [rx, ry, rz] in degrees, applied as Rx*Ry*Rz (rz first). Colours are "#rrggbb".

TOP-LEVEL KEYS: format (required, "jcad/0.1"), name, params, parts (required), assembly (required), animations, sim, print, cam, post.
- params: name -> number or expression. Use params for every key dimension so the model can be edited.
- Any number may be an expression string starting with "=": + - * / % ** parentheses, parameter names, pi, sin cos tan sqrt radians degrees ceil floor. Example "=m*(z1+z2)/2".
- parts: name -> part definition. assembly: list of instances {id (unique), part, pos [x,y,z], rot [rx,ry,rz], color}. animations: [{target: [instance ids], rpm}].

PART TYPES (required fields):
- box {size:[x,y,z]}   - cylinder {r,h}   - bearing {id,od,w}
- spur_gear {module, teeth (>=8), width, bore, backlash (optional mm)}  20 degree pressure angle
- turned {profile:[[z,r],...]}  solid of revolution, e.g. stepped shafts
- hex_nut {s (across flats), h, hole}   - stl {file, scale (optional)} an imported real-world mesh from the user's uploaded files (only use a file name the user gave you)   - sphere {r}   - cone {r1, r2, h} (frustum, r2 may be 0 for a point)   - torus {R, r}   - prism {n, r, h} regular n-gon, circumradius r
- std (standard parts): {std:"ISO4762", size:"M6", length:20} socket screw (head up, shank down from z=0, sizes M3 M4 M5 M6 M8 M10 M12);
  {std:"ISO4032", size:"M6"} nut; {std:"ISO7089", size:"M6"} washer; {std:"bearing", size:"6201"} deep groove bearing (623 624 625 626 608 6000 6001 6200 6201 6202 6203 6204 6205)
- boolean {op:"cut"|"union"|"intersect", base:"<part>", tools:[{part:"<part>", pos:[x,y,z], rot:[...]}]}  tool poses are in the base part's own frame; use it for holes, pockets and merging solids (union). Mesh booleans are tolerance based: make cutting tools LONGER than the part so they poke out of both faces; never end a tool exactly flush with a face
- sketch_extrude {points:{id:[x,y]}, lines:[["a","b"],["b","c","m"],...], constraints:[...], circles:[{c:"pointId", r}], depth}
  lines run in a closed loop; a third entry makes a 3-point arc through that mid point; circles are holes. Optional "islands":[[["i1","i2"],...], ...] are extra separate outer loops of the same extrusion (they must not touch or cross each other; an island may stand inside a hole of another outline (a pin in a window); every hole belongs to the innermost outline that contains it). Optional "booleans":[{"op":"union"|"diff"|"intersect","rect":["pA","pB"]} | {"op":...,"circle":{"c":"pC","r":8}} | {"op":...,"poly":["p1","p2","p3"],"arcs":{"1":"pMid"}}] are parametric 2D boolean operations applied in order to the whole material region of the sketch (outline, islands, holes): the shape corners/centre are ordinary points in "points" (they can be dimensioned and moved), arcs are kept exactly (union adds the shape, diff cuts it out, intersect keeps only what lies inside it). Optional "slots":[{a:"pointId",b:"pointId",r:3}] are slot-shaped holes (stadium around the segment between two centre points). Optional "holes":[[["e","f"],["f","g"],...], ...] are extra closed loops (same line/arc syntax, points listed in "points") cut out of the outline; they must lie inside it and not touch each other. Optional "edges":{"top":{"kind":"chamfer"|"fillet","size":2},"bottom":{...}} rounds/bevels the top/bottom edges of the extrusion (also applied to the hole edges). Optional "fillets":[{p:"pointId",r:3}] and "chamfers":[{p:"pointId",d:2}] round or bevel the vertical corner at that point (both adjacent lines must be straight). Constraints: ["fix",a] ["horizontal",a,b] ["vertical",a,b] ["coincident",a,b] ["distance",a,b,value] ["perp",a,b,c,d].
  Constrain the sketch fully (fix one point, then horizontal/vertical/distance) so it cannot drift. Constraints: ["fix",p] ["horizontal",a,b] ["vertical",a,b] ["coincident",a,b] ["distance",a,b,value] and, for lines given by their end points, ["parallel",a,b,c,d] ["perpendicular",a,b,c,d] ["equal",a,b,c,d] (equal length), ["midpoint",m,a,b], ["online",p,a,b] (p on the line through a and b), ["symmetric",a,b,c,d] (a and b mirror images about the line through c and d). For arcs (a third point m on the arc) and circles ({c: centrePointId, r}): ["radius",a,b,m,value], ["tangent_arc",x,e,f,m] (line x-e tangent at e to the arc through e,f,m), ["tangent_arcs",e,f1,m1,f2,m2], ["tangent_line_circle",a,b,centreId], ["tangent_circles",centreId1,centreId2,"ext"|"int"]; concentric circles are ["coincident",centreId1,centreId2].

GEARS MESH ONLY IF: same module, centre distance = module*(z1+z2)/2 along X (or any direction in the same plane), same Z plane. Gear 2 needs the phase rot [0,0,"=180/z2*(1-z2%2)"] when gear 1 has no rotation.
Output speed: rpm2 = -rpm1*z1/z2 (opposite sense). Put the gear and its shaft in the same animation target list.
Optional blocks: sim {input:"<gear instance>", torque (N*m), material:"PLA|PETG|PA12|POM|Al6061|Steel|Brass", efficiency}; print {layer, infill, perimeters, support, ids:[...]}; cam [{op:"lathe"|"contour"|"pocket", part, tool, depth, ap}]; post "generic|grbl|mach3|linuxcnc|fanuc".
Shaft/bearing analysis (when sim is present) needs each gear on a coaxial turned (or cylinder) shaft instance with at least TWO bearing instances on the same axis (same x,y, z positions within the shaft length, gear between them);
use {std:"bearing", size:"608"}-style parts so the bearing life can be computed; sim.shaft_material is Steel|Al6061|Brass|PLA|PETG|PA12|POM.
Time simulation of the drive (start-up): dyn {stall_torque (N*m), no_load_rpm, load_gear (instance id), load_torque (N*m at that gear), motor_inertia (kg*cm2), load_inertia (kg*cm2), friction (N*m*s/rad), t_end (s)};
the input gear is sim.input. Include an animation rpm on the input gear to play the start-up in 3D.

FILE INTERCHANGE (done by the user in the editor, not in the JSON): DXF outlines can be imported as sketch_extrude parts, sketches exported as DXF, any part sectioned to DXF, STL meshes imported as stl parts.

QUALITY RULES: instance ids and part names unique; every instance refers to an existing part; no unknown keys; do not overlap solids unless intended; seat shafts in bearings; keep clearances realistic (>=0.2 mm for 3D printing).
When asked to MODIFY a model, return the COMPLETE updated document, keeping everything that was not mentioned."""

class AIError(Exception):
    pass

def _examples():
    out = []
    for n in ("gearbox", "fasteners", "housing"):
        f = ROOT / "examples" / f"{n}.jcad.json"
        if f.exists(): out.append(f"--- example: {n} ---\n" + json.dumps(json.loads(f.read_text(encoding="utf-8")), separators=(",", ":"), ensure_ascii=False))
    return "\n".join(out)

def system_prompt():
    sc = ROOT / "schema" / "jcad.schema.json"
    schema = json.dumps(json.loads(sc.read_text(encoding="utf-8")), separators=(",", ":")) if sc.exists() else "{}"
    return RULES + "\n\nJSON SCHEMA:\n" + schema + "\n\nVALID EXAMPLES:\n" + _examples()

def extract_json(text):
    """First balanced {...} object in the text (ignores fences/prose; braces inside strings are handled)."""
    s = text.strip(); i = s.find("{")
    if i < 0: raise ValueError("no JSON object found")
    depth = 0; ins = False; esc = False
    for j in range(i, len(s)):
        c = s[j]
        if ins:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': ins = False
        elif c == '"': ins = True
        elif c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try: return json.loads(s[i:j + 1])
                except json.JSONDecodeError as e: raise ValueError(f"invalid JSON: {e}")
    raise ValueError("unterminated JSON object")

def _schema_basic(doc):
    sc = json.loads((ROOT / "schema" / "jcad.schema.json").read_text(encoding="utf-8")); P = sc["$defs"]["part"]; errs = []
    types = P["properties"]["type"]["enum"]; req = {}
    for rule in P["allOf"]: req[rule["if"]["properties"]["type"]["const"]] = rule["then"]["required"]
    for k in doc:
        if k not in sc["properties"]: errs.append(f"unknown top-level key '{k}'")
    for k in ("format", "parts", "assembly"):
        if k not in doc: errs.append(f"missing required key '{k}'")
    for name, p in (doc.get("parts") or {}).items():
        if not isinstance(p, dict) or p.get("type") not in types: errs.append(f"part '{name}': unknown type '{p.get('type') if isinstance(p, dict) else p}' (allowed: {', '.join(types)})"); continue
        for r in req.get(p["type"], []):
            if r not in p: errs.append(f"part '{name}' ({p['type']}): missing '{r}'")
    for i, a in enumerate(doc.get("assembly") or []):
        for r in ("id", "part"):
            if r not in a: errs.append(f"assembly[{i}]: missing '{r}'")
    return errs

def check(doc):
    """List of human-readable problems (empty = the document is valid AND builds)."""
    if not isinstance(doc, dict): return ["the document must be a JSON object"]
    errs = _schema_basic(doc)
    if errs: return errs
    try: model.validate(doc)
    except Exception as e: return [f"schema/reference: {getattr(e, 'message', str(e))[:300]}"]
    if not doc["assembly"]: return ["assembly is empty"]
    try: r = model.resolve_doc(doc)
    except Exception as e: return [f"expression/parameter: {type(e).__name__}: {e}"]
    try: backend_mesh.triangles(r)
    except ValueError as e:
        if "cadquery" not in str(e): errs.append(f"geometry: {e}")          # boolean parts can only be built where cadquery is installed
    except Exception as e: errs.append(f"geometry: {type(e).__name__}: {e}")
    return errs

def call_anthropic(system, messages):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key: raise AIError("ANTHROPIC_API_KEY is not set on the server")
    url = os.environ.get("JCAD_AI_URL", "https://api.anthropic.com/v1/messages")
    body = json.dumps({"model": os.environ.get("JCAD_AI_MODEL", DEFAULT_MODEL), "max_tokens": 8000, "system": system, "messages": messages}).encode()
    req = urllib.request.Request(url, body, {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r: data = json.loads(r.read())
    except urllib.error.HTTPError as e: raise AIError(f"API error {e.code}: {e.read().decode(errors='replace')[:300]}")
    except urllib.error.URLError as e: raise AIError(f"cannot reach the AI service: {e.reason}")
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")

def generate(prompt, doc=None, call=None, max_fix=2):
    call = call or call_anthropic
    if not str(prompt or "").strip(): raise AIError("empty prompt")
    user = str(prompt).strip() + (("\n\nCURRENT MODEL (return the complete modified JSON):\n" + json.dumps(doc, ensure_ascii=False)) if doc else "")
    msgs = [{"role": "user", "content": user}]; errs = []
    for attempt in range(1, max_fix + 2):
        text = call(system_prompt(), msgs)
        try: d = extract_json(text); errs = check(d)
        except ValueError as e: d = None; errs = [f"could not parse the reply as JSON: {e}"]
        if not errs: return {"doc": d, "attempts": attempt}
        msgs += [{"role": "assistant", "content": text}, {"role": "user", "content": "The JSON has problems:\n- " + "\n- ".join(errs) + "\nReturn the complete corrected JSON object only."}]
    raise AIError(f"the model's output is still invalid after {max_fix + 1} attempts: " + "; ".join(errs))
