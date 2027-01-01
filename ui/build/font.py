"""python ui/build/font.py : draws the game's own typeface, Watchkeeper Sans, in two weights. Writes ui/fonts/*.ttf.

Every letter is a few strokes described here and joined into one outline by outline.py. Nothing is taken from another font.
It is drawn for a screen seen from a sofa: tall lowercase, open shapes, and letters that can't be confused (I l 1, O 0, B 8, S 5).
"""
import math
import os
import re
import sys
import unicodedata

import numpy as np
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alphabets
import outline as ol

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts")
NAME = "Watchkeeper Sans"
CAP, XH, ASC, DESC, TAB = 700, 524, 742, -196, 580
OS = 9                                                            # round letters reach a little past the line


class Pen:
    """Collects the strokes of one letter."""

    def __init__(self, w, h):
        self.w, self.h, self.shapes, self.cuts = w, h, [], []

    def s(self, text, taper=None, w=None, h=None):
        for pts, closed in ol.path(text):
            self.shapes.append(ol.stroke(pts, closed, w or self.w, h or self.h, taper))
        return self

    def poly(self, *pts):
        self.shapes.append([ol.polygon(*pts)])
        return self

    def dot(self, x, y, r=None):
        r = r or self.w * .60
        return self.poly((x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r))

    def diag(self, x0, y0, x1, y1, k=1.0):
        """A slanted stroke with level ends. x0 and x1 are the middles of its ends."""
        t = self.w * k * np.hypot(x1 - x0, y1 - y0) / abs(y1 - y0) / 2
        return self.poly((x0 - t, y0), (x0 + t, y0), (x1 + t, y1), (x1 - t, y1))

    def outline(self):
        return ol.union(self.shapes, self.cuts)


