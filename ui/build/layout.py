"""What the screens are made of: text, plates, gauges, lists and button prompts, written as SVG and described as JSON. screens.py uses it."""
import contextlib
import html
import json
import math
import os
import sys

from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import icons

T = json.load(open(os.path.join(HERE, "..", "tokens.json"), encoding="utf-8"))
C = {k: v["value"] for k, v in T["color"].items()}
INK, RAISED, LINE, TEXT, SOFT, OWN, CAUTION, ALERT = (C[k] for k in ("ink", "raised", "line", "text", "soft", "own", "caution", "alert"))
SMALL, BODY, STRONG, HEAD, TITLE, HERO = (T["type"][k] for k in ("small", "body", "strong", "heading", "title", "hero"))
W, H, MX, MY = 1920, 1080, T["space"]["margin_x"], T["space"]["margin_y"]
ICON = icons.everything()
FONTS = {k: TTFont(os.path.join(HERE, "..", "fonts", f"WatchkeeperSans-{f}.ttf")) for k, f in ((400, "Regular"), (700, "Bold"))}
ADV = {k: ({c: f["hmtx"][g][0] for c, g in f.getBestCmap().items()}) for k, f in FONTS.items()}
STANCE = dict(friendly=("status/friendly", OWN), wary=("status/wary", TEXT), hostile=("status/hostile", ALERT))
# controller button -> what does the same on a keyboard and mouse. A screen can overrule one.
KEYS = dict(a="key_enter", b="key_esc", x="key_x", y="key_y", lb="key_q", rb="key_e", lt="key_z", rt="key_c", view="key_m", menu="key_esc", ls_move="mouse_move", rs_move="key_wasd", dpad="key_up", dpad_updown="key_updown", dpad_leftright="key_leftright",
            ls_click="key_l", rs_click="key_c", rs_updown="mouse_wheel")


def width(text, size, bold=False):
    a = ADV[700 if bold else 400]
    return sum(a.get(ord(c), 560) for c in str(text)) * size / 1000


def wrap(text, size, w, bold=False):
    out, line = [], ""
    for word in str(text).split():
        if line and width(line + " " + word, size, bold) > w:
            out.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    return out + [line]


def num(v, digits=0):
    return f"{v:,.{digits}f}"


