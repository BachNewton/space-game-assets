"""Prints, labels, stencils and seals, drawn as shapes. Writing is real words (words.py) in each culture's own script; only numbers can be read.

draw("label:hallin:3", width, height in pixels) gives an RGBA picture. bake.py lays it on a model.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import words
from cultures import CULTURES

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ui", "fonts", "scripts")
INK, PALE = (22, 22, 24), (226, 222, 210)


def srgb(c):
    return tuple(round(255 * (12.92 * x if x < .0031308 else 1.055 * x ** (1 / 2.4) - .055)) for x in c)


def color(word, culture="none"):
    c = CULTURES[culture]
    if word in ("hull", "second", "accent", "light"):
        return srgb(c[word])
    named = dict(ink=INK, pale=PALE, white=(240, 240, 238), black=(12, 12, 13), red=(176, 34, 24), yellow=(224, 178, 22), gold=(196, 150, 62), blue=(38, 78, 140), green=(48, 104, 62), grey=(120, 122, 122), stamp=(140, 158, 22), lilac=(150, 126, 190),
                 orange=(212, 104, 20), coral=(214, 82, 66), cyan=(30, 120, 130), plum=(96, 30, 74), brown=(92, 62, 36), faint=(150, 146, 134))
    return named[word] if word in named else tuple(int(word[i:i + 2], 16) for i in (0, 2, 4))


def font(px, bold=True):
    return ImageFont.truetype("bahnschrift.ttf" if bold else "consola.ttf", max(6, round(px)))


class Said:
    """What is still to be written on the thing in hand."""
    def __init__(self, name):
        self.title, self.lines, text = words.of(name)
        self.words, self.line, self.word = text.split(), 0, 0

    def next(self):
        self.line += 1
        return self.lines[(self.line - 1) % len(self.lines)]


said = Said("")


def begin(name):
    """Call this before drawing the prints of a thing."""
    global said
    said = Said(name)


def letters(culture, s):
    """A culture's script, its signs 1.4 s high. What belongs to no culture is written in the plain signs of the Likewise."""
    return ImageFont.truetype(os.path.join(SCRIPTS, ("likewise" if culture == "none" else culture) + ".ttf"), max(6, round(s * 2)))


def glyph(d, culture, letter, x, y, s, ink):
    """One sign in a box s wide and 1.4 s high."""
    f = letters(culture, s)
    b = f.getbbox(letter)
    k = min(1, s / (b[2] - b[0]), 1.4 * s / (b[3] - b[1]))
    f = letters(culture, s * k)
    b = f.getbbox(letter)
    d.text((x + (s - b[0] - b[2]) / 2, y + (1.4 * s - b[1] - b[3]) / 2), letter, font=f, fill=ink)


ROOM = {"human": .11}      # more room between signs, in signs: those that stand on a foot line would join into an underline


def length(f, culture, text):
    return f.getlength(text) + ROOM.get(culture, 0) * f.size * max(0, len(text) - 1)


def write(d, culture, text, x, y, s, wide, ink, middle=False):
    """A line of script from x, its signs 1.4 s high or lower, so that it fits into `wide`."""
    f = letters(culture, s)
    n = length(f, culture, text)
    if n > wide:
        y += .7 * s * (1 - wide / n)
        f = letters(culture, s * wide / n)
        n = length(f, culture, text)
    b = f.getbbox("abcdefghijklmnopqrstuvwxyz")
    x, y = x + (wide - n) / 2 * middle, y + min(.7 * s, (b[3] - b[1]) / 2) - (b[1] + b[3]) / 2
    for k, part in enumerate(text if culture in ROOM else [text]):
        d.text((x + length(f, culture, text[:k] + " ") - f.getlength(" ") if k else x, y), part, font=f, fill=ink)


def flow(d, culture, x, y, s, wide, ink):
    """As much of the thing's text as fits on a line, from where the last line ended. Stops at a full stop near the end, as paragraphs do."""
    f, line = letters(culture, s), ""
    while True:
        w = said.words[said.word % len(said.words)]
        more = (line + " " + w).strip()
        if length(f, culture, more) > wide:
            break
        line, said.word = more, said.word + 1
        if w.endswith(".") and length(f, culture, line) > wide * .55 and said.word % 3 == 0:
            break
    if line:
        write(d, culture, line, x, y, s, wide, ink)
    else:
        said.word += 1


def bars(d, seed, x, y, w, h, ink):
    """A machine-readable strip."""
    r, px = random.Random(f"bars{seed}"), x
    while px < x + w:
        b = r.choice((1, 1, 2, 3)) * w / 90
        d.rectangle([px, y, min(px + b, x + w), y + h], fill=ink)
        px += b + r.choice((1, 2, 2, 3)) * w / 90


