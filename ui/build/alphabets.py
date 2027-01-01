"""The Greek and Cyrillic letters of Watchkeeper Sans, drawn with the same strokes as the Latin ones. font.py calls more() once for each weight."""

# letters that look the same share one drawing
SAME = dict(zip("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧο", "ABEZHIKMNOPTYXo")) | dict(zip("АВЕКМНОРСТХІЈЅаеорсухіјѕ", "ABEKMHOPCTXIJSaeopcyxijs")) | {"ν": "v", "ћ": "hbar", "·": "periodcentered", "\u0387": "periodcentered", "\u037E": "semicolon", "№": "numero"}
NEW = {c: f"uni{ord(c):04X}" for c in "ΓΔΘΛΞΠΣΦΨΩαβγδεζηθικλμξπρσςτυφχψω" "БДЖЗИЛУЦЧШЩЪЫЬЭЮЯЄҐЂЉЊЋЏ" "бвгджзиклмнптфцчшщъыьэюяєґђљњџ"}
SAME |= {"Г": NEW["Γ"], "П": NEW["Π"], "Ф": NEW["Φ"]}
ACCENTED = "ΆΈΉΊΌΎΏΪΫάέήίόύώϊϋΐΰ" "ЙЁЇЎЃЌЍЀйёїўѓќѝѐ"
KERN = {"Γ": "period-90 comma-90 a-40 e-40 o-44 α-44 ο-44 А-44 Л-40 Д-40 л-40 д-36 hyphen-40 я-30 и-24 н-24 р-24 у-24", "У": "period-84 comma-84 a-50 e-50 o-50 Л-44 Д-44 л-44 д-44 hyphen-44", "T": "α-60 л-50 д-50 я-44 и-34 н-34 в-34 ω-56 σ-60",
        "Λ": "T-62 Y-60 O-10 V-46", "г": "period-60 comma-60 л-24 д-24 a-10 o-8", "Ь": "T-50", "ь": "т-36", "Л": "", "A": "У-50 Ч-34 ч-20 ψ-10", "P": "Л-44 Д-44 л-24 д-24", "т": "period-50 comma-50 л-20 д-20"}


