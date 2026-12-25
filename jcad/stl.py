"""STL import (binary and ASCII) for real-world parts: {"type":"stl","file":"motor.stl","scale":1}. Files live in <projects>/files (uploaded by the editor)."""
import pathlib, re, struct
FILES = pathlib.Path(__file__).resolve().parent.parent / "projects" / "files"
NAME = re.compile(r"^[\w\-][\w\-. ]{0,98}\.(stl|STL)$")
MAX_BYTES = 60_000_000

def parse(data, scale=1.0, weld=1e-5):
    """bytes -> jcad.backend_mesh.Mesh (vertices welded, degenerate triangles dropped)."""
    from .backend_mesh import Mesh
    tris = []
    n = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else 0
    if len(data) == 84 + 50 * n and n > 0:
        for i in range(n):
            f = struct.unpack_from("<12f", data, 84 + 50 * i); tris.append((f[3:6], f[6:9], f[9:12]))
    else:
        txt = data.decode("utf-8", "replace"); v = [tuple(map(float, m)) for m in re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", txt)]
        tris = [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v) - 2, 3)]
    if not tris: raise ValueError("no triangles found in the STL file")
    m = Mesh(); idx = {}
    def vid(p):
        k = (round(p[0] * scale / weld), round(p[1] * scale / weld), round(p[2] * scale / weld))
        if k not in idx: idx[k] = len(m.v); m.v.append((p[0] * scale, p[1] * scale, p[2] * scale))
        return idx[k]
    for t in tris:
        a, b, c = vid(t[0]), vid(t[1]), vid(t[2])
        if a != b and b != c and a != c: m.t.append((a, b, c))
    return m

def load(name, scale=1.0):
    if not NAME.match(name): raise ValueError(f"bad STL file name '{name}'")
    p = FILES / name
    if not p.is_file(): raise ValueError(f"STL file not found: {name} (upload it in the editor or put it in {FILES})")
    return parse(p.read_bytes(), scale)
