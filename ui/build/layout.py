"""What the screens are made of: panels that grow with their text, lists that scroll, gauges and button prompts, written as SVG and described as JSON.

screens.py uses it. Nothing here has a fixed size for text: every screen can be made with larger letters (k) and in another language, and the boxes follow.
"""
import contextlib
import html
import json
import math
import os
import re
import sys

from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import icons

T = json.load(open(os.path.join(HERE, "..", "tokens.json"), encoding="utf-8"))
WORDS = json.load(open(os.path.join(HERE, "words.json"), encoding="utf-8"))["words"] if os.path.exists(os.path.join(HERE, "words.json")) else {}
C = {k: v["value"] for k, v in T["color"].items()}
INK, RAISED, LINE, TEXT, SOFT, OWN, CAUTION, ALERT = (C[k] for k in ("ink", "raised", "line", "text", "soft", "own", "caution", "alert"))
SMALL, BODY, STRONG, HEAD, TITLE, HERO = (T["type"][k] for k in ("small", "body", "strong", "heading", "title", "hero"))
W, H, MX, MY = 1920, 1080, T["space"]["margin_x"], T["space"]["margin_y"]
ICON = icons.everything()
FONTS = {k: TTFont(os.path.join(HERE, "..", "fonts", f"WatchkeeperSans-{f}.ttf")) for k, f in ((400, "Regular"), (700, "Bold"))}
ADV = {k: ({c: f["hmtx"][g][0] for c, g in f.getBestCmap().items()}) for k, f in FONTS.items()}
STANCE = dict(friendly=("status/friendly", OWN), wary=("status/wary", TEXT), hostile=("status/hostile", ALERT))
# controller button -> what does the same on a keyboard and mouse. A screen can overrule one.
KEYS = dict(a="key_enter", b="key_esc", x="key_x", y="key_y", lb="key_q", rb="key_e", lt="key_z", rt="key_c", view="key_m", menu="key_esc", ls_move="mouse_move", rs_move="key_wasd", dpad="key_up", dpad_updown="key_updown",
            dpad_leftright="key_leftright", dpad_left="key_left", dpad_right="key_right", dpad_up="key_up", dpad_down="key_down", ls_click="key_l", rs_click="key_c", rs_updown="mouse_wheel")


KEEP = re.compile(r"(?<=\d) (?=(?:\d{3}|[a-zA-Z%°³]{1,3}|min|ly|Lj|km)\b|%)|(?<= [–-]) ")       # a number and its unit stay on one line


class Done(str):
    """Text that is already in the player's language."""


def width(text, size, bold=False):
    a = ADV[700 if bold else 400]
    return sum(a.get(32 if c == "\u00a0" else ord(c), 560) for c in str(text)) * size / 1000


def wrap(text, size, w, bold=False):
    """Lines of text that is already in the player's language."""
    out, line = [], ""
    for word in KEEP.sub("\u00a0", str(text)).split(" "):
        if line and width(line + " " + word, size, bold) > w:
            out.append(Done(line))
            line = word
        else:
            line = (line + " " + word).strip()
    return out + [Done(line)]


def num(v, digits=0):
    return f"{v:,.{digits}f}"


