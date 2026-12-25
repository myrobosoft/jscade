import argparse, sys
from . import model

def main(argv=None):
    ap = argparse.ArgumentParser(prog="jcad"); sub = ap.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("serve"); sv.add_argument("--port", type=int, default=8000); sv.add_argument("--dir")
    for n in ("validate", "info", "build"):
        s = sub.add_parser(n); s.add_argument("file")
        if n == "build":
            s.add_argument("--step"); s.add_argument("--stl")
            s.add_argument("--backend", choices=["auto", "cq", "mesh"], default="auto")
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        from .server import serve; serve(a.port, a.dir); return 0
    doc = model.load(a.file); model.validate(doc); r = model.resolve_doc(doc)
    if a.cmd == "validate": print("OK")
    elif a.cmd == "info": print(r["name"], r["params"], f"{len(r['parts'])} parts, {len(r['assembly'])} instances")
    else:
        be = a.backend
        if be == "auto":
            try: import cadquery; be = "cq"
            except ImportError: be = "mesh"
        if be == "mesh":
            if a.step: sys.exit("STEP export needs --backend cq (cadquery); mesh backend writes STL only")
            from . import backend_mesh as b
            if not a.stl: sys.exit("give --stl OUT.stl")
            t = b.triangles(r); b.write_stl(t, a.stl); print(f"mesh backend: {len(t)} triangles -> {a.stl}")
        else:
            from . import backend_cq as b
            b.export(b.assemble(r), a.step, a.stl); print("built (cadquery)")
    return 0
if __name__ == "__main__": sys.exit(main())