def symbol(d, what, cx, cy, r, ink, hole):
    """Handling and danger signs that need no words."""
    at = lambda a, q: (cx + q * r * math.sin(math.radians(a)), cy - q * r * math.cos(math.radians(a)))     # noqa: E731
    w = max(1, round(r * .13))
    if what == "cold":
        for k in range(6):
            d.line([at(k * 60, 0), at(k * 60, .9)], fill=ink, width=w)
            for s in (1, -1):
                d.line([at(k * 60, .5), at(k * 60 + 24 * s, .80)], fill=ink, width=w)
    elif what == "fragile":
        d.polygon([at(-38, .95), at(38, .95), (cx + r * .42, cy - r * .1), (cx + r * .1, cy + r * .2), (cx + r * .1, cy + r * .72), (cx + r * .45, cy + r * .86), (cx - r * .45, cy + r * .86), (cx - r * .1, cy + r * .72), (cx - r * .1, cy + r * .2), (cx - r * .42, cy - r * .1)], fill=ink)
        d.line([(cx + r * .08, cy - r * .78), (cx - r * .12, cy - r * .42), (cx + r * .12, cy - r * .28), (cx - r * .04, cy + .02 * r)], fill=hole, width=max(1, round(r * .08)))
    elif what == "live":
        d.pieslice([cx - r * .85, cy - r * .9, cx + r * .55, cy + r * .5], 0, 90, fill=ink)
        for s in (1, -1):
            d.polygon([(cx, cy + r * .35)] + [(cx + s * r * (.08 + .8 * math.sin(t * math.pi / 8) * (1 if t < 5 else .96)), cy + r * (.35 - 1.1 * t / 8)) for t in range(9)], fill=ink)
        d.line([(cx, cy + r * .95), (cx, cy - r * .5)], fill=hole, width=w)
        d.line([(cx, cy + r * .95), (cx, cy + r * .3)], fill=ink, width=w)
    elif what == "blast":                                              # a charge with a burning fuse, as in ui/icons/dangers
        d.ellipse([cx - r * .78, cy - r * .35, cx + r * .38, cy + r * .81], fill=ink)
        d.line([(cx + r * .18, cy - r * .12), (cx + r * .42, cy - r * .36), (cx + r * .62, cy - r * .42), (cx + r * .82, cy - r * .64)], fill=ink, width=round(w * 1.3), joint="curve")
    elif what == "rays":
        for k in range(3):
            d.pieslice([cx - r * .95, cy - r * .95, cx + r * .95, cy + r * .95], k * 120 - 120, k * 120 - 60, fill=ink)
        d.ellipse([cx - r * .28, cy - r * .28, cx + r * .28, cy + r * .28], fill=hole)
        d.ellipse([cx - r * .17, cy - r * .17, cx + r * .17, cy + r * .17], fill=ink)
    elif what == "poison":                                             # a flask
        q = lambda *p: [(cx + u * r, cy + v * r) for u, v in p]        # noqa: E731
        d.polygon(q((-.20, -.85), (.20, -.85), (.20, -.20), (.78, .78), (.66, .92), (-.66, .92), (-.78, .78), (-.20, -.20)), fill=ink)
        d.polygon(q((-.05, -.76), (.05, -.76), (.05, -.14), (.28, .25), (-.28, .25), (-.05, -.14)), fill=hole)
        d.rectangle([cx - r * .36, cy - r * .95, cx + r * .36, cy - r * .76], fill=ink)
    elif what == "liquid":
        d.polygon([at(0, .98), (cx + r * .5, cy + r * .05), (cx - r * .5, cy + r * .05)], fill=ink)
        d.ellipse([cx - r * .58, cy - r * .32, cx + r * .58, cy + r * .84], fill=ink)
    elif what == "gas":
        d.rounded_rectangle([cx - r * .34, cy - r * .55, cx + r * .34, cy + r * .9], r * .3, fill=ink)
        d.rectangle([cx - r * .12, cy - r * .8, cx + r * .12, cy - r * .5], fill=ink)
        d.rectangle([cx - r * .36, cy - r * .95, cx + r * .36, cy - r * .78], fill=ink)
    elif what == "up":
        for s in (-.45, .45):
            d.polygon([(cx + s * r, cy - r * .85), (cx + s * r + r * .36, cy - r * .25), (cx + s * r - r * .36, cy - r * .25)], fill=ink)
            d.rectangle([cx + s * r - r * .12, cy - r * .3, cx + s * r + r * .12, cy + r * .85], fill=ink)
    elif what == "dry":                                                # an umbrella over a box
        d.pieslice([cx - r * .9, cy - r * .9, cx + r * .9, cy + r * .9], 180, 360, fill=ink)
        d.line([(cx, cy), (cx, cy + r * .35)], fill=ink, width=w)
        d.rectangle([cx - r * .5, cy + r * .35, cx + r * .5, cy + r * .95], fill=ink)
    elif what == "stack":                                              # three high and no more
        for k in range(3):
            d.rectangle([cx - r * .55, cy + r * (.38 - .62 * k), cx + r * .55, cy + r * (.92 - .62 * k)], fill=ink)
    elif what == "ore":
        d.polygon([(cx - r * .9, cy + r * .6), (cx - r * .5, cy - r * .3), (cx + r * .05, cy - r * .7), (cx + r * .6, cy - r * .2), (cx + r * .9, cy + r * .6)], fill=ink)
        d.line([(cx - r * .5, cy - r * .3), (cx - r * .05, cy + r * .1), (cx + r * .6, cy - r * .2), (cx - r * .05, cy + r * .1), (cx - r * .15, cy + r * .6)], fill=hole, width=max(1, round(r * .08)))