class Screen:
    def __init__(self, id, name, view, picture=None, k=1, lang="en", **about):
        self.id, self.name, self.view, self.picture, self.k, self.lang = id, name, view, picture, k, lang
        self.g = 1 + (k - 1) * .7                                     # icons, gauges and rooms grow a little less than letters
        self.big = k > 1.2
        self.layers, self.elements, self.about, self.now = {}, [], about, None
        self.together = view == "menu" and id not in ("main_menu", "loading")
        self.prompt_list, self.inside, self.clips, self.missing, self.notes = [], 0, 0, set(), []
        self.top, self.bottom = MY, H - MY

    def note(self, *a):
        self.notes.append(" ".join(map(str, a)))

    # ---------------------------------------------------------------- language
    def _(self, text, *args):
        """Text in the player's language. {} takes the values, so that each language can put them where it wants."""
        if isinstance(text, Done):
            return text
        text = str(text)
        if self.lang == "long":                                       # every word a good third longer: no real language is worse
            out = re.sub(r"[^\W\d_]{3,}", lambda m: m.group() + ("enselun" * 9)[:math.ceil(len(m.group()) * .35)], text)
        elif self.lang != "en":
            if text in WORDS:
                out = WORDS[text][self.lang]
            else:
                out = text
                if re.search(r"[^\W\d_]{3}", text):
                    self.missing.add(text)
        else:
            out = text
        return Done(out.format(*[self._(a) if isinstance(a, str) else a for a in args]) if args else out)

    # ---------------------------------------------------------------- structure
    def put(self, text):
        (self.now if self.now is not None else self.layers.setdefault("panels", [])).append(text)

    @contextlib.contextmanager
    def el(self, name, anchor, x, y, w, h, layer="panels", data=None, about="", item=None, live=None):
        """One element. anchor: the corner, side or middle of the screen that it stays with. data: field -> (where the value comes from, sample).
        item: makes it something that can be focused: dict(go=screen it leads to, press=what A does, range=dict(low, high, step, value, unit), options=[...])."""
        if self.together and layer == "panels":                       # a menu stays in one piece in the middle of a wide screen
            anchor = "center"
        outer, self.now = self.now, []
        i0 = len(self.elements)
        box = [x, y, w, h]
        self.inside += 1
        yield box
        self.inside -= 1
        x, y, w, h = box
        body, self.now = "".join(self.now), outer
        cls = ("item" if item is not None else "") + (" focus" if item and item.get("focus") else "")
        extra = f' data-go="{item["go"]}"' if item and item.get("go") else ""
        if item and item.get("range"):
            extra += " data-range='" + json.dumps(item["range"]) + "'"
        if item and item.get("options"):
            extra += f' data-options="{html.escape("|".join(self._(o) for o in item["options"]))}"'
        if item and item.get("does"):
            extra += f' data-does="{item["does"]}"'
        if live:
            extra += f' data-live="{live}"'
        where = f' data-anchor="{anchor}"' if not self.inside else ""
        part = f'<g id="{name}"{f" class={chr(34)}{cls.strip()}{chr(34)}" if cls else ""}{where}{extra}>{body}</g>'
        (outer if outer is not None else self.layers.setdefault(layer, [])).append(part)
        e = dict(name=name, layer=layer, anchor=anchor)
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
        self.elements.insert(i0, e)

    def mark(self, layer="panels"):
        return len(self.elements), layer, len(self.layers.setdefault(layer, [])), len(self.prompt_list)

    def undo(self, mark):
        """Takes back everything drawn since mark()."""
        n, layer, m, q = mark
        del self.elements[n:], self.layers[layer][m:], self.prompt_list[q:]

    def shift(self, i0, dy):
        for e in self.elements[i0:]:
            x, y, w, h = e["_box"]
            e["_box"] = (x, y + dy, w, h)

    def scroller(self, x, y, w, view, full, body):
        """A window onto something taller. The preview moves what has the class "moving"."""
        self.clips += 1
        c = f"clip_{self.id}_{self.clips}"
        self.put(f'<g class="scroll" data-view="{view:g}" data-full="{full:g}"><clipPath id="{c}"><rect x="{x - 6:g}" y="{y:g}" width="{w + 6:g}" height="{view:g}"/></clipPath><g clip-path="url(#{c})"><g class="moving">{body}</g></g>')
        self.rect(x + w + 12, y, 6, view, LINE, .6, "track")
        self.rect(x + w + 10, y, 10, view * view / full, TEXT, 1, "thumb")
        self.put("</g>")

    # ---------------------------------------------------------------- drawing
    def t(self, x, y, text, size=BODY, fill=TEXT, bold=False, at="start", hud=False, cls="", font=None, fit=None):
        """Text on its baseline, in real size (see z). hud: over the picture, so it gets a dark edge. fit: the room it has."""
        text = self._(text)
        if fit and not font:
            n = width(text, size, bold)
            if n > fit:
                if fit / n < .86:
                    self.note("doesn't fit:", text, round(n), "in", round(fit))
                size *= max(.86, fit / n)
        a = f' text-anchor="{at}"' if at != "start" else ""
        b = ' font-weight="700"' if bold else ""
        edge = f' stroke="{INK}" stroke-width="{max(5, size * .16):.0f}" stroke-opacity=".82" stroke-linejoin="round" paint-order="stroke"' if hud else ""
        f = f' font-family="{font}"' if font else ""
        self.put(f'<text class="t {cls}" x="{x:.4g}" y="{y:.4g}" font-size="{size:.3g}" fill="{fill}"{b}{a}{f}{edge}>{html.escape(str(text))}</text>')
        return x + width(text, size, bold)

    def z(self, size):
        """A text size from the style guide, as large as the player has set it."""
        return size * self.k

    def icon(self, key, x, y, size=36, fill=TEXT, hud=False, cls="t"):
        e = ICON[key]
        w = size * e["w"] / e["h"]
        halo = f'<g stroke="{INK}" stroke-width="{5 * e["h"] / size:.2f}" stroke-opacity=".8" stroke-linejoin="round">{{EDGE:{key}}}</g>' if hud else ""
        self.put(f'<svg class="{cls}" x="{x:.4g}" y="{y:.4g}" width="{w:.4g}" height="{size:.4g}" viewBox="0 0 {e["w"]} {e["h"]}" color="{fill}" overflow="visible">{halo}{{ICON:{key}}}</svg>')
        return x + w

    def rect(self, x, y, w, h, fill=INK, op=1, cls="", stroke=None, sw=2):
        o = f' fill-opacity="{op}"' if op != 1 else ""
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        c = f' class="{cls}"' if cls else ""
        self.put(f'<rect{c} x="{x:.4g}" y="{y:.4g}" width="{max(0, w):.4g}" height="{h:.4g}" fill="{fill}"{o}{s}/>')

    def line(self, x0, y0, x1, y1, fill=LINE, w=2, dash=None, cls="", hud=False):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        if hud:
            self.put(f'<line x1="{x0:.4g}" y1="{y0:.4g}" x2="{x1:.4g}" y2="{y1:.4g}" stroke="{INK}" stroke-opacity=".7" stroke-width="{w + 4}"/>')
        self.put(f'<line{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} x1="{x0:.4g}" y1="{y0:.4g}" x2="{x1:.4g}" y2="{y1:.4g}" stroke="{fill}" stroke-width="{w}"{d}/>')

    def path(self, d, fill="none", stroke=None, w=2, dash=None, op=1, hud=False, cls="", rule=""):
        if hud:
            self.put(f'<path d="{d}" fill="none" stroke="{INK}" stroke-opacity=".7" stroke-width="{w + 4}"/>')
        self.put(f'<path{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} d="{d}" fill="{fill}"' + (f' stroke="{stroke}" stroke-width="{w}"' if stroke else "") + (f' stroke-dasharray="{dash}"' if dash else "") + (f' fill-rule="{rule}"' if rule else "")
                 + (f' opacity="{op}"' if op != 1 else "") + "/>")

    def circle(self, x, y, r, fill="none", stroke=None, w=2, dash=None, hud=False, op=1):
        if hud:
            self.put(f'<circle cx="{x:.4g}" cy="{y:.4g}" r="{r:.4g}" fill="none" stroke="{INK}" stroke-opacity=".7" stroke-width="{w + 4}"/>')
        self.put(f'<circle cx="{x:.4g}" cy="{y:.4g}" r="{r:.4g}" fill="{fill}"' + (f' fill-opacity="{op}"' if op != 1 else "") + (f' stroke="{stroke}" stroke-width="{w}"' if stroke else "") + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def plate(self, x, y, w, h, op=.9):
        """The ground that text stands on. Calm and plain: no frame, no glow."""
        self.rect(x, y, w, h, INK, op, "plate" if op else "plate row")

    def gauge(self, x, y, w, value, most, mark=None, fill=TEXT, h=14, cls=""):
        """A length against its full length. mark: the value at which something changes, always shown."""
        self.rect(x, y, w, h, LINE, .55, "track")
        self.rect(x, y, w * max(0, min(1, value / most)), h, fill, 1, "fill " + cls)
        if mark is not None:
            self.line(x + w * mark / most, y - 7, x + w * mark / most, y + h + 7, TEXT, 4, cls="ts")

    def stance(self, kind, x, y, size=30, hud=False):
        k, c = STANCE[kind]
        self.icon(k, x, y, size, c, hud, cls="stance")

    def fade(self, y0, y1, op=.92):
        """Darkens the lower part of a picture, for the words that stand there."""
        self.put(f'<defs><linearGradient id="fade_{self.id}" x2="0" y2="1"><stop offset="0" stop-color="{INK}" stop-opacity="0"/><stop offset="{(y1 - y0) / (H - y0):.2f}" stop-color="{INK}" stop-opacity="{op}"/></linearGradient></defs>'
                 f'<rect class="stretch" y="{y0:.4g}" width="{W}" height="{H - y0:.4g}" fill="url(#fade_{self.id})"/>')

    # ---------------------------------------------------------------- panels
    @contextlib.contextmanager
    def panel(self, name, anchor, x, y, w, h=None, most=None, grow="down", op=.9, pad=26, data=None, about="", layer="panels", live=None, edge=None):
        """A box whose content flows from top to bottom. It is as high as what it holds.

        h: at least this high. most: never higher; then it scrolls. grow: "down" from y, "up" from y, or "both" ways. edge: a bar of this color on its left."""
        i0 = len(self.elements)
        with self.el(name, anchor, x, y, w, h or 0, layer, data, about, live=live) as box:
            outer, self.now = self.now, []
            i1 = len(self.elements)
            p = Panel(self, x + pad, pad, w - 2 * pad)
            yield p
            body, self.now = "".join(self.now), outer
            full = max(h or 0, p.y + pad - p.after)
            view = min(full, most or full)
            Y = y if grow == "down" else y - view if grow == "up" else y - view / 2
            self.shift(i1, Y)
            if op:
                self.plate(x, Y, w, view, op)
            if edge:
                self.rect(x, Y, 8, view, edge)
            if full > view + 1:
                room = view - 62 * self.g
                self.put(f'<g transform="translate(0 {Y:.4g})">')
                self.scroller(x + pad, pad, w - 2 * pad, room - pad, full - 2 * pad, body)
                self.put("</g>")
                self.key("rs_updown", x + pad, Y + view - 54 * self.g, 40 * self.g, "Read on")
            else:
                self.put(f'<g transform="translate(0 {Y:.4g})">{body}</g>')
            box[:] = [x, Y, w, view]
        p.box = (x, Y, w, view)
        p.end = Y + view

    def list(self, name, rows, x, y, w, room, anchor="center", op=0, least=78, size=32, rule=True, grow="down", gap=6, mid=None, about="", first=True):
        """Rows to choose from, one of them in focus. Each is a dict: id, title, and any of icon, stance, emblem, sub, mid, value, color, tail, picture, range, options,
        focus, go, press, also, data. Too many for the room: the list scrolls with the focus."""
        i0 = len(self.elements)
        for only in (w, w - 30):                                      # a list that scrolls is narrower by its bar
            del self.elements[i0:]
            outer, self.now, yy = self.now, [], 0
            self.inside += 1
            for i, r in enumerate(rows):
                h = self.row(r, x, yy, only, op, least, size, mid)
                if rule and i:
                    self.line(x, yy - gap / 2, x + only, yy - gap / 2, LINE, 1)
                yy += h + gap
            self.inside -= 1
            full, body, self.now = yy - gap, "".join(self.now), outer
            if full <= room:
                break
        view = min(room, full)
        Y = y if grow == "down" else y - view if grow == "up" else y - view / 2
        self.shift(i0, Y)
        anchor = "center" if self.together else anchor
        for e in self.elements[i0:]:
            e["anchor"] = anchor
        where = f' data-anchor="{anchor}"' if not self.inside else ""
        self.put(f'<g id="{name}"{where}><g transform="translate(0 {Y:.4g})">')
        if full > room:
            self.scroller(x, 0, only, view, full, body)
        else:
            self.put(body)
        self.put("</g></g>")
        return Y + view

    def row(self, r, x, y, w, op, least, size, mid):
        k, g, z = self.k, self.g, self.z
        item = {n: r[n] for n in ("go", "focus", "press", "also", "range", "options", "does") if n in r}
        size = r.get("size", size)
        with self.el(r["id"], "center", x, y, w, 0, data=r.get("data"), item=item) as box:
            outer, self.now = self.now, []
            left, c = x + 24, r.get("color", TEXT)
            pic = r.get("picture")
            if pic:
                ph = 152 if not self.big else 130
                self.put(f'<image href="{{root}}{pic}" x="{x + 14}" y="{y + 14}" width="{ph * 16 / 9:.0f}" height="{ph}" preserveAspectRatio="xMidYMid slice"/>')
                left = x + 14 + ph * 16 / 9 + 28
            sign = left
            if r.get("icon") or r.get("stance"):
                left += 40 * g + 22
            right = x + w - 24
            ts, vs = z(size), z(r.get("vsize", min(size, 32)))
            title, value = self._(r["title"]), self._(r.get("value", ""))
            vb = r.get("vbold", True)
            vw = width(value, vs, vb)
            tw = width(title, ts, True) + (46 * g if r.get("tail") else 0)
            bar = 220 if r.get("range") else 0
            need = tw + (vw + 28 if value else 0) + (bar + 24 if bar else 0) + (mid or 0) * 0
            two = (value or bar) and need > right - left
            if mid and r.get("mid") is not None:
                mw = width(self._(r["mid"]), z(BODY))
                two_mid = left + tw + 24 > x + w * mid - (mw if r.get("mid_right") else 0) or x + w * mid + (0 if r.get("mid_right") else mw) + 24 > right - vw
            else:
                two_mid = False
            room = right - left if two or not value else right - left - vw - 28
            lines = wrap(title, ts, room - (46 * g if r.get("tail") else 0), True)
            base = y + 13 + ts * .93
            tall = len(lines) * ts * 1.16
            extra = []
            if two_mid:
                extra.append(("mid", self._(r["mid"])))
            for l in wrap(self._(r["sub"]), z(SMALL), (right if two else right - (vw + 28 if value else 0)) - left) if r.get("sub") else []:
                extra.append(("sub", l))
            if two:
                extra.append(("value", value))
            sh = z(SMALL) * 1.38
            inner = tall + sum(z(BODY) * 1.25 if a != "sub" else sh for a, _ in extra)
            H_ = max(r.get("least", least), inner + 26, 180 * (pic is not None))
            d = (H_ - inner) / 2 - 13                                   # short rows stand in the middle
            base += d
            for i, l in enumerate(lines):
                end = self.t(left, base + i * ts * 1.16, l, ts, c, True)
            if r.get("tail"):
                self.icon(r["tail"], end + 14, base + (len(lines) - 1) * ts * 1.16 - 27 * g, 32 * g)
            first = base - ts * .35 + (len(lines) - 1) * ts * .58
            yy = base + (len(lines) - 1) * ts * 1.16
            for a, text in extra:
                yy += sh if a == "sub" else z(BODY) * 1.25
                if a == "value":
                    if bar:
                        self.gauge(left, yy - 20 * g, right - left - vw - 28, r["range"]["value"] - r["range"]["low"], r["range"]["high"] - r["range"]["low"], r.get("mark"), cls="bar")
                    self.t(right, yy, text, vs, r.get("vcolor", TEXT), vb, "end", cls="value")
                else:
                    self.t(left, yy, text, z(SMALL if a == "sub" else BODY), SOFT, cls="ts")
            cy = y + H_ / 2
            vy = cy + vs * .35 if not r.get("sub") or pic is None and len(extra) > 1 else base
            if value and not two:
                self.t(right, vy, value, vs, r.get("vcolor", TEXT), vb, "end", cls="value")
            if bar and not two:
                self.gauge(right - 104 * k - bar, vy - vs * .35 - 7, bar, r["range"]["value"] - r["range"]["low"], r["range"]["high"] - r["range"]["low"], r.get("mark"), cls="bar")
            if r.get("mid") is not None and not two_mid:
                self.t(x + w * mid, cy + z(BODY) * .35, r["mid"], z(BODY), SOFT, at="end" if r.get("mid_right") else "start", cls="ts")
            if r.get("icon"):
                self.icon(r["icon"], sign, cy - 20 * g, 40 * g, r.get("icolor", TEXT), cls="t")
            elif r.get("stance"):
                self.stance(r["stance"], sign, cy - 17 * g, 34 * g)
            body, self.now = "".join(self.now), outer
            self.plate(x, y, w, H_, op)
            self.put(body)
            box[:] = [x, y, w, H_]
        return H_

    # ---------------------------------------------------------------- repeated parts
    def foot(self, left=(), right=(), plate=True, keys=None):
        """The foot of every menu: which buttons do something now. Each is (button, words) or (button, words, screen it leads to). Long words get a second line."""
        keys = dict(KEYS, **(keys or {}))
        size, ic, step = self.z(28), 40 * self.g, 60 * self.g
        rows = {}
        for kind in ("pad", "keys"):
            pic = lambda b: "controller/" + b if kind == "pad" else "keyboard/" + keys[b]
            full = lambda r: ic * ICON[pic(r[0])]["w"] / 24 + 12 + width(self._(r[1]), size) + 44
            lines, x = [[]], 0
            if sum(map(full, left)) + sum(map(full, right)) - 44 <= W - 2 * MX:
                lines = [[(r, full(r), "left") for r in left] + [(r, full(r), "right") for r in right]]
            else:
                for r in [*left, *right]:
                    if x + full(r) - 44 > W - 2 * MX:
                        lines.append([])
                        x = 0
                    lines[-1].append((r, full(r), "left"))
                    x += full(r)
            rows[kind] = lines
        n = max(len(v) for v in rows.values())
        y0 = H - MY - n * step - 2
        with self.el("button_bar", "bottom", 0, y0, W, H - y0, "prompts", about="What the buttons do here. Shows the controller or the keyboard, whichever was touched last."):
            if plate:
                self.rect(0, y0, W, H - y0, INK, .9, "stretch ground")
            for kind, lines in rows.items():
                self.put(f'<g class="{kind}">')
                for j, line in enumerate(lines):
                    y = y0 + step * j + step * .5 + 4 + (n - len(lines)) * step / 2
                    xl, xr = MX, W - MX + 44 - sum(f for _, f, s in line if s == "right")
                    for (b, words, *go), f, side in line:
                        x = xl if side == "left" else xr
                        p = "controller/" + b if kind == "pad" else "keyboard/" + keys[b]
                        self.put(f'<g class="prompt" data-button="{b}" data-anchor="bottom{"" if self.together else " " + side}"{f" data-go={chr(34)}{go[0]}{chr(34)}" if go else ""}>')
                        self.rect(x - 12, y - step / 2, f - 20, step, INK, 0)
                        self.icon(p, x, y - ic / 2, ic)
                        self.t(x + ic * ICON[p]["w"] / 24 + 12, y + size * .35, words, size)
                        self.put("</g>")
                        if side == "left":
                            xl += f
                        else:
                            xr += f
                self.put("</g>")
            self.prompt_list += [dict(button=r[0], key=keys[r[0]], does=r[1], side=side, **(dict(go=r[2]) if len(r) > 2 else {})) for side, rs in (("left", left), ("right", right)) for r in rs]
        self.bottom = y0 - 26

    def key_width(self, b, size, words="", keys=None, text=28):
        k = dict(KEYS, **(keys or {}))[b]
        return max(size * ICON[n]["w"] / ICON[n]["h"] for n in ("controller/" + b, "keyboard/" + k)) + (12 + width(self._(words), self.z(text)) if words else 0)

    def key(self, b, x, y, size=44, words="", keys=None, hud=False, fill=TEXT, text=28, go=None, does=None, room=None):
        """One button, with what it does beside it, where the eye already is."""
        k = dict(KEYS, **(keys or {}))[b]
        end, text = x, self.z(text)
        words = self._(words)
        lines = wrap(words, text, room - (self.key_width(b, size, keys=keys) + 12)) if room else [words]
        self.put(f'<g class="prompt" data-button="{b}"{f" data-go={chr(34)}{go}{chr(34)}" if go else ""}{f" data-does={chr(34)}{does}{chr(34)}" if does else ""}>')
        for kind, n in (("pad", "controller/" + b), ("keys", "keyboard/" + k)):
            w = size * ICON[n]["w"] / ICON[n]["h"]
            self.put(f'<g class="{kind}">')
            self.icon(n, x if words else x + (size * ICON["controller/" + b]["w"] / 24 - w) / 2, y, size, fill, hud=hud)
            if words:
                for i, l in enumerate(lines):
                    self.t(x + w + 12, y + size / 2 + text * (.35 + 1.2 * i), Done(l), text, hud=hud)
            self.put("</g>")
            end = max(end, x + w + (12 + width(words, text) if words else 0))
        if words:
            self.prompt_list.append(dict(button=b, key=k, does=words, **(dict(go=go) if go else {})))
        self.put("</g>")
        return end

    def head(self, title, right=None, tabs=None, here=None):
        """Title and, in the ship's own menus, the row of tabs that LB and RB turn."""
        ts = TITLE * min(self.k, 1.2)
        y = MY + ts * .93
        size, ic = self.z(30), 40 * self.g
        gap = 52 if not self.big else 36
        tw = width(self._(title), ts, True)
        room = W - 2 * MX
        if tabs:
            names = [(self._(n), go, n == here) for n, go in tabs]
            full = sum(width(n, size, on) + gap for n, _, on in names) - gap + 2 * (ic * 1.3 + 24)
            if full > room:
                size *= room / full
                full = sum(width(n, size, on) + gap for n, _, on in names) - gap + 2 * (ic * 1.3 + 24)
            below = tw + full + 60 > room
            ty = y + 74 * self.g if below else y - 10
        elif right:
            below = tw + width(self._(right), size) + 60 > room
            ty = y + size * 1.4 if below else y - 10
        else:
            below, ty = False, y
        rule = (ty if below else y) + 28
        with self.el("title", "top left", MX, MY, room, rule - MY, about="Where you are"):
            self.t(MX, y, title, ts, bold=True)
            self.line(MX, rule, W - MX, rule, LINE, 2, cls="wide")
        if tabs:
            x = MX if below else W - MX - full
            with self.el("tabs", "top right", x, ty - size, full, size * 1.7, about="LB and RB go to the next tab, from anywhere on the screen"):
                x = self.key("lb", x, ty - size * .35 - ic / 2, ic) + 24
                for n, go, on in names:
                    w = width(n, size, on)
                    self.put(f'<g class="tab" data-go="{go}">')
                    self.rect(x - 14, ty - size * 1.2, w + 28, size * 1.9, INK, 0)
                    self.t(x, ty, n, size, TEXT if on else SOFT, on)
                    if on:
                        self.rect(x, ty + 16, w, 6, TEXT)
                    self.put("</g>")
                    x += w + gap
                self.key("rb", x - gap + 24, ty - size * .35 - ic / 2, ic)
            self.about["tabs"] = [go for _, go in tabs]
        if right:
            with self.el("aside", "top right", MX, ty - size, room, size * 1.4):
                self.t(MX if below else W - MX, ty, right, size, at="start" if below else "end")
        self.top = rule + 26

    def chips(self, names, here, x, y, w, left="lt", right="rt", keys=None, go=None):
        """A short row of choices that two buttons turn, such as Buy and Sell."""
        size, ic = self.z(30), 40 * self.g
        names = [self._(n) for n in names]
        gap = 34
        full = sum(width(n, size, True) + gap for n in names) + 2 * ic * 1.3 + 30
        if full > w:
            size *= w / full
            gap *= w / full
        x = self.key(left, x, y, ic, keys=keys) + 24
        for i, n in enumerate(names):
            self.put(f'<g class="tab"{f" data-go={chr(34)}{go[i]}{chr(34)}" if go else ""}>')
            end = self.t(x, y + ic / 2 + size * .35, n, size, TEXT if i == here else SOFT, i == here)
            if i == here:
                self.rect(x, y + ic / 2 + size * .35 + 14, end - x, 6, TEXT)
            self.put("</g>")
            x = end + gap
        self.key(right, x - gap + 24, y, ic, keys=keys)
        return y + ic + 24

    def ground(self, op=.9):
        with self.el("ground", "center", 0, 0, W, H, "ground", about="Darkens the picture so that text can be read"):
            self.rect(0, 0, W, H, INK, op, "stretch ground")

    def range_line(self, x, y, w, most, marks, here=None, step=1000):
        """The instrument that returns on every flight screen: one line of distance, with everything that depends on distance marked on it.
        marks: (distance, words, above?, color, shape). Words that would meet get a line of their own. Returns how far it reaches up and down."""
        at = lambda d: x + w * d / most
        size = self.z(SMALL)
        self.line(x, y, x + w, y, TEXT, 4)
        for i in range(int(most / step) + 1):
            self.line(at(i * step), y - 9, at(i * step), y + 9, TEXT, 3)
        reach = [0, 0]
        for side in (True, False):
            used = []
            for d, words, up, color, shape in sorted((m for m in marks if m[2] == side), key=lambda m: -m[0]):
                s = -1 if up else 1
                words = self._(words)
                tw, pad = width(words, size), 22 * self.g if shape else 10
                right = at(d) + pad + tw < x + w + 20
                a = max(x - 20, at(d) + pad if right else at(d) - pad - tw)
                b = a + tw
                lane = 0
                while any(l == lane and a < q + 16 and b > p - 16 for l, p, q in used):
                    lane += 1
                used.append((lane, a - (pad if right else 0), b + (0 if right else pad)))
                yy = y + s * (50 + lane * size * 1.25)
                self.line(at(d), y, at(d), yy - s * 16, color, 4)
                if shape:
                    self.icon(shape, at(d) - 15 * self.g, yy - 15 * self.g, 30 * self.g, color, cls="")
                self.t(a, yy + size * .35, words, size, color)
                reach[0 if up else 1] = max(reach[0 if up else 1], abs(yy - y) + size * .6)
        if here is not None:
            self.put(f'<path d="M{at(here):.4g} {y - 4:.4g}l15 -24h-30z" fill="{TEXT}"/>')
        return reach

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
        focus = [e["name"] for e in self.elements if e.get("_first")]
        order = [k for k in keep if k in self.layers] + [k for k in self.layers if k not in keep]
        body = "".join(f'<g id="layer_{k}" class="layer">{"".join(self.layers[k])}</g>' for k in order)
        info = dict(id=self.id, name=self.name, view=self.view, size=[W, H], about=self.about.pop("about", ""), layers=order, first_focus=focus[0] if focus else None, buttons=self.prompt_list, **self.about,
                    elements=[place(e) for e in self.elements])
        return body, info



class Panel:
    """Where the next thing goes inside a panel. Every method writes one thing and moves down by as much as it needed."""

    def __init__(self, s, x, y, w):
        self.s, self.x, self.y, self.w, self.after = s, x, y, w, 0

    def gap(self, n=14):
        self.y += n
        self.after = 0
        return self

    def _down(self, h, after=10):
        self.y += h + after
        self.after = after
        return self

    def title(self, text, sub=None, icon=None, color=TEXT, size=HEAD, stance=None, isize=60, scolor=SOFT):
        s, x = self.s, self.x
        y0 = self.y
        if icon or stance:
            n = isize * s.g
            (s.icon(icon, x, y0, n, color, cls="") if icon else s.stance(stance, x, y0, n))
            x += n * (ICON[icon]["w"] / ICON[icon]["h"] if icon else 1) + 22
        z = s.z(size)
        for l in wrap(s._(text), z, self.x + self.w - x, True):
            s.t(x, self.y + z * .78, l, z, bold=True)
            self.y += z * 1.14
        if sub:
            z = s.z(BODY if size >= STRONG else SMALL)
            for l in wrap(s._(sub), z, self.x + self.w - x):
                s.t(x, self.y + z * .86, l, z, scolor)
                self.y += z * 1.28
        self.y = max(self.y, y0 + (isize * s.g if icon or stance else 0))
        return self._down(0, 16)

    def para(self, text, size=BODY, fill=TEXT, bold=False, lead=1.32, at="start", icon=None):
        s, z, x = self.s, self.s.z(size), self.x
        if icon:
            s.icon(icon, x, self.y + z * .5 - 17 * s.g, 34 * s.g, fill, cls="")
            x += 46 * s.g
        for l in wrap(s._(text), z, self.x + self.w - x, bold):
            s.t(x if at == "start" else self.x + self.w / 2, self.y + z * .86, l, z, fill, bold, at)
            self.y += z * lead
        return self._down(0, 8)

    def pair(self, label, value, icon=None, color=TEXT, size=BODY, vsize=None, gauge=None, lcolor=SOFT, bold=True, cls="", h=14, icolor=None, sub=None):
        """A label at the left, its value at the right. A value that has no room beside its label goes below it."""
        s, x = self.s, self.x
        y0 = self.y
        if icon:
            s.icon(icon, x, self.y - 2, 40 * s.g, icolor or (color if color != TEXT else SOFT), cls="")
            x += 40 * s.g + 18
        z, v = s.z(size), s.z(vsize or size)
        label, value = s._(label), s._(value)
        room = self.x + self.w - x
        big = max(z, v)
        if width(label, z) + width(value, v, bold) + 20 <= room:
            s.t(x, self.y + big * .86, label, z, lcolor)
            s.t(self.x + self.w, self.y + big * .86, value, v, color, bold, "end", cls=cls)
            self.y += big * 1.22
        else:
            for l in wrap(label, z, room):
                s.t(x, self.y + z * .86, l, z, lcolor)
                self.y += z * 1.2
            for l in wrap(value, v, room, bold):
                s.t(self.x + self.w, self.y + v * .86, l, v, color, bold, "end", cls=cls)
                self.y += v * 1.2
        if gauge:
            s.gauge(x, self.y + 5, room, gauge[0], gauge[1], gauge[2] if len(gauge) > 2 else None, color, h)
            self.y += h + 14
        if sub:
            q = s.z(SMALL)
            for l in wrap(s._(sub), q, room):
                s.t(x, self.y + q * .9, l, q, SOFT)
                self.y += q * 1.25
        self.y = max(self.y, y0 + (40 * s.g if icon else 0))
        return self._down(0, 14)

    def tag(self, text, kind="caution", size=SMALL, on=None):
        """A short status. The shape says as much as the color."""
        c, k = dict(caution=(CAUTION, "menu/warning"), alert=(ALERT, "menu/alert"), own=(OWN, "menu/check"), plain=(SOFT, "menu/info"))[kind]
        s, z = self.s, self.s.z(size)
        s.icon(k, self.x, self.y + z * .02, z * 1.06, c, cls="tag")
        for l in wrap(s._(text), z, self.w - z * 1.06 - 12, True):
            s.t(self.x + z * 1.06 + 12, self.y + z * .88, l, z, c, True, cls="tag")
            self.y += z * 1.24
        return self._down(0, 10)

    def rule(self):
        self.y += 4
        self.s.line(self.x, self.y, self.x + self.w, self.y, LINE, 2)
        return self._down(0, 18)

    def gauge(self, value, most, mark=None, fill=TEXT, h=14, cls=""):
        self.s.gauge(self.x, self.y + 6, self.w, value, most, mark, fill, h, cls)
        return self._down(h + 12)

    def keys(self, rows, size=44, text=28):
        """Buttons side by side, and below one another when they have no room."""
        s, x = self.s, self.x
        n = size * s.g
        for i, (b, words, *more) in enumerate(rows):
            m = more[0] if more else {}
            w = s.key_width(b, n, words, m.get("keys"), text)
            if x > self.x and x + w > self.x + self.w:
                x, self.y = self.x, self.y + n + 12
            s.key(b, x, self.y, n, words, text=text, room=self.w if w > self.w else None, **m)
            if w > self.w:
                self.y += (len(wrap(s._(words), s.z(text), self.w - s.key_width(b, n, keys=m.get("keys")) - 12)) - 1) * s.z(text) * 1.2
            x += w + 32
        return self._down(n)

    def row(self, text, icon=None, color=TEXT, size=BODY, bold=False, icolor=None, value=None):
        """A line with a sign in front."""
        s, z, x = self.s, self.s.z(size), self.x
        y0 = self.y
        n = 38 * s.g
        if icon:
            s.icon(icon, x, self.y, n, icolor or color, cls="")
            x += n + 16
        vw = width(s._(value), z, True) + 20 if value else 0
        lines = wrap(s._(text), z, self.x + self.w - x - vw, bold)
        self.y += max(0, (n - z * 1.2) / 2) if icon and len(lines) == 1 else 0
        if value:
            s.t(self.x + self.w, self.y + z * .88, value, z, color, True, "end")
        for l in lines:
            s.t(x, self.y + z * .88, l, z, color, bold)
            self.y += z * 1.2
        self.y = max(self.y, y0 + (n if icon else 0))
        return self._down(0, 12)


def place(e):
    """An element for the JSON: where it stands, seen from its anchor."""
    x, y, w, h = e["_box"]
    ax, ay = {"left": 0, "right": W}.get(e["anchor"].split()[-1], W / 2), {"top": 0, "bottom": H}.get(e["anchor"].split()[0], H / 2)
    out = {k: e[k] for k in ("name", "layer", "anchor")} | dict(offset=[round(x - ax), round(y - ay)], size=[round(w), round(h)])
    return out | {k: v for k, v in e.items() if k[0] != "_" and k not in out}


def solid_edge(body):
    return body.replace('stroke="currentColor"', "").replace('stroke-width="2"', "").replace("currentColor", INK)
