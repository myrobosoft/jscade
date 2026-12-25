import json, os, pathlib, threading, urllib.request, urllib.error, http.server
from jcad import ai, model, server
ROOT = pathlib.Path(__file__).parent.parent
GOOD = json.loads((ROOT / "examples" / "fasteners.jcad.json").read_text())
def raises(f, exc=Exception):
    try: f()
    except exc: return True
    return False
def test_extract_json_variants():
    assert ai.extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert ai.extract_json('Sure! Here it is: {"a": {"b": "x } y"}, "c": [1, 2]} hope it helps {') == {"a": {"b": "x } y"}, "c": [1, 2]}
    assert ai.extract_json('{"q": "say \\"hi\\" }"}') == {"q": 'say "hi" }'}
    assert raises(lambda: ai.extract_json("no json here"), ValueError) and raises(lambda: ai.extract_json('{"a": 1'), ValueError)
def test_prompt_contains_the_whole_vocabulary_and_valid_examples():
    p = ai.system_prompt()
    for w in ("spur_gear", "sketch_extrude", "boolean", "hex_nut", "ISO4762", "6205", "=180/z2*(1-z2%2)", "JSON SCHEMA", "VALID EXAMPLES", "Persian"): assert w in p, w
    for ex in p.split("--- example: ")[1:]: assert not ai.check(json.loads(ex.split("---\n", 1)[1].splitlines()[0])), ex[:30]   # every embedded example passes the checker
def test_check_catches_what_ai_gets_wrong():
    bad = lambda f: ai.check(f(json.loads(json.dumps(GOOD))))
    def part(d): d["parts"]["x"] = {"type": "flange"}; return d
    def req(d): del d["parts"]["plate"]["size"]; return d
    def ref(d): d["assembly"][0]["part"] = "nope"; return d
    def key(d): d["colour"] = 1; return d
    def expr(d): d["assembly"][0]["pos"] = ["=oops", 0, 0]; return d
    def teeth(d): d["parts"]["g"] = {"type": "spur_gear", "module": 2, "teeth": 5, "width": 5, "bore": 2}; d["assembly"].append({"id": "g", "part": "g"}); return d
    def empty(d): d["assembly"] = []; return d
    for f, word in ((part, "flange"), (req, "size"), (ref, "nope"), (key, "colour"), (expr, "oops"), (teeth, "teeth"), (empty, "empty")):
        e = bad(f); assert e and word in " ".join(e), (f.__name__, e)
    assert ai.check(GOOD) == [] and ai.check("not a dict") != []
def test_generate_repairs_with_feedback_then_gives_up():
    seen = []
    def fake(system, msgs):
        seen.append([m["content"] for m in msgs])
        return "```json\n" + json.dumps({"format": "jcad/0.1", "parts": {"a": {"type": "flange"}}, "assembly": []}) + "\n```" if len(seen) == 1 else json.dumps(GOOD)
    r = ai.generate("make a bolted plate", call=fake); assert r["attempts"] == 2 and not ai.check(r["doc"])
    assert "flange" in seen[1][-1] and "corrected" in seen[1][-1] and len(seen[1]) == 3                         # the error list was sent back
    assert raises(lambda: ai.generate("x", call=lambda s, m: "{not json"), ai.AIError) and raises(lambda: ai.generate("  ", call=fake), ai.AIError)
    r2 = ai.generate("add a nut", doc=GOOD, call=lambda s, m: (seen.append(m[0]["content"]), json.dumps(GOOD))[1]); assert "CURRENT MODEL" in seen[-1] and "ISO4762" in seen[-1]
def test_server_endpoints_with_a_mock_anthropic_api():
    got = {}
    class Mock(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); got.update(h={k.lower(): v for k, v in self.headers.items()}, b=body)   # header names are case-insensitive
            out = json.dumps({"content": [{"type": "text", "text": "Here you go:\n" + json.dumps(GOOD)}]}).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
        def log_message(self, *a): pass
    mock = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Mock); threading.Thread(target=mock.serve_forever, daemon=True).start()
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H); threading.Thread(target=s.serve_forever, daemon=True).start()
    old = {k: os.environ.get(k) for k in ("ANTHROPIC_API_KEY", "JCAD_AI_URL", "JCAD_AI_MODEL")}
    def post(path, data):
        return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}{path}", json.dumps(data).encode(), {"X-JCAD": "1"})).read()
    try:
        os.environ.pop("ANTHROPIC_API_KEY", None)
        assert json.loads(urllib.request.urlopen(f"http://127.0.0.1:{s.server_port}/api/health").read())["ai"] is False
        try: post("/api/ai", {"prompt": "a plate"})
        except urllib.error.HTTPError as e: assert e.code == 400 and b"ANTHROPIC_API_KEY" in e.read()
        else: raise AssertionError("must fail without a key")
        os.environ.update(ANTHROPIC_API_KEY="sk-test", JCAD_AI_URL=f"http://127.0.0.1:{mock.server_port}/v1/messages", JCAD_AI_MODEL="m-test")
        assert json.loads(urllib.request.urlopen(f"http://127.0.0.1:{s.server_port}/api/health").read())["ai"] is True
        res = json.loads(post("/api/ai", {"prompt": "یک صفحه با پیچ و مهره بساز"})); assert res["attempts"] == 1 and res["doc"]["name"] == GOOD["name"]
        assert got["h"]["x-api-key"] == "sk-test" and got["h"]["anthropic-version"] == "2023-06-01" and got["b"]["model"] == "m-test"
        assert "JSON SCHEMA" in got["b"]["system"] and got["b"]["messages"][0]["content"].startswith("یک صفحه")          # Persian prompt passes through untouched
        assert json.loads(post("/api/validate", GOOD))["errors"] == [] and json.loads(post("/api/validate", {"format": "jcad/0.1"}))["errors"]
        assert urllib.request.urlopen(f"http://127.0.0.1:{s.server_port}/api/prompt").read().decode() == ai.system_prompt()
    finally:
        for k, v in old.items(): (os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v))
        s.shutdown(); mock.shutdown()
def test_page_embeds_exactly_the_current_prompt():
    import re
    page = next((p for p in (ROOT.parent / "jcad.html", ROOT / "jcad.html") if p.exists()), None)
    if not page: return
    lit = re.search(r"const AIP=(\".*?\");\n", page.read_text(encoding="utf-8"), re.S).group(1)
    assert json.loads(lit.replace("<\\/", "</")) == ai.system_prompt(), "editor's embedded AI prompt is stale: regenerate it from jcad.ai.system_prompt()"
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
