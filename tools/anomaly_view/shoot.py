"""Pictures and costs of the anomalies, with a browser of its own.

    python shoot.py <folder> <anomaly>[:view][?name=value&...] ... [--size 1920x1080] [--count]

--count prints what a frame costs instead (count.js): triangles, draw calls, pixels shaded, texture reads and loop steps, memory
"""
import functools
import glob
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
opt = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    w, h = map(int, opt("--size", "1920x1080").split("x"))
    jobs = [a for i, a in enumerate(sys.argv[2:], 2) if not a.startswith("--") and sys.argv[i - 1] != "--size"]
    with sync_playwright() as p:
        exe = sorted(glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright", "chromium-*", "chrome-win*", "chrome.exe")))[-1]
        b = p.chromium.launch(executable_path=exe, headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--force_high_performance_gpu"])
        for job in jobs:
            name, _, more = job.partition("?")
            show, _, view = name.partition(":")
            page = b.new_page(viewport=dict(width=w, height=h))
            page.on("console", lambda m: print("PAGE", m.text[:1800]) if m.type in ("error", "warning") and "404" not in m.text else None)
            page.on("pageerror", lambda e: print("ERROR", str(e)[:900]))
            page.goto(f"http://127.0.0.1:{server.server_port}/tools/anomaly_view/{'ground.html' if show == 'ground' else ''}?bare&show={show}" + (f"&view={view}" if view else "") + (f"&{more}" if more else ""))
            page.wait_for_selector("body[data-ready]", state="attached", timeout=90000)
            if "--count" in sys.argv:
                print("COUNT", job, json.dumps(page.evaluate("anomaly.cost()")), flush=True)
            else:
                page.screenshot(path=os.path.join(sys.argv[1], f"{show}_{view or 'lead'}.png"), timeout=90000)
                print("SHOT", job, flush=True)
            page.close()
        b.close()


main()
