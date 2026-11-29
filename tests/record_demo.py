"""Record assets/readme/demo.gif from the running app, using cached results only (no LLM calls).

    .venv/bin/python tests/record_demo.py [base_url] [out.gif]

Flow: home page, the arXiv link 1706.03762 pasted and submitted, the loading stages, the highlighted
reader, a hover note, and the reading plan panel. The analyze and status requests are answered in the
browser with the cached Attention result and the pipeline's real stage names, so nothing is fetched
or sent to a model. Frames are screenshots; Pillow writes the GIF (no ffmpeg needed).
"""
import io
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from screenshot import launch  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8770").rstrip("/")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "assets" / "readme" / "demo.gif"
W, H = 1200, 750
LINK = "https://arxiv.org/abs/1706.03762"
STAGES = [  # (stage, progress) as reported by app.py and pipeline/analyze.py
    ("Reading the paper", 0.02), ("Computing section signals", 0.05), ("Finding the main claims", 0.10),
    ("Analyzing 1 Introduction", 0.21), ("Analyzing 3.2 Attention", 0.37), ("Analyzing 3.5 Positional Encoding", 0.52),
    ("Analyzing 5.4 Regularization", 0.68), ("Building the reading plan", 0.85), ("Mapping highlights onto the paper", 0.95),
]


def cached_attention() -> str:
    with urllib.request.urlopen(BASE + "/api/recent?limit=20") as r:
        items = json.load(r)
    doc = next((i["doc_id"] for i in items if i["kind"] == "pdf" and "Attention" in i["title"]), None)
    if not doc:
        raise SystemExit("open the bundled Attention sample once so a cached result exists")
    return doc


class Recorder:
    def __init__(self, page):
        self.pg, self.frames, self.mouse = page, [], None

    def snap(self, ms):
        png = self.pg.screenshot(type="png")
        self.frames.append((png, ms, self.mouse))

    def move(self, x, y, steps=8, ms=40):
        x0, y0 = self.mouse or (W * 0.55, H * 0.55)
        for i in range(1, steps + 1):
            self.mouse = (x0 + (x - x0) * i / steps, y0 + (y - y0) * i / steps)
            self.pg.mouse.move(*self.mouse)
            self.snap(ms)

    def scroll(self, dy, steps=8, ms=60):
        for _ in range(steps):
            self.pg.mouse.wheel(0, dy / steps)
            self.pg.wait_for_timeout(30)
            self.snap(ms)


def cursor(img, pos):
    if not pos:
        return img
    x, y = pos
    d = ImageDraw.Draw(img)
    arrow = [(0, 0), (0, 17), (4.5, 13), (7.5, 20), (10, 19), (7, 12.5), (12.5, 12.5)]
    d.polygon([(x + a, y + b) for a, b in arrow], fill=(255, 255, 255), outline=(20, 20, 20))
    return img


