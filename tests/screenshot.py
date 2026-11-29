"""Headless UI check and screenshots. Uses documents already analyzed on the server, so it makes
no LLM calls. Run with the server up:

    .venv/bin/python tests/screenshot.py [base_url] [out_dir]

Defaults: http://127.0.0.1:8770 and .shots/ (git-ignored; the README images in docs/screenshots
are hand-picked copies). Writes home, reader, reader-tip, article,
loading and error at 1440 wide, plus home, reader, tip and panel at 390 wide (-narrow).
Exits non-zero on page errors or broken layout checks.
"""
import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8770").rstrip("/")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / ".shots"
OUT.mkdir(parents=True, exist_ok=True)


def launch(p):
    for kw in ({"executable_path": "/usr/bin/google-chrome"}, {}):
        try:
            return p.chromium.launch(args=["--no-sandbox"], **kw)
        except Exception:
            continue
    raise SystemExit("no chromium available")


def recent():
    with urllib.request.urlopen(BASE + "/api/recent?limit=20") as r:
        items = json.load(r)
    pdf = next((i["doc_id"] for i in items if i["kind"] == "pdf" and "Attention" in i["title"]), None)
    pdf = pdf or next((i["doc_id"] for i in items if i["kind"] == "pdf"), None)
    html = next((i["doc_id"] for i in items if i["kind"] == "html"), None)
    return pdf, html


def shot(pg, name):
    pg.screenshot(path=str(OUT / f"{name}.png"))


def main():
    pdf, html = recent()
    if not pdf:
        raise SystemExit("analyze a PDF first (the bundled sample works)")
    problems = []
    with sync_playwright() as p:
        b = launch(p)
        # legend overlap is also checked at 1200 (panel docked, legend at its shortest)
        pg = b.new_page(viewport={"width": 1200, "height": 800})
        pg.goto(f"{BASE}/?doc={pdf}")
        pg.wait_for_selector(".page .hl", timeout=30000)
        boxes = pg.evaluate("""() => [...document.querySelectorAll('.legend .chip, .legend .zoom, .legend .dl')]
            .map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right]; })""")
        if any(min(r1, r2) - max(l1, l2) > 1 for i, (l1, r1) in enumerate(boxes) for l2, r2 in boxes[i + 1:]):
            problems.append("legend controls overlap at 1200px")
        pg.close()
        for width, height, sfx in ((1440, 900, ""), (390, 844, "-narrow")):
            pg = b.new_page(viewport={"width": width, "height": height}, device_scale_factor=2 if sfx else 1)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))

            pg.goto(BASE + "/")
            pg.wait_for_selector("#home:not(.hidden)")
            pg.wait_for_function("document.fonts.status === 'loaded'")
            pg.wait_for_selector("#recent[data-loaded]", state="attached")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(OUT / f"home{sfx}.png"), full_page=not sfx)

            pg.click("#intake button[type=submit]")
            if not pg.locator("#formError").inner_text().strip():
                problems.append("empty submit should explain itself")

            pg.goto(f"{BASE}/?doc={pdf}")
            pg.wait_for_selector(".page .hl", timeout=30000)
            pg.wait_for_function("[...document.images].slice(0,2).every(i => i.complete && i.naturalWidth > 0)")
            pg.wait_for_timeout(300)
            # legend controls must not cover each other
            boxes = pg.evaluate("""() => [...document.querySelectorAll('.legend .chip, .legend .zoom, .legend .dl')]
                .map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right]; })""")
            for i, (l1, r1) in enumerate(boxes):
                for l2, r2 in boxes[i + 1:]:
                    if min(r1, r2) - max(l1, l2) > 1:
                        problems.append(f"legend controls overlap at {width}px")
            shot(pg, f"reader{sfx}")
            if not sfx:
                pg.evaluate("localStorage.setItem('ph-theme', 'dark')")
                pg.reload()
                pg.wait_for_selector(".page .hl", timeout=30000)
                pg.wait_for_function("[...document.images].slice(0,2).every(i => i.complete && i.naturalWidth > 0)")
                pg.locator(".page .hl.claim").first.scroll_into_view_if_needed()
                pg.mouse.wheel(0, -200)
                pg.wait_for_timeout(300)
                shot(pg, "reader-dark")
                pg.evaluate("localStorage.setItem('ph-theme', 'light')")
                pg.reload()
                pg.wait_for_selector(".page .hl", timeout=30000)

            hl = pg.locator(".page .hl.complex").nth(2)
            hl.scroll_into_view_if_needed()
            pg.mouse.wheel(0, -180)
            pg.wait_for_timeout(300)
            if sfx:
                hl.click()
            else:
                hl.hover()
            pg.wait_for_timeout(250)
            if pg.locator("#tip.hidden").count():
                problems.append(f"no note shown for a highlight at {width}px")
            shot(pg, f"reader-tip{sfx}" if not sfx else f"tip{sfx}")
            pg.keyboard.press("Escape")

            if sfx:
                pg.click("#panelToggle")
                pg.wait_for_timeout(350)
                shot(pg, "panel-narrow")
                pg.click("#panelClose")

            if html and not sfx:
                pg.goto(f"{BASE}/?doc={html}")
                pg.wait_for_selector("article mark.hl", timeout=30000)
                pg.wait_for_timeout(300)
                shot(pg, "article")

            if not sfx:
                # loading: hold the status endpoint mid-analysis
                pg.route("**/api/status/*", lambda r: r.fulfill(
                    status=200, content_type="application/json",
                    body=json.dumps({"status": "running", "stage": "Analyzing 3.2 Attention", "progress": 0.46, "ready": False})))
                pg.goto(f"{BASE}/?doc={pdf}")
                pg.wait_for_selector("#loading:not(.hidden)")
                pg.wait_for_timeout(900)
                shot(pg, "loading")
                pg.unroute("**/api/status/*")
                # error: an id the server does not know
                pg.goto(f"{BASE}/?doc=0000000000000000")
                pg.wait_for_selector("#error:not(.hidden)", timeout=10000)
                shot(pg, "error")
            if errors:
                problems.append(f"page errors at {width}px: {errors}")
            pg.close()
        b.close()
    print("screenshots in", OUT)
    if problems:
        print("\n".join(problems))
        sys.exit(1)


if __name__ == "__main__":
    main()
