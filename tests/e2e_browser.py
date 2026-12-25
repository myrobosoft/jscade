"""Human-like end-to-end checks of the sketch tools in a real browser (Playwright + Chromium): press-drag-release, click-click, typed radius, cancel.
Run by hand:  python3 tests/e2e_browser.py   (needs `pip install playwright` and a Chromium; three.js is replaced by a stub, so only the 2D sketch is exercised)."""
import pathlib, sys
STUB = """const mk=()=>new Proxy(function(){},{get:(t,k)=>k===Symbol.toPrimitive?()=>0:k==="children"?[]:mk(),set:()=>true,apply:()=>mk(),construct:()=>mk()});
window.THREE=new Proxy({},{get:(t,k)=>k==="WebGLRenderer"?function(){return {domElement:document.createElement("canvas"),setSize(){},setPixelRatio(){},render(){}}}:k==="Vector3"?class{constructor(x,y,z){this.x=x||0;this.y=y||0;this.z=z||0}clone(){return this}copy(){}set(){}setComponent(){return this}getComponent(){return 0}add(){return this}multiplyScalar(){return this}project(){return this}}:mk()});"""
PAGE = next(p for p in (pathlib.Path(__file__).parent.parent / "jcad.html", pathlib.Path(__file__).parent.parent.parent / "jcad.html") if p.exists())
def main():
    from playwright.sync_api import sync_playwright
    fails = []
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1360, "height": 900}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.route("**/three.min.js", lambda r: r.fulfill(body=STUB, content_type="application/javascript")); pg.route("**/fonts.googleapis.com/**", lambda r: r.abort())
        def fresh():
            pg.goto(PAGE.as_uri()); pg.wait_for_timeout(500)
            pg.evaluate("document.querySelector('[data-card=\"Extrude\"]').open=true;TV.w=60;TV.h=40"); pg.click("[data-tool=extrude]"); pg.wait_for_timeout(200); pg.click("[data-sk]"); pg.wait_for_timeout(300)
            pg.evaluate("skSetVb([-45,-30,100,60]);skRender()"); pg.wait_for_timeout(80)
            bb = pg.locator("#sk svg").bounding_box(); vb = pg.evaluate("sk.vb")
            def px(x, y):
                W, H = bb["width"], bb["height"]; s = min(W / vb[2], H / vb[3]); ox = bb["x"] + (W - vb[2] * s) / 2; oy = bb["y"] + (H - vb[3] * s) / 2
                return ox + (x - vb[0]) * s, oy + (-y - vb[1]) * s
            return px
        def sp(): return pg.evaluate("JSON.parse(JSON.stringify(doc.parts[sk.key]))")
        def check(name, cond, info=""):
            print(("ok   " if cond else "FAIL ") + name + (("  " + str(info)) if (info and not cond) else "")); 
            if not cond: fails.append(name)
        def click(px, x, y): pg.mouse.move(*px(x, y)); pg.mouse.down(); pg.mouse.up(); pg.wait_for_timeout(40)
        def drag(px, a, c, steps=10): pg.mouse.move(*px(*a)); pg.mouse.down(); pg.mouse.move(*px(*c), steps=steps); pg.mouse.up(); pg.wait_for_timeout(60)
        tool = lambda n: pg.click(f"[data-sktool={n}]")
        # --- circle hole
        px = fresh(); tool("circle"); click(px, 0, 0); pg.mouse.move(*px(5, 3), steps=6); click(px, 6, 0); check("circle hole: click, move, click", len(sp().get("circles", [])) == 1 and sp()["circles"][0]["r"] == 6)
        px = fresh(); tool("circle"); drag(px, (0, 0), (6, 0)); check("circle hole: press-drag-release", len(sp().get("circles", [])) == 1 and sp()["circles"][0]["r"] == 6, sp().get("circles"))
        px = fresh(); tool("circle"); click(px, 0, 0); pg.keyboard.type("5"); pg.keyboard.press("Enter"); pg.wait_for_timeout(80); check("circle hole: typed radius", len(sp().get("circles", [])) == 1 and sp()["circles"][0]["r"] == 5, sp().get("circles"))
        px = fresh(); tool("circle"); click(px, 25, 0); click(px, 40, 0); err = pg.evaluate("!!document.querySelector('#sk [style*=\"c0392b\"]')")
        check("circle hole across the edge: red banner, draft kept", err and pg.evaluate("!!sk.draft") and not sp().get("circles"), pg.evaluate("sk.msg")); pg.keyboard.press("Escape"); check("Esc cancels the draft", not pg.evaluate("!!sk.draft"))
        px = fresh(); tool("circle"); click(px, 0, 0); pg.mouse.move(*px(8, 2), steps=4); pg.mouse.click(*px(8, 2), button="right"); pg.wait_for_timeout(60); check("right mouse button cancels the draft", not pg.evaluate("!!sk.draft") and pg.evaluate("sk.tool") == "circle")
        px = fresh(); tool("circle"); click(px, 0, 0); pg.click("[data-sktab=constrain]"); pg.wait_for_timeout(60); check("a toolbar tab cancels the draft", not pg.evaluate("!!sk.draft") and pg.evaluate("sk.tab") == "constrain")
        # --- rectangle hole
        px = fresh(); tool("rect"); click(px, -10, -8); pg.mouse.move(*px(5, 4), steps=5); click(px, 10, 8); check("rect hole: click-click", len(sp().get("holes", [])) == 1)
        px = fresh(); tool("rect"); drag(px, (-10, -8), (10, 8)); check("rect hole: press-drag-release", len(sp().get("holes", [])) == 1, sp().get("holes"))
        # --- slot
        px = fresh(); tool("slot"); drag(px, (-10, 0), (10, 0)); click(px, 10, 4); check("slot: drag the two centres then click the width", len(sp().get("slots", [])) == 1, pg.evaluate("sk.msg"))
        px = fresh(); tool("slot"); click(px, -10, 0); click(px, 10, 0); click(px, 10, 4); check("slot: click-click-click", len(sp().get("slots", [])) == 1)
        # --- polygon hole, outline, island
        px = fresh(); tool("poly"); [click(px, *pt) for pt in [(-10, -5), (10, -5), (0, 8)]]; pg.keyboard.press("Enter"); pg.wait_for_timeout(60); check("polygon hole closed with Enter", len(sp().get("holes", [])) == 1)
        px = fresh(); tool("poly"); [click(px, *pt) for pt in [(-10, -5), (10, -5), (0, 8), (-10, -5)]]; check("polygon hole closed by the first point", len(sp().get("holes", [])) == 1)
        px = fresh(); tool("outline"); [click(px, *pt) for pt in [(-20, -10), (20, -10), (24, 10), (-24, 10), (-20, -10)]]; check("new outline", len(sp()["lines"]) == 4 and pg.evaluate("sk.msg") == "outline replaced", pg.evaluate("sk.msg"))
        px = fresh(); tool("island"); [click(px, *pt) for pt in [(34, -8), (44, -8), (44, 8), (34, 8), (34, -8)]]; check("island", len(sp().get("islands", [])) == 1, pg.evaluate("sk.msg"))
        # --- Boolean tab
        px = fresh(); pg.click("[data-sktab=bool]"); tool("cut_circle"); drag(px, (30, 0), (38, 0)); check("cut circle by dragging (parametric)", len(sp().get("booleans", [])) == 1, pg.evaluate("sk.msg"))
        px = fresh(); pg.click("[data-sktab=bool]"); tool("cut_rect"); drag(px, (20, -5), (40, 5)); check("cut rect by dragging", len(sp().get("booleans", [])) == 1, pg.evaluate("sk.msg"))
        px = fresh(); pg.click("[data-sktab=bool]"); tool("uni_circle"); click(px, -30, 0); pg.keyboard.type("9"); pg.keyboard.press("Enter"); pg.wait_for_timeout(80); check("add circle with a typed radius", len(sp().get("booleans", [])) == 1 and sp()["booleans"][0]["circle"]["r"] == 9, sp().get("booleans"))
        px = fresh(); pg.click("[data-sktab=bool]"); tool("int_rect"); drag(px, (-20, -10), (20, 10)); check("intersect rect by dragging", len(sp().get("booleans", [])) == 1, pg.evaluate("sk.msg"))
        px = fresh(); top0 = pg.locator("#sk svg").bounding_box()["y"]; tool("rect"); click(px, -10, -8); top1 = pg.locator("#sk svg").bounding_box()["y"]; check("the canvas does not jump when a status message appears", abs(top0 - top1) < 0.5, (top0, top1))
        # --- editing: drag a point, constraints from clicked points, typed dimension, zoom / pan then draw, buttons while a tool is active
        px = fresh(); tool("rect"); drag(px, (-10, -8), (10, 8)); pg.keyboard.press("Escape"); pg.wait_for_timeout(100); before = sp()["points"]["h1_3"]; drag(px, (10, 8), (14, 10), steps=25); after = sp()["points"]["h1_3"]
        check("dragging a hole corner moves it (grid snapped)", abs(after[0] - 14) < 0.51 and abs(after[1] - 10) < 0.51 and after != before, (before, after))
        px = fresh(); click(px, -30, -20); click(px, 30, -20); pg.keyboard.press("d"); pg.wait_for_timeout(120); pg.keyboard.type("50"); pg.keyboard.press("Enter"); pg.wait_for_timeout(120)
        c = sp()["constraints"]; check("two clicked points + D + typed length", any(x[0] == "distance" and abs(x[3] - 50) < 1e-9 for x in c), c)
        px = fresh(); pg.mouse.move(*px(0, 0)); pg.mouse.wheel(0, -400); pg.wait_for_timeout(100); pg.mouse.move(*px(0, 0)); pg.mouse.down(button="right"); pg.mouse.move(px(0, 0)[0] + 60, px(0, 0)[1] + 20, steps=5); pg.mouse.up(button="right"); pg.wait_for_timeout(100)
        bb2 = pg.locator("#sk svg").bounding_box(); vb2 = pg.evaluate("sk.vb")
        def px2(x, y):
            W, H = bb2["width"], bb2["height"]; s = min(W / vb2[2], H / vb2[3]); ox = bb2["x"] + (W - vb2[2] * s) / 2; oy = bb2["y"] + (H - vb2[3] * s) / 2
            return ox + (x - vb2[0]) * s, oy + (-y - vb2[1]) * s
        tool("circle"); drag(px2, (0, 0), (5, 0)); cc = sp().get("circles", []); pt = sp()["points"][cc[0]["c"]] if cc else None
        check("drawing after zoom and pan lands where the cursor is", bool(cc) and abs(pt[0]) < 1.01 and abs(pt[1]) < 1.01 and abs(cc[0]["r"] - 5) < 0.6, (cc, pt))
        px = fresh(); tool("circle"); pg.click("[data-a=snap]"); pg.wait_for_timeout(60); check("toolbar buttons work while a tool is active (Snap toggles)", pg.evaluate("sk.snap") is False and pg.evaluate("sk.tool") == "circle"); click(px, 0, 0.37); check("with Snap off the centre is where you click", abs(pg.evaluate("sk.draft.c[1]") - 0.37) < 0.2, pg.evaluate("sk.draft&&sk.draft.c"))
        px = fresh(); pg.click("[data-sktab=modify]"); pg.fill("[data-tv=od]", "4"); pg.click("[data-mod=offhole]"); pg.wait_for_timeout(120); check("typing an offset then pressing the button", len(sp().get("holes", [])) == 1 and sorted(abs(round(sp()["points"][k][0])) for k in sp()["points"] if k.startswith("h1_")) == [26, 26, 26, 26], (sp().get("points"), pg.evaluate("sk.msg")))
        px = fresh(); pg.click("[data-sktab=draw]"); tool("rect"); drag(px, (-10, -8), (10, 8)); pg.keyboard.press("Escape"); pg.keyboard.press("Control+z"); pg.wait_for_timeout(100); check("undo removes the hole just drawn", len(sp().get("holes", [])) == 0, sp().get("holes"))
        print("page errors:", errs); b.close()
    print("FAILED: " + ", ".join(fails) if fails else "all human-like flows passed"); return 1 if fails else 0
if __name__ == "__main__":
    try: sys.exit(main())
    except ImportError: print("playwright is not installed: skipped")