def write_gif(frames, out):
    imgs, durs = [], []
    prev = None
    for png, ms, pos in frames:
        im = cursor(Image.open(io.BytesIO(png)).convert("RGB"), pos)
        if prev is not None and im.tobytes() == prev.tobytes():
            durs[-1] += ms  # merge identical frames
            continue
        imgs.append(im)
        durs.append(ms)
        prev = im
    pal = [im.quantize(colors=160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for im in imgs]
    out.parent.mkdir(parents=True, exist_ok=True)
    pal[0].save(out, save_all=True, append_images=pal[1:], duration=durs, loop=0, optimize=True, disposal=1)
    return len(imgs), sum(durs)


def main():
    doc = cached_attention()
    calls = {"n": 0}
    with sync_playwright() as p:
        b = launch(p)
        ctx = b.new_context(viewport={"width": W, "height": H}, color_scheme="light")
        pg = ctx.new_page()
        pg.add_init_script("try { localStorage.setItem('ph-theme', 'light') } catch (e) {}")
        pg.route("**/api/analyze", lambda r: r.fulfill(status=200, content_type="application/json",
                                                        body=json.dumps({"doc_id": doc, "kind": "pdf"})))

        def status(route):
            i = calls["n"]
            calls["n"] += 1
            if i < len(STAGES):
                s, prog = STAGES[i]
                body = {"status": "running", "stage": s, "progress": prog, "ready": False}
            else:
                body = {"status": "done", "stage": "Done", "progress": 1.0, "ready": True}
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

        pg.route(f"**/api/status/{doc}", status)
        rec = Recorder(pg)

        # home
        pg.goto(BASE + "/")
        pg.wait_for_selector("#home:not(.hidden)")
        pg.wait_for_function("document.fonts.status === 'loaded'")
        pg.wait_for_selector("#recent[data-loaded]", state="attached")
        pg.wait_for_timeout(300)
        rec.snap(1400)
        box = pg.locator("#urlInput").bounding_box()
        rec.move(box["x"] + 60, box["y"] + box["height"] / 2)
        pg.click("#urlInput")
        rec.snap(300)
        pg.fill("#urlInput", LINK)  # pasted in one go
        rec.snap(1100)
        btn = pg.locator("#intake button[type=submit]").bounding_box()
        rec.move(btn["x"] + btn["width"] / 2, btn["y"] + btn["height"] / 2, steps=6)
        rec.snap(250)
        pg.click("#intake button[type=submit]")
        rec.mouse = None

        # loading stages (one status poll every 500 ms)
        pg.wait_for_selector("#loading:not(.hidden)")
        for _ in range(int(len(STAGES) * 2.2)):
            pg.wait_for_timeout(180)
            rec.snap(260)
            if pg.locator("#readerView:not(.hidden)").count():
                break

        # reader
        pg.wait_for_selector(".page .hl", timeout=30000)
        pg.wait_for_function("[...document.images].slice(0,2).every(i => i.complete && i.naturalWidth > 0)")
        pg.wait_for_timeout(300)
        rec.snap(1500)
        target = pg.locator(".page .hl.complex").nth(2)
        y = target.evaluate("e => e.getBoundingClientRect().top + window.scrollY")
        rec.scroll(y - pg.evaluate("window.scrollY") - 330, steps=10, ms=70)
        pg.wait_for_timeout(400)
        rec.snap(500)

        # hover note
        tb = target.bounding_box()
        rec.move(tb["x"] + tb["width"] * 0.45, tb["y"] + tb["height"] / 2, steps=10)
        pg.wait_for_timeout(200)
        rec.snap(2800)
        rec.move(tb["x"] + tb["width"] * 0.45, tb["y"] - 60, steps=4)

        # reading plan panel: browse claims, then open a section from the plan
        claims_tab = pg.locator(".tab[data-tab=claims]").bounding_box()
        rec.move(claims_tab["x"] + 20, claims_tab["y"] + 20, steps=10)
        pg.click(".tab[data-tab=claims]")
        pg.wait_for_timeout(150)
        rec.snap(1800)
        plan_tab = pg.locator(".tab[data-tab=plan]").bounding_box()
        rec.move(plan_tab["x"] + 14, plan_tab["y"] + 20, steps=6)
        pg.click(".tab[data-tab=plan]")
        pg.wait_for_timeout(150)
        rec.snap(900)
        sec = pg.locator("#tab-plan .sec").nth(2)
        sb = sec.bounding_box()
        rec.move(sb["x"] + 60, sb["y"] + 14, steps=8)
        rec.snap(400)
        sec.click()
        for _ in range(10):  # the reader scrolls smoothly to that section
            pg.wait_for_timeout(90)
            rec.snap(90)
        rec.snap(2600)
        b.close()

    n, total = write_gif(rec.frames, OUT)
    print(f"{OUT}: {n} frames, {total / 1000:.1f}s, {OUT.stat().st_size / 1e6:.2f} MB, status polls answered: {calls['n']}")


if __name__ == "__main__":
    main()
