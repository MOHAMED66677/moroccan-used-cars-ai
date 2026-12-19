"""Photographs the built site (dist/) at several screen sizes, to check the layout by eye.
    python web/photos.py <folder>      -> one picture per page and size, plus a list of elements wider than the screen"""
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
ONLY = sys.argv[2:]
sys.argv = sys.argv[:1]
from playwright.sync_api import sync_playwright                     # noqa: E402
from test_site import ROOT, Pages                                   # noqa: E402

SHOTS = [("home", "", 390, 844, "dark"), ("home", "", 390, 844, "light"), ("home", "", 360, 640, "dark"), ("home", "", 430, 932, "dark"),
         ("home", "", 768, 1024, "dark"), ("home", "", 1366, 768, "dark"), ("home", "", 1920, 1080, "light"),
         ("chat", "chat", 390, 844, "dark"), ("verifier", "verifier", 390, 844, "dark"), ("about", "a-propos", 390, 844, "dark"), ("chat", "chat", 360, 640, "light"),
         ("verifier", "verifier", 390, 844, "light"), ("about", "a-propos", 390, 844, "light"),
         *((f"menu-{n}", u, 390, 844, t) for n, u in (("home", ""), ("chat", "chat"), ("verifier", "verifier"), ("about", "a-propos")) for t in ("light", "dark")),
         ("menu2-home", "", 390, 844, "light"), ("menu2-about", "a-propos", 390, 844, "dark")]
OVERFLOW = """() => { const w = document.documentElement.clientWidth; return [document.documentElement.scrollWidth - w, [...document.querySelectorAll('main *, header *')].filter((e) => {
  const r = e.getBoundingClientRect(); if (!r.width || (r.right <= w + 1 && r.left >= -1)) return false;
  for (let p = e.parentElement; p; p = p.parentElement) if (/auto|scroll|hidden|clip/.test(getComputedStyle(p).overflowX)) return false; return true; })
  .slice(0, 6).map((e) => e.tagName + '.' + (e.className.baseVal ?? e.className))] }"""


def shoot(base, job):
    name, page, w, h, theme = job
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        g = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1.5 if w < 900 else 1, is_mobile=w < 900, has_touch=w < 900,
                          reduced_motion="reduce", locale="fr-FR").new_page()
        g.set_default_timeout(120_000)
        log = []
        g.on("console", lambda m: log.append(m.text[:200]) if m.type in ("error", "warning") else None)
        g.on("pageerror", lambda e: log.append(str(e)[:200]))
        g.add_init_script(f"localStorage.setItem('muc-theme', '{theme}')")
        if name == "home":
            g.goto(base + page)
            g.wait_for_selector("#hero-3d.scene-ready, #hero-3d.no-webgl")
            if g.locator("#hero-3d.no-webgl").count():
                return f"{name} {w} {theme}: NO 3D {log}"
        else:
            g.goto(base + page)
        if name.startswith("menu"):                                  # the open phone menu ("menu2" = opened from the floating header)
            if name.startswith("menu2"):
                g.evaluate("scrollTo({ top: 1000, behavior: 'instant' })"); g.wait_for_selector(".nav-scrolled")
            g.locator(".nav-toggle").click()
            g.wait_for_timeout(1200)
            g.screenshot(path=str(OUT / f"{name}_{w}_{theme}.png"))
            b.close()
            return f"{name} {theme}"
        g.wait_for_load_state("networkidle")
        g.evaluate("""async () => { const step = innerHeight * 0.8;      // scroll like a visitor: scenes and counters start when seen
          for (let y = 0; y < document.documentElement.scrollHeight; y += step) { scrollTo({ top: y, behavior: 'instant' }); await new Promise((r) => setTimeout(r, 500)); }
          scrollTo({ top: 0, behavior: 'instant' }); }""")
        g.wait_for_timeout(2000)                                     # last frame of the 3D scene
        wide = g.evaluate(OVERFLOW)
        g.screenshot(path=str(OUT / f"{name}_{w}_{theme}.png"), full_page=w < 900)
        b.close()
    return f"{name:<9}{w}x{h} {theme:<6} page wider than the screen by {wide[0]} px {wide[1] or ''}"


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Pages, directory=str(ROOT / "dist")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    jobs = [s for s in SHOTS if not ONLY or f"{s[0]}_{s[2]}_{s[4]}" in ONLY]
    with ThreadPoolExecutor(1 if any(j[0] == "home" for j in jobs) else 3) as pool:      # several 3D pages at once overload the graphics
        for line in pool.map(partial(shoot, f"http://127.0.0.1:{srv.server_port}/moroccan-used-cars-ai/"), jobs):
            print(line, flush=True)
