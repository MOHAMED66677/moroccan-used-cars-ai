"""Opens the online version in a real browser and uses it like a visitor.
    python web/test_site.py            -> tests dist/ with a small static server (same rules as GitHub Pages)
    python web/test_site.py <address>  -> tests the published site"""
import asyncio
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None


class Pages(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".glb": "model/gltf-binary"}

    def translate_path(self, path):
        path = path.split("?")[0]
        if not path.startswith("/moroccan-used-cars-ai/"):
            return str(ROOT / "dist" / "__missing__")                  # an address without the repository name must fail
        p = super().translate_path(path.removeprefix("/moroccan-used-cars-ai"))
        return p + ".html" if not Path(p).suffix and Path(p + ".html").exists() else p

    def log_message(self, *a): pass


ThreadingHTTPServer.request_queue_size = 128                           # several browsers at once: do not refuse connections


async def main(url):
    problems, opts = [], dict(locale="fr-FR", reduced_motion="reduce")
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge")

        async def visit(name, page_name, **kw):
            ctx = await browser.new_context(**{**opts, "viewport": {"width": 1366, "height": 850}, **kw})
            page = await ctx.new_page()
            page.set_default_timeout(120_000)
            page.on("pageerror", lambda e: problems.append(f"{name}: JS error {e}"))
            page.on("console", lambda m: print("          ", m.text, flush=True) if m.text.startswith("[IA]") else None)
            page.on("response", lambda r: problems.append(f"{name}: {r.status} {r.url}") if r.status >= 400 and "favicon" not in r.url else None)
            t = time.perf_counter()
            await page.goto(url + page_name, wait_until="domcontentloaded")
            return page, t

        async def shot(page, name):
            if SHOTS: await page.screenshot(path=str(SHOTS / f"{name}.png"))

        async def ask(page, text, expected):
            await page.locator(".msg-bot:not(.typing)").first.wait_for()     # the page is ready (welcome message)
            n = await page.locator(".msg-bot:not(.typing)").count()
            await page.locator("textarea").first.fill(text); await page.keyboard.press("Enter")
            answer = page.locator(".msg-bot:not(.typing)").nth(n)
            await expect(answer).to_contain_text(expected, timeout=120_000)
            print(f"chat     : {text!r} -> OK", flush=True)

        async def chat():
            page, t = await visit("chat", "chat")
            await ask(page, "l9it golf 7 2016 b 15 mlyon, 180 alf km, wach nchriha ?", "159 300 DH")
            print(f"chat     : first answer {time.perf_counter() - t:.1f} s after opening the page", flush=True)
            await shot(page, "chat")
            await page.locator('.nav-links a[href$="/a-propos"]').first.click()       # leave the page, come back: memory kept?
            await expect(page).to_have_title(__import__("re").compile("Donn|propos", 2))
            await page.locator('.nav-links a[href$="/chat"]').first.click()
            await ask(page, "w chhal katn9ss f l3am ?", "Golf 7")
            await ask(page, "شحال تسوى لوغان 2017؟", "الكيلومتراج")
            await expect(page.locator(".msg-bot .bubble").last).to_have_attribute("dir", "rtl")
            await ask(page, "120000", "درهم"); await shot(page, "chat_ar")
            await ask(page, "logan wla sandero 2018 ?", "Dacia Sandero")
            await ask(page, "khayef ytnsab 3liya", "l3arboun")
            await ask(page, "Combien vaut une Clio 2018 ?", "kilométrage")
            await page.locator("label", has=page.locator("#darija-toggle")).first.click()
            await ask(page, "wach logan 2018 b 9 mlyon, 120000 km mzyana ?", "Recommandation")

        async def verifier():
            page, _ = await visit("verifier", "verifier")
            await page.wait_for_function("[...document.querySelectorAll('select option')].some(o => o.label.trim() === 'Volkswagen')", polling=200)   # brand list loaded
            await page.get_by_role("button", name="Golf 7 2016").first.click()
            send = page.locator('form button[type="submit"]').first
            if await page.get_by_text("159 300").count() == 0: await send.click()
            await expect(page.locator("main")).to_contain_text("159 300", timeout=120_000)
            await shot(page, "verifier"); print("verifier : Golf 7 2016 -> 159 300 DH OK", flush=True)

        async def fixed():
            page, t = await visit("home", "")
            await expect(page.locator("#example-body")).to_contain_text("159 300")
            await expect(page.locator('.nav-links a[aria-current="page"]')).to_have_text("Accueil")
            await page.wait_for_function("performance.getEntriesByType('resource').some(r => r.name.endsWith('hassan_ii.glb') && r.responseEnd > 0)", polling=300)
            await expect(page.locator("#hero-3d.scene-ready")).to_have_count(1)
            await page.wait_for_timeout(2500); await shot(page, "home"); print("home     : example and menu OK", flush=True)
            await page.locator("#asks").scroll_into_view_if_needed()      # sliding cards: the arrow moves them, every link opens the chat
            await page.locator("#asks-next").click()
            await page.wait_for_function("document.getElementById('asks').scrollLeft > 200")
            if await page.locator('#asks a[href*="/chat?q="]').count() != 5: problems.append("home: card links")
            await page.locator(".how-list summary").nth(2).click()        # the list: one step open at a time
            await expect(page.locator(".how-list details[open]")).to_have_count(1)
            await page.locator('.chip[data-verdict="bad"]').click()
            await expect(page.locator('.scale[data-zone="bad"]')).to_have_count(1)
            await expect(page.locator(".nav-scrolled .nav-cta")).to_be_visible()
            print("home     : cards, list, price scale and floating header OK", flush=True)
            for w, h in ((360, 640), (390, 844), (768, 1024), (1440, 900)):   # the 3D picture must touch both edges of the screen
                await page.set_viewport_size({"width": w, "height": h})
                try:
                    await page.wait_for_function("""() => { const r = document.querySelector('#hero-3d canvas').getBoundingClientRect();
                      return r.left <= 0.5 && r.right >= document.documentElement.clientWidth - 0.5 }""", timeout=5000)
                except Exception: problems.append(f"home: gap beside the 3D picture at {w}px")
            print("home     : 3D picture from edge to edge (360 to 1440 px) checked", flush=True)
            page, _ = await visit("about", "a-propos")
            await expect(page.locator("main")).to_contain_text("15 353")
            await expect(page.locator("main")).to_contain_text("91 % en validation croisée, 96 % sur 100 messages nouveaux")
            bad = await page.evaluate("""async () => { const i=[...document.images]; i.forEach(x=>x.loading='eager'); await Promise.all(i.map(x=>x.decode().catch(()=>0))); return i.filter(x=>!x.naturalWidth && !x.src.startsWith('data:')).map(x=>x.src) }""")
            if bad: problems.append(f"about: broken images {bad}")
            print("about    : scores and figures OK", flush=True)

        async def phone():
            page, _ = await visit("phone", "chat", viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
            await ask(page, "bghit tomobil l l3ayla b 12 mlyon", "t9der tl9a")
            wide = await page.evaluate("document.documentElement.scrollWidth - innerWidth")
            if wide > 0: problems.append(f"phone: page too wide by {wide}px")
            await shot(page, "phone")
            await page.locator(".nav-toggle").click()                 # the open menu must be readable in both modes
            for theme in ("dark", "light"):
                await page.evaluate("t => { document.documentElement.dataset.theme = t }", theme)
                await page.wait_for_timeout(500)                      # end of the colour transition
                worst = await page.evaluate("""() => { const rgb = (c) => c.match(/[\\d.]+/g).map(Number);
                  const lum = (c) => rgb(c).slice(0, 3).map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
                  const bg = getComputedStyle(document.querySelector('.nav-links')).backgroundColor; if (rgb(bg).length > 3 && rgb(bg)[3] < 1) return 0;
                  return Math.min(...[...document.querySelectorAll('.nav-links a')].map((a) => { const [x, y] = [lum(getComputedStyle(a).color), lum(bg)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); })); }""")
                print(f"menu     : {theme} mode, contrast {worst:.1f}", flush=True)
                if worst < 4.5: problems.append(f"phone menu hard to read in {theme} mode (contrast {worst:.1f})")

        for test in (chat, verifier, fixed, phone):               # one at a time: each page has a 3D scene
            try:
                await test()
            except Exception as e:
                problems.append(f"{test.__name__}: {e!r}"[:300])
            for c in browser.contexts:
                await c.close()
        await browser.close()
    print("\n".join(sorted(set(problems))) if problems else "SITE OK"); return bool(problems)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "local":
        address = sys.argv[1]
    else:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Pages, directory=str(ROOT / "dist")))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{srv.server_port}/moroccan-used-cars-ai/"
    sys.exit(asyncio.run(main(address)))