class Screen:
    def __init__(self, id, name, view, picture=None, shade=0, **about):
        self.id, self.name, self.view, self.picture, self.shade = id, name, view, picture, shade
        self.layers, self.order, self.elements, self.about, self.now = {}, [], [], about, None
        self.together = view == "menu" and id != "main_menu"
        self.prompt_list, self.tone, self.clash = [], None, []

    # ---------------------------------------------------------------- structure
    def put(self, text):
        (self.now if self.now is not None else self.layers.setdefault("panels", [])).append(text)

    @contextlib.contextmanager
    def el(self, name, anchor, x, y, w, h, layer="panels", data=None, about="", item=None, live=None):
        """One element. anchor: the corner, side or middle of the screen that it stays with. data: field -> (where the value comes from, sample).
        item: makes it something that can be focused: dict(go=screen it leads to, press=what A does, range=(low, high, step, value))."""
        if self.together and layer == "panels":  # a menu stays in one piece in the middle of a wide screen
            anchor = "center"
        if layer not in self.layers:
            self.layers[layer] = []
        outer, self.now = self.now, []
        yield self
        body, self.now = "".join(self.now), outer
        cls = ("item" if item is not None else "") + (" focus" if item and item.get("focus") else "")
        extra = f' data-go="{item["go"]}"' if item and item.get("go") else ""
        if item and item.get("range"):
            extra += " data-range='" + json.dumps(item["range"]) + "'"
        if item and item.get("options"):
            extra += f' data-options="{"|".join(item["options"])}"'
        if live:
            extra += f' data-live="{live}"'
        part = f'<g id="{name}"{f" class={chr(34)}{cls.strip()}{chr(34)}" if cls else ""} data-anchor="{anchor}"{extra}>{body}</g>'
        (outer if outer is not None else self.layers[layer]).append(part)
        ax = {"left": 0, "right": W}.get(anchor.split()[-1], W / 2)
        ay = {"top": 0, "bottom": H}.get(anchor.split()[0], H / 2)
        e = dict(name=name, layer=layer, anchor=anchor, offset=[round(x - ax), round(y - ay)], size=[round(w), round(h)])
        if about:
            e["about"] = about
        if data:
            e["data"] = {k: dict(source=v[0], sample=v[1]) for k, v in data.items()}
        if item is not None:
            e["focusable"] = True
            e["_first"] = bool(item.get("focus"))
            for k in ("press", "go", "range", "options", "also"):
                if item.get(k):
                    e[k] = item[k]
        e["_box"] = (x, y, w, h)
        self.elements.append(e)

    # ---------------------------------------------------------------- drawing
    def t(self, x, y, text, size=BODY, fill=TEXT, bold=False, at="start", hud=False, cls="", font=None, track=0):
        """Text on its baseline. hud: over the picture, so it gets a dark edge."""
        a = f' text-anchor="{at}"' if at != "start" else ""
        b = ' font-weight="700"' if bold else ""
        edge = f' stroke="{INK}" stroke-width="{max(5, size * .16):.0f}" stroke-opacity=".82" stroke-linejoin="round" paint-order="stroke"' if hud else ""
        f = f' font-family="{font}"' if font else ""
        sp = f' letter-spacing="{track}"' if track else ""
        self.put(f'<text class="t {cls}" x="{x:g}" y="{y:g}" font-size="{size}" fill="{fill}"{b}{a}{f}{edge}{sp}>{html.escape(str(text))}</text>')
        return x + width(text, size, bold)

    def para(self, x, y, w, text, size=BODY, fill=TEXT, lead=1.36, bold=False, hud=False, rows=None):
        ls = wrap(text, size, w, bold)
        if rows and len(ls) > rows:
            print("NOTE too long in", self.id, ":", text[:50])
        for i, l in enumerate(ls):
            self.t(x, y + i * size * lead, l, size, fill, bold, hud=hud)
        return y + len(ls) * size * lead

    def icon(self, key, x, y, size=36, fill=TEXT, hud=False, cls="t"):
        e = ICON[key]
        w = size * e["w"] / e["h"]
        halo = f'<g stroke="{INK}" stroke-width="{5 * e["h"] / size:.2f}" stroke-opacity=".8" stroke-linejoin="round">{solid_edge(e["body"])}</g>' if hud else ""
        self.put(f'<svg class="{cls}" x="{x:g}" y="{y:g}" width="{w:g}" height="{size:g}" viewBox="0 0 {e["w"]} {e["h"]}" color="{fill}" overflow="visible">{halo}{e["body"]}</svg>')
        return x + w

    def rect(self, x, y, w, h, fill=INK, op=1, cls="", stroke=None, sw=2):
        o = f' fill-opacity="{op}"' if op != 1 else ""
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        c = f' class="{cls}"' if cls else ""
        self.put(f'<rect{c} x="{x:g}" y="{y:g}" width="{max(0, w):g}" height="{h:g}" fill="{fill}"{o}{s}/>')

    def line(self, x0, y0, x1, y1, fill=LINE, w=2, dash=None, cls="", hud=False):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        if hud:
            self.put(f'<line x1="{x0:g}" y1="{y0:g}" x2="{x1:g}" y2="{y1:g}" stroke="{INK}" stroke-opacity=".7" stroke-width="{w + 4}"/>')
        self.put(f'<line{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} x1="{x0:g}" y1="{y0:g}" x2="{x1:g}" y2="{y1:g}" stroke="{fill}" stroke-width="{w}"{d}/>')

    def path(self, d, fill="none", stroke=None, w=2, dash=None, op=1, hud=False):
        if hud:
            self.put(f'<path d="{d}" fill="none" stroke="{INK}" stroke-opacity=".7" stroke-width="{w + 4}"/>')
        self.put(f'<path d="{d}" fill="{fill}"' + (f' stroke="{stroke}" stroke-width="{w}"' if stroke else "") + (f' stroke-dasharray="{dash}"' if dash else "") + (f' opacity="{op}"' if op != 1 else "") + "/>")

    def circle(self, x, y, r, fill="none", stroke=None, w=2, dash=None, hud=False):
        if hud:
            self.put(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="none" stroke="{INK}" stroke-opacity=".7" stroke-width="{w + 4}"/>')
        self.put(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}"' + (f' stroke="{stroke}" stroke-width="{w}"' if stroke else "") + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def plate(self, x, y, w, h, op=.9):
        """The ground that text stands on. Calm and plain: no frame, no glow."""
        self.rect(x, y, w, h, INK, op, "plate")

    def gauge(self, x, y, w, value, most, mark=None, fill=TEXT, h=14, cls=""):
        """A length against its full length. mark: the value at which something changes, always shown."""
        self.rect(x, y, w, h, LINE, .55, "track")
        self.rect(x, y, w * max(0, min(1, value / most)), h, fill, 1, "fill " + cls)
        if mark is not None:
            self.line(x + w * mark / most, y - 7, x + w * mark / most, y + h + 7, TEXT, 4, cls="ts")

    def stance(self, kind, x, y, size=30, hud=False):
        k, c = STANCE[kind]
        self.icon(k, x, y, size, c, hud, cls="stance")

    def tag(self, x, y, text, kind="caution", size=SMALL):
        """A short status. The shape says as much as the color."""
        c, k = dict(caution=(CAUTION, "menu/warning"), alert=(ALERT, "menu/alert"), own=(OWN, "menu/check"), plain=(SOFT, "menu/info"))[kind]
        self.icon(k, x, y - size * .84, size * 1.06, c, cls="tag")
        self.t(x + size * 1.06 + 10, y, text, size, c, True, cls="tag")
        return x + size * 1.06 + 10 + width(text, size, True)

    # ---------------------------------------------------------------- repeated parts
    def prompts(self, left=(), right=(), y=H - MY, plate=True, keys=None):
        """The foot of every screen: which buttons do something now. Each is (button, words) or (button, words, screen it leads to)."""
        keys = dict(KEYS, **(keys or {}))
        with self.el("button_bar", "bottom", 0, y - 54, W, 54 + H - y, "prompts", about="What the buttons do here. Shows the controller or the keyboard, whichever was touched last."):
            if plate:
                self.rect(0, y - 62, W, H - y + 62, INK, .9, "stretch")
            for kind in ("pad", "keys"):
                pic = lambda b: "controller/" + b if kind == "pad" else "keyboard/" + keys[b]
                self.put(f'<g class="{kind}">')
                for side, rows in (("left", left), ("right", right)):
                    wide = [40 * ICON[pic(r[0])]["w"] / 24 + 12 + width(r[1], 28) + 44 for r in rows]
                    x = MX if side == "left" else W - MX - sum(wide) + 44
                    for (b, words, *go), full in zip(rows, wide):
                        iw = full - 44 - 12 - width(words, 28)
                        self.put(f'<g class="prompt" data-button="{b}" data-anchor="bottom{"" if self.together else " " + side}"{f" data-go={chr(34)}{go[0]}{chr(34)}" if go else ""}>')
                        self.rect(x - 12, y - 52, full - 20, 60, INK, 0)
                        self.icon(pic(b), x, y - 42, 40)
                        self.t(x + iw + 12, y - 12, words, 28)
                        self.put("</g>")
                        x += full
                self.put("</g>")
            self.prompt_list += [dict(button=r[0], key=keys[r[0]], does=r[1], side=side, **(dict(go=r[2]) if len(r) > 2 else {})) for side, rows in (("left", left), ("right", right)) for r in rows]

    def key(self, b, x, y, size=44, words="", keys=None, hud=False, fill=TEXT, text=28, go=None):
        """One button, with what it does beside it, where the eye already is."""
        k = dict(KEYS, **(keys or {}))[b]
        end = x
        self.put(f'<g class="prompt" data-button="{b}"{f" data-go={chr(34)}{go}{chr(34)}" if go else ""}>')
        for kind, n in (("pad", "controller/" + b), ("keys", "keyboard/" + k)):
            w = size * ICON[n]["w"] / ICON[n]["h"]
            self.put(f'<g class="{kind}">')
            self.icon(n, x if words else x + (size * ICON["controller/" + b]["w"] / 24 - w) / 2, y, size, fill, hud=hud)
            if words:
                self.t(x + w + 12, y + size / 2 + text * .35, words, text, hud=hud)
            self.put("</g>")
            end = max(end, x + w + (12 + width(words, text) if words else 0))
        if words:
            self.prompt_list.append(dict(button=b, key=k, does=words, **(dict(go=go) if go else {})))
        self.put("</g>")
        return end

    def head(self, title, right=None, tabs=None, here=None):
        """Title and, in the ship's own menus, the row of tabs that LB and RB turn."""
        with self.el("title", "top left", MX, MY, 800, 70, about="Where you are"):
            self.t(MX, MY + 56, title, TITLE, bold=True)
            self.line(MX, MY + 84, W - MX, MY + 84, LINE, 2, cls="wide")
        if tabs:
            x = W - MX - sum(width(n, 30, n == here) + 52 for n, _ in tabs) - 64 + 52
            with self.el("tabs", "top right", x - 74, MY, W - MX - x + 74, 70, about="LB and RB go to the next tab, from anywhere on the screen"):
                self.key("lb", x - 78, MY + 14, 40)
                for n, go in tabs:
                    w = width(n, 30, n == here)
                    self.put(f'<g class="tab" data-go="{go}">')
                    self.rect(x - 14, MY, w + 28, 64, INK, 0)
                    self.t(x, MY + 46, n, 30, TEXT if n == here else SOFT, n == here)
                    if n == here:
                        self.rect(x, MY + 62, w, 6, TEXT)
                    self.put("</g>")
                    x += w + 52
                self.key("rb", x - 30, MY + 14, 40)
            self.about["tabs"] = [go for _, go in tabs]
        if right:
            with self.el("aside", "top right", W - MX - 600, MY, 600, 70):
                self.t(W - MX, MY + 46, right, 30, at="end")

    def ground(self, op=.9):
        with self.el("ground", "center", 0, 0, W, H, "ground", about="Darkens the picture so that text can be read"):
            self.rect(0, 0, W, H, INK, op, "stretch")

    def range_line(self, x, y, w, most, marks, here=None, name="Distance", step=1000, unit="m", kilo=True):
        """The instrument that returns on every flight screen: one line of distance, with everything that depends on distance marked on it.
        marks: (distance, words, above?, color, shape)."""
        at = lambda d: x + w * d / most
        self.line(x, y, x + w, y, TEXT, 4)
        for i in range(int(most / step) + 1):
            self.line(at(i * step), y - 9, at(i * step), y + 9, TEXT, 3)
        for d, words, up, color, shape in marks:
            s = -1 if up else 1
            self.line(at(d), y, at(d), y + s * 34, color, 4)
            if shape:
                self.icon(shape, at(d) - 15, y + s * 50 - 15, 30, color, cls="")
            tw = width(words, SMALL)
            left = at(d) + (22 if shape else 10)
            self.t(left, y + s * 50 + 9, words, SMALL, color) if left + tw < x + w + 40 else self.t(at(d) - (22 if shape else 10), y + s * 50 + 9, words, SMALL, color, at="end")
        if here is not None:
            self.put(f'<path d="M{at(here):g} {y - 4:g}l15 -24h-30z" fill="{TEXT}"/>')

    # ---------------------------------------------------------------- output
    def focus_map(self):
        """Where each direction goes from each item: the nearest one that way, worked out from where they stand."""
        items = [e for e in self.elements if e.get("focusable")]
        fixed = self.about.pop("directions", {})
        for e in items:
            x, y, w, h = e["_box"]
            go = {}
            for d, (dx, dy) in dict(up=(0, -1), down=(0, 1), left=(-1, 0), right=(1, 0)).items():
                best = None
                for o in items:
                    if o is e:
                        continue
                    a, b, c, f = o["_box"]
                    gap = {"up": y - (b + f), "down": b - (y + h), "left": x - (a + c), "right": a - (x + w)}[d]
                    if gap < -8:
                        continue
                    off = max(0, max(a - (x + w), x - (a + c))) if dy else max(0, max(b - (y + h), y - (b + f)))
                    mid = abs((a + c / 2) - (x + w / 2)) if dy else abs((b + f / 2) - (y + h / 2))
                    score = gap + off * 3 + mid * .3
                    if best is None or score < best[0]:
                        best = (score, o["name"])
                if best:
                    go[d] = best[1]
            go |= fixed.get(e["name"], {})
            if e.get("range") or e.get("options"):
                go.pop("left", None), go.pop("right", None)
                e["sideways"] = "changes the value"
            e["directions"] = go
        # nothing may be out of reach: whatever no direction leads to takes the way back from its own nearest neighbor
        by = {e["name"]: e for e in items}
        for _ in range(6):
            seen, todo = set(), [next((e["name"] for e in items if e.get("_first")), items[0]["name"])] if items else []
            while todo:
                n = todo.pop()
                if n not in seen:
                    seen.add(n)
                    todo += by[n]["directions"].values()
            lost = [e for e in items if e["name"] not in seen]
            if not lost:
                break
            for d, back in (("up", "down"), ("down", "up"), ("left", "right"), ("right", "left")):
                n = lost[0]["directions"].get(d)
                if n in seen and not (by[n].get("range") or by[n].get("options")):
                    by[n]["directions"][back] = lost[0]["name"]
                    break
        else:
            print("NOTE", self.id, "can't reach", [e["name"] for e in lost])

    def finish(self, keep=("ground", "world", "panels", "prompts")):
        self.focus_map()
        focus = [e["name"] for e in self.elements if e.get("focusable") and f'id="{e["name"]}" class="item focus"' in "".join("".join(v) for v in self.layers.values())]
        order = [k for k in keep if k in self.layers] + [k for k in self.layers if k not in keep]
        body = "".join(f'<g id="layer_{k}" class="layer">{"".join(self.layers[k])}</g>' for k in order)
        info = dict(id=self.id, name=self.name, view=self.view, size=[W, H], about=self.about.pop("about", ""), layers=order, first_focus=focus[0] if focus else None, buttons=self.prompt_list, **self.about,
                    elements=[{k: v for k, v in e.items() if k[0] != "_"} for e in self.elements])
        # text that leaves the screen, or the quiet edge that a television may hide
        for e in self.elements:
            x, y, w, h = e["_box"]
            if e["layer"] in ("panels",) and (x < MX - 30 or x + w > W - MX + 30 or y < MY - 24 or y + h > H - MY + 24) and w < W - 200:
                print("NOTE", self.id, e["name"], "reaches the edge", (x, y, w, h))
        return body, info


def solid_edge(body):
    return body.replace('stroke="currentColor"', "").replace('stroke-width="2"', "").replace("currentColor", INK)
