"""Builds the sky: stars with true places, the galaxy's band, and the nebulae as 3D clouds. Needs Python with numpy, torch and OpenCV.

    python ../tools/run_blender.py --python build_sky.py [stars] [band] [volumes] [--only emission,dark] [--draft]

Without a step named, all three run. Everything is made here from formulas and a fixed seed; nothing is downloaded.
sky/README.md says how an engine uses the results. The far pictures of the nebulae come from tools/sky_view/shoot.py --far.
"""
import json
import math
import os
import struct
import sys
import time

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2                                                          # noqa: E402
import numpy as np                                                  # noqa: E402
import torch                                                        # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT, SKY, CLOUDS_AT = os.path.dirname(HERE), os.path.join(HERE, "sky"), os.path.join(HERE, "nebulae")
DRAFT = "--draft" in sys.argv
GPU = "cuda" if torch.cuda.is_available() else "cpu"
LY_PC = 3.26156
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(((x - a) / (b - a)).clamp(0, 1))
vec = lambda *c: torch.tensor(c, dtype=torch.float32, device=GPU)


# ---------------------------------------------------------------- noise, on the graphics card
def _gradients():
    g = np.random.default_rng(5).normal(size=(4096, 3))
    return torch.tensor(g / np.linalg.norm(g, axis=1)[:, None], dtype=torch.float32, device=GPU)


GRAD = _gradients()


def noise(p, seed=0, wrap=0):
    """Gradient noise at points p (..., 3), about -1 to 1. wrap > 0 makes it repeat after that many cells."""
    i = torch.floor(p)
    f = p - i
    i = i.long()
    w = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0
    for c in range(8):
        o = (c >> 2 & 1, c >> 1 & 1, c & 1)
        x, y, z = i[..., 0] + o[0], i[..., 1] + o[1], i[..., 2] + o[2]
        if wrap:
            x, y, z = x % wrap, y % wrap, z % wrap
        h = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (seed * 2654435761 + 12345)
        h = (h ^ (h >> 13)) * 1274126177
        g = GRAD[((h ^ (h >> 16)) & 4095)]
        d = g[..., 0] * (f[..., 0] - o[0]) + g[..., 1] * (f[..., 1] - o[1]) + g[..., 2] * (f[..., 2] - o[2])
        out = out + d * (w[..., 0] if o[0] else 1 - w[..., 0]) * (w[..., 1] if o[1] else 1 - w[..., 1]) * (w[..., 2] if o[2] else 1 - w[..., 2])
    return out * 1.55


TILT = torch.tensor(np.linalg.qr(np.random.default_rng(8).normal(size=(3, 3)))[0], dtype=torch.float32, device=GPU)        # each octave lies at another angle, or the noise's grid shows as boxes


def fbm(p, seed, octaves, gain=.5, wrap=0):
    out, amp, full = 0, 1.0, 0.0
    for o in range(octaves):
        if not wrap:
            p = p @ TILT
        out = out + amp * noise(p * 2.0 ** o + (0 if wrap else 17.3 * o), seed + o * 31, wrap * 2 ** o)
        full, amp = full + amp, amp * gain
    return out / full * 1.35


def threads(p, seed, octaves, gain=.55, wrap=0, sharp=2.4):
    """Ridged noise, 0 to 1: thin bright sheets and strings, finer ones growing on larger ones."""
    out, amp, full, carry = 0, 1.0, 0.0, 1.0
    for o in range(octaves):
        if not wrap:
            p = p @ TILT
        v = 1 - (noise(p * 2.0 ** o + (0 if wrap else 9.1 * o), seed + o * 37, wrap * 2 ** o).abs() * sharp).clamp(max=1)
        v = v * v
        out = out + amp * v * carry
        carry = (v * 1.6).clamp(max=1)
        full, amp = full + amp, amp * gain
    return out / full


def swirl(p, seed, amount, freq, octaves=3, rounds=1):
    """Moves points along smooth random currents, several times over, so shapes built on them curl and trail."""
    for r in range(rounds):
        a = amount / rounds
        q = p * freq
        p = p + a * torch.stack([fbm(q + 31.7 * k, seed + 101 * k + 7 * r, octaves) for k in range(3)], -1)
    return p


# ---------------------------------------------------------------- stars
def heat_color(t):
    """Linear RGB of a glowing body at t kelvin, brightest channel 1. Planck's law through the eye's response (Wyman's fit), to sRGB."""
    t = np.atleast_1d(np.asarray(t, float))[:, None]
    w = np.arange(380, 781, 5.0)[None]
    b = w ** -5 / (np.exp(1.4388e7 / (w * t)) - 1)
    g = lambda m, a, c: np.exp(-.5 * ((w - m) * np.where(w < m, a, c)) ** 2)
    x = .362 * g(442, .0624, .0374) + 1.056 * g(599.8, .0264, .0323) - .065 * g(501.1, .0490, .0382)
    y = .821 * g(568.8, .0213, .0247) + .286 * g(530.9, .0613, .0322)
    z = 1.217 * g(437, .0845, .0278) + .681 * g(459, .0385, .0725)
    xyz = np.stack([(b * k).sum(1) for k in (x, y, z)], 1)
    c = xyz @ np.array([[3.2406, -.9689, .0557], [-1.5372, 1.8758, -.2040], [-.4986, .0415, 1.0570]])
    c = np.maximum(c, 0)
    return c / c.max(1, keepdims=True)