# ================================================================ whole prints
def script(d, W, H, culture, seed, ink="ink"):
    write(d, culture, said.next(), 0, 0, H / 1.4, W, color(ink, culture), True)


def num(d, W, H, text, ink="ink", bold="1"):
    f = font(H * 1.12, bold == "1")
    b = d.textbbox((0, 0), text.replace("_", " "), font=f)
    k = min(1, W / (b[2] - b[0]))
    f = font(H * 1.12 * k, bold == "1")
    b = d.textbbox((0, 0), text.replace("_", " "), font=f)
    d.text(((W - b[2] - b[0]) / 2, (H - b[3] - b[1]) / 2), text.replace("_", " "), font=f, fill=color(ink))


def label(d, W, H, culture, seed, back="pale", ink="ink", sign=""):
    """A cargo label: a sign, lines of script, a number and a strip for machines."""
    m, I, r = H * .07, color(ink, culture), random.Random(f"l{culture}{seed}")
    d.rounded_rectangle([0, 0, W - 1, H - 1], H * .03, fill=color(back, culture))
    d.rectangle([m * .6, m * .6, W - m * .6, H - m * .6], outline=I, width=max(1, round(H * .008)))
    x = m * 1.4
    if sign:
        symbol(d, sign, x + H * .19, m * 1.4 + H * .19, H * .19, I, color(back, culture))
        x += H * .46
    write(d, culture, said.title, x, m * 1.5, H * .11, W - x - m * 1.4, I)
    for k in range(2):
        write(d, culture, words.SIGNS[sign] if sign and k == 0 else said.next(), x, m * 1.5 + H * (.20 + k * .11), H * .055, W - x - m * 1.4, I)
    d.line([m * 1.4, H * .60, W - m * 1.4, H * .60], fill=I, width=max(1, round(H * .008)))
    d.text((m * 1.5, H * .63), f"{r.randint(100, 999)} {r.randint(1000, 9999)}", font=font(H * .17), fill=I)
    bars(d, seed, W * .55, H * .66, W * .45 - m * 1.6, H * .22, I)


def plate(d, W, H, culture, seed, back="grey", ink="ink"):
    """A maker's plate."""
    d.rounded_rectangle([0, 0, W - 1, H - 1], H * .08, fill=color(back, culture))
    write(d, culture, said.title, H * .15, H * .16, H * .24, W - H * .3, color(ink, culture))
    r = random.Random(f"p{seed}")
    d.text((H * .15, H * .58), f"{r.randint(10, 99)}-{r.randint(1000, 9999)}", font=font(H * .3), fill=color(ink, culture))


def sign(d, W, H, what, ink="ink", back=""):
    if back:
        d.rounded_rectangle([0, 0, W - 1, H - 1], H * .12, fill=color(back))
    symbol(d, what, W / 2, H / 2, min(W, H) * (.40 if back else .49), color(ink), color(back) if back else (0, 0, 0, 0))


DANGERS = {                                                            # outline on a square of 48, and where the sign stands in it: middle and size
    "poison": ([(24, 1.5), (46.5, 24), (24, 46.5), (1.5, 24)], 24, 24, 27),
    "blast": ([(15, 2), (33, 2), (46, 15), (46, 33), (33, 46), (15, 46), (2, 33), (2, 15)], 22.9, 24.6, 34),
    "rays": ([(24, 2.5), (47, 44.5), (1, 44.5)], 24, 30.6, 29),
}


