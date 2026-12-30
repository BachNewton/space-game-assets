"""Heads for every species: one simple designed shape with a mouth, eyelids, brows, ears, hair and facial signs.

    from face import Head
    h = Head(width=.08, ears=dict(kind="long"), signs=[...])
    parts = h.parts()                      # {"skin": (points, faces), "lids": ..., "hair": ...}  facing -Y, origin mid head
    parts = h.parts(**VISEMES["aa"])       # the same points and faces in another pose: subtract to get a morph target

Everything lies on one surface, radius(direction), so parts can't sink into each other: hair, brows, freckles, plates and
horns all start from it. Angles are in degrees: az 0 is straight ahead and + is the character's left, el is up.
"""
import numpy as np

rad = np.radians
VISEMES = {
    "sil": {}, "PP": dict(press=1), "FF": dict(up=1.5, down=1, tuck=1), "TH": dict(up=2, down=3, tongue=1), "DD": dict(up=2, down=3, tongue=.6),
    "kk": dict(up=2.5, down=4.5), "CH": dict(up=3, down=3.5, wide=.72, pucker=.6), "SS": dict(up=1.8, down=1.8, wide=1.1), "nn": dict(up=2, down=3, tongue=.8),
    "RR": dict(up=2.5, down=3, wide=.8, pucker=.4), "aa": dict(up=3.5, down=11, wide=.95), "E": dict(up=3, down=6, wide=1.12), "I": dict(up=2.5, down=4, wide=1.2),
    "O": dict(up=4, down=8, wide=.68, pucker=.7), "U": dict(up=2.5, down=4, wide=.5, pucker=1)}
FACES = {"blink": dict(blink=1), "smile": dict(smile=4, wide=1.15, squint=.25), "frown": dict(smile=-4), "brows_up": dict(brow_lift=4), "brows_down": dict(brow_lift=-2.5, brow_tilt=-5),
         "brows_worried": dict(brow_tilt=7, brow_lift=2), "eyes_wide": dict(squint=-.45), "squint": dict(squint=.55),
         "look_left": dict(look=(.34, 0)), "look_right": dict(look=(-.34, 0)), "look_up": dict(look=(0, .28)), "look_down": dict(look=(0, -.28))}


def ease(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def way(az, el):
    az, el = np.broadcast_arrays(rad(np.asarray(az, float)), rad(np.asarray(el, float)))
    return np.stack([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)], -1)


def grid(rows, cols, loop=True, start=0, flip=False):
    n = cols if loop else cols - 1
    f = [(start + i * cols + j, start + i * cols + (j + 1) % cols, start + (i + 1) * cols + (j + 1) % cols, start + (i + 1) * cols + j) for i in range(rows - 1) for j in range(n)]
    return [q[::-1] for q in f] if flip else f


def join(items):
    v, f, at = [], [], 0
    for p, q in items:
        v.append(np.asarray(p))
        f += [tuple(i + at for i in t) for t in q]
        at += len(p)
    return (np.concatenate(v), f) if v else (np.zeros((0, 3)), [])