def letters(w, h):
    """name -> (Pen, width of the drawing, room to its left, room to its right)."""
    G, l, b = {}, w / 2, h / 2
    X = (w - 90)                                                  # extra width that a heavier weight needs
    t, x = CAP - b, XH - b
    to, xo, bo = t + OS, x + OS, b - OS
    SIDE, ROUND, SLANT = 74 - X * .18, 46 - X * .16, 16

    def add(name, W, left=None, right=None):
        p = Pen(w, h)
        G[name] = (p, W, SIDE if left is None else left, SIDE if right is None else right)
        return p

    # ---------------------------------------------------------------- capitals
    W = 596 + X
    hw = w * 1.07
    p = add("A", W, SLANT, SLANT)
    p.diag(hw / 2, 0, W / 2, CAP).diag(W - hw / 2, 0, W / 2, CAP)
    y = 196
    i = lambda yy: hw / 2 + (W / 2 - hw / 2) * yy / CAP
    p.s(f"M {i(y)} {y} L {W - i(y)} {y}")
    W = 498 + X
    r, m = W - l, 366
    add("B", W, None, ROUND).s(f"M {l} 0 L {l} {CAP}").s(f"M {l} {t} L {W * .52} {t} H {r - 22} {(t + m) / 2} V {W * .52} {m} L {l} {m}").s(
        f"M {W * .5} {m} L {W * .55} {m} H {r} {(m + b) / 2} V {W * .55} {b} L {l} {b}")
    W = 556 + X
    r, c = W - l, W * .52
    add("C", W, ROUND, 34).s(f"M {r} {CAP * .655} V {c} {to} H {l} {CAP / 2} V {c} {bo} H {r} {CAP * .345}")
    W = 556 + X
    add("D", W, None, ROUND).s(f"M {l} 0 L {l} {CAP}").s(f"M {l} {t} L {W * .40} {t} H {W - l} {CAP * .56} L {W - l} {CAP * .44} V {W * .40} {b} L {l} {b}")
    W = 446 + X
    add("E", W, None, 40).s(f"M {l} 0 L {l} {CAP}").s(f"M {l} {t} L {W} {t}").s(f"M {l} 364 L {W - 34} 364").s(f"M {l} {b} L {W} {b}")
    add("F", W - 6, None, 26).s(f"M {l} 0 L {l} {CAP}").s(f"M {l} {t} L {W - 6} {t}").s(f"M {l} 346 L {W - 42} 346")
    W = 590 + X
    r, c = W - l, W * .5
    add("G", W, ROUND, 64).s(f"M {r - 4} {CAP * .68} V {c} {to} H {l} {CAP / 2} V {c} {bo} H {r} {CAP * .33} L {r} {330 + b} ").s(f"M {W * .56} 330 L {W} 330")
    W = 552 + X
    add("H", W).s(f"M {l} 0 L {l} {CAP}").s(f"M {W - l} 0 L {W - l} {CAP}").s(f"M {l} 362 L {W - l} 362")
    W = 276 + X
    add("I", W, 48, 48).s(f"M {W / 2} 0 L {W / 2} {CAP}").s(f"M 0 {t} L {W} {t}").s(f"M 0 {b} L {W} {b}")
    W = 400 + X
    add("J", W, 20, 70).s(f"M 120 {t} L {W - l} {t} L {W - l} 200 V {W * .47} {bo} H {l} 190")
    W = 552 + X
    p = add("K", W, None, SLANT).s(f"M {l} 0 L {l} {CAP}")
    hk = w * 1.28
    p.poly((l, 236), (l, 372), (W - hk - 12, CAP), (W - 12, CAP)).poly((W - hk, 0), (W, 0), (W * .50 + 26, 448), (W * .50 - 74, 366))
    W = 434 + X
    add("L", W, None, 24).s(f"M {l} {CAP} L {l} 0").s(f"M {l} {b} L {W} {b}")
    W = 676 + X * 1.4
    hm = w * 1.10
    p = add("M", W).s(f"M {l} 0 L {l} {CAP}").s(f"M {W - l} 0 L {W - l} {CAP}")
    p.poly((w * .35, CAP), (w * .35 + hm, CAP), (W / 2 + hm * .5, 190), (W / 2 - hm * .5, 190)).poly((W - w * .35, CAP), (W - w * .35 - hm, CAP), (W / 2 - hm * .5, 190), (W / 2 + hm * .5, 190))
    W = 570 + X
    hn = w * 1.20
    add("N", W).s(f"M {l} 0 L {l} {CAP}").s(f"M {W - l} 0 L {W - l} {CAP}").poly((w * .1, CAP), (w * .1 + hn, CAP), (W - w * .1, 0), (W - w * .1 - hn, 0))
    W = 626 + X
    oval = lambda W, top, bot, k=.60, mid=0: (f"R {k} M {l} {(top + bot) / 2 + mid} L {l} {(top + bot) / 2 - mid} V {W / 2} {bot} H {W - l} {(top + bot) / 2 - mid} "
                                      f"L {W - l} {(top + bot) / 2 + mid} V {W / 2} {top} H {l} {(top + bot) / 2 + mid} Z")
    add("O", W, ROUND, ROUND).s(oval(W, to, bo, .585, 22))
    add("Q", W, ROUND, ROUND).s(oval(W, to, bo, .585, 22)).poly((W * .50, 190), (W * .50 + w * 1.34, 190), (W + 22, -34), (W + 22 - w * 1.34, -34))
    W = 486 + X
    add("P", W, None, 32).s(f"M {l} 0 L {l} {CAP}").s(f"M {l} {t} L {W * .54} {t} H {W - l} {(t + 306) / 2} V {W * .54} 306 L {l} 306")
    W = 520 + X
    add("R", W, None, 24).s(f"M {l} 0 L {l} {CAP}").s(f"M {l} {t} L {W * .50} {t} H {W - l - 18} {(t + 322) / 2} V {W * .50} 322 L {l} 322").poly(
        (W - w * 1.14, 0), (W, 0), (W * .58 + w * .45, 340), (W * .58 - w * .69, 340))
    W = 504 + X
    r, c, m = W - l, W / 2, 358
    add("S", W, 38, 38).s(f"M {r - 10} {CAP * .705} V {c} {to} H {l + 8} 520 C {l + 8} {m + 62} {c - 70} {m + 20} {c} {m} C {c + 78} {m - 21} {r} {m - 66} {r} 190 V {c} {bo} H {l} {CAP * .285}")
    W = 524 + X
    add("T", W, 20, 20).s(f"M {W / 2} 0 L {W / 2} {CAP}").s(f"M 0 {t} L {W} {t}")
    W = 556 + X
    add("U", W, 68, 68).s(f"M {l} {CAP} L {l} 240 V {W / 2} {bo} H {W - l} 240 L {W - l} {CAP}")
    W = 588 + X
    add("V", W, SLANT - 4, SLANT - 4).diag(W / 2, 0, hw / 2, CAP).diag(W / 2, 0, W - hw / 2, CAP)
    W = 850 + X * 1.5
    hv = w * 1.0
    q = W * .285
    add("W", W, SLANT, SLANT).diag(q, 0, hv / 2, CAP, .96).diag(q, 0, W / 2, CAP, .96).diag(W - q, 0, W / 2, CAP, .96).diag(W - q, 0, W - hv / 2, CAP, .96)
    W = 560 + X
    hx = w * 1.22
    add("X", W, SLANT, SLANT).poly((0, 0), (hx, 0), (W - 14, CAP), (W - 14 - hx, CAP)).poly((W, 0), (W - hx, 0), (14, CAP), (14 + hx, CAP))
    W = 560 + X
    add("Y", W, SLANT - 6, SLANT - 6).s(f"M {W / 2} 0 L {W / 2} 300").poly((W / 2 - l, 268), (W / 2 + l, 268), (W / 2 + l, 330), (hx, CAP), (0, CAP)).poly(
        (W / 2 + l, 268), (W / 2 - l, 268), (W / 2 - l, 330), (W - hx, CAP), (W, CAP))
    W = 506 + X
    def slope(R, top):
        """The slanted stroke of a Z, from corner to corner of its two bars and as thick as an upright one."""
        a = w
        for _ in range(8):
            a = w * .98 * math.hypot(R - a, top - 2 * h) / (top - 2 * h)
        return (0, h * .5), (0, h), (R - a, top - h), (R - a, top - h * .5), (R, top - h * .5), (R, top - h), (a, h), (a, h * .5)
    add("Z", W, 40, 40).s(f"M 14 {t} L {W - 6} {t}").s(f"M 0 {b} L {W} {b}").poly(*slope(W - 6, CAP))

    # ---------------------------------------------------------------- lowercase
    TH = [(0, .62), (.22, 1), (1, 1)]                             # an arch is thinner where it leaves its stem
    W = 466 + X
    bowl = lambda W, top=xo, bot=bo: oval(W, top, bot, .60, 10)
    p = add("a", 446 + X, 38, 66)
    W = 446 + X
    p.s(f"M {l + 12} {XH * .725} V {W * .48} {xo} H {W - l} {XH * .655} L {W - l} 0").s(
        f"M {W - l} {XH * .575} L {W * .46} {XH * .575} H {l} {XH * .29} V {W * .43} {bo} H {W - l} {XH * .36}", [(0, .96), (.6, 1), (.85, .9), (1, .6)])
    W = 478 + X
    p = add("b", W, 68, ROUND - 4).s(f"M {l} 0 L {l} {ASC}")
    bb = lambda W: f"M {l} {XH * .60} V {W * .53} {xo} H {W - l} {XH * .56} L {W - l} {XH * .44} V {W * .53} {bo} H {l} {XH * .40}"
    TB = [(0, .6), (.16, 1), (.84, 1), (1, .6)]
    p.s(bb(W), TB)
    bd = lambda W: f"M {W - l} {XH * .60} V {W * .47} {xo} H {l} {XH * .56} L {l} {XH * .44} V {W * .47} {bo} H {W - l} {XH * .40}"
    add("d", W, ROUND - 4, 68).s(f"M {W - l} 0 L {W - l} {ASC}").s(bd(W), TB)
    add("p", W, 68, ROUND - 4).s(f"M {l} {DESC} L {l} {XH}").s(bb(W), TB)
    add("q", W, ROUND - 4, 68).s(f"M {W - l} {DESC} L {W - l} {XH}").s(bd(W), TB)
    add("g", W, ROUND - 4, 68).s(f"M {W - l} {XH} L {W - l} -10 V {W * .47} {DESC + b - 4} H {l + 14} {-58}").s(bd(W), TB)
    W = 432 + X
    add("c", W, ROUND - 4, 24).s(f"M {W - l} {XH * .665} V {W * .52} {xo} H {l} {XH * .5} V {W * .52} {bo} H {W - l} {XH * .335}")
    W = 470 + X
    e = XH * .495
    add("e", W, ROUND - 4, 34).s(f"M {W - l - 6} {XH * .285} V {W * .51} {bo} H {l} {XH * .5} V {W * .5} {xo} H {W - l} {XH * .56} L {W - l} {e - b}").s(f"M {l} {e} L {W - l} {e}", h=h * .94)
    W = 304 + X * .7
    add("f", W, 18, 8).s(f"M {W * .40} 0 L {W * .40} 560 V {W - 20} {ASC - b} L {W} {ASC - b}").s(f"M 0 {x} L {W - 8} {x}")
    W = 454 + X
    arch = f"M {l} {XH * .56} V {W * .54} {xo} H {W - l} {XH * .62} L {W - l} 0"
    TA = [(0, .58), (.18, 1), (1, 1)]
    add("h", W, 68, 64).s(f"M {l} 0 L {l} {ASC}").s(arch, TA)
    add("n", W, 68, 64).s(f"M {l} 0 L {l} {XH}").s(arch, TA)
    add("dotlessi", w, 72, 72).s(f"M {l} 0 L {l} {XH}")
    r = w * .59
    add("i", w, 72, 72).s(f"M {l} 0 L {l} {XH}").dot(l, ASC - r, r)
    W = 176 + X * .8
    jj = f"M {W - l} {XH} L {W - l} -30 V {W * .26} {DESC + b} L -14 {DESC + b}"
    add("dotlessj", W, 8, 72).s(jj)
    add("j", W, 8, 72).s(jj).dot(W - l, ASC - r, r)
    W = 454 + X
    p = add("k", W, 68, SLANT - 2).s(f"M {l} 0 L {l} {ASC}")
    hk = w * 1.24
    p.poly((l, 160), (l, 288), (W - hk - 14, XH), (W - 14, XH)).poly((W - hk, 0), (W, 0), (W * .50 + 30, 338), (W * .50 - 64, 268))
    W = 214 + X * .6
    add("l", W, 72, 20).s(f"M {l} {ASC} L {l} 150 V {W - 30} {b} L {W} {b}")
    W = 742 + X * 1.6
    q = W / 2
    add("m", W, 68, 64).s(f"M {l} 0 L {l} {XH}").s(f"M {l} {XH * .56} V {l + (q - l) * .58} {xo} H {q} {XH * .62} L {q} 0", TA).s(
        f"M {q} {XH * .56} V {q + (q - l) * .58} {xo} H {W - l} {XH * .62} L {W - l} 0", TA)
    W = 488 + X
    add("o", W, ROUND - 4, ROUND - 4).s(bowl(W))
    W = 306 + X * .7
    add("r", W, 68, 6).s(f"M {l} 0 L {l} {XH}").s(f"M {l} {XH * .52} V {W - 14} {xo - 4} L {W} {xo - 4}", [(0, .58), (.3, 1), (1, 1)])
    W = 408 + X
    r, c, m = W - l, W / 2, XH * .505
    add("s", W, 32, 32).s(f"M {r - 10} {XH * .715} V {c} {xo} H {l + 6} {XH * .735} C {l + 6} {m + 46} {c - 60} {m + 15} {c} {m} C {c + 64} {m - 15} {r} {m - 50} {r} {XH * .27} V {c} {bo} H {l} {XH * .285}")
    W = 306 + X * .7
    add("t", W, 16, 22).s(f"M {W * .38} {XH + 136} L {W * .38} 160 V {W - 24} {b} L {W} {b}").s(f"M 0 {x} L {W - 10} {x}")
    W = 454 + X
    add("u", W, 64, 68).s(f"M {W - l} 0 L {W - l} {XH}").s(f"M {W - l} {XH * .44} V {W * .46} {bo} H {l} {XH * .38} L {l} {XH}", TA)
    W = 462 + X
    add("v", W, SLANT - 6, SLANT - 6).diag(W / 2, 0, hw / 2, XH).diag(W / 2, 0, W - hw / 2, XH)
    W = 690 + X * 1.4
    q = W * .283
    add("w", W, SLANT - 4, SLANT - 4).diag(q, 0, hv / 2, XH, .94).diag(q, 0, W / 2, XH, .94).diag(W - q, 0, W / 2, XH, .94).diag(W - q, 0, W - hv / 2, XH, .94)
    W = 452 + X
    hx = w * 1.24
    add("x", W, SLANT - 2, SLANT - 2).poly((0, 0), (hx, 0), (W - 8, XH), (W - 8 - hx, XH)).poly((W, 0), (W - hx, 0), (8, XH), (8 + hx, XH))
    W = 468 + X
    g = W / 2 - hw / 2                                           # the tail runs on along the right arm
    lean = (W - hw / 2 - W / 2) / XH
    p = add("y", W, SLANT - 6, SLANT - 6).diag(W / 2, 0, hw / 2, XH).diag(W / 2 + lean * (DESC + h * .9), DESC + h * .9, W - hw / 2, XH)
    xx = W / 2 + lean * (DESC + h * .9)
    p.poly((xx + hw * .5, DESC + h), (xx - hw * .5, DESC + h * 1.0), (xx - hw * .62, DESC + h), (xx - 128, DESC + h), (xx - 128, DESC), (xx - 20, DESC), (xx + hw * .18, DESC + h * .3))
    W = 410 + X
    add("z", W, 34, 34).s(f"M 8 {x} L {W - 4} {x}").s(f"M 0 {b} L {W} {b}").poly(*slope(W - 4, XH))

    # ---------------------------------------------------------------- numerals: one width, so that a changing value never shakes
    def num(name, W):
        p = add(name, W)
        G[name] = (p, W, (TAB + X * .7 - W) / 2, (TAB + X * .7 - W) / 2)
        return p
    W = 462 + X * .8
    num("zero", W).s(oval(W, to, bo, .60, 90))
    num("one", 372 + X * .6).s(f"M {206 + X * .3} 0 L {206 + X * .3} {CAP}").s(f"M 0 {b} L {372 + X * .6} {b}").poly((206, CAP), (10, 574), (10, 574 - h * 1.16), (206, CAP - h * 1.16))
    W = 448 + X * .8
    r = W - l
    num("two", W).s(f"M {l} {CAP * .70} V {W * .48} {to} H {r} {CAP * .715} C {r} 420 {r - 60} 360 {W * .60} 270 L {w * .62} {h * .55}").s(f"M 6 {b} L {W} {b}")
    W = 452 + X * .8
    r, c, m = W - l, W * .47, 366
    num("three", W).s(f"M {l + 4} {CAP * .735} V {c} {to} H {r - 16} {(to + m) / 2} V {c + 24} {m} L {W * .30} {m}").s(f"M {c} {m} L {c + 24} {m} H {r} {(m + bo) / 2} V {c} {bo} H {l} {CAP * .265}")
    W = 490 + X * .8
    num("four", W).s(f"M {W - 104 - l} 0 L {W - 104 - l} {CAP}").s(f"M 0 {176} L {W} {176}").poly((0, 176 - b), (0, 176 + b + 20), (W - 104 - w * 1.16, CAP), (W - 104, CAP), (w * 1.16 - (W - 104 - w * 1.16) * (2 * b + 20) / (CAP - 196 - b), 176 - b))
    W = 450 + X * .8
    r, c = W - l, W * .48
    num("five", W).s(f"M {W - 26} {t} L {l + 22} {t} L {l + 6} 372", ).s(f"M {l + 6} 372 C {l + 50} 420 {c - 40} 440 {c + 10} 440 H {r} 226 V {c} {bo} H {l} {CAP * .25}", [(0, .8), (.1, 1), (1, 1)])
    W = 462 + X * .8
    r = W - l
    num("six", W).s(f"M {r - 14} {CAP * .745} V {W * .52} {to} H {l} {CAP * .52} L {l} 220").s(oval(W, 432, bo, .60, 6))
    W = 440 + X * .8
    num("seven", W).s(f"M 0 {t} L {W} {t}").poly((92, 0), (92 + w * 1.1, 0), (W, CAP - h), (W, CAP - h * .5), (W - w * 1.1, CAP - h * .5), (W - w * 1.1, CAP - h))
    W = 468 + X * .8
    p = num("eight", W)
    p.s(f"M {l + 20} 530 V {W / 2} {to} H {W - l - 20} 530 V {W / 2} 368 H {l + 20} 530 Z").s(f"M {l} 190 V {W / 2} 368 H {W - l} 190 V {W / 2} {bo} H {l} 190 Z")
    W = 462 + X * .8
    num("nine", W).s(f"M {l + 14} {CAP * .255} V {W * .48} {bo} H {W - l} {CAP * .48} L {W - l} 480").s(oval(W, to, CAP - 432, .60, 6))

    # ---------------------------------------------------------------- signs
    d = w * .60
    add("period", 2 * d, 56, 56).dot(d, d, d)
    add("comma", 2 * d, 50, 56).poly((0, 2 * d), (2 * d, 2 * d), (2 * d, d * .5), (d * .75, -d * 1.7), (-d * .25, -d * 1.7), (d * .5, 0), (0, 0))
    add("colon", 2 * d, 60, 60).dot(d, d, d).dot(d, XH - d, d)
    add("semicolon", 2 * d, 56, 60).dot(d, XH - d, d).poly((0, 2 * d), (2 * d, 2 * d), (2 * d, d * .5), (d * .75, -d * 1.7), (-d * .25, -d * 1.7), (d * .5, 0), (0, 0))
    add("exclam", 2 * d, 70, 70).dot(d, d, d).poly((d - l * 1.06, CAP), (d + l * 1.06, CAP), (d + l * .8, 216), (d - l * .8, 216))
    add("exclamdown", 2 * d, 70, 70).dot(d, XH - d, d).poly((d - l * 1.06, XH - CAP), (d + l * 1.06, XH - CAP), (d + l * .8, XH - 216), (d - l * .8, XH - 216))
    W = 408 + X
    qm = lambda p, f, g: p.s(f"M {f(l)} {g(CAP * .70)} V {f(W * .48)} {g(to)} H {f(W - l)} {g(CAP * .74)} C {f(W - l)} {g(430)} {f(W * .52)} {g(430)} {f(W * .47)} {g(300)} L {f(W * .47)} {g(216)}").dot(f(W * .47), g(d), d)
    qm(add("question", W, 28, 28), lambda v: v, lambda v: v)
    qm(add("questiondown", W, 28, 28), lambda v: W - v, lambda v: XH - v)
    add("hyphen", 250 + X * .4, 44, 44).s(f"M 0 262 L {250 + X * .4} 262")
    add("endash", 430, 44, 44).s("M 0 262 L 430 262")
    add("emdash", 780, 44, 44).s("M 0 262 L 780 262")
    add("underscore", 500, 0, 0).s("M 0 -120 L 500 -120")
    add("periodcentered", 2 * d, 56, 56).dot(d, 262, d)
    add("bullet", 220, 60, 60).dot(110, 300, 110)
    add("ellipsis", 6 * d + 160, 56, 56).dot(d, d, d).dot(3 * d + 80, d, d).dot(5 * d + 160, d, d)
    add("slash", 380, 10, 10).diag(w * .5, -70, 380 - w * .5, ASC, .92)
    add("backslash", 380, 10, 10).diag(380 - w * .5, -70, w * .5, ASC, .92)
    add("bar", w, 90, 90).s(f"M {l} {DESC} L {l} {ASC + 20}")
    W = 236 + X * .5
    add("parenleft", W, 50, 18).s(f"M {W - 10} {ASC + 20} C {l - 20} 560 {l - 20} 20 {W - 10} -150")
    add("parenright", W, 18, 50).s(f"M 10 {ASC + 20} C {W - l + 20} 560 {W - l + 20} 20 10 -150")
    add("bracketleft", W, 76, 24).s(f"M {W} {ASC} L {l} {ASC} L {l} -130 L {W} -130")
    add("bracketright", W, 24, 76).s(f"M 0 {ASC} L {W - l} {ASC} L {W - l} -130 L 0 -130")
    W = 290 + X * .5
    add("braceleft", W, 30, 24).s(f"M {W} {ASC} L {W - 40} {ASC} H {W * .5} 620 L {W * .5} 410 V 0 305 L 0 305 H {W * .5} 200 L {W * .5} -20 V {W - 40} -130 L {W} -130")
    add("braceright", W, 24, 30).s(f"M 0 {ASC} L 40 {ASC} H {W * .5} 620 L {W * .5} 410 V {W} 305 L {W} 305 H {W * .5} 200 L {W * .5} -20 V 40 -130 L 0 -130")
    mark = lambda x0: [(x0, CAP), (x0 + w, CAP), (x0 + w * .88, CAP - 240), (x0 + w * .12, CAP - 240)]
    add("quotesingle", w, 60, 60).poly(*mark(0))
    add("quotedbl", 2 * w + 80, 60, 60).poly(*mark(0)).poly(*mark(w + 80))
    tick = lambda p, x0, y0, s: p.poly(*[(x0 + d + s * u, y0 + s * v) for u, v in ((-d, d), (d, d), (d, -d * .5), (-d * .2, -d * 2.5), (-d * 1.1, -d * 2.5), (-d * .4, -d), (-d, -d))])
    gap = 2 * d + 64
    for name, n, yy, s in (("quoteright", 1, CAP - d, 1), ("quotedblright", 2, CAP - d, 1), ("quoteleft", 1, CAP - 2.5 * d, -1), ("quotedblleft", 2, CAP - 2.5 * d, -1), ("quotesinglbase", 1, d, 1), ("quotedblbase", 2, d, 1)):
        p = add(name, 2 * d + gap * (n - 1), 56, 56)
        for k in range(n):
            tick(p, gap * k, yy, s)
    chev = lambda p, x0, s: p.s(f"M {x0 + (200 if s > 0 else 0)} 462 L {x0 + (0 if s > 0 else 200)} 262 L {x0 + (200 if s > 0 else 0)} 62")
    for name, s, n in (("guilsinglleft", 1, 1), ("guillemotleft", 1, 2), ("guilsinglright", -1, 1), ("guillemotright", -1, 2)):
        p = add(name, 200 + 200 * (n - 1), 60, 60)
        for k in range(n):
            chev(p, 200 * k, s)
    wide = lambda name, W=440: add(name, W + X * .6, (TAB + X * .1 - W) / 2, (TAB + X * .1 - W) / 2)
    Q = 440 + X * .6
    y = 340
    wide("plus").s(f"M 0 {y} L {Q} {y}").s(f"M {Q / 2} {y - Q / 2} L {Q / 2} {y + Q / 2}", w=h)
    wide("minus").s(f"M 0 {y} L {Q} {y}")
    wide("equal").s(f"M 0 {y + 92} L {Q} {y + 92}").s(f"M 0 {y - 92} L {Q} {y - 92}")
    wide("plusminus").s(f"M 0 {y + 60} L {Q} {y + 60}").s(f"M {Q / 2} {y + 60 - 180} L {Q / 2} {y + 60 + 180}", w=h).s(f"M 0 {b} L {Q} {b}")
    wide("approxequal").s(f"M 20 {y + 50} C 120 {y + 190} {Q - 120} {y + 10} {Q - 20} {y + 150}").s(f"M 20 {y - 150} C 120 {y - 10} {Q - 120} {y - 190} {Q - 20} {y - 50}")
    k = Q * .40
    wide("multiply").s(f"M {Q / 2 - k} {y - k} L {Q / 2 + k} {y + k}", w=h, h=h).s(f"M {Q / 2 - k} {y + k} L {Q / 2 + k} {y - k}", w=h, h=h)
    wide("divide").s(f"M 0 {y} L {Q} {y}").dot(Q / 2, y + 170, d * .95).dot(Q / 2, y - 170, d * .95)
    wide("less").s(f"M {Q - 10} {y + 210} L 40 {y} L {Q - 10} {y - 210}", w=h, h=h)
    wide("greater").s(f"M 10 {y + 210} L {Q - 40} {y} L 10 {y - 210}", w=h, h=h)
    wide("lessequal").s(f"M {Q - 10} {y + 260} L 40 {y + 80} L {Q - 10} {y - 100}", w=h, h=h).s(f"M 10 {b + 60} L {Q - 10} {b + 60}")
    wide("greaterequal").s(f"M 10 {y + 260} L {Q - 40} {y + 80} L 10 {y - 100}", w=h, h=h).s(f"M 10 {b + 60} L {Q - 10} {b + 60}")
    wide("asciitilde").s(f"M 20 {y - 50} C 130 {y + 130} {Q - 130} {y - 130} {Q - 20} {y + 50}")
    wide("asciicircum").s(f"M 40 420 L {Q / 2} {CAP - 20} L {Q - 40} 420", w=h, h=h)
    add("asterisk", 320, 40, 40).s(f"M 160 {CAP} L 160 {CAP - 300}", w=h, h=h).s(f"M 30 {CAP - 75} L 290 {CAP - 225}", w=h, h=h).s(f"M 30 {CAP - 225} L 290 {CAP - 75}", w=h, h=h)
    add("numbersign", 540, 30, 30).diag(130, 0, 215, CAP, .84).diag(325, 0, 410, CAP, .84).s(f"M 20 {CAP * .67} L 540 {CAP * .67}", h=h * .86).s(f"M 0 {CAP * .31} L 520 {CAP * .31}", h=h * .86)
    W = 790 + X * 1.4
    p = add("percent", W, 36, 36).diag(W / 2 - 130, 0, W / 2 + 130, CAP, .84)
    rr = 142 + X * .35
    for cx, cy in ((rr + l * .1, CAP - rr), (W - rr - l * .1, rr)):
        q = rr - l * .82
        p.s(f"M {cx - q} {cy} V {cx} {cy + q} H {cx + q} {cy} V {cx} {cy - q} H {cx - q} {cy} Z", w=w * .82, h=h * .82)
    rr = 128 + X * .2
    q = rr - h * .4
    add("degree", 2 * rr, 40, 40).s(f"M {rr - q} {CAP - rr} V {rr} {CAP - rr + q} H {rr + q} {CAP - rr} V {rr} {CAP - rr - q} H {rr - q} {CAP - rr} Z", w=h * .8, h=h * .8)
    W = 600 + X
    add("ampersand", W, 42, 18).s(f"M {W - 6} 20 L {W * .30} 430 C {W * .15} 520 {W * .18} {to} {W * .40} {to} C {W * .64} {to} {W * .64} 500 {W * .44} 420 C {W * .10} 300 {l} 260 {l} 180 C {l} {b + 20} {W * .20} {bo} {W * .40} {bo} C {W * .66} {bo} {W * .84} 180 {W * .86} 360")
    W = 830
    add("at", W, 50, 50).s(f"R .58 M {W * .70} 60 C {W * .62} -70 {W * .52} -100 {W * .48} -100 H {l} 300 V {W * .5} {CAP - 10} H {W - l} 320 C {W - l} 180 {W * .88} 120 {W * .80} 120 C {W * .72} 120 {W * .70} 170 {W * .70} 220 L {W * .70} 460", w=w * .74, h=h * .74).s(
        f"M {W * .30} 300 V {W * .5} 450 H {W * .70} 300 V {W * .5} 140 H {W * .30} 300 Z", w=w * .78, h=h * .78)
    W = 480 + X
    r = W - l
    p = add("Euro", W + 40, 30, 30)
    p.s(f"M {r + 20} {CAP * .68} V {W * .60} {to} H {l + 62} {CAP / 2} V {W * .60} {bo} H {r + 20} {CAP * .32}").s(f"M 0 {CAP * .59} L {W * .76} {CAP * .59}", h=h * .78).s(f"M 0 {CAP * .41} L {W * .72} {CAP * .41}", h=h * .78)
    add("sterling", 480 + X, 40, 40).s(f"M {r} {CAP * .74} V {W * .60} {to} H {W * .30} {CAP * .70} L {W * .30} 180 C {W * .30} 100 {W * .2} {b} 20 {b} L {W} {b}").s(f"M 20 330 L {W * .78} 330")
    add("dollar", 504 + X, 38, 38)
    sp = G["S"][0].shapes[0]
    G["dollar"][0].shapes.append(sp)
    G["dollar"][0].s(f"M {(504 + X) / 2} -90 L {(504 + X) / 2} {CAP + 90}", w=w * .72)
    W = 440 + X
    add("section", W, 50, 50).s(f"M {W - l - 10} {CAP * .80} V {W / 2} {to} H {l + 10} {CAP * .78} C {l + 10} 460 {W - l} 440 {W - l} 300 C {W - l} 220 {W * .6} 190 {W * .5} 190", h=h * .86).s(
        f"M {W * .5} 500 C {W * .3} 490 {l} 440 {l} 390 C {l} 270 {W - l - 10} 230 {W - l - 10} 60 V {W / 2} -90 H {l + 10} 20", h=h * .86)
    add("brokenbar", w, 90, 90).s(f"M {l} {DESC} L {l} 200").s(f"M {l} 360 L {l} {ASC + 20}")
    add("grave", 200, 20, 20).poly((0, ASC), (w * 1.2, ASC), (200, 600), (200 - w * .9, 600))
    add("acute", 200, 20, 20).poly((200, ASC), (200 - w * 1.2, ASC), (0, 600), (w * .9, 600))

    # arrows and the few signs that the screens use in text
    for name, pts in (("arrowright", "M 20 300 L 560 300|M 350 510 L 560 300 L 350 90"), ("arrowleft", "M 580 300 L 40 300|M 250 510 L 40 300 L 250 90"),
                      ("arrowup", "M 300 20 L 300 560|M 90 350 L 300 560 L 510 350"), ("arrowdown", "M 300 580 L 300 40|M 90 250 L 300 40 L 510 250")):
        p = add(name, 600, 40, 40)
        for q in pts.split("|"):
            p.s(q, w=h, h=h)
    add("triangleup", 560, 40, 40).poly((0, 60), (560, 60), (280, 560))
    add("triangledown", 560, 40, 40).poly((0, 560), (560, 560), (280, 60))
    add("triangleright", 500, 40, 40).poly((0, 30), (0, 590), (500, 310))
    add("triangleleft", 500, 40, 40).poly((500, 30), (500, 590), (0, 310))
    add("diamond", 600, 40, 40).poly((300, 0), (600, 300), (300, 600), (0, 300))
    add("square", 500, 50, 50).poly((0, 50), (500, 50), (500, 550), (0, 550))
    p = add("circle", 540, 50, 50)
    p.shapes.append([ol.ellipse(270, 300, 270)])
    add("check", 560, 30, 30).s("M 30 310 L 210 110 L 530 560", w=h * 1.1, h=h * 1.1)

    # ---------------------------------------------------------------- letters of their own
    W = 800 + X
    p = add("AE", W, SLANT, 40)
    p.s(f"M {W * .50} 0 L {W * .50} {CAP}").s(f"M {W * .44} {t} L {W} {t}").s(f"M {W * .5} 364 L {W - 34} 364").s(f"M {W * .5} {b} L {W} {b}").diag(hw / 2, 0, W * .50, CAP).s(f"M {W * .17} 196 L {W * .5} 196")
    W = 880 + X
    add("OE", W, ROUND, 40).s(f"M {W * .56} 0 L {W * .56} {CAP}").s(f"M {W} {t} L {W * .36} {t} H {l} {CAP * .54} L {l} {CAP * .46} V {W * .36} {b} L {W} {b}").s(f"M {W * .56} 364 L {W - 34} 364")
    W = 760 + X * 1.5
    A = 446 + X
    add("ae", W, 38, 34).s(f"M {l + 12} {XH * .725} V {A * .48} {xo} H {A - l} {XH * .655} L {A - l} {XH * .3}").s(
        f"M {A - l} {XH * .575} L {A * .46} {XH * .575} H {l} {XH * .29} V {A * .43} {bo} H {A - l} {XH * .36}", [(0, .96), (.6, 1), (.85, .95), (1, .8)]).s(
        f"M {W - l - 6} {XH * .285} V {A - l + (W - A) * .55} {bo} H {A - l} {XH * .5} V {A - l + (W - A) * .55} {xo} H {W - l} {XH * .56} L {W - l} {e - b}").s(f"M {A - l} {e} L {W - l} {e}", h=h * .94)
    W = 820 + X * 1.5
    A = 488 + X
    add("oe", W, ROUND - 4, 34).s(bowl(A)).s(f"M {W - l - 6} {XH * .285} V {A - l + (W - A + l) * .5} {bo} H {A - l} {XH * .5} V {A - l + (W - A + l) * .5} {xo} H {W - l} {XH * .56} L {W - l} {e - b}").s(f"M {A - l} {e} L {W - l} {e}", h=h * .94)
    for name, base, W, top in (("Oslash", "O", 626 + X, CAP), ("oslash", "o", 488 + X, XH)):
        p = add(name, W, ROUND if top == CAP else ROUND - 4, ROUND if top == CAP else ROUND - 4)
        p.shapes += G[base][0].shapes
        p.diag(W * .10, -34, W * .90, top + 34, .62)
    W = 604 + X
    add("Eth", W, 26, ROUND).s(f"M {48 + l} 0 L {48 + l} {CAP}").s(f"M {48 + l} {t} L {W * .44} {t} H {W - l} {CAP * .56} L {W - l} {CAP * .44} V {W * .44} {b} L {48 + l} {b}").s(f"M 0 362 L {W * .52} 362", h=h * .9)
    G["Dcroat"] = G["Eth"]
    W = 488 + X
    add("eth", W, ROUND - 4, ROUND - 4).s(oval(W, XH * .93, bo, .60, 0)).s(f"M {W - l} {XH * .5} C {W - l} 600 {W * .5} 680 {W * .26} {ASC - 20}").s(f"M {W * .28} 560 L {W * .84} {ASC - 20}", w=h * .8, h=h * .8)
    W = 486 + X
    add("Thorn", W, None, 32).s(f"M {l} 0 L {l} {CAP}").s(f"M {l} {t - 130} L {W * .54} {t - 130} H {W - l} {(t + 176) / 2 - 65} V {W * .54} 176 L {l} 176")
    W = 478 + X
    add("thorn", W, 68, ROUND - 4).s(f"M {l} {DESC} L {l} {ASC}").s(bb(W), TB)
    W = 500 + X
    add("germandbls", W, 68, 34).s(f"M {l} 0 L {l} 500 V {W * .48} {ASC - b} H {W - l - 20} 580 V {W * .58} 420 L {W * .40} 420").s(f"M {W * .5} 420 L {W * .58} 420 H {W - l} 220 V {W * .52} {bo} L {W * .40} {bo}")
    W = 580 + X
    add("uni1E9E", W, None, 34).s(f"M {l} 0 L {l} {CAP * .62} V {W * .46} {to} L {W - 40} {to} L {W * .48} 410").s(f"M {W * .40} 410 L {W * .56} 410 H {W - l} 210 V {W * .54} {bo} L {W * .42} {bo}")
    W = 482 + X
    add("Lslash", W, 26, 24).s(f"M {48 + l} {CAP} L {48 + l} 0").s(f"M {48 + l} {b} L {W} {b}").s(f"M 0 272 L {48 + w + 150} 424", w=h * .9, h=h * .9)
    add("lslash", 280 + X * .5, 20, 14).s(f"M {80 + l} {ASC} L {80 + l} 150 V {250 + X * .5} {b} L {280 + X * .5} {b}").s(f"M 0 320 L {w + 160} 450", w=h * .9, h=h * .9)
    W = 660 + X
    add("Hbar", W, 20, 20).s(f"M {54 + l} 0 L {54 + l} {CAP}").s(f"M {W - 54 - l} 0 L {W - 54 - l} {CAP}").s(f"M {54 + l} 320 L {W - 54 - l} 320").s(f"M 0 530 L {W} 530", h=h * .9)
    W = 510 + X
    add("hbar", W, 12, 64).s(f"M {56 + l} 0 L {56 + l} {ASC}").s(f"M {56 + l} {XH * .56} V {56 + (W - 56) * .54} {xo} H {W - l} {XH * .62} L {W - l} 0", TA).s(f"M 0 632 L {W * .58} 632", h=h * .84)
    W = 534 + X
    add("dcroat", W, ROUND - 4, 12).s(f"M {478 + X - l} 0 L {478 + X - l} {ASC}").s(bd(478 + X), TB).s(f"M {W * .44} 632 L {W} 632", h=h * .84)
    W = 454 + X
    add("eng", W, 68, 64).s(f"M {l} 0 L {l} {XH}").s(f"M {l} {XH * .56} V {W * .54} {xo} H {W - l} {XH * .62} L {W - l} -30 V {W - 180} {DESC + b}", TA)
    W = 570 + X
    add("Eng", W, None, 68).s(f"M {l} 0 L {l} {CAP}").s(f"M {l} {CAP * .62} V {W * .54} {to} H {W - l} {CAP * .66} L {W - l} 0 V {W - 200} {DESC + b}", TA)
    W = 340
    add("ordfeminine", W, 40, 40).s(f"M 50 {CAP - 90} V 160 {CAP - 30} H 300 {CAP - 110} L 300 430", w=w * .7, h=h * .7).s(f"M 300 {CAP - 130} L 160 {CAP - 130} H 40 530 V 150 455 H 300 530", w=w * .7, h=h * .7)
    add("ordmasculine", W, 40, 40).s(f"M 35 565 V 170 {CAP - 30} H 305 565 V 170 440 H 35 565 Z", w=w * .7, h=h * .7)
    for name, base in (("onesuperior", "one"), ("twosuperior", "two"), ("threesuperior", "three"), ("foursuperior", "four")):
        G[name] = (base, .56, 312)
    alphabets.more(locals(), CAP, XH, ASC, DESC, OS)
    return G