def danger(d, W, H, what, back="yellow", ink="ink"):
    """A danger sign. Each danger has an outline of its own, so that it reads without color, and the same one as on a tag (signs.py)."""
    o, x, y, size = DANGERS[what]
    q = min(W, H) / 48
    at = lambda p, f: ((x + (p[0] - x) * f) * q + (W - 48 * q) / 2, (y + (p[1] - y) * f) * q + (H - 48 * q) / 2)     # noqa: E731
    for f, c in ((1, ink), (.95, back), (.90, ink), (.80, back)):
        d.polygon([at(p, f) for p in o], fill=color(c))
    symbol(d, what, *at((x, y), 1), size * q * (.48 if what == "blast" else .42), color(ink), color(back))


def stripes(d, W, H, a="yellow", b="ink", n="6"):
    n = int(n)
    d.rectangle([0, 0, W, H], fill=color(a))
    step = W / n
    for k in range(-2, n + 2):
        d.polygon([(k * step, H), (k * step + step / 2, H), (k * step + step / 2 + H, 0), (k * step + H, 0)], fill=color(b))


def band(d, W, H, c, culture="none"):
    d.rectangle([0, 0, W, H], fill=color(c, culture))


def disc(d, W, H, c, culture="none"):
    d.ellipse([0, 0, W - 1, H - 1], fill=color(c, culture))


def page(d, W, H, culture, seed, ink="ink", size="26", margin=".10"):
    """Close handwriting over a whole sheet; `size` lines to the height."""
    n, m, r = int(size), float(margin) * min(W, H), random.Random(f"pg{seed}")
    s = (H - 2 * m) / n
    for k in range(n):
        if r.random() > .06:
            flow(d, culture, m, m + k * s, s * .5, W - 2 * m, color(ink, culture))


def seal(d, W, H, culture, seed, ink="ink", teeth="24"):
    """A round stamp."""
    c, r, I, n = (W / 2, H / 2), min(W, H) / 2, color(ink, culture), int(teeth)
    for q, w in ((.97, .05), (.80, .025), (.50, .025)):
        d.ellipse([c[0] - r * q, c[1] - r * q, c[0] + r * q, c[1] + r * q], outline=I, width=max(1, round(r * w)))
    for k in range(n):
        a = math.tau * k / n
        d.line([(c[0] + r * .84 * math.cos(a), c[1] + r * .84 * math.sin(a)), (c[0] + r * .92 * math.cos(a), c[1] + r * .92 * math.sin(a))], fill=I, width=max(1, round(r * .04)))
    round_ = said.title.replace(" ", "")
    for k in range(9):
        a = math.tau * k / 9
        glyph(d, culture, round_[k % len(round_)], c[0] + r * .64 * math.sin(a) - r * .07, c[1] - r * .64 * math.cos(a) - r * .1, r * .14, I)
    glyph(d, culture, round_[0], c[0] - r * .2, c[1] - r * .28, r * .4, I)


def signature(d, W, H, seed, ink="blue"):
    """A name written fast by someone who writes it often: a tall first letter, loops that grow smaller, a stroke under it. The pen presses on the way down."""
    r, I = random.Random(f"s{seed}"), color(ink)
    n = r.randint(6, 8)
    tall = [1.0] + [r.choice((.28, .32, .36, .80, -.62)) for _ in range(n - 1)]            # above the line, or below it
    if max(tall[2:]) < .7:
        tall[r.randint(2, n - 2)] = .78
    wide, base, h = [1.9] + [r.uniform(.8, 1.25) for _ in range(n - 1)], H * .66, H * .60
    left = W * .05
    unit = W * .74 / sum(wide)
    p, x = [], left
    for k, (t, w) in enumerate(zip(tall, wide)):
        for i in range(40):                                            # one loop: up with a lean, over, and down again
            a = math.tau * i / 40
            y = (1 - math.cos(a)) / 2
            lean = .55 * unit * y * abs(t) * (1 if t > 0 else -.4)
            p.append((x + w * unit * i / 40 + (.66 if abs(t) > .5 else .36) * unit * math.sin(a) * -1 + lean, base - h * t * y * (1 - .25 * k / n * (t < .5)) + H * .02 * math.sin(k + i * .05)))
        x += w * unit
    for i in range(30):                                                # the last letter runs out
        u = i / 29
        p.append((x + W * .15 * u, base - H * .05 * math.sin(math.pi * u) - H * .06 * u))
    under = [(W * (.88 - .74 * (i / 50)), H * (.80 + .07 * math.sin(i / 50 * 3.0 + .4))) for i in range(51)] if r.random() < .7 else []
    for q in (p, under):
        q = [tuple(sum(q[min(max(i + j, 0), len(q) - 1)][a] for j in (-2, -1, 0, 1, 2)) / 5 for a in (0, 1)) for i in range(len(q))]
        for i, ((x0, y0), (x1, y1)) in enumerate(zip(q, q[1:])):
            down = max(0, y1 - y0) / (math.hypot(x1 - x0, y1 - y0) + 1e-6)
            w = H * (.013 + .022 * down) * (min(1, (len(q) - i) / 14) * .7 + .3)
            d.line([(x0, y0), (x1, y1)], fill=I, width=max(1, round(2 * w)))
            d.ellipse([x1 - w, y1 - w, x1 + w, y1 + w], fill=I)


