import json, pathlib, tempfile, threading, struct, urllib.request, urllib.error, http.server
from jcad import server
EX = (pathlib.Path(__file__).parent.parent / "examples" / "gearbox.jcad.json").read_bytes()

def call(port, path, data=None, hdr=None, method=None):
    h = {"X-JCAD": "1"} if data is not None else {}; h.update(hdr or {})
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data, h, method=method)
    try:
        with urllib.request.urlopen(req) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()

def test_api():
    server.H.projects = pathlib.Path(tempfile.mkdtemp())
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); port = s.server_port
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        assert json.loads(call(port, "/api/health")[1])["ok"]
        assert call(port, "/api/save?name=gb", EX)[0] == 200
        assert json.loads(call(port, "/api/files")[1]) == ["gb"]
        assert json.loads(call(port, "/api/load?name=gb")[1])["name"] == "Gearbox"
        c, d = call(port, "/api/build?fmt=stl", EX); assert c == 200 and len(d) == 84 + 50 * struct.unpack("<I", d[80:84])[0]
        assert call(port, "/api/save?name=../x", EX)[0] == 400                      # path traversal
        assert call(port, "/api/save?name=gb", EX, {"X-JCAD": "0"})[0] == 403        # missing header
        assert call(port, "/api/health", hdr={"Host": "evil.com"})[0] == 403         # DNS rebinding
        assert call(port, "/api/save?name=a", b'{"format":"jcad/0.1","parts":{},"assembly":[{"id":"x","part":"nope"}]}')[0] == 400
    finally: s.shutdown()
if __name__ == "__main__": test_api(); print("ok test_api")
