"""Shared body and face for every humanoid: MakeHuman's CC0 base mesh and shapes, read straight from its data files.

    from people import Body
    b = Body(gender=.5, muscle=.5, weight=.5, age=.5)      # each 0 to 1; age .5 is a young adult, 1 is old
    b.shape("head/head-round", .6)                          # any file in data/targets, without its ending; _both does l- and r-
    b.v                                                     # vertices in metres, Z up, facing -Y, feet on the floor
    b.faces, b.group["helper-l-eye"], b.delta("viseme_aa")  # polygons, named vertex sets, mouth and face shapes
"""
import gzip
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "makehuman", "blender", "extensions", "user_default", "mpfb", "data")
FACE = os.path.join(HERE, "makehuman", "assets", "targets")
VISEMES = ["sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn", "RR", "aa", "E", "I", "O", "U"]
turn = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1) * .1
_cache = {}


def read(path):
    """A shape file as an array of offsets for all vertices, or None if there is no such file."""
    if path not in _cache:
        d = None
        for p, op in ((path + ".target.gz", gzip.open), (path + ".target", open)):
            if os.path.exists(p):
                d = np.zeros((19158, 3))
                with op(p, "rt") as f:
                    for line in f:
                        w = line.split()
                        if len(w) == 4 and w[0].isdigit():
                            d[int(w[0])] = [float(x) for x in w[1:]]
                d = turn(d)
                break
        _cache[path] = d
    return _cache[path]