def visual_share(t):
    """Share of a star's light that the eye sees, against the sun's."""
    def share(t):
        w = np.linspace(100, 6000, 6000)[None]
        b = w ** -5 / (np.exp(1.4388e7 / (w * np.atleast_1d(t)[:, None])) - 1)
        return (b * np.exp(-.5 * ((w - 551) / 38) ** 2)).sum(1) / b.sum(1)
    return share(np.asarray(t, float)) / share(5772.0)


# name, stars per cubic parsec, visual magnitude, spread, temperature from..to, thickness of their layer in parsecs
KINDS = [("O", 3e-8, -5.0, .5, 31000, 44000, 55), ("early B", 8e-6, -2.4, .9, 17000, 29000, 60), ("late B", 8e-5, .2, .6, 10500, 16000, 90),
         ("A", 6e-4, 1.7, .5, 7600, 10200, 120), ("F", 2.5e-3, 3.3, .45, 6000, 7500, 190), ("G", 6.5e-3, 5.0, .45, 5300, 6000, 260),
         ("K", 1.2e-2, 6.9, .7, 3900, 5200, 300), ("M", 7e-2, 11.3, 1.8, 2700, 3800, 300), ("yellow giant", 4e-5, .9, .6, 5100, 6400, 200),
         ("orange giant", 3e-4, .8, .45, 4450, 5000, 260), ("upper giant", 6e-5, -.5, .5, 3750, 4400, 260), ("red giant", 1e-5, -1.0, .6, 3150, 3700, 260),
         ("supergiant", 3e-8, -5.6, .8, 3500, 20000, 60)]
FAINTEST, FAR_PC = 7.5, 3600