def more(v, CAP, XH, ASC, DESC, OS):
    """v: everything that letters() has at hand."""
    w, h, l, b, X, add, oval, slope, hw, bd, TB, TA, bb = (v[k] for k in ("w", "h", "l", "b", "X", "add", "oval", "slope", "hw", "bd", "TB", "TA", "bb"))
    SIDE, ROUND, SLANT, bo, to, xo, t, x = (v[k] for k in ("SIDE", "ROUND", "SLANT", "bo", "to", "xo", "t", "x"))
    foot = 124                                                    # how far the foot of a letter such as Ц goes down
    stem = lambda at, H, low=0: f"M {at} {low} L {at} {H}"
    bar = lambda x0, x1, y: f"M {x0} {y} L {x1} {y}"

    def ring(x0, x1, top, bot, k=.585, mid=0):
        c, m = (x0 + x1) / 2, (top + bot) / 2
        return f"R {k} M {x0} {m + mid} L {x0} {m - mid} V {c} {bot} H {x1} {m - mid} L {x1} {m + mid} V {c} {top} H {x0} {m + mid} Z"

    def bowl(at, W, top):
        """The lower bowl of Ь, from the stem at `at` to the right edge W."""
        c = at + (W - at) * .50
        return f"M {at} {top} L {c} {top} H {W - l} {(top + b) / 2} V {c} {b} L {at} {b}"

    for up in (True, False):
        H, k = (CAP, 1) if up else (XH, .84)
        T, O = H - b, H - b + OS
        R = ROUND if up else ROUND - 4
        S = SIDE if up else 68
        n = lambda a, c: NEW[a if up else c]

        # ------------------------------------------------ Cyrillic, both cases
        W = 436 * k + X
        add(NEW["Γ"] if up else NEW["г"], W, S, 14).s(stem(l, H)).s(bar(l, W, T))
        add(n("Ґ", "ґ"), W, S, 14).s(stem(l, H)).s(bar(l, W, T)).s(f"M {W - l * .9} {T} L {W - l * .9} {H + 104 * k}", w=w * .9)
        W = 548 * k + X
        add(NEW["Π"] if up else NEW["п"], W, S, S).s(stem(l, H)).s(stem(W - l, H)).s(bar(l, W - l, T))
        if not up:
            add(NEW["н"], W, S, S).s(stem(l, H)).s(stem(W - l, H)).s(bar(l, W - l, H * .515))
        W = 566 * k + X
        q = W * .30
        add(n("Л", "л"), W, 14, S).s(stem(W - l, H)).s(bar(q - l * .6, W - l, T)).s(f"M {q} {H - 4} L {q - 4} {H * .36} V {2} {b}")
        W = 640 * k + X
        q, e = W * .30, W - 62 * k - l
        add(n("Д", "д"), W, 18, 18).s(stem(e, H)).s(bar(q - l * .7, e, T)).s(bar(0, W, b)).s(stem(l * .86, h, -foot * k), w=w * .86).s(stem(W - l * .86, h, -foot * k), w=w * .86).s(
            f"M {q} {H - 4} L {q - 4} {H * .46} C {q - 8} {H * .28} {q - 26} {H * .18} {q - 62 * k} {b}", w=w * .94)
        W = 800 * k + X * 1.5
        c, a = W / 2, w * .62
        p = add(n("Ж", "ж"), W, SLANT, SLANT).s(stem(c, H))
        for g in (1, -1):
            f = lambda d: c + g * d
            p.diag(f(a * .2), H * .46, f(c - a), H, .94).diag(f(a * .35), H * .56, f(c - a), 0, .94)
        W = 476 * k + X
        r, c, m = W - l, W * .48, H * .523
        add(n("З", "з"), W, 32, R).s(f"M {l + 2} {H * .745} V {c} {O} H {r - 14} {(O + m) / 2} V {c + 16} {m} L {W * .32} {m}").s(f"M {c} {m} L {c + 20} {m} H {r} {(m + bo) / 2} V {c} {bo} H {l} {H * .255}")
        W = 570 * k + X
        hn = w * (1.20 if up else 1.26)
        add(n("И", "и"), W, S, S).s(stem(l, H)).s(stem(W - l, H)).poly((w * .1, 0), (w * .1 + hn, 0), (W - w * .1, H), (W - w * .1 - hn, H))
        W = 560 * k + X
        add(n("Ц", "ц"), W + 54, S, 14).s(stem(l, H)).s(stem(W - l, H)).s(bar(l, W + 54, b)).s(stem(W + 54 - l * .88, h, -foot * k), w=w * .88)
        add(n("Џ", "џ"), W, S, S).s(stem(l, H)).s(stem(W - l, H)).s(bar(l, W - l, b)).s(stem(W / 2, h, -foot * k), w=w * .88)
        W = 524 * k + X
        add(n("Ч", "ч"), W, S - 12, S).s(stem(W - l, H)).s(f"M {l} {H} L {l} {H * .62} V {W * .48} {H * .385} L {W - l} {H * .385}")
        W = 790 * k + X * 1.5
        for a, c, tail in (("Ш", "ш", 0), ("Щ", "щ", 54)):
            p = add(n(a, c), W + tail, S, 14 if tail else S).s(stem(l, H)).s(stem(W / 2, H)).s(stem(W - l, H)).s(bar(l, W + tail if tail else W - l, b))
            if tail:
                p.s(stem(W + tail - l * .88, h, -foot * k), w=w * .88)
        W, m = 486 * k + X, H * (.585 if up else .60)
        add(n("Ь", "ь"), W, S, R).s(stem(l, H)).s(bowl(l, W, m))
        add(n("Ъ", "ъ"), W + 100 * k, 14, R).s(stem(100 * k + l, H)).s(bar(0, 100 * k + l, T)).s(bowl(100 * k + l, W + 100 * k, m))
        add(n("Ы", "ы"), W + 78 * k + w, S, S).s(stem(l, H)).s(bowl(l, W - 24 * k, m)).s(stem(W + 78 * k + w - l, H))
        if up:
            add(NEW["Б"], W, S, R).s(stem(l, H)).s(bowl(l, W, m)).s(bar(l, W - 34, T))
        W = 540 * k + X
        r, c, m = W - l, W * .48, H * .515
        ends = .665 if not up else .67
        add(n("Э", "э"), W, 30, R).s(f"M {l} {H * ends} V {c} {O} H {r} {H / 2} V {c} {bo} H {l} {H * (1 - ends)}").s(bar(W * .34, r, m))
        add(n("Є", "є"), W, R, 30).s(f"M {r} {H * ends} V {W - c} {O} H {l} {H / 2} V {W - c} {bo} H {r} {H * (1 - ends)}").s(bar(l, W * .66, m))
        W = 830 * k + X * 1.5
        q = 236 * k + X * .3
        add(n("Ю", "ю"), W, S, R).s(stem(l, H)).s(bar(l, q + l, m)).s(ring(q + l, W - l, O, bo, mid=16 * k))
        W = 516 * k + X
        m = H * (.46 if up else .44)
        add(n("Я", "я"), W, 20, S).s(stem(W - l, H)).s(f"M {W - l} {T} L {W * .50} {T} H {l + 14} {(T + m) / 2} V {W * .50} {m} L {W - l} {m}").poly((0, 0), (w * 1.14, 0), (W * .42 + w * .69, m + b * .4), (W * .42 - w * .45, m + b * .4))
        W = 850 * k + X * 1.5
        q, m = W * .52, H * (.56 if up else .58)
        add(n("Љ", "љ"), W, 14, R).s(stem(q, H)).s(bar(W * .19 - l * .6, q, T)).s(f"M {W * .19} {H - 4} L {W * .19 - 4} {H * .36} V 2 {b}").s(bowl(q, W, m))
        add(n("Њ", "њ"), W - 10, S, R).s(stem(l, H)).s(stem(q - 10, H)).s(bar(l, q, m)).s(bowl(q - 10, W - 10, m))

    # ---------------------------------------------------- Cyrillic, one case
    W = 560 + X
    lean = (W - hw / 2 - W * .24) / CAP
    at = lambda y: W * .24 + lean * y
    add(NEW["У"], W, SLANT - 6, SLANT - 6).diag(at(h * .5), h * .5, W - hw / 2, CAP).diag(at(CAP * .33), CAP * .33, hw / 2, CAP).s(bar(W * .24 - 120, at(h * .5) + w * .2, b))
    W = 690 + X * 1.2
    add(NEW["Φ"], W, ROUND, ROUND).s(stem(W / 2, CAP + 14, -14)).s(ring(l, W - l, CAP * .86 - b + OS, CAP * .14 + b - OS, .60))
    W = 630 + X
    add(NEW["Ђ"], W, 14, 64).s(stem(W * .30, CAP)).s(bar(0, W * .86, t)).s(f"M {W * .30} {CAP * .44} V {W * .66} {CAP * .60} H {W - l} {CAP * .40} L {W - l} 40 V {W - 190} {DESC + b + 40}", TA)
    add(NEW["Ћ"], W, 14, 64).s(stem(W * .30, CAP)).s(bar(0, W * .86, t)).s(f"M {W * .30} {CAP * .44} V {W * .66} {CAP * .60} H {W - l} {CAP * .40} L {W - l} 0", TA)
    W = 510 + X
    add(NEW["ђ"], W, 12, 64).s(stem(56 + l, ASC)).s(f"M {56 + l} {XH * .56} V {56 + (W - 56) * .54} {xo} H {W - l} {XH * .62} L {W - l} -30 V {W - 180} {DESC + b}", TA).s(f"M 0 632 L {W * .58} 632", h=h * .84)
    W = 488 + X
    add(NEW["б"], W, ROUND - 4, ROUND - 4).s(ring(l, W - l, xo, bo, .60, 10)).s(f"M {l} {XH * .46} C {l - 4} {XH * .98} {W * .22} {ASC - b - 60} {W * .52} {ASC - b - 34} C {W * .70} {ASC - b - 20} {W - l - 20} {ASC - b - 10} {W - l + 4} {ASC + 24}", [(0, 1), (.3, .96), (1, .92)])
    W = 448 + X
    r, m = W - l, XH * .525
    add(NEW["в"], W, 68, 34).s(stem(l, XH)).s(f"M {l} {x} L {W * .50} {x} H {r - 20} {(x + m) / 2} V {W * .50} {m} L {l} {m}").s(f"M {W * .48} {m} L {W * .53} {m} H {r} {(m + b) / 2} V {W * .53} {b} L {l} {b}")
    W = 458 + X
    hk = w * 1.28
    for c in ("к", "κ"):
        add(NEW[c], W, 68, SLANT - 2).s(stem(l, XH)).poly((l, 176), (l, 300), (W - hk - 12, XH), (W - 12, XH)).poly((W - hk, 0), (W, 0), (W * .52 + 30, 350), (W * .52 - 66, 276))
    W = 592 + X * 1.4
    hm = w * 1.10
    add(NEW["м"], W, 68, 68).s(stem(l, XH)).s(stem(W - l, XH)).poly((w * .35, XH), (w * .35 + hm, XH), (W / 2 + hm * .5, 120), (W / 2 - hm * .5, 120)).poly((W - w * .35, XH), (W - w * .35 - hm, XH), (W / 2 - hm * .5, 120), (W / 2 + hm * .5, 120))
    W = 440 + X
    for c in ("т", "τ"):
        add(NEW[c], W, 14, 14).s(stem(W / 2, XH)).s(bar(0, W, x))
    W = 700 + X * 1.3
    for c in ("ф", "φ"):
        add(NEW[c], W, ROUND - 4, ROUND - 4).s(stem(W / 2, ASC, DESC)).s(ring(l, W - l, xo, bo, .60, 6))

    # ---------------------------------------------------- Greek capitals
    W = 616 + X
    add(NEW["Λ"], W, SLANT, SLANT).diag(hw / 2, 0, W / 2, CAP).diag(W - hw / 2, 0, W / 2, CAP)
    add(NEW["Δ"], W + 24, SLANT, SLANT).diag(hw / 2, 0, W / 2 + 12, CAP).diag(W + 24 - hw / 2, 0, W / 2 + 12, CAP).s(bar(hw * .4, W + 24 - hw * .4, b))
    W = 626 + X
    add(NEW["Θ"], W, ROUND, ROUND).s(oval(W, to, bo, .585, 22)).s(bar(W * .30, W * .70, CAP / 2))
    W = 500 + X
    add(NEW["Ξ"], W, 44, 44).s(bar(0, W, t)).s(bar(40, W - 40, 362)).s(bar(0, W, b))
    W = 510 + X
    add(NEW["Σ"], W, 44, 34).s(bar(0, W - 10, t)).s(bar(0, W, b)).diag(w * .62, CAP - h * .6, W * .50, CAP * .49).diag(w * .62, h * .6, W * .50, CAP * .53)
    W = 690 + X * 1.2
    add(NEW["Ψ"], W, 50, 50).s(stem(W / 2, CAP)).s(f"M {l} {CAP} L {l} {CAP * .56} V {W / 2} {CAP * .27} H {W - l} {CAP * .56} L {W - l} {CAP}")
    W = 650 + X
    add(NEW["Ω"], W, 40, 40).s(bar(0, W * .36 + l, b)).s(bar(W * .64 - l, W, b)).s(f"M {W * .36} {b} L {W * .36} 100 C {W * .16} 170 {l} 260 {l} 410 V {W / 2} {to} H {W - l} 410 C {W - l} 260 {W * .84} 170 {W * .64} 100 L {W * .64} {b}")

    # ---------------------------------------------------- Greek lowercase
    tail = f"V {{c}} {b} H {{r}} {-64} V {{e}} {DESC + b + 30}"
    W = 478 + X
    add(NEW["α"], W + 46, ROUND - 4, 14).s(bd(W), TB).s(f"M {W - l} {XH} L {W - l} 130 V {W + 30} {b} L {W + 46} {b}")
    W = 482 + X
    add(NEW["β"], W, 68, 36).s(f"M {l} {DESC} L {l} 540 V {W * .48} {ASC - b} H {W - l - 22} 578 V {W * .50} 424 L {W * .36} 424").s(f"M {W * .46} 424 L {W * .52} 424 H {W - l} 222 V {W * .50} {bo} H {l} 170")
    W = 470 + X
    add(NEW["γ"], W, SLANT - 6, SLANT - 6).diag(W / 2, 10, hw / 2, XH).diag(W / 2, 10, W - hw / 2, XH).s(stem(W / 2, 70, DESC))
    W = 488 + X
    add(NEW["δ"], W, ROUND - 4, ROUND - 4).s(ring(l, W - l, XH * .96 - b, bo, .60, 4)).s(f"M {W - 34} {ASC - b} L {W * .50} {ASC - b} H {l + 62} 616 C {l + 62} 520 {W - l} 480 {W - l} {XH * .46}")
    W = 410 + X
    r, c, m = W - l, W * .54, XH * .525
    add(NEW["ε"], W, 30, 28).s(f"M {r} {XH * .74} V {c} {xo} H {l + 14} {(xo + m) / 2} V {c - 10} {m} L {W * .70} {m}").s(f"M {c} {m} L {c - 14} {m} H {l} {(m + bo) / 2} V {c} {bo} H {r} {XH * .26}")
    W = 418 + X
    add(NEW["ζ"], W, 36, 20).s(bar(20, W - 10, ASC - b)).s(f"M {W - w * .8} {ASC - b} C {W * .40} 560 {l} 400 {l} 210 " + tail.format(c=W * .54, r=W - l, e=W * .46))
    W = 454 + X
    add(NEW["η"], W, 68, 64).s(stem(l, XH)).s(f"M {l} {XH * .56} V {W * .54} {xo} H {W - l} {XH * .62} L {W - l} {DESC}", TA)
    W = 480 + X
    add(NEW["θ"], W, ROUND, ROUND).s(ring(l, W - l, ASC - b, bo, .60, 84)).s(bar(l, W - l, ASC / 2))
    W = 200 + X * .6
    add(NEW["ι"], W, 72, 16).s(f"M {l} {XH} L {l} 146 V {W - 24} {b} L {W} {b}")
    W = 470 + X
    add(NEW["λ"], W, SLANT - 6, SLANT - 6).diag(W - hw / 2, 0, W * .32, ASC).diag(hw / 2, 0, W * .53, XH * .86).s(bar(W * .10, W * .34, ASC - b))
    W = 454 + X
    add(NEW["μ"], W, 68, 68).s(stem(W - l, XH)).s(stem(l, XH, DESC)).s(f"M {W - l} {XH * .44} V {W * .46} {bo} H {l} {XH * .38} L {l} {XH}", TA)
    W = 430 + X
    add(NEW["ξ"], W, 34, 20).s(f"M {W - 30} {ASC - b} L {W * .52} {ASC - b} H {l + 24} 578 V {W * .54} 434 L {W - 56} 434").s(f"M {W * .58} 434 L {W * .52} 434 H {l} 224 " + tail.format(c=W * .54, r=W - l, e=W * .46))
    W = 560 + X
    add(NEW["π"], W, 16, 16).s(bar(0, W, x)).s(stem(W * .22, x)).s(stem(W * .78, x))
    W = 484 + X
    add(NEW["ρ"], W, 62, ROUND - 4).s(ring(l, W - l, xo, bo, .60, 10)).s(stem(l, XH * .5, DESC))
    W = 488 + X
    add(NEW["σ"], W + 66, ROUND - 4, 12).s(ring(l, W - l, xo, bo, .60, 6)).s(bar(W / 2, W + 66, x))
    W = 430 + X
    add(NEW["ς"], W, ROUND - 4, 20).s(f"M {W - l} {XH * .72} V {W * .52} {xo} H {l} {XH * .5} " + tail.format(c=W * .54, r=W - l, e=W * .46))
    W = 460 + X
    add(NEW["υ"], W, 62, ROUND).s(f"M {l} {XH} L {l} 220 V {W / 2} {bo} H {W - l} 250 L {W - l} {XH}")
    W = 470 + X
    hx = w * 1.16
    add(NEW["χ"], W, SLANT - 4, SLANT - 4).poly((0, DESC), (hx, DESC), (W, XH), (W - hx, XH)).poly((W, DESC), (W - hx, DESC), (0, XH), (hx, XH))
    W = 650 + X * 1.3
    add(NEW["ψ"], W, 60, 60).s(stem(W / 2, ASC, DESC)).s(f"M {l} {XH} L {l} 230 V {W / 2} {bo} H {W - l} 230 L {W - l} {XH}")
    W = 680 + X * 1.5
    c = W / 2
    add(NEW["ω"], W, ROUND, ROUND).s(f"M {l + 34} {XH} C {l + 6} {XH * .80} {l} {XH * .62} {l} {XH * .46} V {c * .54} {bo} H {c} {XH * .36} L {c} {XH * .66}").s(
        f"M {W - l - 34} {XH} C {W - l - 6} {XH * .80} {W - l} {XH * .62} {W - l} {XH * .46} V {W - c * .54} {bo} H {c} {XH * .36} L {c} {XH * .66}")
    W = 570 + X
    add("numero", W + 300, None, 30).s(stem(l, CAP)).s(stem(W - l, CAP)).poly((w * .1, CAP), (w * .1 + w * 1.2, CAP), (W - w * .1, 0), (W - w * .1 - w * 1.2, 0)).s(ring(W + 60, W + 260, 560, 330, .58), w=w * .8, h=h * .8).s(bar(W + 30, W + 290, 210), h=h * .8)