class Body:
    def __init__(self, gender=.5, muscle=.5, weight=.5, age=.5, proportions=.5, height=.5):
        v, self.faces, self.face_group, self.uv, self.face_uv, g = [], [], [], [], [], ""
        for line in open(os.path.join(DATA, "3dobjs", "base.obj")):
            w = line.split()
            if not w:
                continue
            if w[0] == "v":
                v.append([float(x) for x in w[1:4]])
            elif w[0] == "vt":
                self.uv.append([float(x) for x in w[1:3]])
            elif w[0] == "g":
                g = w[1]
            elif w[0] == "f":
                c = [x.split("/") for x in w[1:]]
                self.faces.append([int(x[0]) - 1 for x in c])
                self.face_uv.append([int(x[1]) - 1 for x in c])
                self.face_group.append(g)
        self.v = turn(np.array(v))
        self.group = {}
        for f, g in zip(self.faces, self.face_group):
            self.group.setdefault(g, set()).update(f)
        self.group = {k: np.array(sorted(s)) for k, s in self.group.items()}
        two = lambda x, low, high: [(low, 1 - x), (high, x)]
        three = lambda x, a, b, c: two(x * 2, a, b) if x < .5 else two(x * 2 - 1, b, c)
        G = two(gender, "female", "male")
        A = two((age - .1875) / .3125, "child", "young") if age < .5 else two(age * 2 - 1, "young", "old")
        M, W = three(muscle, "minmuscle", "averagemuscle", "maxmuscle"), three(weight, "minweight", "averageweight", "maxweight")
        m = "macrodetails/"
        for g, a in G:
            for y, b in A:
                for r in ("african", "asian", "caucasian"):
                    self.shape(f"{m}{r}-{g}-{y}", a * b / 3)
                for k, c in M:
                    for w, d in W:
                        self.shape(f"{m}universal-{g}-{y}-{k}-{w}", a * b * c * d)
                        for lo, hi, x, folder in (("uncommonproportions", "idealproportions", proportions, "proportions/"), ("minheight", "maxheight", height, "height/")):
                            t = x * 2 - 1
                            if t:
                                self.shape(f"{m}{folder}{g}-{y}-{k}-{w}-{hi if t > 0 else lo}", a * b * c * d * abs(t))

    def shape(self, name, amount=1.0):
        if abs(amount) < 1e-4:
            return self
        folder, _, last = name.rpartition("/")
        names = [f"{folder}/{s}-{last[:-5]}" for s in "lr"] if last.endswith("_both") else [name]
        for n in names:
            d = read(os.path.join(DATA, "targets", n))
            if d is None:
                raise KeyError(n)
            self.v = self.v + d * amount
        return self

    def delta(self, name):
        """Offsets of a mouth shape (viseme_aa) or an expression (jawOpen, eyeBlinkLeft)."""
        return read(os.path.join(FACE, "visemes" if name.startswith("viseme") else "faceunits", name))

    def joint(self, name):
        return self.v[self.group["joint-" + name]].mean(0)


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Look:
    """Remolds the head into a simple designed shape and keeps the small relief: lids, lips, nose. The same bending of space
    is applied to every mouth and face shape, so they keep working.

    width, height, depth   half sizes of the head in metres        jaw   chin width as a share of head width, 1 straight, .5 pointed
    square                 2 is an egg, 4 a soft box                crown the same as jaw, for the top
    eye, eye_tall          how many times wider and taller the eyes are   eye_apart, eye_up   metres   relief  0 to 1, how much stays
    wide, smile            how open the eyes and how pleased the mouth at rest
    head                   size of the whole head against the body
    """

    def __init__(self, body, width=.082, height=.118, depth=.098, jaw=.55, crown=.95, square=2.3, eye=1.35, eye_tall=1.8, eye_apart=.004, eye_up=0, wide=.5, smile=.4, relief=.8, head=1.12, flat=0):
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        self.b, self.p = body, dict(eye=eye, tall=eye_tall, apart=eye_apart, up=eye_up, relief=relief, head=head)
        for n, a in (("eyeWide", wide), ("mouthSmile", smile)):
            body.v = body.v + (body.delta(n + "Left") + body.delta(n + "Right")) * a
        body.v = body.v - [0, 0, body.v[body.group["body"]][:, 2].min()]          # feet on the floor
        v = body.v
        self.eyes = {s: v[body.group[f"helper-{s}-eye"]].mean(0) for s in "lr"}
        self.eye_r = np.ptp(v[body.group["helper-l-eye"]][:, 2]) / 2
        lips = np.linalg.norm(body.delta("viseme_U"), axis=1)
        self.mouth = v[lips > .6 * lips.max()].mean(0)
        ears = sum(np.linalg.norm(read(os.path.join(DATA, "targets", "ears", f"{s}-ear-scale-incr")), axis=1) for s in "lr")
        self.ear = ears > 1e-5
        lobe = ears > .35 * ears.max()
        for sign in (1, -1):
            e_ = v[lobe & (v[:, 0] * sign > 0)]
            near = np.all((v > e_.min(0) - .002) & (v < e_.max(0) + .002), axis=1) & (np.abs(v[:, 0]) > np.percentile(np.abs(e_[:, 0]), 12))
            lobe = lobe | near
        self.lobe = lobe
        skin = [f for f, g in zip(body.faces, body.face_group) if (g == "body" and not self.ear[f].any()) or g in ("helper-l-eye", "helper-r-eye")]
        head = body.group["body"][v[body.group["body"]][:, 2] > self.mouth[2] - .02]
        self.top = v[head][:, 2].max()
        e = (self.eyes["l"] + self.eyes["r"]) / 2
        self.c = np.array([0, e[1] + .085, e[2] - .022])
        n = 2600
        i = np.arange(n) + .5
        z = 1 - 2 * i / n
        a = np.pi * (1 + 5 ** .5) * i
        self.dirs = np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], 1)
        tree = BVHTree.FromPolygons([Vector(p) for p in v], skin)
        r = np.full(n, np.nan)
        for k, d in enumerate(self.dirs):
            hit = tree.ray_cast(Vector(self.c + d * .3), Vector(-d), .3)
            if hit[0] is not None:
                r[k] = .3 - hit[3]
        r = np.where(np.isnan(r), np.nanmedian(r), r)
        # what is removed from the original: broad forms near lips, nose and lids, everything elsewhere
        dot = self.dirs @ self.dirs.T
        smooth = lambda deg: (lambda w: (w @ r) / w.sum(1))(np.exp((dot - 1) / (1 - np.cos(np.radians(deg)))))
        nose = np.array([0, self.mouth[1] - .012, self.mouth[2] + .03])
        spots = [(self.mouth, 17), (nose, 13), (self.eyes["l"], 13), (self.eyes["r"], 13)]
        ang = [np.degrees(np.arccos(np.clip(self.dirs @ ((p - self.c) / np.linalg.norm(p - self.c)), -1, 1))) - size for p, size in spots]
        fine = ease(np.min(ang, axis=0), -4, 14)
        base = smooth(13) * (1 - fine) + smooth(3) * fine
        # the designed head, joined to a simple round neck
        want = self.solid(self.dirs, width, height, depth, jaw, crown, square, flat)
        ring = v[body.group["body"]]
        ring = ring[np.abs(ring[:, 2] - (self.mouth[2] - .085)) < .008]
        ring = ring[np.abs(ring[:, 0]) < .1]
        nx, ny0, ny1 = np.abs(ring[:, 0]).max(), ring[:, 1].min() - self.c[1], ring[:, 1].max() - self.c[1]
        my, hy = (ny0 + ny1) / 2, (ny1 - ny0) / 2
        A = (self.dirs[:, 0] / nx) ** 2 + (self.dirs[:, 1] / hy) ** 2
        B, C = -2 * self.dirs[:, 1] * my / hy ** 2, my * my / hy ** 2 - 1
        neck = np.where(self.dirs[:, 2] < 0, (-B + np.sqrt(np.maximum(B * B - 4 * A * C, 0))) / (2 * A).clip(1e-9), 0)
        neck = np.minimum(neck, .16)
        soft = .012                                                    # rounded inner corner where skull meets neck
        joined = np.where(self.dirs[:, 2] < 0, np.log(np.exp(want / soft) + np.exp((neck - .004) / soft)) * soft, want)
        elev = np.degrees(np.arcsin(self.dirs[:, 2]))
        rear = ease(self.dirs[:, 1], -.35, .15)
        want = want * (1 - rear) + joined * rear
        keep = ease(elev + 45 * np.clip(-self.dirs[:, 1], 0, 1), -62, -30) * (1 - rear) + ease(elev, -68, -50) * rear
        self.ratio = 1 + (want / base - 1) * keep
        self.base = base

    def solid(self, d, w, h, dep, jaw, crown, n, flat):
        """Radius of the designed head along each direction."""
        lo, hi = np.zeros(len(d)), np.full(len(d), .4)
        for _ in range(24):
            r = (lo + hi) / 2
            p = d * r[:, None]
            t = p[:, 2] / h
            taper = np.where(t < 0, 1 + (jaw - 1) * np.clip((-t - .05) / .85, 0, 1) ** 1.3, 1 + (crown - 1) * ease(t, 0, 1))
            front = dep * np.where(p[:, 1] < 0, .92 * (1 - flat), 1.04)
            tuck = np.where(p[:, 1] > 0, 1 - .5 * ease(-t, .15, 1.0), 1)      # the back of the skull curves in to the nape
            front = front * tuck
            f = np.abs(p[:, 0] / (w * taper)) ** n + np.abs(p[:, 1] / (front * (1 + (taper - 1) * .35))) ** n + np.abs(t) ** n
            lo, hi = np.where(f < 1, r, lo), np.where(f < 1, hi, r)
        return (lo + hi) / 2

    def field(self, d, values):
        out = np.empty(len(d))
        for s in range(0, len(d), 2000):
            w = np.exp((d[s:s + 2000] @ self.dirs.T - 1) / (1 - np.cos(np.radians(4))))
            out[s:s + 2000] = (w @ values) / w.sum(1)
        return out

    def warp(self, p):
        """Moves any points in and around the head. Everything else on the character passes through this too."""
        q = p.copy()
        near = p[:, 2] > self.mouth[2] - .16
        x = p[near] - self.c
        r = np.linalg.norm(x, axis=1).clip(1e-6)
        d = x / r[:, None]
        fade = ease(p[near][:, 2], self.mouth[2] - .115, self.mouth[2] - .045)
        ratio, base = self.field(d, self.ratio), self.field(d, self.base)
        flat = np.where(r > base * .8, base + (r - base) * self.p["relief"], r)
        r2 = r + (flat * ratio - r) * fade
        x = d * r2[:, None]
        q[near] = self.c + x
        for s, sign in (("l", 1), ("r", -1)):              # larger eyes, moved apart, lids and all
            e = self.eyes[s] - self.c
            er = np.linalg.norm(e)
            c = self.c + e / er * er * self.field((e / er)[None], self.ratio)[0]
            o = q - c
            d = (np.linalg.norm(o * [1, .5, 1], axis=1) / (1.12 * self.eye_r)).clip(1e-6)
            front = ease(-o[:, 1], -.05, -.02)
            # grows by k inside the lids, then eases back to nothing further out, never folding over itself
            def grow(k, end=3.7):
                t = np.clip((d - 1) / (end - 1), 0, 1)
                g = (2 * t**3 - 3 * t**2 + 1) * k + (t**3 - 2 * t**2 + t) * (end - 1) * min(k, 1.2 * (end - k) / (end - 1)) + (3 * t**2 - 2 * t**3) * end + (t**3 - t**2) * (end - 1)
                return np.where(d < 1, k, np.where(d < end, g / d, 1)) - 1
            f = (1 - ease(d, 1, 3.7)) * front
            q = q + o * np.stack([grow(self.p["eye"]), grow(1 + (self.p["eye"] - 1) * .3), grow(self.p["tall"])], 1) * front[:, None] + np.array([sign * self.p["apart"], 0, self.p["up"]]) * f[:, None]
        k = 1 + (self.p["head"] - 1) * ease(q[:, 2], self.mouth[2] - .16, self.mouth[2] + .03)
        pivot = np.array([0, self.c[1], self.mouth[2] - .07])
        return pivot + (q - pivot) * k[:, None]

    def vertices(self):
        if not hasattr(self, "_rest"):
            self._rest = self.warp(self.b.v)
        return self._rest.copy()

    def delta(self, name, amount=1.0):
        """Offsets of a mouth or face shape on the remolded head. Only the points that move are worked out."""
        d = self.b.delta(name) * amount
        i = np.where(np.abs(d).max(1) > 1e-6)[0]
        out = np.zeros_like(d)
        out[i] = self.warp(self.b.v[i] + d[i]) - self.vertices()[i]
        return out

    def hair(self, front=None, side=4, back=-34, thick=.014, gap=9):
        """Points and faces of a simple cap of hair. Its edge sinks into the skin along the hairline and around the ears.
        front, side, back   hairline heights in degrees seen from the head's middle; front is kept `gap` degrees above the brows
        """
        v = self.vertices()
        x = v - self.c
        r = np.linalg.norm(x, axis=1).clip(1e-6)
        up = np.degrees(np.arcsin(x[:, 2] / r))
        a = np.degrees(np.arctan2(np.abs(x[:, 0]), -x[:, 1]))          # 0 front, 90 side, 180 back
        least = max(self.brow_top + gap, 0) if hasattr(self, "brow_top") else 0
        front = max(front or 0, least)
        ear = v[self.lobe]
        m = ear[ear[:, 0] > 0].mean(0) - self.c
        at = np.degrees(np.arctan2(m[0], -m[1]))                        # where the ear sits
        line = np.interp(a, [0, at - 34, at - 16, at - 11, at, at + 14, at + 26, 180], [front, front, max(front * .75, least * .9), side + 3, side + 6, side - 8, back * .85, back])
        away, k = np.ones(len(v)), np.where(v[:, 2] > self.mouth[2] - .1)[0]
        for i in range(0, len(k), 500):
            away[k[i:i + 500]] = np.linalg.norm(v[k[i:i + 500], None] - ear[None], axis=2).min(1)
        inside = up - line
        t = thick * ease(inside, 0, 16) * ease(away, .004, .016) + .004 * np.clip(np.minimum(inside / 6, (away - .006) / .006), -1, .35)
        use = (inside > -11) & ~self.lobe & (v[:, 2] > self.mouth[2] - .09)
        faces = [f for f, g in zip(self.b.faces, self.b.face_group) if g == "body" and use[f].all() and (t[f] > -.0038).any()]
        return v + x / r[:, None] * t[:, None], faces

    def brow(self, side, width=1, thick=.13, up=1.5, arch=1, tilt=-.1):
        """A tapered bar lying on the skin above one eye. Returns points, faces and, for each point, how it follows the skin."""
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        v = self.vertices()
        faces = [f for f, g in zip(self.b.faces, self.b.face_group) if g == "body" and v[f][:, 2].min() > self.mouth[2]]
        tree = BVHTree.FromPolygons([Vector(p) for p in v], faces)
        g = v[self.b.group[f"helper-{side}-eye"]]
        c, h = (g.max(0) + g.min(0)) / 2, np.ptp(g, axis=0) / 2
        sg = 1 if side == "l" else -1
        pts, tie = [], []
        for i in range(9):
            u = i / 8
            px = c[0] + sg * (u - .5) * h[0] * 2.1 * width
            pz = c[2] + h[2] * (up + .35 * arch * np.sin(u * np.pi) + tilt * (u - .5))
            th = h[0] * thick * (1 - .55 * u * u) * (1 if 0 < i < 8 else .45)
            for dz, lift in ((-1, -.0015), (-.6, .0022), (0, .003), (.6, .0022), (1, -.0015)):
                hit = tree.ray_cast(Vector((px, c[1] - .25, pz + dz * th)), Vector((0, 1, 0)))
                if hit[0] is None:
                    raise ValueError("brow runs off the head; make it narrower or lower")
                f = faces[hit[2]]
                w = 1 / np.linalg.norm(v[f] - np.array(hit[0]), axis=1).clip(1e-5)
                pts.append(np.array(hit[0]) + np.array(hit[1]) * lift)
                tie.append((f, w / w.sum()))
        pts = np.array(pts)
        x = pts - self.c
        self.brow_top = max(getattr(self, "brow_top", -90), np.degrees(np.arcsin(x[:, 2] / np.linalg.norm(x, axis=1))).max())
        quads = [(i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5) for i in range(8) for j in range(4)]
        return pts, quads + [tuple(range(5)), tuple(range(44, 39, -1))], tie
