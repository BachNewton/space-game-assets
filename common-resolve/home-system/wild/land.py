"""The wild place of Verity: the shape of its land, and where everything lies on it. Other scripts import it.

Meters. x east, y north, z up, from a point in the middle of the place. In the game's files that is X east, Y up, Z south.
A forest valley that nobody lives in, at 38.29 north, 14.44 west: the next lit window is far beyond the hills. Snow mountains stand to the southeast.
"""
import numpy as np
from scipy.interpolate import RBFInterpolator

LATITUDE, LONGITUDE, ABOVE_SEA = 38.29, -14.44, 640
HALF = 150                                                       # half the side of the place that one walks in

# what lies where: x, y, height of the ground
FIRE = (64.0, 40.0, 19.0)                                        # the one warm point that orbit sees at night
HUT = (82.0, 51.0, 19.5)
HATCH = (59.5, 44.0, 19.0)                                       # under moss
PAD = (-116.0, -92.0, 4.2)                                       # firm gravel beside the stream
LOOKOUT = (-4.0, -62.0, 42.0)
CAMP = (112.0, -52.0, 26.0)                                      # a hollow that nobody can look into, neither from the fire nor from the lookout
WATER = (36.0, 80.0, 9.4)                                        # where he fetches it
LISTEN = (2.0, 24.0, 13.4)                                       # from here one hears the ax and smells smoke, and sees nothing yet
STREAM = np.array([(360, 250, 52), (260, 190, 32), (190, 158, 21), (150, 136, 16), (112, 104, 12.6), (78, 92, 10.8), (40, 87, 9.0), (4, 80, 7.4), (-22, 52, 6.0), (-52, 34, 4.6), (-70, 0, 3.4), (-104, -18, 2.4), (-122, -56, 1.4), (-156, -84, .5), (-250, -130, -1.6), (-420, -190, -6)], float)
WAYS = {                                                         # the two ways in, and the small paths of one man
    "worn path": [(-106, -84), (-98, -66), (-84, -48), (-62, -40), (-48, -24), (-50, -4), (-36, 12), (-18, 14), LISTEN[:2], (14, 36), (30, 34), (44, 30), (54, 36), FIRE[:2]],
    "way over the lookout": [(-106, -100), (-88, -108), (-62, -106), (-44, -92), (-26, -84), (-14, -72), LOOKOUT[:2], (8, -50), (16, -32), (30, -18), (44, -2), (54, 14), (61, 28)],
    "stream": [(-110, -76), (-115, -58), (-99, -25), (-64, -5), (-45, 29), (-17, 46), (8, 74), WATER[:2], (46, 68), (56, 54)],
    "behind the ridge": [(112, -40), (104, -22), (92, -8), (88, 10), (80, 26), (72, 34)]}
SHAPE = [FIRE, HUT, PAD, LOOKOUT, CAMP, WATER, LISTEN, (77, 34, 19.3), (52, 30, 18.6), (56, 56, 18.2), (44, 40, 17.4), (96, 54, 23), (108, 62, 29), (94, 34, 22), (110, 30, 30), (62, 18, 20.4), (30, 48, 14.4), (60, 70, 15.5), (76, 76, 16),
         (-62, -40, 8.6), (-48, -24, 9.6), (-50, -4, 8.8), (-36, 12, 9.6), (-18, 14, 11.2), (30, 34, 16.4), (-84, -48, 6.0), (-98, -66, 4.8), (-130, -104, 3.9), (-100, -106, 5.4), (-88, -108, 8), (-62, -106, 17), (-44, -92, 27), (-26, -84, 35), (-36, -56, 23), (-20, -30, 22), (4, -22, 24),
         (30, -18, 25), (44, -2, 22.6), (16, -32, 30), (20, -60, 39), (44, -48, 38), (66, -42, 37), (84, -30, 34), (74, -6, 28), (92, -8, 24.4), (88, 10, 22.4), (84, -66, 37), (110, -74, 37), (132, -56, 36), (126, -36, 33), (108, -36, 28), (104, -22, 27), (122, -14, 39), (138, 6, 50), (134, 44, 50), (134, 76, 38),
         (168, 20, 76), (178, -50, 75), (160, -100, 60), (190, 80, 76), (60, 124, 29), (20, 120, 34), (-24, 104, 32), (-60, 76, 25), (-100, 40, 19), (-140, 8, 15), (100, 150, 42), (60, 172, 70), (0, 172, 76), (-70, 144, 64), (-140, 100, 48), (-196, 50, 36),
         (-4, -84, 37), (30, -92, 34), (90, -104, 40), (-10, -112, 14), (40, -124, 13), (-50, -132, 8), (100, -140, 36), (-110, -126, 3.6), (-150, -130, 2), (0, -170, 4), (70, -180, 7), (-90, -180, 1), (160, -180, 46), (-200, -160, 0), (-175, -40, 6), (-210, -50, 9)]