def chart(d, W, H, ink="9a5a12", seed="1"):
    """A chart of lanes: harbors, currents and depth lines."""
    r, I = random.Random(seed), color(ink)
    fade = tuple((c + 255) // 2 for c in I)
    for k in range(9):
        cx, cy, a = r.uniform(0, W), r.uniform(0, H), r.uniform(.06, .2) * H
        for q in range(4):
            p = [(cx + (a * (1 + q * .55)) * (1 + .18 * math.sin(3 * t + k) + .1 * math.sin(5 * t + 2 * k)) * math.cos(t) * 1.5, cy + a * (1 + q * .55) * (1 + .15 * math.sin(2 * t + k)) * math.sin(t)) for t in [math.tau * i / 60 for i in range(61)]]
            d.line(p, fill=fade, width=max(1, round(H * .0016)))
    at = [(r.uniform(.05, .95) * W, r.uniform(.06, .94) * H) for _ in range(26)]
    for i, a in enumerate(at):
        for b in sorted(at, key=lambda b: math.dist(a, b))[1:3]:
            d.line([a, b], fill=I, width=max(1, round(H * .0026)))
    for a in at:
        q = H * r.choice((.006, .010, .015))
        d.ellipse([a[0] - q, a[1] - q, a[0] + q, a[1] + q], fill=I)
        write(d, "marowen", said.next(), a[0] + q * 1.5, a[1] - q, H * .012, H * .1, I)
    for k in range(13):
        d.line([(W * k / 12, 0), (W * k / 12, H)], fill=fade, width=1)
    for k in range(7):
        d.line([(0, H * k / 6), (W, H * k / 6)], fill=fade, width=1)
    d.rectangle([H * .01, H * .01, W - H * .01, H - H * .01], outline=I, width=max(1, round(H * .005)))


def portrait(d, W, H):
    """A worn photograph of a head and shoulders, too small and faded to know anyone by."""
    d.rectangle([0, 0, W, H], fill=(150, 146, 136))
    d.ellipse([W * .08, H * .70, W * .92, H * 1.5], fill=(62, 58, 58))
    d.rectangle([W * .40, H * .55, W * .60, H * .80], fill=(138, 112, 96))
    d.ellipse([W * .30, H * .16, W * .70, H * .70], fill=(46, 40, 38))
    d.ellipse([W * .335, H * .235, W * .665, H * .695], fill=(160, 130, 112))
    d.pieslice([W * .30, H * .17, W * .70, H * .60], 185, 330, fill=(46, 40, 38))
    d.rectangle([W * .38, H * .415, W * .62, H * .445], fill=(112, 90, 80))
    d.polygon([(W * .5, H * .235), (W * .665, H * .30), (W * .665, H * .62), (W * .56, H * .69)], fill=(126, 101, 88))


def strip(d, W, H, c="ink", seed="1"):
    """Random numbers in groups of five."""
    r, n = random.Random(seed), int(W / H / 2.4)
    for k in range(n):
        d.text((W * k / n + H * .2, H * .1), f"{r.randint(0, 99999):05d}", font=font(H * .75, False), fill=color(c))


def plant(d, W, H, seed, ink="gold"):
    """A stitched picture of a food plant."""
    r, I, w = random.Random(f"pl{seed}"), color(ink), max(1, round(W * .035))
    kind, x, y = int(seed) % 5, W / 2, H * .92
    d.line([(x, y), (x + W * .03, H * .3)], fill=I, width=w)
    for k in range(3 + kind % 3):
        h = H * (.78 - .14 * k)
        for s in (1, -1):
            e = (x + s * W * r.uniform(.22, .36), h - H * r.uniform(.08, .2))
            d.line([(x, h), e], fill=I, width=w)
            if kind in (1, 3):
                d.ellipse([e[0] - W * .07, e[1] - W * .07, e[0] + W * .07, e[1] + W * .07], outline=I, width=w)
            elif kind == 2:
                d.line([e, (e[0], e[1] + H * .1)], fill=I, width=w)
    if kind in (0, 4):
        for k in range(5):
            for s in (1, -1):
                d.line([(x + W * .02, H * (.34 - k * .05)), (x + s * W * .12, H * (.27 - k * .05))], fill=I, width=w)
    else:
        d.ellipse([x - W * .16, H * .1, x + W * .16, H * .34], outline=I, width=w)


def sleeve(d, W, H, seed="1"):
    """A hand-painted record sleeve: broad strokes over blue."""
    r = random.Random(seed)
    d.rectangle([0, 0, W, H], fill=(28, 48, 84))
    for k in range(70):
        x, y, a = r.uniform(-.1, 1) * W, H * (.15 + .8 * (k / 70)), r.uniform(-.5, .3)
        c = r.choice(((196, 142, 62), (168, 74, 44), (212, 196, 160), (44, 88, 126), (20, 32, 58), (88, 120, 128)))
        L = W * r.uniform(.15, .5)
        for h in range(14):
            o = (h - 7) * H * .0035
            d.line([(x, y + o), (x + L * .5 * r.uniform(.9, 1.1), y + o + a * L * .25), (x + L * r.uniform(.85, 1.1), y + o + a * L * .32)], fill=tuple(max(0, min(255, v + r.randint(-16, 16))) for v in c), width=max(1, round(H * .004)))
    d.ellipse([W * .56, H * .14, W * .82, H * .40], fill=(222, 206, 170))


def mend(d, W, H, seed="1", ink="gold", n="3"):
    """Gold seams: a broken line with small stitches across."""
    r, I = random.Random(f"m{seed}"), color(ink)
    for k in range(int(n)):
        vertical = r.random() < .5
        L, M = (H, W) if vertical else (W, H)
        q, p = r.uniform(.15, .85) * M, []
        for i in range(13):
            p.append((L * i / 12, q))
            q += r.uniform(-.07, .07) * M
        if r.random() < .5:
            p = p[:r.randint(7, 11)] if r.random() < .5 else p[r.randint(2, 5):]
        put = lambda x, y: (y, x) if vertical else (x, y)              # noqa: E731
        d.line([put(*a) for a in p], fill=I, width=max(2, round(min(W, H) * .008)), joint="curve")
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            for t in range(6):
                x, y, e = x0 + (x1 - x0) * t / 6, y0 + (y1 - y0) * t / 6, min(W, H) * .016
                d.line([put(x - e * .25, y - e), put(x + e * .25, y + e)], fill=I, width=max(1, round(min(W, H) * .005)))


def thumb(d, W, H, ink="ink"):
    """A thumbprint."""
    for k in range(1, 11):
        q = k / 10.5
        p = [(W / 2 + W * .48 * q * math.cos(t) + W * .02 * math.sin(3 * t + k), H * .55 + H * .46 * q * math.sin(t) * (1 if math.sin(t) < 0 else .9) + H * .02 * math.sin(2 * t + k)) for t in [math.tau * i / 50 for i in range(51)]]
        d.line(p, fill=color(ink), width=max(1, round(W * .022)), joint="curve")


def zigzag(d, W, H, ink="coral", n="5"):
    n = int(n)
    d.line([(W * (.03 + .94 * i / n), H * (.18 if i % 2 else .82)) for i in range(n + 1)], fill=color(ink), width=round(H * .16), joint="curve")


def board(d, W, H):
    """Scored lines of a bar in twelve."""
    for k in range(1, 6):
        d.rectangle([W * k / 6 - W * .008, 0, W * k / 6 + W * .008, H], fill=(0, 0, 0))
    d.rectangle([0, H * .48, W, H * .52], fill=(0, 0, 0))


def label_wear(d, W, H, c="paler"):
    """Where a name was scratched away and the place rubbed clean."""
    r = random.Random(4)
    d.rounded_rectangle([W * .04, H * .08, W * .96, H * .92], H * .3, fill=(216, 204, 176, 190))
    for _ in range(130):
        x, y, L = r.uniform(.06, .9) * W, r.uniform(.14, .86) * H, r.uniform(.05, .22) * W
        d.line([(x, y), (x + L, y + r.uniform(-.12, .12) * H)], fill=(232, 222, 198, r.randint(120, 255)) if r.random() < .6 else (150, 128, 96, r.randint(60, 150)), width=max(1, round(H * .008)))


def motif(d, W, H, k="0", ink="gold"):
    """Ornament of an old house: a branch, a knot, a sun."""
    I, w, k, c = color(ink), max(2, round(W * .045)), int(k), (W / 2, H / 2)
    if k == 0:
        d.line([(c[0], H * .96), (c[0], H * .2)], fill=I, width=w)
        for i in range(5):
            for s in (1, -1):
                y = H * (.84 - .15 * i)
                d.pieslice([c[0] + (0 if s > 0 else -W * .40), y - H * .11, c[0] + (W * .40 if s > 0 else 0), y + H * .03], *((180, 360) if s > 0 else (180, 360)), fill=I)
        d.ellipse([c[0] - W * .1, H * .04, c[0] + W * .1, H * .2], fill=I)
    elif k == 1:
        for a in (0, 90, 180, 270):
            x, y = c[0] + W * .2 * math.cos(math.radians(a)), c[1] + W * .2 * math.sin(math.radians(a))
            d.ellipse([x - W * .24, y - W * .24, x + W * .24, y + W * .24], outline=I, width=w)
        d.ellipse([c[0] - W * .47, c[1] - W * .47, c[0] + W * .47, c[1] + W * .47], outline=I, width=w)
    else:
        for i in range(16):
            a = math.tau * i / 16
            d.line([(c[0] + W * .22 * math.cos(a), c[1] + W * .22 * math.sin(a)), (c[0] + W * (.46 if i % 2 else .36) * math.cos(a), c[1] + W * (.46 if i % 2 else .36) * math.sin(a))], fill=I, width=w)
        d.ellipse([c[0] - W * .16, c[1] - W * .16, c[0] + W * .16, c[1] + W * .16], fill=I)


def frame(d, W, H, ink="gold"):
    """A double line along the edge, with turned corners."""
    I, m = color(ink), min(W, H)
    for q, w in ((.01, .010), (.045, .005)):
        d.rectangle([m * q, m * q, W - m * q, H - m * q], outline=I, width=max(1, round(m * w)))
    for x in (0, 1):
        for y in (0, 1):
            cx, cy = m * .085 + x * (W - m * .17), m * .085 + y * (H - m * .17)
            d.ellipse([cx - m * .028, cy - m * .028, cx + m * .028, cy + m * .028], outline=I, width=max(1, round(m * .006)))


def warmth(d, W, H):
    """A strip whose fields change color when it got too warm. All are still good."""
    d.rounded_rectangle([0, 0, W - 1, H - 1], H * .2, fill=(236, 236, 232))
    for i in range(6):
        c = ((52, 92, 140), (70, 120, 160), (104, 150, 170), (150, 176, 176), (206, 206, 196), (222, 220, 210))[i]
        x = W * (.03 + .157 * i)
        d.rounded_rectangle([x, H * .16, x + W * .14, H * .84], H * .1, fill=c, outline=INK, width=max(1, round(H * .03)))
    d.polygon([(W * .97, H * .5), (W * .985, H * .2), (W * .985, H * .8)], fill=INK)


def glyph1(d, W, H, culture, k, ink="ink"):
    """One large sign."""
    glyph(d, culture, said.title[0], W * .05, 0, W * .90, color(ink, culture))


def steps(d, W, H, k):
    """What to do, without a word: numbered pictures of a body and hands."""
    k, I, R_, w = int(k), INK, (186, 52, 36), max(2, round(W * .022))
    d.rounded_rectangle([1, 1, W - 2, H - 2], W * .05, fill=(232, 234, 232), outline=I, width=max(1, w // 2))
    d.text((W * .06, H * .03), str(k + 1), font=font(H * .2), fill=I)
    d.ellipse([W * .12, H * .46, W * .30, H * .64], outline=I, width=w)     # somebody lying down
    d.rounded_rectangle([W * .32, H * .48, W * .72, H * .66], H * .07, outline=I, width=w)
    d.line([(W * .72, H * .55), (W * .93, H * .55)], fill=I, width=w * 2)
    d.line([(W * .06, H * .70), (W * .95, H * .70)], fill=I, width=w)
    x, y = (.5, .2, .55, .38, .62, .5)[k] * W, (.52, .55, .57, .57, .55, .57)[k] * H
    d.ellipse([x - W * .05, y - W * .05, x + W * .05, y + W * .05], fill=R_)
    if k in (0, 2, 4):
        d.line([(x, H * .14), (x, y - H * .09)], fill=R_, width=w * 2)
        d.polygon([(x - W * .05, y - H * .12), (x + W * .05, y - H * .12), (x, y - H * .05)], fill=R_)
    elif k in (1, 5):
        d.arc([x - W * .17, y - W * .32, x + W * .17, y + W * .02], 200, 340, fill=R_, width=w * 2)
    else:
        for s in (-1, 1):
            d.line([(x + s * W * .12, H * .2), (x + s * W * .03, H * .44)], fill=R_, width=w * 2)
    d.ellipse([W * .70, H * .10, W * .92, H * .32], outline=I, width=w)     # how long it takes
    d.pieslice([W * .73, H * .13, W * .89, H * .29], -90, -90 + 55 * (k + 1), fill=I)


def label_tea(d, W, H):
    d.rectangle([0, 0, W, H], fill=(186, 170, 208))
    frame(d, W, H, "plum")
    for i in range(5):                                                 # reeds
        x = W * (.18 + .035 * i)
        d.line([(x, H * .84), (x + W * .02 * (i - 2), H * .22)], fill=color("plum"), width=max(1, round(W * .010)))
        d.ellipse([x + W * .02 * (i - 2) - W * .012, H * .16, x + W * .02 * (i - 2) + W * .012, H * .32], fill=color("plum"))
    write(d, "lorune", said.title, W * .40, H * .20, H * .17, W * .52, color("plum"))
    for k in range(4):
        write(d, "lorune", said.next(), W * .40, H * (.50 + .09 * k), H * .055, W * .5, color("plum"))


def label_tin(d, W, H):
    """A faded supper."""
    d.rectangle([0, 0, W, H], fill=(178, 156, 116))
    d.rectangle([0, H * .06, W, H * .30], fill=(132, 62, 46))
    write(d, "pellin", said.title, W * .12, H * .10, H * .11, W * .8, (206, 190, 156))
    d.ellipse([W * .16, H * .38, W * .84, H * .80], fill=(150, 132, 102), outline=(112, 92, 70), width=max(1, round(H * .012)))
    r = random.Random(2)
    d.ellipse([W * .22, H * .42, W * .78, H * .74], fill=(122, 74, 44))
    for _ in range(26):
        x, y, q = W * r.uniform(.28, .70), H * r.uniform(.46, .68), H * r.uniform(.012, .030)
        d.ellipse([x - q, y - q * .7, x + q, y + q * .7], fill=r.choice(((158, 104, 58), (96, 106, 58), (164, 128, 78), (100, 56, 36))))
    d.text((W * .10, H * .86), "600", font=font(H * .09), fill=(92, 62, 46))
    bars(d, 4, W * .55, H * .86, W * .36, H * .08, (92, 62, 46))


def smear(d, W, H, c="606060"):
    """Paint rolled over a stencil that somebody didn't want read."""
    r, C_ = random.Random(6), color(c)
    write(d, "stelk", said.title, W * .10, H * .25, H * .30, W * .8, (28, 30, 30, 90))
    for k in range(7):
        y = H * (.14 + .12 * k)
        x0, x1 = W * r.uniform(0, .05), W * r.uniform(.92, 1)
        d.rectangle([x0, y - H * .075, x1, y + H * .075], fill=(*(min(255, v + r.randint(-6, 6)) for v in C_), 215))
        for _ in range(16):
            a = H * r.uniform(-.07, .07)
            d.line([(x1, y + a), (x1 + W * r.uniform(0, .04), y + a)], fill=C_, width=max(1, round(H * .012)))


def draw(spec, W, H):
    W, H = max(8, round(W)), max(8, round(H))
    k = 2 if W * H < 3e6 else 1
    im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    name, *args = spec.split(":")
    globals()[name](ImageDraw.Draw(im), W * k, H * k, *args)
    if name == "portrait":                                             # an old print: soft, and nearly without color
        im = Image.blend(im, im.convert("L").convert("RGBA"), .75).filter(ImageFilter.GaussianBlur(W * k * .034))
        im = Image.merge("RGBA", [b.point(lambda v, a=a: int(46 + v * .62 * a)) for b, a in zip(im.split()[:3], (1.06, 1.0, .88))] + [im.split()[3]])
    return im.resize((W, H), Image.LANCZOS) if k > 1 else im


if __name__ == "__main__":                                             # a look at everything
    import sys
    sheet = Image.new("RGB", (1600, 1500), (128, 128, 128))
    all_ = ["label:human:1", "label:hallin:2:white:accent:cold", "label:brannoc:3:grey:ink:ore", "label:selvane:4", "label:stelk:5:pale:ink:blast", "label:ombrey:6", "label:lorune:7", "label:kesh:8", "label:amarit:9", "label:marowen:1", "label:oshene:3", "label:pellin:2",
            "danger:rays", "danger:blast", "danger:poison", "sign:cold", "sign:fragile:ink:pale", "sign:live:ink:pale", "sign:liquid", "sign:gas", "sign:up", "seal:ombrey:3", "portrait", "sleeve", "plant:1", "plant:2", "plant:0", "stripes", "signature:3", "chart", "page:lorune:3"]
    for i, s in enumerate(all_):
        im = draw(s, 190, 120)
        sheet.paste(im, (10 + i % 8 * 198, 10 + i // 8 * 200), im)
    sheet.save(sys.argv[1])
