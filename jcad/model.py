import json, pathlib
from .expr import resolve
from .stdparts import expand
SCHEMA = pathlib.Path(__file__).resolve().parent.parent / "schema" / "jcad.schema.json"

def load(path): return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))

def validate(doc):
    try:
        import jsonschema
        jsonschema.validate(doc, json.loads(SCHEMA.read_text(encoding="utf-8")))
    except ImportError:
        if not str(doc.get("format", "")).startswith("jcad/"): raise ValueError("bad 'format'")
    ids = [a["id"] for a in doc.get("assembly", [])]
    if len(ids) != len(set(ids)): raise ValueError("duplicate assembly ids")
    for a in doc.get("assembly", []):
        if a["part"] not in doc["parts"]: raise ValueError(f"unknown part '{a['part']}'")
    for an in doc.get("animations", []):
        for t in an["target"]:
            if t not in ids: raise ValueError(f"animation target '{t}' not in assembly")

def resolve_doc(doc):
    env = {}
    for k, v in doc.get("params", {}).items(): env[k] = resolve(v, env)
    out = dict(doc, params=env)
    for key, dflt in (("parts", {}), ("assembly", []), ("animations", [])):
        out[key] = resolve(doc.get(key, dflt), env)
    out["parts"] = {k: expand(v) for k, v in out["parts"].items()}
    return out