def marks(w, h):
    """Accents, drawn round x = 0 with their foot at y = 0."""
    G = {}

    def add(name):
        G[name] = Pen(w, h)
        return G[name]
    u, v = w * .82, h * .84
    add("gravecomb").poly((-120, 150), (-120 + w * 1.15, 150), (62, 0), (62 - w * .82, 0))
    add("acutecomb").poly((120, 150), (120 - w * 1.15, 150), (-62, 0), (-62 + w * .82, 0))
    add("uni0302").poly((-150, 0), (-150 + u * 1.1, 0), (0, 84), (150 - u * 1.1, 0), (150, 0), (u * .58, 150), (-u * .58, 150))
    add("uni030C").poly((-150, 150), (-150 + u * 1.1, 150), (0, 66), (150 - u * 1.1, 150), (150, 150), (u * .58, 0), (-u * .58, 0))
    add("tildecomb").s("M -150 20 C -90 150 -40 110 0 72 C 40 34 90 0 150 124", w=v * .96, h=v * .96)
    r = w * .52
    add("uni0308").dot(-104, r, r).dot(104, r, r)
    add("uni0307").dot(0, r, r)
    rr = 84 + (w - 90) * .2
    add("uni030A").s(f"M {-rr + u * .35} {rr} V 0 {2 * rr - u * .35} H {rr - u * .35} {rr} V 0 {u * .35} H {-rr + u * .35} {rr} Z", w=u * .7, h=u * .7)
    add("uni0306").s("M -128 150 V 0 30 H 128 150", w=v * .96, h=v * .96)
    add("uni0304").s(f"M -140 {60} L 140 {60}", h=v * .9)
    add("uni030B").poly((30, 150), (30 - w, 150), (-140, 0), (-140 + w * .76, 0)).poly((190, 150), (190 - w, 150), (20, 0), (20 + w * .76, 0))
    d = w * .5
    add("uni0326").poly((-d, -50), (d, -50), (d, -50 - d * 1.2), (-d * .1, -50 - d * 3), (-d * 1.05, -50 - d * 3), (-d * .3, -50 - d * 1.6), (-d, -50 - d * 1.6))
    add("uni0312").poly((-d, 150), (d, 150), (d, 0), (-d, 0)).poly((-d, 0), (d, 0), (d * 1.1, -d * .9), (d * .1, -d * .9))
    add("uni0327").s("M 0 20 L -16 -62 C 70 -66 84 -110 74 -136 C 62 -176 -10 -184 -76 -164", w=v * .78, h=v * .78)
    add("uni0328").s("M 30 20 C -50 -50 -60 -150 20 -158 C 44 -160 66 -154 84 -146", w=v * .82, h=v * .82)
    return G


