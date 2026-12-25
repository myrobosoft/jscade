"""Local JCAD server (stdlib only): serves the editor + file/build API on 127.0.0.1.
POST endpoints need the custom header X-JCAD (blocks cross-site requests); Host must be localhost."""
import json, os, re, pathlib, tempfile, http.server, urllib.parse
from . import model, backend_mesh

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAME = re.compile(r"^[\w\-]{1,64}$"); MAX = 5_000_000

def has_cq():
    try: import cadquery; return True
    except ImportError: return False

def asset(name):
    for d in (ROOT, ROOT / "html"):
        if (d / name).is_file(): return d / name

class H(http.server.BaseHTTPRequestHandler):
    projects = ROOT / "projects"
    def _send(self, code, body=b"", ctype="application/json", extra=None):
        if isinstance(body, (dict, list)): body = json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
    def _q(self, k, d=""): return urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get(k, [d])[0]
    def _name(self):
        n = self._q("name")
        if not NAME.match(n): raise ValueError("bad name (letters, digits, - _ only)")
        return n
    def _guard(self, post):
        if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"): raise PermissionError("bad host")
        if post and self.headers.get("X-JCAD") != "1": raise PermissionError("missing X-JCAD header")
    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path
        try:
            self._guard(False)
            if p in ("/", "/index.html", "/jcad.html"):
                f = asset("jcad.html")
                return self._send(200, f.read_bytes(), "text/html; charset=utf-8") if f else self._send(404, {"error": "jcad.html not found next to the jcad/ folder"})
            if p == "/three.min.js":
                f = asset("three.min.js")
                return self._send(200, f.read_bytes(), "application/javascript") if f else self._send(404, {"error": "no local three.min.js"})
            if p == "/api/file":
                from . import stl
                n = self._q("name")
                if not stl.NAME.match(n): raise ValueError("bad file name")
                return self._send(200, (stl.FILES / n).read_bytes(), "application/octet-stream")
            if p == "/api/stls":
                from . import stl
                return self._send(200, sorted(f.name for f in stl.FILES.glob("*") if stl.NAME.match(f.name)) if stl.FILES.is_dir() else [])
            if p == "/api/health": return self._send(200, {"ok": True, "cadquery": has_cq(), "ai": bool(os.environ.get("ANTHROPIC_API_KEY"))})
            if p == "/api/prompt":
                from . import ai
                return self._send(200, ai.system_prompt().encode(), "text/plain; charset=utf-8")
            if p == "/api/files": return self._send(200, sorted(f.name[:-10] for f in self.projects.glob("*.jcad.json")))
            if p == "/api/load": return self._send(200, (self.projects / f"{self._name()}.jcad.json").read_bytes())
            self._send(404, {"error": "not found"})
        except PermissionError as e: self._send(403, {"error": str(e)})
        except Exception as e: self._send(400, {"error": str(e)})
    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        try:
            self._guard(True); n = int(self.headers.get("Content-Length", 0))
            if p == "/api/upload":      # raw STL bytes: POST /api/upload?name=part.stl
                from . import stl
                name = self._q("name")
                if not stl.NAME.match(name): raise ValueError("bad file name (letters, digits, - _ . space; must end in .stl)")
                if n > stl.MAX_BYTES: raise ValueError("file too large")
                data = self.rfile.read(n); m = stl.parse(data)              # validates before saving
                stl.FILES.mkdir(parents=True, exist_ok=True); (stl.FILES / name).write_bytes(data)
                xs = [v[0] for v in m.v]; ys = [v[1] for v in m.v]; zs = [v[2] for v in m.v]
                return self._send(200, {"saved": name, "triangles": len(m.t), "bbox": [[min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]]})
            if n > MAX: raise ValueError("body too large")
            doc = json.loads(self.rfile.read(n) or b"{}")
            if p == "/api/validate":
                from . import ai
                return self._send(200, {"errors": ai.check(doc)})
            if p == "/api/ai":      # {"prompt": "...", "doc": optional current document}
                from . import ai
                return self._send(200, ai.generate(doc.get("prompt"), doc.get("doc")))
            model.validate(doc); r = model.resolve_doc(doc)
            if p == "/api/save":
                name = self._name(); self.projects.mkdir(parents=True, exist_ok=True)
                (self.projects / f"{name}.jcad.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
                return self._send(200, {"saved": name})
            if p == "/api/dxf":      # ?ids=A,B&z=3.5 -> cross-section DXF
                from . import dxf
                ids = [i for i in self._q("ids").split(",") if i] or None; z = self._q("z") or None
                fn = re.sub(r"[^\w\-]", "_", str(doc.get("name", "model")))
                return self._send(200, dxf.section_dxf(r, ids, z).encode(), "text/plain; charset=utf-8", {"Content-Disposition": f'attachment; filename="{fn}.dxf"'})
            if p == "/api/slice":
                from . import slicer
                fn = re.sub(r"[^\w\-]", "_", str(doc.get("name", "model")))
                return self._send(200, slicer.slice_gcode(r).encode(), "text/plain; charset=utf-8", {"Content-Disposition": f'attachment; filename="{fn}.gcode"'})
            if p == "/api/gcode":
                from . import cam
                fn = re.sub(r"[^\w\-]", "_", str(doc.get("name", "model")))
                return self._send(200, cam.cam_gcode(r, post=self._q("post") or None).encode(), "text/plain; charset=utf-8", {"Content-Disposition": f'attachment; filename="{fn}.nc"'})
            if p == "/api/meshes":  # tessellated B-Rep of boolean parts, in part-local coordinates
                try: from . import backend_cq as b
                except ImportError: raise ValueError("boolean parts need cadquery (pip install cadquery)")
                out = {}
                for k, s in r["parts"].items():
                    if s["type"] != "boolean": continue
                    v, tr = b.part(s, r["parts"]).val().tessellate(0.05, 0.2)
                    out[k] = {"v": [round(c, 3) for q in v for c in (q.x, q.y, q.z)], "i": [i for t3 in tr for i in t3]}
                return self._send(200, out)
            if p == "/api/build":
                fmt = self._q("fmt", "stl")
                if fmt not in ("stl", "step"): raise ValueError("fmt must be stl or step")
                with tempfile.TemporaryDirectory() as d:
                    f = pathlib.Path(d) / f"out.{fmt}"
                    if fmt == "stl": backend_mesh.write_stl(backend_mesh.triangles(r), str(f))
                    else:
                        try: from . import backend_cq as b
                        except ImportError: raise ValueError("STEP needs cadquery (pip install cadquery)")
                        b.export(b.assemble(r), step=str(f))
                    data = f.read_bytes()
                fn = re.sub(r"[^\w\-]", "_", str(doc.get("name", "model")))
                return self._send(200, data, "application/octet-stream", {"Content-Disposition": f'attachment; filename="{fn}.{fmt}"'})
            self._send(404, {"error": "not found"})
        except PermissionError as e: self._send(403, {"error": str(e)})
        except Exception as e: self._send(400, {"error": f"{type(e).__name__}: {e}"})
    def log_message(self, *a): pass

def serve(port=8000, projects=None):
    if projects:
        H.projects = pathlib.Path(projects).resolve()
    from . import stl; stl.FILES = H.projects / "files"
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"JCAD editor: http://127.0.0.1:{s.server_port}   projects: {H.projects}   (Ctrl+C to stop)")
    try: s.serve_forever()
    except KeyboardInterrupt: pass
