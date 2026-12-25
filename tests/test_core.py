import math, pathlib
from jcad import model
from jcad.expr import evaluate
from jcad.gears import spur_profile
EX = pathlib.Path(__file__).parent.parent / "examples" / "gearbox.jcad.json"

def raises(fn):
    try: fn()
    except Exception: return True
    return False
def test_expr():
    assert evaluate("7%4+180/z*(1-z%2)", dict(z=31)) == 3 and evaluate("180/z*(1-z%2)", dict(z=32)) == 5.625
    assert evaluate("-a*b/c", dict(a=2, b=6, c=4)) == -3
    assert raises(lambda: evaluate("__import__('os')", {}))
def test_resolve_and_validate():
    d = model.load(EX); model.validate(d); r = model.resolve_doc(d)
    assert r["params"]["cd"] == 48 and r["assembly"][1]["pos"][0] == 48
    assert r["animations"][1]["rpm"] == -30
def test_bad_ref():
    d = model.load(EX); d["assembly"][0]["part"] = "nope"
    assert raises(lambda: model.validate(d))
def test_gear():
    assert len(spur_profile(2, 16)) == 16 * 20
    assert max(math.hypot(*p) for p in spur_profile(2, 16)) <= 2 * 16 / 2 + 2 + 1e-9
if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