_f = RBFInterpolator(np.array(SHAPE)[:, :2], np.array(SHAPE)[:, 2], kernel="thin_plate_spline", smoothing=2.0)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))     # noqa: E731


def _hash(i, j, s):
    n = (i * 374761393 + j * 668265263 + s * 1274126177) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0


def noise(x, y, s=0):
    """Soft noise from -1 to 1, one wave to the meter."""
    i, j = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    u, v = x - i, y - j
    u, v = u * u * u * (u * (6 * u - 15) + 10), v * v * v * (v * (6 * v - 15) + 10)
    a, b, c, d = _hash(i, j, s), _hash(i + 1, j, s), _hash(i, j + 1, s), _hash(i + 1, j + 1, s)
    return 2 * ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v) - 1


def waves(x, y, size, n, s=0, ridged=False):
    out, amp, tot = 0, 1, 0
    for k in range(n):
        q = noise(x / size * 2 ** k + 17.3 * k, y / size * 2 ** k - 9.1 * k, s + k)
        out, tot, amp = out + amp * ((1 - 2 * np.abs(q)) if ridged else q), tot + amp, amp * .5
    return out / tot


def along(x, y, line):
    """Distance to a line of points, and the value of its third column there."""
    best, val = np.full(np.shape(x), 1e9), np.zeros(np.shape(x))
    L = np.array([(*p, 0)[:3] for p in line], float)
    for a, b in zip(L, L[1:]):
        d = b - a
        t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2), 0, 1)
        r = np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1])
        near = r < best
        best, val = np.where(near, r, best), np.where(near, a[2] + t * d[2], val)
    return best, val


