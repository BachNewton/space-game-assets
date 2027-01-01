"""Takes pictures of the sky view page with a browser of its own, and measures how long the nebula takes to draw.

    python shoot.py <folder> [--only emission,dark] [--views outside,inside] [--time] [--size 2560x1440] [--share .5] [--mode cheap] [--system Umbrel] [--km 1000]
    python shoot.py --pictures [--only ...] writes shared/sky/renders, the pictures for the showcase site
    python shoot.py --far [--only ...]      writes shared/nebulae/volumes/<name>_far.png, the picture for the sky
"""
import functools
import glob
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
opt = lambda n, d=None: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    site = "--pictures" in sys.argv
    w, h = map(int, opt("--size", "2560x1440" if site else "1920x1080").split("x"))
    names, views = opt("--only", "emission,reflection,dark,remnant").split(","), opt("--views", "outside,inside" if site else "sky,far,outside,side,edge,inside,deep").split(",")
    far = "--far" in sys.argv
    with sync_playwright() as p:
        # Playwright's own Chromium, whichever version is there: never the user's browser
        exe = sorted(glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright", "chromium-*", "chrome-win*", "chrome.exe")))[-1]
        b = p.chromium.launch(executable_path=exe, headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--force_high_performance_gpu"])
        page = b.new_page(viewport=dict(width=w, height=h))
        page.on("console", lambda m: print("PAGE", m.text[:1500]) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: print("ERROR", str(e)[:1500]))
        page.goto(f"http://127.0.0.1:{server.server_port}/tools/sky_view/?bare&nebula={names[0]}&share={opt('--share', '.5')}" + ("&fine" if far else "") + "&system=" + opt("--system", "Meridian") + (f"&km={opt('--km')}" if "--km" in sys.argv else ""))
        page.wait_for_selector("body[data-ready]", state="attached", timeout=180000)
        print("GPU", page.evaluate("sky.card"), flush=True)
        for n in names:
            if far:
                import base64
                import cv2
                import numpy as np
                page.evaluate("n => sky.go({nebula: n})", n)
                px = 2048
                rows = [np.frombuffer(base64.b64decode(page.evaluate("([px, y]) => { const a = new Uint8Array(sky.strip(px, y).buffer); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); }", [px, y])), np.float32).reshape(128, px, 4) for y in range(0, px, 128)]
                a = np.concatenate(rows)[::-1]
                light, cover = a[..., :3] * 1.35, 1 - a[..., 3]
                peak = light.max(-1, keepdims=True)
                light = light * (1 - np.exp(-peak)) / np.maximum(peak, 1e-6)          # bright places keep their hue
                alpha = np.clip(np.maximum(light.max(-1), cover), 0, 1)
                col = light / np.maximum(alpha, 1e-4)[..., None]
                col = np.where(col < .0031308, col * 12.92, 1.055 * np.maximum(col, 1e-8) ** (1 / 2.4) - .055)
                out = np.concatenate([col[..., ::-1], alpha[..., None]], -1)
                f = os.path.join(ROOT, "shared", "nebulae", "volumes", n + "_far.png")
                cv2.imwrite(f, np.round(np.clip(out, 0, 1) * 255 + np.random.default_rng(0).uniform(-.5, .5, out.shape) * (out > .002)).clip(0, 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 9])
                print("FAR", n, round(os.path.getsize(f) / 2 ** 20, 1), "MiB", flush=True)
                continue
            for v in views:
                page.evaluate("async ([n, v, m]) => { await sky.go({nebula: n, view: v, mode: m}); sky.frame(); sky.frame(); }", [n, v, opt("--mode", "full")])
                if "--time" in sys.argv:
                    print("TIME", n, v, page.evaluate("sky.measure()"), flush=True)
                else:
                    page.evaluate("new Promise(r => requestAnimationFrame(() => { sky.frame(); r(); }))")
                    out = os.path.join(ROOT, "shared", "sky", "renders", f"nebula_{n}{'' if v == 'outside' else '_' + v}.png") if site else os.path.join(sys.argv[1], f"{n}_{v}.png")
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    page.screenshot(path=out)
        b.close()


main()