SIGN = {c: n for c, n in zip("0123456789", "zero one two three four five six seven eight nine".split())} | {
    ".": "period", ",": "comma", ":": "colon", ";": "semicolon", "!": "exclam", "¡": "exclamdown", "?": "question", "¿": "questiondown", "-": "hyphen", "–": "endash", "—": "emdash",
    "_": "underscore", "·": "periodcentered", "•": "bullet", "…": "ellipsis", "/": "slash", "\\": "backslash", "|": "bar", "(": "parenleft", ")": "parenright", "[": "bracketleft", "]": "bracketright",
    "{": "braceleft", "}": "braceright", "'": "quotesingle", '"': "quotedbl", "’": "quoteright", "‘": "quoteleft", "”": "quotedblright", "“": "quotedblleft", "‚": "quotesinglbase", "„": "quotedblbase",
    "‹": "guilsinglleft", "›": "guilsinglright", "«": "guillemotleft", "»": "guillemotright", "+": "plus", "−": "minus", "=": "equal", "±": "plusminus", "≈": "approxequal", "×": "multiply", "÷": "divide",
    "<": "less", ">": "greater", "≤": "lessequal", "≥": "greaterequal", "~": "asciitilde", "^": "asciicircum", "*": "asterisk", "#": "numbersign", "%": "percent", "°": "degree", "&": "ampersand", "@": "at",
    "€": "Euro", "£": "sterling", "$": "dollar", "§": "section", "¦": "brokenbar", "`": "grave", "´": "acute", "→": "arrowright", "←": "arrowleft", "↑": "arrowup", "↓": "arrowdown", "▲": "triangleup",
    "▼": "triangledown", "►": "triangleright", "◄": "triangleleft", "◆": "diamond", "■": "square", "●": "circle", "✓": "check", "Æ": "AE", "æ": "ae", "Œ": "OE", "œ": "oe", "Ø": "Oslash", "ø": "oslash", "Ð": "Eth",
    "Đ": "Dcroat", "đ": "dcroat", "ð": "eth", "Þ": "Thorn", "þ": "thorn", "ß": "germandbls", "ẞ": "uni1E9E", "Ł": "Lslash", "ł": "lslash", "Ħ": "Hbar", "ħ": "hbar", "ŋ": "eng", "Ŋ": "Eng", "ı": "dotlessi", "ȷ": "dotlessj",
    "ª": "ordfeminine", "º": "ordmasculine", "¹": "onesuperior", "²": "twosuperior", "³": "threesuperior", "⁴": "foursuperior"}