class Head:
    def __init__(self, width=.078, height=.112, depth=.098, jaw=.72, crown=.96, square=2.4, flat=.1, neck=.052, neck_len=.10, neck_back=.012,
                 nose=dict(), mouth=dict(), eyes=dict(), brows=dict(), ears=dict(), hair=None, signs=()):
        self.s = dict(w=width, h=height, d=depth, jaw=jaw, crown=crown, n=square, flat=flat, neck=neck, neck_len=neck_len, neck_back=neck_back)
        self.nose = dict(el=-14, size=.017, wide=11, up=17, down=6) | nose
        self.mouth = dict(el=-37, wide=13, smile=1.6, lips=.0017, tone=True) | mouth
        self.eyes = dict(az=25, el=2, w=.0125, h=.017, out=.42, iris=.74, open_up=40, open_down=48, slant=0) | eyes
        self.brows = dict(el=23, wide=15, thick=2.0, arch=2.5, tilt=0, lift=.003, inner=None) | brows if brows is not None else None
        self.ears = dict(kind="round", az=96, el=-6, long=.026, wide=.017, lean=15, out=22) | ears if ears is not None else None
        self.hair, self.signs = hair, list(signs)

    # ---- the one surface
    def radius(self, d):
        s = self.s
        shape = d.shape[:-1]
        d = d.reshape(-1, 3)
        lo, hi = np.zeros(len(d)), np.full(len(d), .4)
        for _ in range(22):
            r = (lo + hi) / 2
            p = d * r[:, None]
            t = p[:, 2] / s["h"]
            taper = np.where(t < 0, 1 + (s["jaw"] - 1) * ease(-t, -.1, 1.05), 1 + (s["crown"] - 1) * ease(t, 0, 1))
            dep = s["d"] * np.where(p[:, 1] < 0, (1 - s["flat"]) * (1 + (taper - 1) * .3), 1 - .35 * ease(-t, 0, 1))
            f = np.abs(p[:, 0] / (s["w"] * taper)) ** s["n"] + np.abs(p[:, 1] / dep) ** s["n"] + np.abs(t) ** s["n"]
            lo, hi = np.where(f < 1, r, lo), np.where(f < 1, hi, r)
        r = lo
        A = (d[:, 0] ** 2 + d[:, 1] ** 2).clip(1e-9)
        nb, nr = s["neck_back"], s["neck"]
        n = (d[:, 1] * nb + np.sqrt(np.maximum((d[:, 1] * nb) ** 2 - A * (nb * nb - nr * nr), 0))) / A
        n = np.minimum(n, (s["h"] + s["neck_len"]) / np.maximum(-d[:, 2], 1e-3))
        soft = .006
        r = np.where(d[:, 2] < -.05, soft * np.logaddexp(r / soft, np.minimum(n, .5) / soft - .5), r)
        az, el = np.degrees(np.arctan2(d[:, 0], -d[:, 1])), np.degrees(np.arcsin(d[:, 2].clip(-1, 1)))
        q = self.nose
        e = el - q["el"]
        r = r + q["size"] * np.exp(-(az / q["wide"]) ** 2 - (e / np.where(e > 0, q["up"], q["down"])) ** 2)
        for g in self.signs:
            if g.get("kind", "ridge") == "ridge":
                r = r + self.ridge(g, d)
        return r.reshape(shape)

    def ridge(self, g, d):
        """Raised path through points [(az, el), ...]: width in degrees, height in metres, edge soft (0) to crisp plate (1)."""
        out = np.zeros(len(d))
        sides = (1, -1) if g.get("mirror", True) else (1,)
        for m in sides:
            p = way([m * a for a, _ in g["path"]], [b for _, b in g["path"]])
            best, along = np.full(len(d), 1e9), np.zeros(len(d))
            for i in range(len(p) - 1):
                ab = p[i + 1] - p[i]
                t = np.clip(((d - p[i]) @ ab) / (ab @ ab), 0, 1)
                x = np.degrees(np.linalg.norm(d - (p[i] + t[:, None] * ab), axis=1))
                along = np.where(x < best, (i + t) / (len(p) - 1), along)
                best = np.minimum(best, x)
            w = g["width"] * (1 + (g.get("taper", 1) - 1) * along)
            k = g.get("edge", 0)
            h = (1 - k) * np.exp(-(best / w) ** 2) + k * (1 - ease(best, w * .8, w * 1.25))
            out = np.maximum(out, g["height"] * (1 + (g.get("fade", 1) - 1) * along) * h)
        return out

    def on(self, az, el, lift=0.):
        d = way(az, el)
        return d * (self.radius(d) + lift)[..., None]

    def jaw_drop(self, p, drop):
        """Lower face follows the jaw; the skull and the neck stay."""
        if not drop:
            return p
        d = p / np.linalg.norm(p, axis=-1, keepdims=True).clip(1e-9)
        el, az = np.degrees(np.arcsin(d[..., 2].clip(-1, 1))), np.degrees(np.arctan2(d[..., 0], -d[..., 1]))
        k = ease(self.mouth["el"] - el, -3, 9) * (1 - ease(np.abs(az), 55, 100)) * (1 - ease(-el, 62, 80))
        return p + np.stack([0 * k, .15 * drop * k, -drop * k], -1)

    # ---- parts
    def face(self, up=0, down=0, wide=1, smile=0, pucker=0, press=0, tuck=0, **_):
        m, cols = self.mouth, 64
        th = np.linspace(0, 2 * np.pi, cols, endpoint=False)
        c, s = np.cos(th), np.sin(th)
        W, sm = m["wide"] * wide, m["smile"] + smile
        edge = np.stack([W * np.sign(c) * np.abs(c) ** .9, np.where(s > 0, up + .12, down + .12) * np.sign(s) * np.abs(s) ** .8 + sm * (np.abs(c) ** 2.2 - .35)], 1)
        full = 32 * np.stack([c, s], 1)
        near = np.array([0, .03, .07, .12, .18, .25, .33, .42, .52, .63, .75, .87, 1])
        far = np.concatenate([np.linspace(35.5, 100, 20), np.linspace(108, 176, 9)])
        xy = [edge * (1 - k) + full * k for k in near] + [np.stack([c, s], 1) * a for a in far]
        s_ = np.concatenate([near, 1 + np.arange(1, len(far) + 1)])
        ax, ex = way(0, m["el"]), np.array([1., 0, 0])
        ez = np.cross(ax, ex) * -1
        ez = ez if ez[2] > 0 else -ez
        rows = []
        drop = down * .0012
        self.skin_rows = len(xy)
        for k, q in zip(s_, xy):
            a = np.linalg.norm(q, axis=1)
            u = q / a.clip(1e-9)[:, None]
            d = np.cos(rad(a))[:, None] * ax + np.sin(rad(a))[:, None] * (u[:, :1] * ex + u[:, 1:] * ez)
            r = self.radius(d)
            lip = np.exp(-((k - .085) / .06) ** 2) * (.35 + .65 * np.abs(s) ** .6)
            r = r + m["lips"] * (1 - .8 * press) * lip + .009 * pucker * np.exp(-(k / .3) ** 2) - .0035 * tuck * np.where(s < 0, 1, 0) * np.exp(-(k / .16) ** 2) - .003 * np.exp(-(k / .035) ** 2)
            rows.append(self.jaw_drop(d * r[:, None], drop * ease(k, .5, 1.) if k <= 1 else drop))
        inside = [rows[0] * f + (ax * .075 - rows[0] * f) * g for f, g in ((.95, .0), (.86, .12), (.74, .5))]
        v = np.concatenate(rows + [rows[-1].mean(0, keepdims=True)])
        n = len(v) - 1
        f = grid(len(rows), cols, flip=False) + [((len(rows) - 1) * cols + (j + 1) % cols, n, (len(rows) - 1) * cols + j) for j in range(cols)]
        lips = grid(5, cols)
        mv = np.concatenate([rows[0], *inside, inside[-1].mean(0, keepdims=True) * .9])
        mf = grid(4, cols, flip=True) + [(3 * cols + j, 3 * cols + (j + 1) % cols, 4 * cols) for j in range(cols)]
        return v, f, set(lips), (mv, mf), drop

    def teeth(self, drop, tongue):
        m, out = self.mouth, []
        for sign in (1, -1):
            a = np.linspace(-m["wide"], m["wide"], 15)
            far = 5.0 if sign > 0 else 2.3
            rows = []
            for e, k in ((sign * far, .0115), (sign * far, .0075), (sign * .5, .0075), (sign * .5, .0115)):
                rows.append(self.on(a, np.full(15, m["el"] + m["smile"] * .3 + e)) * [.94, 1, 1] + np.array([0, k, 0]))
            p = np.concatenate(rows)
            out.append((p + (np.array([0, .15 * drop, -drop]) if sign < 0 else 0), grid(4, 15, loop=False)))
        t, p = np.meshgrid(np.linspace(0, 2 * np.pi, 20, endpoint=False), np.linspace(.05, np.pi - .05, 9))
        c = self.on(0, m["el"] - 4) + np.array([0, .031, 0]) + np.array([0, .1 * drop, -drop * .85 + .006 * tongue])
        c = c + way(0, m["el"]) * .010 * tongue
        size = np.array([.018 * m["wide"] / 13, .021, .0055])
        tv = c + np.stack([np.sin(p) * np.cos(t), np.cos(p), np.sin(p) * np.sin(t)], -1).reshape(-1, 3) * size
        return join(out), (tv, grid(9, 20))

    def eye_parts(self, blink=0, squint=0, look=(0, 0), **_):
        e, balls, iris, lids = self.eyes, [], [], []
        for m in (1, -1):
            d = way(m * e["az"], e["el"])
            size = np.array([e["w"], .011, e["h"]])
            c = d * (self.radius(d[None])[0] - .011 * (1 - e["out"]))
            turn = rad(m * e["az"] * .45)
            R = np.array([[np.cos(turn), -np.sin(turn), 0], [np.sin(turn), np.cos(turn), 0], [0, 0, 1]])
            z = rad(m * e["slant"])
            R = R @ np.array([[np.cos(z), 0, np.sin(z)], [0, 1, 0], [-np.sin(z), 0, np.cos(z)]])
            put = lambda q: c + (q * size) @ R.T
            t, p = np.meshgrid(np.linspace(0, 2 * np.pi, 28, endpoint=False), np.linspace(.02, np.pi - .02, 11))
            balls.append((put(np.stack([np.sin(p) * np.cos(t), -np.cos(p), np.sin(p) * np.sin(t)], -1).reshape(-1, 3)), grid(11, 28, flip=True)))
            k, t = np.meshgrid(np.linspace(.001, 1, 7), np.linspace(0, 2 * np.pi, 28, endpoint=False), indexing="ij")
            small = min(size[0], size[2]) * e["iris"] if e["iris"] < .95 else None
            x = k * np.cos(t) * (small / size[0] if small else .97)
            y = k * np.sin(t) * ((small * 1.25) / size[2] if small else .97)
            if e["iris"] < .95:                                       # solid dark eyes have no pupil to move
                x, y = x + look[0], y + look[1]
            iris.append((put(np.stack([x, -np.sqrt((1 - x * x - y * y).clip(0)) - .03, y], -1).reshape(-1, 3)), grid(7, 28, flip=False)))
            for up in (1, -1):
                o = e["open_up"] if up > 0 else e["open_down"]
                o = o * (1 - (squint if squint > 0 else squint * .8))
                a0 = o * (1 - blink) + (-16 if up > 0 else 14) * blink
                rows = []
                for a, q in ((a0, 1.01), (a0, 1.09), (a0 + 5, 1.12), *[(a0 + (118 - a0) * i / 7, 1.10) for i in range(1, 8)]):
                    s = np.linspace(.05, np.pi - .05, 21)
                    rows.append(put(q * np.stack([np.cos(s), -np.sin(s) * np.cos(rad(a)), up * np.sin(s) * np.sin(rad(a))], 1)))
                lids.append((np.concatenate(rows), grid(len(rows), 21, loop=False, flip=up < 0)))
        return join(balls), join(iris), join(lids)

    def brow_parts(self, brow_lift=0, brow_tilt=0, **_):
        b, e, out = self.brows, self.eyes, []
        for m in (1, -1):
            u = np.linspace(0, 1, 13)
            start = b["inner"] if b["inner"] is not None else e["az"] - b["wide"] / 2
            az = start + u * b["wide"]
            el = b["el"] + b["arch"] * np.sin(np.pi * u ** .8) + b["tilt"] * (u - .5) + brow_lift + brow_tilt * (.5 - u) * 1.2
            th = b["thick"] * (1 - .5 * u ** 2) * np.where((u == 0) | (u == 1), .35, 1)
            rows = [self.on(m * az, el + k * th, h) for k, h in ((-1, -.0012), (-.72, b["lift"] * .75), (0, b["lift"]), (.72, b["lift"] * .75), (1, -.0012))]
            out.append((np.concatenate(rows), grid(5, 13, loop=False, flip=m < 0)))
        return join(out)

    def ear_parts(self):
        q, out = self.ears, []
        kind = q["kind"]
        for m in (1, -1):
            base = self.on(m * q["az"], q["el"], -.002)
            up = np.array([0, np.sin(rad(q["lean"])), np.cos(rad(q["lean"]))])                   # leaning back
            back = np.array([0, np.cos(rad(q["lean"])), -np.sin(rad(q["lean"]))])
            side = np.array([m, 0, 0.])
            o = rad(q["out"])
            back2, nrm = back * np.cos(o) + side * np.sin(o), side * np.cos(o) - back * np.sin(o)
            t = np.linspace(0, 2 * np.pi, 28, endpoint=False)
            L, B = q["long"], q["wide"]
            y, x = np.sin(t) * L, np.cos(t) * B
            if kind == "long":                                                                     # drawn out to a soft point, swept back
                k = ease(np.sin(t), -.2, 1)
                y, x = y * (1 + .5 * k), x * (1 - .55 * k) + .55 * L * k
            if kind == "lobed":
                k = ease(-np.sin(t), .2, 1)
                y, x = y * (1 + .8 * k), x * (1 - .35 * k)
            T, rows = max(.006, B * .32), []
            for r, h in ((.02, -.25), (.35, -.15), (.6, .15), (.8, .62), (.93, .6), (1, .15), (.93, -.4), (.7, -.65), (.4, -.75), (.02, -.8)):
                rows.append(base + np.outer(x * r + B * .62, back2) + np.outer(y * r, up) + nrm * T * h)
            out.append((np.concatenate(rows), grid(len(rows), 28, flip=m > 0)))
        return join(out)

    def hair_part(self, drop=0):
        h = dict(thick=.012, front=42, temple=30, side=10, nape=-38, lumps=0, lump_size=16) | self.hair
        kind = h.get("kind", "cap")
        n = 72
        t = np.linspace(0, 2 * np.pi, n, endpoint=False)
        if kind == "fur":                                        # a ring of fur around the face, beard included
            ax = way(0, h.get("mid", -8))
            ex, rows = np.array([1., 0, 0]), []
            ez = np.array([0, -ax[2], 0]) * 0 + np.cross(ex, ax)
            ez = ez if ez[2] > 0 else -ez
            for i, k in enumerate(np.concatenate([[0, .012, .035, .07], np.linspace(.12, 1, 24)])):
                a0 = h["face"] * (1 + h.get("tall", .15) * np.sin(t) ** 2 * np.where(np.sin(t) > 0, 1, 1.0))
                a = a0 + (174 - a0) * k
                d = np.cos(rad(a))[:, None] * ax + np.sin(rad(a))[:, None] * (np.cos(t)[:, None] * ex + np.sin(t)[:, None] * ez)
                g = 1 + .16 * np.sin(t * 18 + 2.2 * np.sin(k * 9)) * ease(k, .01, .1)
                lift = h["thick"] * np.sqrt(ease(k, -.012, .07)) * g - (.004 if i == 0 else 0)
                low = np.degrees(np.arcsin(d[:, 2].clip(-1, 1)))
                lift = lift * (1 - .75 * ease(-low, 50, 68))
                rows.append(self.jaw_drop(d * (self.radius(d) + lift)[:, None], drop))
            v = np.concatenate(rows + [rows[-1].mean(0, keepdims=True)])
            e = (len(rows) - 1) * n
            return v, grid(len(rows), n) + [(e + (j + 1) % n, len(v) - 1, e + j) for j in range(n)]
        az = np.degrees(t)
        a = np.abs((az + 180) % 360 - 180)
        e = self.ears or dict(az=96, el=-6, long=.0, wide=.0)
        top = e["el"] + np.degrees(np.arctan(e["long"] / .085)) * (1.0 if e.get("kind") != "none" else 0)
        line = np.interp(a, [0, 34, 52, e["az"] - 26, e["az"] - 16, e["az"] - 4, e["az"] + 22, e["az"] + 34, 180],
                         [h["front"], h["front"], h["temple"], h["side"] + 6, max(h["side"], top - 2), top + 5, top + 5, h["nape"] * .8, h["nape"]])
        line = np.convolve(np.tile(line, 3), np.hanning(7) / np.hanning(7).sum(), "same")[n:2 * n]
        rows = []
        for i, k in enumerate(np.concatenate([[0, 0, .02, .05, .1], np.linspace(.16, 1, 14)])):
            el = line + (89.9 - line) * k
            g = np.zeros(n)
            if h["lumps"]:
                ls = h["lump_size"]
                g = h["lumps"] * np.abs(np.sin(rad(az) * round(360 / ls / 2)) * np.sin(rad(el) * 180 / ls)) ** .7 * ease(k, .02, .12)
            lift = -.004 if i == 0 else h["thick"] * (np.sqrt(ease(k, -.03, .12)) + g)
            rows.append(self.on(az, el, lift))
        if h.get("long"):                                        # falls behind the shoulders
            k = np.linspace(0, 1, 22)[:, None]                    # one gathered fall, tied at the nape, down the back
            root = self.on(180, h["nape"] * .55, h["thick"] * .2)
            c = root + np.concatenate([0 * k, .030 * np.sin(np.clip(k * 2.2, 0, 1) * np.pi / 2) + .012 * k, -h["long"] * k], 1)
            q = np.linspace(0, 2 * np.pi, 20, endpoint=False)
            size = np.interp(k[:, 0], [0, .06, .14, .2, .45, .85, .97, 1], [.012, .017, .013, .017, .024, .018, .007, .001])
            v = c[:, None] + size[:, None, None] * np.stack([1.25 * np.cos(q), .8 * np.sin(q), 0 * q], 1)[None]
            extra = [(v.reshape(-1, 3), grid(22, 20))]
        else:
            extra = []
        if h.get("bun"):
            c = self.on(180, h.get("bun_el", -8), h["bun"] * .45 + h["thick"])
            u, p = np.meshgrid(np.linspace(0, 2 * np.pi, 24, endpoint=False), np.linspace(.03, np.pi - .03, 12))
            extra.append((c + h["bun"] * np.stack([np.sin(p) * np.cos(u), .8 * np.sin(p) * np.sin(u), np.cos(p)], -1).reshape(-1, 3), grid(12, 24, flip=True)))
        return join([(np.concatenate(rows), grid(len(rows), n))] + extra)

    def sign_parts(self):
        """Solid signs: beads, spines, horns, freckles, bands. Returns {material: mesh}."""
        out = {}
        for g in self.signs:
            kind, mat = g.get("kind", "ridge"), g.get("mat", "sign")
            items = []
            for m in ((1, -1) if g.get("mirror", True) else (1,)):
                if kind in ("beads", "spines", "dots"):
                    if g.get("spine"):                                   # rows running over the crown, x metres from the middle
                        u = np.linspace(rad(34), rad(178), g["count"])
                        x = g["xs"][0]
                        d = np.stack([np.full(len(u), x / .1), -np.cos(u), np.sin(u)], 1)
                        d /= np.linalg.norm(d, axis=1, keepdims=True)
                        pts = np.stack([np.degrees(np.arctan2(d[:, 0], -d[:, 1])), np.degrees(np.arcsin(d[:, 2]))], 1)
                    else:
                        pts = np.array(g["path"], float)
                    if g.get("count") and not g.get("spine"):
                        s = np.linspace(0, len(pts) - 1, g["count"])
                        pts = np.stack([np.interp(s, range(len(pts)), pts[:, i]) for i in (0, 1)], 1)
                    for i, (a, e) in enumerate(pts):
                        k = g["size"] * (1 + (g.get("taper", 1) - 1) * i / max(1, len(pts) - 1))
                        d = way(m * a, e)
                        c = self.on(m * a, e)
                        x = np.cross(d, [0, 0, 1.]); x /= np.linalg.norm(x); y = np.cross(x, d)
                        u, p = np.meshgrid(np.linspace(0, 2 * np.pi, 14, endpoint=False), np.linspace(.03, np.pi * (.5 if kind == "dots" else 1) - .03, 8))
                        tall = g.get("tall", 1)
                        q = np.sin(p)[..., None] * (np.cos(u)[..., None] * x + np.sin(u)[..., None] * y) * k + np.cos(p)[..., None] * d * k * tall
                        items.append(((c + q.reshape(-1, 3)), grid(8, 14)))
                elif kind in ("horn", "band"):
                    pts = np.array(g["path"], float)
                    s = np.linspace(0, len(pts) - 1, 26)
                    a, e = [np.interp(s, range(len(pts)), pts[:, i]) for i in (0, 1)]
                    w = np.hanning(13) / np.hanning(13).sum()
                    a, e = [np.convolve(np.concatenate([2 * z[0] - z[6:0:-1], z, 2 * z[-1] - z[-2:-8:-1]]), w, "valid") for z in (a, e)]
                    u = np.linspace(0, 1, 26)
                    tip = np.sqrt(np.clip(np.minimum(u, 1 - u) / g.get("round", .12), .02, 1))          # rounded ends
                    size = g["size"] * (1 + (g.get("taper", .3 if kind == "horn" else 1) - 1) * u ** 1.5) * tip
                    c = self.on(m * a, e, size * g.get("raise", .35))
                    d = c / np.linalg.norm(c, axis=1, keepdims=True)
                    tan = np.gradient(c, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True)
                    side = np.cross(tan, d); side /= np.linalg.norm(side, axis=1, keepdims=True)
                    t = np.linspace(0, 2 * np.pi, 14, endpoint=False)
                    fl = g.get("flat", 1)
                    v = c[:, None] + size[:, None, None] * (np.cos(t)[None, :, None] * side[:, None] + fl * np.sin(t)[None, :, None] * d[:, None])
                    f = grid(26, 14, flip=m > 0) + [tuple(range(14))[::m], tuple(range(25 * 14, 26 * 14))[::-m]]
                    items.append((v.reshape(-1, 3), f))
                elif kind == "patch":                                    # colored skin, a thin sheet on the surface
                    a0, a1, e0, e1 = g["area"]                       # with `high` it becomes a plate with a crisp rounded rim
                    u = np.concatenate([[-1, -.985, -.95, -.9], np.linspace(-.82, .82, 33), [.9, .95, .985, 1]])
                    x, y = np.meshgrid(u, np.array([-1, -.97, -.9, -.75, -.4, 0, .4, .75, .9, .97, 1]))
                    up = g.get("high", 0) * np.sqrt((1 - np.maximum(np.abs(x), np.abs(y)) ** 6).clip(0)) - (.001 if g.get("high") else -.0005)
                    y = y * (1 - np.abs(x) ** g.get("n", 6)) ** .5
                    items.append((self.on(m * ((a0 + a1) / 2 + x * (a1 - a0) / 2), (e0 + e1) / 2 + y * (e1 - e0) / 2 * (1 + (g.get("wedge", 1) - 1) * (x + 1) / 2) + g.get("skew", 0) * x + g.get("bow", 0) * np.abs(x) ** g.get("bow_n", 2), up).reshape(-1, 3), grid(11, 41, loop=False, flip=m < 0)))
                elif kind == "ring":                                     # around the neck, at a height in metres below the middle of the head
                    t, p = np.meshgrid(np.linspace(0, 2 * np.pi, 48, endpoint=False), np.linspace(0, 2 * np.pi, 8, endpoint=False), indexing="ij")
                    d = np.stack([np.sin(t[:, 0]), -np.cos(t[:, 0]), 0 * t[:, 0]], 1)
                    lo, hi = np.zeros(48), np.full(48, .2)
                    for _ in range(18):
                        k = (lo + hi) / 2
                        q = d * k[:, None] + [0, self.s["neck_back"], -g["z"]]
                        r = np.linalg.norm(q, axis=1)
                        inside = r < self.radius(q / r[:, None])
                        lo, hi = np.where(inside, k, lo), np.where(inside, hi, k)
                    k = lo[:, None] + g["size"] * (.5 + np.cos(p))
                    v = d[:, None] * k[..., None] + [0, self.s["neck_back"], -g["z"]]
                    v[..., 2] += g["size"] * np.sin(p)
                    items.append((v.reshape(-1, 3), [(i * 8 + j, (i + 1) % 48 * 8 + j, (i + 1) % 48 * 8 + (j + 1) % 8, i * 8 + (j + 1) % 8) for i in range(48) for j in range(8)]))
            if items:
                out[mat] = join([out[mat]] + items) if mat in out else join(items)
        return out

    def loose_parts(self, down=0, **_):
        """Only hair and signs. They just follow the jaw, in a straight line, so two shapes give all the others."""
        if not hasattr(self, "_loose"):
            self._loose = []
            for drop in (0, .0132):
                out = {"hair": self.hair_part(drop)} if self.hair else {}
                for k, (p, q) in self.sign_parts().items():
                    out["sign_" + k] = (self.jaw_drop(p, drop), q)
                self._loose.append(out)
            turn = {k: outward(p, f) for k, (p, f) in self._loose[0].items()}
            self._loose_faces = {k: [q[::-1] if t else q for q, t in zip(f, turn[k])] for k, (p, f) in self._loose[0].items()}
        a, b = self._loose
        return {k: (a[k][0] + (b[k][0] - a[k][0]) * (down * .0012 / .0132), self._loose_faces[k]) for k in a}

    def parts(self, **pose):
        v, f, lips, mouth, drop = self.face(**pose)
        teeth, tongue = self.teeth(drop, pose.get("tongue", 0))
        ball, iris, lids = self.eye_parts(**pose)
        out = dict(skin=(v, [q for q in f if q not in lips]), lips=(v, [q for q in f if q in lips]), mouth=mouth, teeth=teeth, tongue=tongue, eye=ball, iris=iris, lids=lids)
        if self.brows is not None:
            out["brow"] = self.brow_parts(**pose)
        if self.ears is not None:
            out["ears"] = self.ear_parts()
        if self.hair:
            out["hair"] = self.hair_part(drop)
        for k, (p, q) in self.sign_parts().items():
            out["sign_" + k] = (self.jaw_drop(p, drop), q)
        if not hasattr(self, "_flip"):
            self._flip = {k: outward(p, f, k == "mouth") for k, (p, f) in out.items()}
        return {k: (p, [q[::-1] if t else q for q, t in zip(f, self._flip[k])]) for k, (p, f) in out.items()}


def outward(v, faces, inward=False):
    """Which faces must be turned round so that every piece shows its outside (or, for the mouth, its inside)."""
    up = list(range(len(v)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for f in faces:
        for i in f[1:]:
            up[root(i)] = root(f[0])
    groups = {}
    for i, f in enumerate(faces):
        groups.setdefault(root(f[0]), []).append(i)
    turn = np.zeros(len(faces), bool)
    for g in groups.values():
        edges = {}
        for i in g:
            f = faces[i]
            for a, b in zip(f, f[1:] + f[:1]):
                edges[min(a, b), max(a, b)] = edges.get((min(a, b), max(a, b)), 0) + 1
        closed = np.mean([n == 2 for n in edges.values()]) > .93
        c = v[[i for j in g for i in faces[j]]].mean(0) if closed else np.zeros(3)
        vol = sum(np.dot(np.cross(v[faces[i][k]] - c, v[faces[i][k + 1]] - c), v[faces[i][0]] - c) for i in g for k in range(1, len(faces[i]) - 1))
        turn[g] = (vol < 0) != inward
    return turn