def stars():
    r = np.random.default_rng(20)
    sky = json.load(open(os.path.join(ROOT, "star-map.json"), encoding="utf-8"))
    homes, named = np.array([s["xyz"] for s in sky["systems"]], float), []
    guess = {"O": 35000, "B": 15000, "A": 8800, "F": 6700, "G": 5650, "K": 4600, "M": 3400}
    for s in sky["systems"]:
        f = os.path.join(ROOT, s["folder"], "home-system", "system_data.json")
        if os.path.exists(f):
            d = json.load(open(f, encoding="utf-8"))["star"]
            name, t, lum = d["name"], d["temperature_k"], d["luminosity_sun"]
        else:
            k = next((c for c in s["star"].split(",")[0].split() if c in guess), "G")
            name, t = s.get("system", s["folder"]), guess[k]
            lum = (t / 5772) ** 7
        named.append(dict(name=name, folder=s["folder"], xyz=s["xyz"], temperature_k=round(t), luminosity_sun=round(lum, 4)))
    views = np.vstack([homes, [[0, 0, 0]]]) / LY_PC

    def dim(p):                                                     # dust between here and there, in magnitudes
        d, z = np.linalg.norm(p, axis=1), np.abs(p[:, 2])
        return .0009 * d * np.where(z < 5, 1, 90 * (1 - np.exp(-z / 90)) / np.maximum(z, 1e-3))

    def best(p, mag):                                               # brightest it looks from any system
        d = np.min([np.linalg.norm(p - v, axis=1) for v in views], axis=0)
        return mag + 5 * np.log10(np.maximum(d, .5) / 10)

    clump = np.stack([r.uniform(-1, 1, 260) * 1500, r.uniform(-1, 1, 260) * 1500, r.normal(0, 45, 260)], 1)
    P, M, T, kinds = [], [], [], {}
    for name, dens, mag, sd, t0, t1, thick in KINDS:
        reach = min(FAR_PC, 10 ** ((FAINTEST - mag + 2.6 * sd) / 5 + 1) + 32)
        high = min(reach, thick * 6)
        n = r.poisson(dens * (2 * reach) ** 2 * 2 * high)
        p = r.uniform(-1, 1, (n, 3)) * [reach, reach, high]
        p = p[r.uniform(size=n) < np.exp(-np.abs(p[:, 2]) / thick)]
        if name in ("O", "early B", "late B"):                      # young stars still stand near where they were born
            move = r.uniform(size=len(p)) < {"O": .9, "early B": .65, "late B": .25}[name]
            k = r.integers(len(clump), size=move.sum())
            p[move] = clump[k] + r.normal(0, 1, (move.sum(), 3)) * r.uniform(12, 60, len(clump))[k][:, None]
        u = r.normal(0, 1, len(p)).clip(-2.6, 2.6)
        t = np.interp(-u + r.normal(0, .5, len(p)), (-2.2, 2.2), (t0, t1)) if name != "supergiant" else np.exp(r.uniform(np.log(t0), np.log(t1), len(p)))
        m = mag + sd * u + dim(p)
        keep = best(p, m) < FAINTEST
        kinds[name] = int(keep.sum())
        P.append(p[keep]), M.append(m[keep]), T.append(t[keep])
    # open clusters: families of stars born together, seen as small knots
    for k, (dist, count, size) in enumerate([(118, 420, 3.2), (165, 300, 3.0), (210, 380, 4.5), (330, 420, 4.5), (420, 300, 4), (560, 600, 6), (700, 420, 5), (900, 600, 7), (1100, 500, 6), (1500, 700, 8)]):
        a, z = r.uniform(0, 2 * np.pi), r.normal(0, 45)
        mid = np.array([np.cos(a) * dist, np.sin(a) * dist, z])
        rad = size * (r.uniform(.02, .9, count) ** (-2 / 3) - 1) ** -.5
        d = r.normal(size=(count, 3))
        p = mid + d / np.linalg.norm(d, axis=1)[:, None] * np.minimum(rad, size * 5)[:, None]
        m = np.minimum(-1.8 + 9 * r.uniform(size=count) ** .55, 9)
        t = np.interp(m, (-3, -1, .5, 2, 3.5, 5, 7, 9), (22000, 15000, 10800, 8600, 6800, 5700, 4500, 3900)) * r.normal(1, .03, count)
        old = r.uniform(size=count) < .02
        m[old], t[old] = r.normal(-.3, .5, old.sum()), r.uniform(4000, 4900, old.sum())
        m = m + dim(p)
        keep = best(p, m) < FAINTEST
        P.append(p[keep]), M.append(m[keep]), T.append(t[keep])
    P, M, T = np.vstack(P) * LY_PC, np.concatenate(M), np.concatenate(T)
    ok = np.min([np.linalg.norm(P - h, axis=1) for h in homes], axis=0) > 3.2       # nobody has an unknown neighbor inside three light years
    P, M, T = P[ok], M[ok], T[ok]
    light = 10 ** (-.4 * (M - 4.83))
    order = np.argsort(-light)                                      # brightest first: an engine may stop early
    P, light, T = P[order], light[order], T[order]
    sP, sT = homes, np.array([s["temperature_k"] for s in named], float)
    sL = np.array([s["luminosity_sun"] for s in named]) * visual_share(sT)
    P, light, T = np.vstack([sP, P]), np.concatenate([sL, light]), np.concatenate([sT, T])
    col = np.round(heat_color(T) * 255).astype(np.uint8)
    rows = np.zeros(len(P), dtype=[("xyz", "<f4", 3), ("light", "<f4"), ("t", "<f4"), ("rgb", "u1", 3), ("kind", "u1")])
    rows["xyz"], rows["light"], rows["t"], rows["rgb"] = P, light, T, col
    rows["kind"][:len(named)] = 1
    rows.tofile(os.path.join(SKY, "stars.bin"))
    for i, (s, v) in enumerate(zip(named, sL)):
        s.update(index=i, visual_light=round(float(v), 5), color_linear=[round(float(c), 3) for c in heat_color(s["temperature_k"])[0]])
    counts = {}
    for s in named:
        m = 4.83 - 2.5 * np.log10(light) + 5 * np.log10(np.maximum(np.linalg.norm(P - s["xyz"], axis=1), .01) / 3.26156 / 10)
        s["neighbors_seen"] = {"brighter_than_mag_6": int((m < 6).sum()) - 1, "all": int((m < FAINTEST).sum()) - 1}
    json.dump(dict(file="stars.bin", count=len(rows), bytes_per_star=24, byte_order="little endian",
                   layout=["float32 x", "float32 y", "float32 z", "float32 visual_light", "float32 temperature_k", "uint8 red", "uint8 green", "uint8 blue", "uint8 kind"],
                   units=dict(xyz="light years, the axes of star-map.json: x and y in the galactic plane, z above it", visual_light="sun = 1, as the eye sees it, with the dust on the way already taken off",
                              rgb="linear, 255 = 1, brightest channel 1", kind="1 = a system of star-map.json, 0 = any other star"),
                   order="the systems first, in the order below, then all others from the most to the least light",
                   magnitude="4.83 - 2.5 * log10(visual_light) + 5 * log10(distance_in_light_years / 32.6156)",
                   complete_to=f"every star brighter than magnitude {FAINTEST} seen from any system of star-map.json", systems=named),
              open(os.path.join(SKY, "stars.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    print("STARS", len(rows), kinds, named[0]["neighbors_seen"], flush=True)


# ---------------------------------------------------------------- the galaxy's band
def band():
    """Looks out through a model of the whole galaxy: old disk, young spiral arms, a barred middle, and torn sheets of dust in between."""
    W = 2048 if DRAFT else 8192
    H, steps = W // 2, 150
    home = vec(-8.0, 0, .012)                                       # kiloparsecs from the middle, which lies along +x
    edges = torch.exp(torch.linspace(math.log(.05), math.log(24), steps + 1, device=GPU))
    img = torch.zeros((H, W, 3))
    lon = -((torch.arange(W, device=GPU) + .5) / W - .5) * 2 * math.pi
    redden = vec(.79, 1.0, 1.27)
    rows = max(1, 2 ** 20 // W)
    for y0 in range(0, H, rows):
        lat = -((torch.arange(y0, min(y0 + rows, H), device=GPU) + .5) / H - .5) * math.pi
        la, lo = torch.meshgrid(lat, lon, indexing="ij")
        d = torch.stack([la.cos() * lo.cos(), la.cos() * lo.sin(), la.sin()], -1).reshape(-1, 3)
        out, tau = torch.zeros_like(d), torch.zeros(len(d), device=GPU)
        for k in range(steps):
            t, dt = (edges[k] * edges[k + 1]).sqrt(), edges[k + 1] - edges[k]
            p = home + d * t
            fine = int(min(12, max(3, math.log2(W / (2 * math.pi) / (float(t) * 2.6)))))         # as much detail as a pixel can show at this distance
            live = (p[:, 2].abs() < 1.5) & (p[:, :2].norm(dim=1) < 15) & (tau < 7)
            idx = live.nonzero()[:, 0]
            if not len(idx):
                continue
            p = p[idx]
            R = p[:, :2].norm(dim=1)
            z = p[:, 2] + .035 * noise(p * vec(.8, .8, 0) + 3, 5) * smooth(.4, 3, t)            # the disk is not perfectly flat
            old = torch.exp(-R / 2.9) * torch.exp(-(z.abs() / .19)) * 11.5
            thick = torch.exp(-R / 3.4) * torch.exp(-(z.abs() / .55)) * .22
            a = math.radians(27)
            bx, by = p[:, 0] * math.cos(a) + p[:, 1] * math.sin(a), -p[:, 0] * math.sin(a) + p[:, 1] * math.cos(a)
            rb = ((bx / 1.75) ** 2 + (by / .72) ** 2 + (z / .52) ** 2).sqrt()
            light = thick[:, None] * vec(1.0, .84, .66) + (torch.exp(-1.9 * rb) * 46)[:, None] * vec(1.0, .74, .47)
            dust = torch.zeros_like(R)
            low = (z.abs() < .42).nonzero()[:, 0]                   # everything young or dusty lies in this thin layer
            if len(low):
                p, r, h = p[low], R[low], z[low]
                ang = torch.atan2(p[:, 1], p[:, 0])
                phase = 4 * (ang + .22 * noise(p * vec(.55, .55, .2), 7) - torch.log(r.clamp(min=.5) / 3.1) / math.tan(math.radians(13.5)) + .55)
                arm = torch.exp((torch.cos(phase) - 1) * 2.6) * smooth(2.2, 3.8, r)
                lane = torch.exp((torch.cos(phase + .55) - 1) * 3.5) * smooth(2.0, 3.4, r)
                # clouds of stars are patchy, in large drifts and small knots
                patch = torch.exp(1.9 * fbm(p * vec(1.9, 1.9, 5.5), 50, min(fine, 9), .70) - .12)
                young = torch.exp(-r / 3.9) * torch.exp(-(h.abs() / .115)) * 15 * (.18 + 1.9 * arm) * patch
                q = swirl(p, 60, .10, 2.1, 3)
                shape = fbm(q * vec(2.6, 2.6, 4.8), 70, fine, .64)
                web = threads(q * vec(1.9, 1.9, 4.2) + 4, 90, max(3, fine - 1), .66)
                layer = torch.exp(-(h / (.085 + .07 * shape.clamp(min=0))).abs() ** 1.1)
                near = torch.exp(-((r - 8) / 1.5) ** 2)
                dust = layer * torch.exp(-((r - 4.8) / 4.8) ** 2) * (.22 + 1.5 * lane + .28 * arm + .55 * near) * torch.exp(6.8 * shape + 5.0 * (web - .33)) * .95 * smooth(.9, 2.6, r + .8 * shape)
                stray = torch.exp(-(h.abs() / .17)) * near * (web - .40).clamp(min=0) * torch.exp(3.0 * shape) * 2.2      # thin arches of dust that leave the plane
                dust = torch.zeros_like(R).index_put_((low,), (dust + stray).clamp(max=60))
                born = (noise(p * 3.1, 95) - .40).clamp(min=0) * arm * torch.exp(-(h / .06) ** 2) * torch.exp(-r / 5) * 110 * torch.exp(1.8 * shape)
                light[low] += (old[low] * patch ** .6)[:, None] * vec(1.0, .82, .62) + young[:, None] * vec(.76, .87, 1.12) + born[:, None] * vec(1.0, .24, .34)
                light = light + (old * torch.ones_like(old).index_fill_(0, low, 0))[:, None] * vec(1.0, .82, .62)
            else:
                light = light + old[:, None] * vec(1.0, .82, .62)
            dtau = dust * dt * 1.15
            seen = torch.exp(-(tau[idx] + .5 * dtau)[:, None] * redden)
            glow = .12 * (1 - torch.exp(-dtau))[:, None] * vec(1.0, .78, .62) * torch.exp(-R / 6)[:, None]    # dust lit by all the stars around it is brown, never black
            out[idx] += seen * (light * torch.exp(-.25 * dtau)[:, None] * dt + glow)
            tau[idx] += dtau
        # a small neighbor galaxy, ragged and blue-white, far below the band
        mid = vec(math.cos(-.62) * math.cos(1.9), math.cos(-.62) * math.sin(1.9), math.sin(-.62))
        e1 = torch.linalg.cross(mid, vec(0, 0, 1)); e1 = e1 / e1.norm(); e2 = torch.linalg.cross(e1, mid)
        near = ((d @ mid) > .9).nonzero()[:, 0]
        if len(near):
            u, v = d[near] @ e1, d[near] @ e2
            u, v = u * .87 + v * .5, -u * .5 + v * .87
            n = fbm(d[near] * 22, 130, 7, .6)
            rr = ((u / .060) ** 2 + (v / .034) ** 2).sqrt() + .45 * fbm(d[near] * 15, 133, 5)
            bar = torch.exp(-((u / .038) ** 2 + ((v - .25 * u) / .009) ** 2))
            knots = (fbm(d[near] * 70, 140, 3) - .45).clamp(min=0) * torch.exp(-rr * 1.2) * 5
            out[near] += (torch.exp(-rr.clamp(min=0) * 2.1) * torch.exp(.9 * n) * .62 + bar * .55)[:, None] * vec(.86, .92, 1.0) + knots[:, None] * vec(1, .5, .6)
        img[y0:y0 + rows] = out.reshape(la.shape + (3,)).cpu()
        if y0 // rows % 8 == 0:
            print("band", y0, "of", H, flush=True)
    img = img.numpy()
    img = img / np.percentile(img[H // 2 - H // 40:H // 2 + H // 40].max(-1), 99.5)          # the brightest star clouds are 1
    img = img * np.array([.97, .97, 1.05], np.float32)
    level = img.max(-1, keepdims=True)
    img = img * (level / (level + .030)) * 1.03                     # clear space between the stars is darker than any cloud
    m, e = np.frexp(img)                                            # eight bits of each number are plenty for this, and the file shrinks to a third
    short = np.ldexp(np.round(m * 256) / 256, e)
    flags = [cv2.IMWRITE_EXR_TYPE, cv2.IMWRITE_EXR_TYPE_HALF, cv2.IMWRITE_EXR_COMPRESSION, cv2.IMWRITE_EXR_COMPRESSION_ZIP]
    cv2.imwrite(os.path.join(SKY, "galaxy_band.exr"), short[..., ::-1].astype(np.float32), flags)
    half = cv2.resize(img, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    write_hdr(os.path.join(SKY, "galaxy_band.hdr"), half)
    flat = img * .34                                                # the plain picture is already as dark as it should look
    flat = np.where(flat < .0031308, flat * 12.92, 1.055 * np.maximum(flat, 1e-8) ** (1 / 2.4) - .055)
    flat = flat + np.random.default_rng(0).uniform(-.5, .5, (H, W, 1)).astype(np.float32) / 255
    cv2.imwrite(os.path.join(SKY, "galaxy_band.png"), np.round(flat.clip(0, 1)[..., ::-1] * 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 6])
    for f in ("galaxy_band.exr", "galaxy_band.hdr", "galaxy_band.png"):
        print(f, round(os.path.getsize(os.path.join(SKY, f)) / 2 ** 20, 1), "MiB", flush=True)


def write_hdr(path, img):
    cv2.imwrite(path, img[..., ::-1].astype(np.float32))


# ---------------------------------------------------------------- nebulae as 3D clouds
# Each fills a cube from -1 to 1, seen best from +Z with +Y up, the axes of the models. Every function gives, at points p:
# gas (what glows or catches light), dust (what stops light) and mix (0 to 1, which of the nebula's own two colors the gas has).
EDGE = 2.0                                                          # of the cube, in these units
unit = lambda v: v / v.norm(dim=-1, keepdim=True).clamp(min=1e-5)
rim = lambda p: smooth(.985, .80, p.norm(dim=-1))                   # all gone before the walls of the cube


def emission(p, o):
    """A star nursery: young hot stars have blown a cavity into a cloud. It broke open to one side, and pillars stand in its walls."""
    c = vec(.04, -.02, .06)
    low = fbm(p * 1.5, 100, 2)
    q = swirl(p, 110, .30, 1.3, 3, 3)
    body, web = fbm(q * 2.2, 140, o, .56), threads(q * 2.1, 160, o, .60)
    v = p - c
    d, way = v.norm(dim=-1), unit(v)
    open_ = smooth(.30, .95, (way * unit(vec(.28, .22, .93))).sum(-1) + .22 * fbm(way * 2.2, 120, 3))
    fingers = smooth(.20, .55, fbm(way * 2.3 + .10 * fbm(p * 5, 125, 2)[..., None], 130, 2, .4) * 1.25)
    wall_at = .36 + .26 * fbm(p * 1.7 + 4, 133, 2) + .75 * open_ - .20 * fingers * (1 - open_)
    x = d + .10 * body - .07 * (web - .35) - wall_at
    hollow, wall = smooth(-.025, .045, x), torch.exp(-(x - .03).clamp(min=0) / .11)
    r = (p * vec(.98, 1.10, 1.06)).norm(dim=-1) + .42 * low + .20 * body - .18 * (web - .3)
    env = smooth(.98, .30, r)
    # thick cloud with clear-cut surfaces, as starlight leaves it: the walls, the pillars and loose knots
    rough = .20 * body + .16 * (web - .35) + .05 * fbm(q * 7.5, 150, max(2, o - 2), .6)
    field = torch.minimum((x - .02) * .9, (.74 - r) * .8) + rough - .035
    outer = smooth(.42, .80, r)                                     # thins out and glows by itself toward the outside
    solid = smooth(0, .055 + .16 * outer, field) * (1 - .65 * outer)
    deep = (field / .30).clamp(0, 1)
    veil = env * hollow * torch.exp(2.6 * body + 3.6 * (web - .36)) * (.045 + .50 * wall)
    haze = .050 * torch.exp(-(d / .30) ** 2) * (1 + 1.8 * body).clamp(min=.1) + .010 * env
    gas = (solid * (.55 + 1.5 * web) * (1 - .45 * deep) + veil + haze) * rim(p)
    dust = (solid * (.55 + 1.9 * web + 1.3 * deep) * 2.4 * (.12 + .88 * smooth(.95, .50, r)) + veil * .35) * rim(p)
    return gas, dust, outer


def reflection(p, o):
    """Cold dust combed into streaks by a magnetic field, lit blue by a loose cluster that drifts through it."""
    low = fbm(p * 1.3 + 3, 200, 2)
    q = swirl(p, 210, .34, .9, 2, 3)
    a = unit(vec(.72, .50, .22)); b = unit(torch.linalg.cross(a, vec(0, .3, 1))); c = torch.linalg.cross(a, b)
    s = torch.stack([(q * a).sum(-1), (q * b).sum(-1), (q * c).sum(-1)], -1)
    streak = threads(s * vec(.75, 3.6, 2.6), 240, o, .62)
    fine = threads(s * vec(1.3, 9.0, 6.5) + 3, 245, max(2, o - 2), .6)
    veil = fbm(s * vec(1.1, 2.4, 2.2), 260, o, .55)
    knot = fbm(q * 1.9 + 9, 280, o, .55)
    r = (p * vec(.86, 1.16, 1.02)).norm(dim=-1) + .46 * low + .30 * veil - .25 * (streak - .3) + .18 * knot
    env = smooth(.96, .18, r)
    rho = env * torch.exp(2.3 * veil + 4.4 * (streak - .36) + 1.5 * (fine - .3) + 1.2 * knot) * .7
    dark = env * (1.9 * knot + 1.1 * streak - .48).clamp(min=0) * 3.0
    rho = rho ** 1.25
    return rho * rim(p), (rho * .30 + dark * 1.5) * rim(p), 0 * r


def dark(p, o):
    """Dust so thick that it hides the stars: leaning columns and loose knots. One side catches a sun's light."""
    low = fbm(p * 1.3 + 5, 300, 2)
    q = swirl(p, 310, .26, 1.5, 3, 3)
    body, web = fbm(q * 2.5, 340, o, .56), threads(q * 2.5, 360, o, .60)

    def column(a, b, r0, r1):
        a, b = vec(*a), vec(*b)
        t = (((q - a) * (b - a)).sum(-1) / ((b - a) ** 2).sum()).clamp(0, 1)
        return (q - a - t[..., None] * (b - a)).norm(dim=-1) / (r0 + (r1 - r0) * t)
    near = torch.stack([column((-.16, -.95, -.05), (-.34, .50, .08), .36, .13), column((.14, -.95, .02), (.40, .12, -.02), .36, .10), column((-.34, .50, .08), (-.10, .70, .16), .13, .06),
                        column((.10, .50, -.12), (.26, .64, -.06), .10, .06), column((.60, .42, .1), (.66, .46, .1), .07, .05), column((-.85, -.80, 0), (.9, -.76, .05), .24, .22)], 0).min(0)[0]
    edge = near + .80 * body - .75 * (web - .3) + 1.5 * smooth(.58, 1.0, p.norm(dim=-1) + .30 * low)      # frays to nothing before the cube ends
    solid = smooth(1.06, .58, edge) * (.7 + 2.9 * web)
    skin = torch.exp(-((edge - 1.06) / .17) ** 2) * (.25 + web)       # thin gas streaming off the lit surfaces
    veil = smooth(2.9, .9, near + .7 * body + .4 * low) * (web - .20 + .5 * body).clamp(min=0)
    fade = rim(p)
    return (solid * (3.0 + 5.5 * web) * (.35 + 1.1 * smooth(.25, 1.0, edge)) + 1.6 * skin + 1.1 * veil) * fade, (solid * 5.5 + .16 * skin + .16 * veil) * fade, smooth(.9, 1.5, edge)


def remnant(p, o):
    """What a dead star threw off, thousands of years on: thin, crumpled sheets of gas that show as threads where they are seen edge-on."""
    r, way = p.norm(dim=-1), unit(p)
    low = fbm(p * 1.4 + 2, 400, 2)
    w = swirl(way * .9 + p * .25, 405, .16, 1.9, 3, 2)
    fold = .115 * fbm(w * 1.7, 410, 3) + .085 * fbm(w * 4.1 + 3, 420, max(2, o - 2), .52)
    front = .74 + .09 * low + fold
    thick = .010
    sheet = lambda at, wide: torch.exp(-((r - at) / wide) ** 2)
    patchy = smooth(-.50, .45, fbm(way * 1.7 + 8, 430, 4) + .25 * low)
    web = threads(swirl(p, 440, .16, 2.0, 3, 2) * 2.5, 445, o, .62)
    grain = torch.exp(1.5 * fbm(w * vec(6, 6, 6) + 5, 450, 4, .6))
    outer = sheet(front, thick) * patchy * grain
    second = sheet(front - .075 - .10 * fbm(w * 2.3 + 9, 460, 4), thick * 1.2) * smooth(-.35, .5, fbm(way * 2.1 + 3, 465, 4)) * grain
    third = sheet(.52 + .14 * fbm(w * 1.9 + 21, 470, 4) + .6 * fold, thick * 1.5) * smooth(-.1, .6, fbm(way * 2.0 + 13, 475, 4)) * grain
    strings = (web - .40).clamp(min=0) ** 1.7 * 9 * torch.exp(-((r - front + .13) / .13) ** 2) * (.25 + patchy)
    core = torch.exp(-(r / .24) ** 2) * (.02 + .42 * (web - .18).clamp(min=0) * 1.6)
    fog = .005 * smooth(front + .02, front - .05, r)
    gas = (outer * 1.0 + second * 1.15 + third * .8 + strings * 1.2 + core + fog) * rim(p)
    teal = (outer + .25 * second + .1 * strings) / (outer + second + third + strings + 1e-4)
    return gas, (.9 * second + .8 * strings + .5 * third) * rim(p), torch.where(core > outer + second + third + strings, torch.full_like(r, 2.0), teal)


# stars inside (place, light, temperature in kelvin); how dark the dust and how bright the gas is
NEBULAE = dict(
    emission=dict(make=emission, stars=[((.05, -.01, .09), 1.0, 38000), ((-.11, .07, .02), .45, 31000), ((.15, .05, -.03), .28, 27000), ((.00, -.12, .12), .12, 20000)], dust=20.0, glow=5.4),
    reflection=dict(make=reflection, stars=[((.08, -.06, .16), .70, 16000), ((-.34, .05, -.04), .55, 14500), ((.44, .16, -.10), .42, 13500), ((-.04, .33, .12), .34, 12500),
                                            ((-.56, -.22, .20), .26, 12000), ((.20, -.38, -.12), .20, 4300)], dust=8.0, glow=5.5),
    dark=dict(make=dark, stars=[((-.80, 1.25, .95), 20.0, 5200), ((.16, .36, -.50), .80, 9500)], dust=26.0, glow=8.0, veil=.42),
    remnant=dict(make=remnant, stars=[((.01, 0, .01), .10, 60000)], dust=3.5, glow=8.5))


def emission_color(reach):
    """Hydrogen glows red, oxygen blue-green only where the starlight is hardest."""
    h = torch.log2(reach + 1e-4)
    at = torch.tensor([-9., -5, -2.5, -.5, 1.5, 4, 7], device=GPU)
    table = vec(.30, .022, .035, .62, .045, .055, 1.0, .105, .085, 1.0, .27, .13, .80, .55, .36, .22, .66, .68, .32, .70, .90).view(7, 3)
    k = ((h[..., None] > at).sum(-1) - 1).clamp(0, 5)
    f = ((h - at[k]) / (at[k + 1] - at[k])).clamp(0, 1)[..., None]
    return table[k] * (1 - f) + table[k + 1] * f


def volumes(only=None):
    out = os.path.join(CLOUDS_AT, "volumes")
    os.makedirs(out, exist_ok=True)
    N, L, o = (128, 64, 5) if DRAFT else (256, 128, 7)
    index = os.path.join(out, "volumes.json")
    notes = json.load(open(index, encoding="utf-8")) if os.path.exists(index) else {"nebulae": {}}
    def write():
        whole = dict(
            size_m=24000, axes="x right, y up, z toward the viewer of the far pictures: the same as the models (glTF)",
            density=dict(resolution=[N] * 3, files="<name>_gas.raw and <name>_dust.raw, one byte each", value="(byte / 255) squared, times gas_scale or dust_scale"),
            light=dict(resolution=[L] * 3, file="<name>_light.raw, four bytes: red, green, blue, gap", value="(byte / 255) squared, times light_scale", gap="byte / 255 * 0.25 = cube edges that are surely empty around this place"),
            detail=dict(resolution=[128] * 3, file="detail.raw, two bytes: soft, threads; it repeats without a seam", value="byte / 255, 0.5 on average"),
            order="x runs fastest, then y, then z; no header",
            atlases=dict(density="<name>_atlas.png: %d by %d tiles, one per z, first at the top left, reading right then down; red gas, green dust, blue gap" % (16, N // 16),
                         light="<name>_light_atlas.png: 16 by %d tiles" % (L // 16), detail="detail_atlas.png: 16 by 8 tiles", color="not sRGB: load as plain data; inside a tile the top row is y = 0"),
            meaning="light added per cube edge = gas * light; light lost per cube edge = 1 - exp(-dust). Places run from 0 to 1 across the cube.",
            nebulae=notes["nebulae"])
        json.dump(whole, open(index, "w", encoding="utf-8", newline="\n"), indent=1)

    grid = lambda n: (torch.arange(n, device=GPU) + .5) / n * 2 - 1
    for name, n in NEBULAE.items():
        if only and name not in only:
            continue
        t0, parts = time.time(), []
        g, slab = grid(N), 16
        for k in range(0, N, slab):
            z, y, x = torch.meshgrid(g[k:k + slab], g, g, indexing="ij")
            parts.append(torch.stack(n["make"](torch.stack([x, y, z], -1), o)))
        gas, dust, mix = torch.cat(parts, 1)
        gmax, dmax = (min(float(v.max()), float(v.flatten()[::97].quantile(.9995)) * 1.3) for v in (gas, dust))
        gas, dust = gas.clamp(0, gmax), dust.clamp(0, dmax)
        # light that reaches each place, through the dust between it and every star
        small = torch.nn.functional.interpolate(torch.stack([dust, mix, gas])[None], (L, L, L), mode="area")[0]
        g = grid(L)
        z, y, x = torch.meshgrid(g, g, g, indexing="ij")
        p = torch.stack([x, y, z], -1)
        look = lambda v, at: torch.nn.functional.grid_sample(v[None, None], at[None], align_corners=False, padding_mode="zeros")[0, 0]
        light, reach = torch.zeros(L, L, L, 3, device=GPU), torch.zeros(L, L, L, device=GPU)
        for pos, power, kelvin in n["stars"]:
            ray = vec(*pos) - p
            d = ray.norm(dim=-1)
            tau, S = torch.zeros_like(d), 96
            for s in range(S):
                tau += look(dust, p + ray * ((s + .5) / S))
            tau = tau * d / S * n["dust"] / EDGE * n.get("veil", 1)        # veil: light creeps further into a cloud than sight does
            # some light arrives after bouncing around, so deep places are dim instead of black
            through = .84 * torch.exp(-tau) + .16 * torch.exp(-.22 * tau)
            fall = power * .05 / (d * d + .0012)
            reach += through * fall
            tint = vec(*heat_color(kelvin)[0])
            thick = torch.stack([.84 * torch.exp(-tau * k) + .16 * torch.exp(-.22 * tau * k) for k in (.80, 1.0, 1.22)], -1)
            light += thick * fall[..., None] * tint
        m = small[1][..., None]
        if name == "emission":
            lit = emission_color(reach) * (reach ** .66 * .80)[..., None] + .10 * light * vec(1, .9, .8) + vec(.15, .019, .024) + m * vec(.80, .095, .105)
        elif name == "reflection":
            lit = (light / (1 + .55 * light.max(-1, keepdim=True)[0])) ** .80 * vec(.50, .80, 1.28) * 1.05 + vec(.008, .007, .010)
        elif name == "dark":
            lit = light * (vec(1.0, .62, .38) * (1 - m) + vec(.95, .30, .28) * m) + vec(.010, .008, .011)
        else:
            shell = vec(1.0, .11, .075) * (1 - m.clamp(0, 1)) + vec(.055, .62, .70) * m.clamp(0, 1)
            lit = torch.where(m > 1.2, vec(.22, .34, 1.0) * 1.0, shell) * (.55 + 1.2 * torch.exp(-(p.norm(dim=-1, keepdim=True) / .5) ** 2)) + light * .25
        lmax = float(lit.reshape(-1, 3).max(-1)[0].quantile(.9997)) if lit[..., 0].numel() < 2 ** 24 else float(lit.max())
        lit = lit.clamp(0, lmax)
        # how far it is from each place to the nearest gas: lets a shader leap over empty space
        from scipy.ndimage import distance_transform_edt
        peak = torch.nn.functional.adaptive_max_pool3d(torch.maximum(gas / gmax, dust / dmax)[None, None], L)[0, 0]
        gap = distance_transform_edt((peak < .0006).cpu().numpy()) / L - 2.0 / L           # in cube edges, on the safe side
        rng = np.random.default_rng(3)
        byte = lambda v, top: (lambda a: np.clip(np.floor(np.sqrt(a) * 255 + rng.uniform(.0, 1, a.shape) * (a > 1e-6)), 0, 255).astype(np.uint8))((v / top).cpu().numpy())
        G, D, C = byte(gas, gmax), byte(dust, dmax), byte(lit, lmax)
        A = np.clip(np.floor(gap / .25 * 255), 0, 255).astype(np.uint8)
        G.tofile(os.path.join(out, name + "_gas.raw"))
        D.tofile(os.path.join(out, name + "_dust.raw"))
        np.concatenate([C, A[..., None]], -1).tofile(os.path.join(out, name + "_light.raw"))
        wide = A.repeat(N // L, 0).repeat(N // L, 1).repeat(N // L, 2)
        atlas(os.path.join(out, name + "_atlas.png"), np.stack([G, D, wide], -1))
        atlas(os.path.join(out, name + "_light_atlas.png"), C)
        notes = json.load(open(index, encoding="utf-8")) if os.path.exists(index) else notes          # another run may have added to it
        notes["nebulae"][name] = dict(
            gas_scale=round(gmax * n["glow"], 4), dust_scale=round(dmax * n["dust"], 4), light_scale=round(lmax, 4),
            stars=[dict(position=[round((c + 1) / 2, 4) for c in pos], light=power, temperature_k=kelvin, color_linear=[round(float(c), 3) for c in heat_color(kelvin)[0]],
                        inside=all(abs(c) < 1 for c in pos)) for pos, power, kelvin in n["stars"]])
        write()
        print("VOLUME", name, "filled", round(float((gas > gmax * .002).float().mean()), 2), notes["nebulae"][name]["gas_scale"], notes["nebulae"][name]["dust_scale"], notes["nebulae"][name]["light_scale"],
              [round(os.path.getsize(os.path.join(out, name + e)) / 2 ** 20, 1) for e in ("_gas.raw", "_light.raw", "_atlas.png", "_light_atlas.png")], round(time.time() - t0), "s", flush=True)
    if not only or "detail" in only:
        K, W = 128, 4
        g = torch.arange(K, device=GPU) / K * W
        z, y, x = torch.meshgrid(g, g, g, indexing="ij")
        p = torch.stack([x, y, z], -1)
        q = p + .42 * torch.stack([fbm(p, 700 + 50 * k, 3, .5, W) for k in range(3)], -1)
        q = q + .16 * torch.stack([fbm(q * 2, 800 + 50 * k, 2, .5, W * 2) for k in range(3)], -1)
        soft, thin = fbm(q, 900, 5, .58, W), threads(q, 950, 5, .62, W)
        even = lambda v: (lambda r: ((r - r.mean()) / r.std() * .19 + .5).clamp(0, 1))(v)
        d = np.round(torch.stack([even(soft), even(thin)], -1).cpu().numpy() * 255).astype(np.uint8)
        d.tofile(os.path.join(out, "detail.raw"))
        atlas(os.path.join(out, "detail_atlas.png"), np.concatenate([d, np.zeros_like(d[..., :1])], -1))
    write()


def atlas(path, v):
    """Lays the z slices out as tiles, 16 in a row."""
    n, h, w, c = v.shape
    sheet = v.reshape(n // 16, 16, h, w, c).transpose(0, 2, 1, 3, 4).reshape(n // 16 * h, 16 * w, c)
    cv2.imwrite(path, sheet[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9])


if __name__ == "__main__":
    os.makedirs(SKY, exist_ok=True)
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    steps = [a for a in sys.argv[1:] if a in ("stars", "band", "volumes")] or ["stars", "band", "volumes"]
    for s in steps:
        t = time.time()
        with torch.no_grad():
            stars() if s == "stars" else band() if s == "band" else volumes(only)
        print("DONE", s, round(time.time() - t), "s", flush=True)