MARK = {"\u0300": "gravecomb", "\u0301": "acutecomb", "\u0302": "uni0302", "\u0303": "tildecomb", "\u0304": "uni0304", "\u0306": "uni0306", "\u0307": "uni0307", "\u0308": "uni0308", "\u030A": "uni030A",
        "\u030B": "uni030B", "\u030C": "uni030C", "\u0326": "uni0326", "\u0327": "uni0327", "\u0328": "uni0328"}
ACCENTED = ("ÀÁÂÃÄÅÇÈÉÊËÌÍÎÏÑÒÓÔÕÖÙÚÛÜÝàáâãäåçèéêëìíîïñòóôõöùúûüýÿĀāĂăĄąĆćĈĉĊċČčĎďĒēĔĕĖėĘęĚěĜĝĞğĠġĢģĤĥĨĩĪīĬĭĮįİĴĵĶķĹĺĻļĽľŃńŅņŇňŌōŎŏŐőŔŕŖŗŘřŚśŜŝŞşŠšŢţŤťŨũŪūŬŭŮůŰűŲųŴŵŶŷŸŹźŻżŽž"
            "ȘșȚțẀẁẂẃẄẅỲỳǪǫǦǧǨǩ")
KERN = {"A": "T-62 V-46 W-28 Y-66 v-18 y-20 t-10 quoteright-50 O-10 C-10 G-10 Q-10 U-8", "T": "A-62 a-64 c-62 e-62 o-62 s-58 r-44 u-44 y-36 w-34 v-36 period-70 comma-70 hyphen-52 O-10 m-44 n-44 g-60",
        "V": "A-46 a-34 e-32 o-32 period-64 comma-64 hyphen-24 u-16 O-8", "W": "A-28 a-22 e-20 o-20 period-46 comma-46 hyphen-14", "Y": "A-66 a-54 e-56 o-56 s-46 u-36 period-70 comma-70 hyphen-50 O-16",
        "L": "T-64 V-52 W-34 Y-70 y-26 v-22 quoteright-70 O-14 hyphen-30", "P": "A-50 a-16 e-16 o-16 period-90 comma-90 hyphen-20", "F": "A-44 a-20 e-16 o-16 period-76 comma-76 hyphen-16", "R": "T-16 V-12 Y-18 O-6",
        "K": "O-18 C-18 o-16 e-16 y-20 hyphen-30", "D": "T-12 V-12 Y-18 A-12 period-16", "O": "T-12 V-10 Y-18 A-12 X-16 period-16", "r": "period-54 comma-54 a-10 hyphen-16", "f": "period-26 comma-26", "v": "period-40 comma-40 a-4 o-6 e-6",
        "w": "period-34 comma-34", "y": "period-40 comma-40 o-6", "k": "o-12 e-12 hyphen-20", "seven": "period-60 comma-60", "x": "o-8 e-8"}
