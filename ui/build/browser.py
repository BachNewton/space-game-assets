"""The headless browser that turns SVG into pictures: Playwright's own Chromium, whichever revision is installed."""
import contextlib
import glob
import os

from playwright.sync_api import sync_playwright


@contextlib.contextmanager
def browser():
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            found = sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(p.chromium.executable_path))), "chromium_headless_shell-*", "*", "chrome-headless-shell*")))
            found = [f for f in found if f.endswith((".exe", "shell"))]
            if not found:
                raise
            b = p.chromium.launch(executable_path=found[-1])
        yield b
        b.close()
