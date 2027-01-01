"""Takes pictures of the effect view page with a browser of its own, and measures how long an effect takes to draw.

    python shoot.py <folder> <effect> [--culture human,selvane] [--kind metal,rock] [--view impact] [--at 0.2,0.5,1] [--hit] [--time] [--size 2560x1440] [--far]
    Several effects in one go, which is much faster: put a + between them, as in  python shoot.py out fire --at 2 + smoke --at 5 --view hall
    --at    seconds from the start, or shares of the whole with a % sign; --hit counts them from the impact of a shot
    --time  prints the milliseconds of each step on the graphics card instead of saving pictures
"""
import functools
import glob
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
opt = lambda words, n, d=None: words[words.index(n) + 1] if n in words else d


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    w, h = map(int, opt(sys.argv, "--size", "1280x720").split("x"))
    folder, jobs = sys.argv[1], [[]]
    for word in sys.argv[2:]:
        jobs.append([]) if word == "+" else jobs[-1].append(word)
    os.makedirs(folder, exist_ok=True)
    with sync_playwright() as p:
        # Playwright's own Chromium, whichever version is there: never the user's browser
        exe = sorted(glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright", "chromium-*", "chrome-win*", "chrome.exe")))[-1]
        b = p.chromium.launch(executable_path=exe, headless=True, args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--force_high_performance_gpu"])
        page = b.new_page(viewport=dict(width=w, height=h))
        page.on("console", lambda m: print("PAGE", m.text[:1800], flush=True) if m.type == "error" or "ERROR" in m.text else None)
        page.on("pageerror", lambda e: print("ERROR", str(e)[:1500], flush=True))
        first = opt(jobs[0], "--culture", "human").split(",")[0]
        page.goto(f"http://127.0.0.1:{server.server_port}/tools/effect_view/?bare&effect={jobs[0][0]}&culture={first if first != 'all' else 'human'}&kind={opt(jobs[0], '--kind', '').split(',')[0]}" + ("&far" if "--far" in sys.argv else ""), wait_until="commit", timeout=300000)
        page.wait_for_selector("body[data-ready]", state="attached", timeout=300000)
        time = "--time" in sys.argv
        if time:
            print("GPU", page.evaluate("fx.card"), flush=True)
        for job in jobs:
            effect, cultures = job[0], opt(job, "--culture", "human").split(",")
            for c in page.evaluate("fx.people") if cultures == ["all"] else cultures:
                for k in opt(job, "--kind", "").split(","):
                    for v in opt(job, "--view", "").split(","):
                        page.evaluate("o => fx.go(o)", dict(effect=effect, culture=c, view=v, **({"kind": k} if k else {})))
                        now = page.evaluate("fx.now")
                        k2, v2 = page.evaluate("[fx.state.kind, fx.state.view]")
                        for at in opt(job, "--at", "50%").split(","):
                            t = now["seconds"] * float(at[:-1]) / 100 if at.endswith("%") else float(at) + (now["hit"] if "--hit" in job else 0)
                            if time:
                                print("TIME", effect, c, k2, v2, at, page.evaluate("t => fx.measure(t)", t), flush=True)
                                print("SURFACE", page.evaluate("([t, r]) => fx.surface(t, r)", [t, {"transporter": 0, "stun": 0, "marks": -1, "thruster": 2.5, "scan": 0, "tractor": 0, "glass": 0}.get(effect)]), flush=True)
                                continue
                            page.evaluate("t => new Promise(r => requestAnimationFrame(() => { fx.frame(t); fx.frame(t); r(); }))", t)
                            page.screenshot(path=os.path.join(folder, f"{effect}_{c}_{k2}_{v2}_{at}.png".replace(" ", "-").replace("%", "")))
        b.close()


if __name__ == "__main__":
    main()