LICENSE = "Copyright BachNewton. All rights reserved. See LICENSE.md of space-game-assets."
LICENSE_URL = "https://github.com/BachNewton/space-game-assets/blob/main/LICENSE.md"


def sub(contours, sc, dx, dy):
    return [[tuple(p * sc + np.array([dx, dy]) for p in s) for s in c] for c in contours]


def draw(contours):
    """Outlines to a TrueType glyph: the outside runs clockwise."""
    pen = TTGlyphPen(None)
    r = lambda p: (int(round(p[0])), int(round(p[1])))
    for c in contours:
        c = ol.reverse(c)
        pen.moveTo(r(c[0][0]))
        for i, s in enumerate(c):
            if len(s) == 3:
                pen.qCurveTo(r(s[1]), r(s[2]))
            elif i < len(c) - 1:
                pen.lineTo(r(s[1]))
        pen.closePath()
    return pen.glyph()


def build(style, w, h, number):
    G, M = letters(w, h), marks(w, h)
    order, glyphs, metric, cmap, shape, adv = [".notdef", "space"], {}, {}, {32: "space", 160: "space", 0x202F: "space", 0x2009: "space"}, {}, {}
    box = Pen(w, h).s("M 40 40 L 40 660 L 440 660 L 440 40 Z", w=50, h=50)
    glyphs[".notdef"], metric[".notdef"] = draw(box.outline()), (480, 15)
    glyphs["space"], metric["space"] = TTGlyphPen(None).glyph(), (236, 0)

    def put(name, contours, advance):
        order.append(name) if name not in order else None
        shape[name], adv[name] = contours, advance
        glyphs[name] = draw(contours)
        xs = [p[0] for c in contours for s in c for p in s]
        metric[name] = (int(round(advance)), int(round(min(xs))) if xs else 0)
    for name, g in G.items():
        if isinstance(g[0], Pen):
            p, W, left, right = g
            put(name, sub(p.outline(), 1, left, 0), W + left + right)
    for name, g in G.items():
        if isinstance(g[0], str):
            heavy = letters(w / g[1] * .80, h / g[1] * .80)[g[0]]
            put(name, sub(heavy[0].outline(), g[1], 30, g[2]), heavy[1] * g[1] + 60)
    for name, p in M.items():
        put(name, p.outline(), 0)
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
        cmap[ord(c)] = c
    cmap |= {ord(c): n for c, n in SIGN.items()} | {ord(c): n for c, n in MARK.items()} | {0xAD: "hyphen", 0x2010: "hyphen", 0x2011: "hyphen", 0x2022: "bullet", 0x2019: "quoteright", 0x25C6: "diamond"}
    cmap |= {ord(c): n for c, n in (alphabets.SAME | alphabets.NEW).items()}
    for c in ACCENTED + alphabets.ACCENTED:
        base, mark = unicodedata.normalize("NFD", c)[:2]
        m, base = MARK[mark], cmap[ord(base)]
        name = f"uni{ord(c):04X}"
        if mark in "\u0300\u0301\u0302\u0303\u0304\u0306\u0307\u0308\u030A\u030B\u030C" and base in "ij":
            base = {"i": "dotlessi", "j": "dotlessj"}[base]
        b = shape[base]
        P = np.array([p for q in b for s in q for p in s])
        x0, x1 = P[:, 0].min(), P[:, 0].max()
        low = c.islower()
        cx, y = (x0 + x1) / 2, (XH if low else CAP) + 64
        wide = 0
        if base in "bdhkl" or (base == "t" and mark == "\u030C"):
            y = ASC + 40
        if mark == "\u030C" and base in "dltL":                   # Czech and Slovak write these with a mark at the side
            m, cx, y, wide = "uni0312", x1 + 20 + w * .2, (ASC if low else CAP) - 150, 30 + w * .4
            if base == "t":
                cx, y = x1 - 6, XH + 74
            if base == "L":
                cx, wide = x1 - 40, 0
        if base == "j" or base == "dotlessj":
            cx = x1 - w / 2
        if base == "g" and mark == "\u0327":                      # the lowercase g carries its comma on top
            m, y = "uni0312", XH + 110
        elif mark in "\u0326\u0327\u0328":
            y = 0
            if mark == "\u0328":
                cx = x1 - w * .62
            if mark == "\u0327" and base not in "CcSs":
                m = "uni0326"
                y = DESC + 10 if base == "g" else 0
        if mark == "\u030A" and base in "Aa":
            y -= 24
        if c in "ΆΈΉΊΌΎΏ":                                        # Greek capitals carry the accent in front
            put(name, sub(shape[m], 1, 62 + w * .3, CAP - 150) + sub(b, 1, 62 + w * .7, 0), adv[base] + 62 + w * .7)
            cmap[ord(c)] = name
            continue
        if c in "ΐΰ":
            r = w * .46
            put(name, sub(b, 1, 0, 0) + sub(Pen(w, h).dot(-196, r, r).dot(196, r, r).outline(), 1, cx, y) + sub(shape["acutecomb"], .86, cx, y + 30), adv[base])
            cmap[ord(c)] = name
            continue
        put(name, sub(b, 1, 0, 0) + sub(shape[m], 1, cx, y) if mark != "\u0328" else ol.union([b, sub(shape[m], 1, cx, y)]), adv[base] + wide)
        cmap[ord(c)] = name
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metric)
    fb.setupHorizontalHeader(ascent=960, descent=-260)
    full = f"{NAME} {style}"
    fb.setupNameTable(dict(copyright="Copyright (c) 2026 BachNewton", familyName=NAME, styleName=style, uniqueFontIdentifier=f"1.0;{full}", fullName=full,
                           psName=full.replace(" ", "").replace("SansR", "Sans-R").replace("SansB", "Sans-B"), version="Version 1.000", licenseDescription=LICENSE, licenseInfoURL=LICENSE_URL))
    fb.setupOS2(sTypoAscender=960, sTypoDescender=-260, sTypoLineGap=0, usWinAscent=1000, usWinDescent=300, sxHeight=XH, sCapHeight=CAP, usWeightClass=number, achVendID="WTCH",
                fsSelection=0x20 if style == "Bold" else 0x40, fsType=0, ulUnicodeRange1=0b1010000111, ulCodePageRange1=0b110011111)
    fb.setupPost(isFixedPitch=0, underlinePosition=-120, underlineThickness=int(h))
    fb.font["head"].macStyle = 1 if style == "Bold" else 0
    fam = {}                                                      # accented letters are kerned like their plain ones
    for c in ACCENTED + alphabets.ACCENTED:
        fam.setdefault(cmap[ord(unicodedata.normalize("NFD", c)[0])], []).append(f"uni{ord(c):04X}")
    pairs = {a: rows.split() for a, rows in KERN.items()}
    for a, rows in alphabets.KERN.items():
        pairs.setdefault(a if len(a) > 1 else cmap[ord(a)], []).extend(rows.split())
    fea = ["languagesystem DFLT dflt; languagesystem latn dflt; languagesystem grek dflt; languagesystem cyrl dflt;", "feature kern {"]
    cls = lambda n: "[" + " ".join([n] + fam.get(n, [])) + "]"
    done = set()
    for a, rows in pairs.items():
        for one in rows:
            b, v = re.match(r"(\w+?)(-\d+)", one).groups()
            b = cmap[ord(b)] if len(b) == 1 else b
            if (a, b) not in done:
                fea.append(f"  pos {cls(a)} {cls(b)} {v};")
            done.add((a, b))
    fea.append("} kern;")
    addOpenTypeFeaturesFromString(fb.font, "\n".join(fea))
    os.makedirs(OUT, exist_ok=True)
    file = os.path.join(OUT, f"WatchkeeperSans-{style}.ttf")
    fb.font["head"].created = fb.font["head"].modified = 3881779200      # a fixed date, so the same script gives the same file
    fb.font.recalcTimestamp = False
    fb.save(file)
    print("FONT", os.path.basename(file), len(cmap), "characters", len(order), "glyphs", os.path.getsize(file) // 1024, "kB")


if __name__ == "__main__":
    build("Regular", 92, 80, 400)
    build("Bold", 142, 116, 700)