def curve(pts, n=8):
    """A path through points, rounded."""
    P = np.array(pts, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        for t in np.arange(n) / n:
            out.append(.5 * (2 * Q[i] + (Q[i + 1] - Q[i - 1]) * t + (2 * Q[i - 1] - 5 * Q[i] + 4 * Q[i + 1] - Q[i + 2]) * t ** 2 + (3 * Q[i] - Q[i - 1] - 3 * Q[i + 1] + Q[i + 2]) * t ** 3))
    return np.array(out + [P[-1]])


BED = curve(STREAM, 6)
PATHS = {n: curve(p, 8) for n, p in WAYS.items()}


def far(x, y):
    """The land beyond, to the horizon: forest hills, a valley that opens to the west, snow mountains in the southeast."""
    r, a = np.hypot(x, y), np.arctan2(y, x)
    k = r / 1000
    toward = .5 + .5 * np.cos(a - np.radians(-38))               # 1 toward the southeast
    hills = 40 + 150 * waves(x, y, 1500, 5, 40, True) * smooth(.15, 2.5, k)
    valley = np.exp(-(along(x, y, [(-420, -170), (-1500, -420), (-4000, -300), (-9000, -1500), (-30000, -3000)])[0] / (160 + 90 * k)) ** 2)
    high = toward ** 3 * smooth(2.0, 22, k) * (1100 + 1500 * waves(x, y, 7000, 6, 60, True))
    return hills * (1 - valley) * (1 - .5 * smooth(5, 40, k) * (1 - toward)) + high - 160 * smooth(1, 30, k) * (1 - toward) - r ** 2 / (2 * 6253828)


def stream_half(x, y):
    """Half the width of the stream: 3 to 5 m across, and wide and slow in the west."""
    return 1.9 + .8 * noise(x / 22, y / 22, 8) + 2.4 * smooth(-60, -150, x)


def height(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    sh = x.shape
    x, y = x.ravel(), y.ravel()
    r = np.maximum(np.abs(x), np.abs(y))
    z = np.zeros(x.shape)
    near = r < 420
    X, Y = x[near], y[near]
    c = np.clip(np.hypot(X, Y) / 215, 1, None)                   # beyond the place, its rim runs on outward
    base = np.concatenate([_f(np.stack([X / c, Y / c], 1)[s:s + 100000]) for s in range(0, len(X), 100000)]) if len(X) else X
    hyp = np.hypot(X, Y)
    z_ = base * (1 - smooth(200, 420, hyp)) + far(X, Y) * smooth(200, 420, hyp)
    # small relief: hummocks in the forest, crags where it is steep
    d, bed = along(X, Y, BED)
    flat = np.ones(X.shape)
    for (px, py, _), rad in ((FIRE, 13), (HUT, 7), (PAD, 13), (CAMP, 10), (LOOKOUT, 5)):
        flat *= smooth(rad * .75, rad * 1.5, np.hypot(X - px, Y - py))
    rough = .55 * waves(X, Y, 14, 4, 5) + .16 * waves(X, Y, 2.3, 3, 9)
    g = np.hypot(*[(np.concatenate([_f(np.stack([(X + a) / c, (Y + b) / c], 1)[s:s + 100000]) for s in range(0, len(X), 100000)]) - base) / 2 if len(X) else X for a, b in ((2, 0), (0, 2))])
    crag = smooth(.62, 1.05, g) * flat
    step = 3.4
    w = z_ + 3.2 * waves(X, Y, 26, 4, 21) + .30 * (X * .5 + Y * .4)      # the layers lean, and break off in blocks
    ledge = (np.floor(w / step) + smooth(.15, .55, w / step - np.floor(w / step))) * step - w      # layers of rock stand out as steps
    z_ = z_ + rough * flat * (1 + .8 * crag) + crag * (ledge * .8 * smooth(-.5, .4, waves(X, Y, 18, 2, 44)) + 1.3 * waves(X, Y, 5, 4, 30, True))
    for p, rad in ((FIRE, 13), (HUT, 7), (PAD, 13), (CAMP, 11), (LOOKOUT, 4)):      # level where people stand, sleep and land
        q = np.hypot(X - p[0], Y - p[1])
        k = 1 - smooth(rad * .75, rad * 1.6, q)
        z_ = z_ * (1 - k) + (p[2] + .05 * waves(X, Y, 3, 3, 12)) * k
    # the stream: a stony bed with banks that it has cut
    wide = stream_half(X, Y)
    cut = bed - .45 + .5 * waves(X, Y, 2.2, 3, 14) * .5
    shore = bed + .35 + .11 * np.maximum(d - wide - 1, 0) ** 1.25
    k = smooth(wide + 7 + 4.5 * waves(X, Y, 26, 2, 33), wide + 1.0, d)
    z_ = np.where(d < wide + 14, z_ * (1 - k) + np.minimum(z_, shore) * k, z_)
    k = smooth(wide + .9, wide - .9, d)
    z_ = z_ * (1 - k) + cut * k
    for n, P in PATHS.items():                                   # worn by one man's feet: a hand deep
        if n != "stream":
            q = along(X, Y, P)[0]
            z_ -= (.22 if n == "worn path" else .12) * np.exp(-(q / .42) ** 2)
    z[near] = z_
    z[~near] = far(x[~near], y[~near])
    return z.reshape(sh)


def steep(x, y, e=.5):
    return np.hypot(height(np.asarray(x) + e, y) - height(np.asarray(x) - e, y), height(x, np.asarray(y) + e) - height(x, np.asarray(y) - e)) / (2 * e)
