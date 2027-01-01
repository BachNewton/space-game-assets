"""Makes the lighter versions of a tree and measures them against the full one.  python lighter.py <kind>

_LOD1: four leaves of five, a little larger, each a flat card of two triangles; branches down to 4 mm thick.
_LOD2: fewer and larger leaves without a cut-out edge, one triangle each, which cover as much as all leaves did; stem and limbs.
_LOD3: pictures of the tree from three sides on crossed cards, and one from above.
Nodes have the names of the full model. No collision.

Measured at the size where each takes over (30, 8 and 2% of a screen of 1440 lines) from four sides (the flat version from eight), as an engine with antialiasing shows it, with the smaller copies of the pictures that it would choose:
  covered: pixels that the tree covers; outline: how much of both outlines is shared; gaps: share of the crown inside its outline where more of the background shows than of the tree.
"""
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

import kinds
import mesh
from bark import COLUMNS, GUTTER
from mesh import Glb, Wood, clean, foot_radius, frames, leaf_material, norm, simplify
from paint import HERE

SIDES_OF = {1: ((.03, 10), (.012, 6), (.005, 4), (0, 3)), 2: ((.03, 6), (.012, 4), (0, 3))}
THIN = {1: .0021, 2: .0085}                                            # branches that start thinner than this are left out
LOOSE_ = {1: .006, 2: .025}
SHADE = {1: 1., 2: .90, 3: .80}                                       # fewer and larger leaves shade each other less than all of them did: this stands for it
SCREEN = {1: .30, 2: .08, 3: .02}
AROUND = {1: (20, 110, 200, 290), 2: (20, 110, 200, 290), 3: tuple(range(10, 360, 45))}


def tex(name):
    return os.path.join(HERE, "textures", name)


def smaller(kind, level, size, names):
    """Smaller copies of a kind's pictures."""
    for n in names:
        im = Image.open(tex(f"{kind}_{n}"))
        im = Image.merge(im.mode, [c.resize((size, size), Image.BOX) for c in im.split()])
        im.save(tex(f"{kind}_LOD{level}_{n}"), **({"quality": 90} if n.endswith("jpg") else {"optimize": True}))


def wood(t, level, top):
    """Stem and branches as plain tubes along the same curves."""
    w = Wood()
    for c, ((D, E), (start, tip, phase)) in enumerate(zip(t["drawn"], t["sway"])):
        if c and E[min(1, len(E) - 1)] < THIN[level]:
            continue
        i = simplify(D, E, np.full(len(D), LOOSE_[level]))
        if c == 0:
            i = np.unique(np.r_[i, [np.abs(D[:, 2] - z).argmin() for z in ((0, .05, .14, .30) if level == 1 else (0, .10))]])
        P, R = D[i], E[i]
        n = next(n for r, n in SIDES_OF[level] if R[0] >= r)
        _, A, B = frames(P)
        th = np.arange(n + 1) / n * 2 * math.pi
        N = np.cos(th)[None, :, None] * A[:, None] + np.sin(th)[None, :, None] * B[:, None]
        r = np.broadcast_to(R[:, None], N.shape[:2]).copy()
        if c == 0:
            r += foot_radius(np.arctan2(N[..., 1], N[..., 0]), np.broadcast_to(P[:, 2:3], r.shape), E[2], t["foot"]) - E[2]
        V = P[:, None] + N * r[..., None]
        lo, hi = COLUMNS["stem" if R[0] > .033 else "limb" if R[0] > .0045 else "twig"]
        x = np.arange(n + 1) / n if R[0] > .0045 else 1 - np.abs(2 * np.arange(n + 1) / n - 1)
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        v = far / (2 * math.pi * max(.004, R.mean())) * (hi - lo) + .37 * c
        U = np.stack([np.broadcast_to(lo + GUTTER + x * (hi - lo - 2 * GUTTER), r.shape), np.broadcast_to(1 - v[:, None], r.shape)], -1)
        prog = start + (tip - start) * far / max(far[-1], 1e-6)
        W = np.stack([np.clip(V[..., 2] / top, 0, 1) ** 2, np.broadcast_to((np.clip(prog / 2.5, 0, 1) ** 1.5)[:, None], r.shape), np.full(r.shape, phase), 0 * r], -1)
        q = (np.arange(len(P) - 1)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
        F = np.concatenate([np.stack([q, q + 1, q + n + 2], 1), np.stack([q, q + n + 2, q + n + 1], 1)])
        w.add(V.reshape(-1, 3), N.reshape(-1, 3), U.reshape(-1, 2), np.ones((r.size, 4)), W.reshape(-1, 4), F)
    return clean(*w.all())


def leaves(L, level, rng, fit=1.):
    """Fewer leaves, each larger, so that together they cover what all of them did."""
    V, N, U, C, W = (a.reshape(-1, 11, a.shape[1]) for a in L[:5])
    n = len(V)
    share = {1: .80, 2: .235}[level]
    i = np.sort(rng.permutation(n)[:round(n * share)])
    foot, tip, mid = V[i, 0], V[i, 10], V[i, 5]
    Y = tip - foot
    X = norm(V[i, 6] - V[i, 4])
    n_ = norm(N[i, 5])
    m = len(i)
    if level == 1:
        grow = math.sqrt(1 / share) * fit
        u = U[i]
        u0, u1, v0, v1 = u[..., 0].min(1), u[..., 0].max(1), u[..., 1].min(1), u[..., 1].max(1)
        half = np.linalg.norm(Y, axis=1) * (u1 - u0) / (v1 - v0) / 2   # the picture is square, so both directions have one scale
        Y, c = Y * grow / 2, (foot + tip) / 2 + .35 * (mid - (foot + tip) / 2)
        X = X * (half * grow)[:, None]
        P = np.stack([c - Y - X, c - Y + X, c + Y + X, c + Y - X], 1)
        T = np.stack([np.stack([u0, v1], 1), np.stack([u1, v1], 1), np.stack([u1, v0], 1), np.stack([u0, v0], 1)], 1)
        F = np.array([(0, 1, 2), (0, 2, 3)])
        w = np.array([0, 0, 1, 1.])
    else:
        tri = lambda a, b, c: np.linalg.norm(np.cross(V[:, b] - V[:, a], V[:, c] - V[:, a]), axis=1) / 2     # noqa: E731
        area = tri(0, 1, 3) + tri(1, 3, 9) + tri(1, 9, 7) + tri(7, 9, 10)
        want = area.sum() / m * rng.uniform(.7, 1.3, m) * fit ** 2
        long = np.sqrt(want * 2 * 1.35)
        y, wide = norm(Y), (long / 1.35 / 2)[:, None]
        P = np.stack([mid - y * (.5 * long)[:, None], mid + y * (.22 * long)[:, None] + X * wide, mid + y * (.5 * long)[:, None] - X * wide], 1)
        c, r = U[i].mean(1), rng.uniform(.5, 1, m)[:, None]
        T = np.stack([c + r * (0, .05), c + r * (.025, 0), c - r * (.025, .03)], 1)      # all of it inside the painted leaf
        F = np.array([(0, 1, 2)])
        w = np.array([.3, .8, 1.])
    k = P.shape[1]
    flip = (np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) * n_).sum(1) < 0
    F = np.broadcast_to(F, (m, *F.shape)).copy()
    F[flip] = F[flip][..., ::-1]
    rep = lambda a: np.repeat(a[:, None], k, 1).reshape(m * k, -1)     # noqa: E731
    w_ = rep(W[i, 5])
    w_[:, 3] = np.tile(w, m)
    return [P.reshape(-1, 3), rep(n_), T.reshape(-1, 2), rep(C[i, 0] * (*[SHADE[level]] * 3, 1)), w_, (F + np.arange(m)[:, None, None] * k).reshape(-1, 3)]


# ---------------------------------------------------------------- pictures, counted in pixels
def copies(im):
    """A picture and its smaller copies, each the average of the one before, as an engine makes them."""
    out = [im.astype(np.float32) / 255]
    while min(out[-1].shape[:2]) > 1:
        a = out[-1]
        out.append((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4)
    return out


def view(parts, around, scale, high, fine=4, above=False):
    """Color and cover of the plant from one side at `scale` pixels for each meter; every pixel is the mean of fine x fine. parts: (V, U, C, F, copies of its picture, cut out?)."""
    w = math.ceil(high * scale * 1.1)
    size = w * fine
    a = math.radians(around)
    right, up, into = np.array((math.cos(a), math.sin(a), 0)), np.array((0, 0, 1.)), np.array((-math.sin(a), math.cos(a), 0))
    if above:
        right, up, into = np.array((1., 0, 0)), np.array((0, 1., 0)), np.array((0, 0, -1.))
    depth, color, cover = np.full((size, size), 1e9), np.zeros((size, size, 3), np.float32), np.zeros((size, size), bool)
    s = scale * fine
    for V, U, C, F, im, cut in parts:
        x = V @ right * s + size / 2
        y = size / 2 - V @ up * s if above else size * .97 - V @ up * s
        z = V @ into
        big = len(im[0])
        for t in F:
            ax, bx, cx, ay, by, cy = *x[t], *y[t]
            x0, x1, y0, y1 = max(0, math.floor(min(ax, bx, cx))), min(size, math.ceil(max(ax, bx, cx))), max(0, math.floor(min(ay, by, cy))), min(size, math.ceil(max(ay, by, cy)))
            d = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
            if x1 <= x0 or y1 <= y0 or abs(d) < 1e-9:
                continue
            X, Y = np.arange(x0, x1)[None] + .5, np.arange(y0, y1)[:, None] + .5
            v = ((X - ax) * (cy - ay) - (cx - ax) * (Y - ay)) / d
            q = ((bx - ax) * (Y - ay) - (X - ax) * (by - ay)) / d
            m = (v >= 0) & (q >= 0) & (v + q <= 1)
            m &= z[t[0]] + v * (z[t[1]] - z[t[0]]) + q * (z[t[2]] - z[t[0]]) < depth[y0:y1, x0:x1]
            if not m.any():
                continue
            e1, e2 = U[t[1]] - U[t[0]], U[t[2]] - U[t[0]]
            # the copy whose points are as large as the pixels of the screen
            du, dv = (e1 * (cy - ay) - e2 * (by - ay)) / d * fine * big, (e2 * (bx - ax) - e1 * (cx - ax)) / d * fine * big
            a_ = im[int(np.clip(round(math.log2(max(1e-6, math.hypot(*du), math.hypot(*dv)))), 0, len(im) - 1))]
            uu, vv = U[t[0], 0] + v[m] * e1[0] + q[m] * e2[0], U[t[0], 1] + v[m] * e1[1] + q[m] * e2[1]
            px = a_[np.floor(vv * len(a_)).astype(int) % len(a_), np.floor(uu * len(a_)).astype(int) % len(a_)]
            if cut:
                keep = px[:, 3] >= .5
                m[m] = keep
                px = px[keep]
            zz = z[t[0]] + v * (z[t[1]] - z[t[0]]) + q * (z[t[2]] - z[t[0]])
            depth[y0:y1, x0:x1][m] = zz[m]
            cover[y0:y1, x0:x1][m] = True
            color[y0:y1, x0:x1][m] = px[:, :3] * C[t[0], :3]
    c = cover.reshape(w, fine, w, fine).mean((1, 3))
    k = color.reshape(w, fine, w, fine, 3).sum((1, 3)) / np.maximum(cover.reshape(w, fine, w, fine).sum((1, 3)), 1)[..., None]
    return k, c


def compare(full, light):
    """Cover against the full one, the share of the outline they have in common, and the gaps in each."""
    soft = len(full) * .018
    a, b = (gaussian_filter(x, soft) > .18 for x in (full, light))
    return light.sum() / full.sum(), (a & b).sum() / (a | b).sum(), (full[a] < .5).mean(), (light[b] < .5).mean()


# ---------------------------------------------------------------- the flat version
CELL = 128
CARDS = (0, 60, 120)


def pictures(parts, high):
    """The tree from three sides and from above: color and cover, four points to a point of the sheet."""
    return [view(parts, a or 0, CELL * 4 / (high * 1.1), high, 2, a is None) for a in (*CARDS, None)]


def flat(shots, high, thin):
    """The cards, and the pictures on them. thin: how much of what the tree covers each card keeps."""
    size = high * 1.1
    sheet = np.zeros((2 * CELL, 2 * CELL, 4), np.float32)
    V, N, U, F = [], [], [], []
    for i, (a, (k, c)) in enumerate(zip((*CARDS, None), shots)):
        n = CELL * 4
        k, c = k[:n, :n], c[:n, :n]
        big = c.reshape(CELL, 4, CELL, 4).mean((1, 3))
        color = (k * c[..., None]).reshape(CELL, 4, CELL, 4, 3).mean((1, 3)) / np.maximum(big, 1e-3)[..., None]
        want = big.sum() * thin * (.6 if a is None else 1)             # the cut at one half keeps as many points as the tree covers
        edge = np.sort(big.reshape(-1))[::-1][min(CELL * CELL - 1, int(want))]
        alpha = np.clip(.5 + (big - edge) * 1.6, 0, 1) * (big > .02)
        near = distance_transform_edt(big < .05, return_indices=True)[1]
        color = color[near[0], near[1]]                                # no dark edge when the picture is made smaller
        x0, y0 = i % 2 * CELL, i // 2 * CELL
        sheet[y0:y0 + CELL, x0:x0 + CELL] = np.dstack([color, alpha])
        h = size / 2
        if a is None:
            z = high * .68
            P = np.array([(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)])
            n_ = np.tile((0, 0, 1.), (4, 1))
        else:
            r, low = np.array((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)), np.array((0, 0, -.03 * size))
            P = np.array([low - r * h, low + r * h, low + r * h + (0, 0, size), low - r * h + (0, 0, size)])
            n_ = norm(P - (0, 0, high * .45))                          # lit like a round crown and not like a board
        u0, u1, v0, v1 = (x0 + .5) / (2 * CELL), (x0 + CELL - .5) / (2 * CELL), (y0 + .5) / (2 * CELL), (y0 + CELL - .5) / (2 * CELL)
        V.append(P), N.append(n_), U.append(np.array([(u0, v1), (u1, v1), (u1, v0), (u0, v0)])), F.append(np.array([(0, 1, 2), (0, 2, 3)]) + 4 * i)
    V, N, U, F = map(np.concatenate, (V, N, U, F))
    W = np.zeros((len(V), 4))
    W[:, 0] = np.clip(V[:, 2] / high, 0, 1) ** 2
    return [V, N, U, np.tile((*[SHADE[3]] * 3, 1.), (len(V), 1)), W, F], sheet


def write(kind):
    smaller(kind, 1, 1024, ("bark_color.jpg", "bark_normal.jpg", "bark_orm.jpg", "leaf_color.png", "leaf_normal.jpg", "leaf_orm.jpg"))
    smaller(kind, 2, 256, ("bark_color.jpg",))
    Image.open(tex(f"{kind}_leaf_color.png")).convert("RGB").resize((256, 256), Image.BOX).save(tex(f"{kind}_LOD2_leaf_color.jpg"), quality=92)
    pic = lambda n: copies(np.asarray(Image.open(tex(n)).convert("RGBA")))     # noqa: E731
    full_pics = pic(f"{kind}_bark_color.jpg"), pic(f"{kind}_leaf_color.png")
    light_pics = {1: (pic(f"{kind}_LOD1_bark_color.jpg"), pic(f"{kind}_LOD1_leaf_color.png")), 2: (pic(f"{kind}_LOD2_bark_color.jpg"), pic(f"{kind}_LOD2_leaf_color.jpg"))}
    drawn = lambda a, im, cut: (a[0], a[2], a[3], a[5], im, cut)     # noqa: E731
    files = {n: Glb() for n in (1, 2, 3)}
    sheets = []
    for g in files.values():
        g.j["nodes"].append(dict(name=kind.title(), children=[]))
        g.j["extensionsUsed"] = ["KHR_materials_specular", "KHR_materials_diffuse_transmission"]
    for s, shape in enumerate(x for x, q in kinds.SHAPES.items() if q["kind"] == kind):
        t, w, L, _, _ = mesh.build(shape)
        w, L_ = clean(*w), clean(*L)
        parts = [drawn(w, full_pics[0], False), drawn(L_, full_pics[1], True)]
        high, total = float(L_[0][:, 2].max()), len(w[5]) + len(L_[5])
        for n, g in files.items():
            scale = SCREEN[n] * 1440 / high
            seen = [view(parts, a, scale, high)[1] for a in AROUND[n]]
            shots = pictures(parts, high) if n == 3 else None
            fit, best = 1., None
            for _ in range(5):                                         # as large as it takes to cover the same number of pixels
                a, sheet = None, None
                if n < 3:
                    a, b = wood(t, n, high), list(clean(*leaves(L, n, np.random.default_rng(900 + s), fit)))
                    mine = [drawn(a, light_pics[n][0], False), drawn(b, light_pics[n][1], n == 1)]
                else:
                    b, sheet = flat(shots, high, fit)
                    mine = [drawn(b, copies((sheet * 255).round()), True)]
                got = np.array([compare(f, view(mine, x, scale, high)[1]) for f, x in zip(seen, AROUND[n])])
                ratio = got[:, 0].mean()
                if best is None or abs(ratio - 1) < abs(best[0] - 1):
                    best = ratio, a, b, got, sheet
                if abs(ratio - 1) < .01:
                    break
                fit *= (1 / ratio) ** (1 if n == 3 else .7)
            _, a, b, got, sheet = best
            nodes, me = g.j["nodes"], []
            nodes[0]["children"].append(len(nodes))
            nodes.append(dict(name=shape, translation=[6. * s, 0, 0], children=me, extras=dict(kind=kind, age=t["year"], wind="COLOR_1: r stem, g branch, b time offset, a leaf")))
            if n == 3:
                sheets.append(sheet)
                b[2] = (b[2] + (s % 2, s // 2)) / 2                    # the pictures of four shapes in one
            for part, q, mat in (("Wood", a, 0), ("Leaves", b, 1 if n < 3 else 0)):
                if q is not None:
                    me.append(len(nodes))
                    nodes.append(dict(name=f"{shape}_{part}", mesh=g.mesh(f"{shape}_{part}", *q, mat)))
            count = sum(len(q[5]) for q in (a, b) if q is not None)
            print(f"{shape} LOD{n}: {count} triangles ({100 * count / total:.1f}% of {total}); {SCREEN[n] * 1440:.0f} pixels high: covers {100 * got[:, 0].mean():.0f}% of what the full one does ({100 * got[:, 0].min():.0f} to {100 * got[:, 0].max():.0f}), "
                  f"shares {100 * got[:, 1].mean():.0f}% of its outline, gaps {100 * got[:, 3].mean():.0f}% of the crown against {100 * got[:, 2].mean():.0f}%", flush=True)
    big = np.zeros((4 * CELL, 4 * CELL, 4), np.float32)
    for s, a in enumerate(sheets):
        big[s // 2 * 2 * CELL:(s // 2 + 1) * 2 * CELL, s % 2 * 2 * CELL:(s % 2 + 1) * 2 * CELL] = a
    Image.fromarray((big * 255).round().astype(np.uint8)).save(tex(f"{kind}_LOD3_color.png"), optimize=True)
    for n, g in files.items():
        name = kinds.KINDS[kind]["name"].title()
        pic_ = lambda f: dict(index=g.image(tex(f)))     # noqa: E731, B023
        leaf = leaf_material(Glb(), kind)                              # what it says of light and its back; the pictures are its own
        leaf.pop("normalTexture"), leaf.pop("occlusionTexture")
        pbr = dict(metallicFactor=0, roughnessFactor=.6)
        if n < 3:
            bark = dict(name=f"{name} bark", pbrMetallicRoughness=dict(baseColorTexture=pic_(f"{kind}_LOD{n}_bark_color.jpg"), metallicFactor=0, roughnessFactor=.9))
            pbr["baseColorTexture"] = pic_(f"{kind}_LOD{n}_leaf_color." + ("png" if n == 1 else "jpg"))
            if n == 1:
                bark["normalTexture"], leaf["normalTexture"] = pic_(f"{kind}_LOD1_bark_normal.jpg"), pic_(f"{kind}_LOD1_leaf_normal.jpg")
                for m, f in ((bark["pbrMetallicRoughness"], "bark_orm.jpg"), (pbr, "leaf_orm.jpg")):
                    m["metallicRoughnessTexture"], m["roughnessFactor"] = pic_(f"{kind}_LOD1_{f}"), 1
            else:
                leaf.pop("alphaMode"), leaf.pop("alphaCutoff")
            g.j["materials"] = [bark, leaf]
        else:
            pbr["baseColorTexture"], pbr["roughnessFactor"] = pic_(f"{kind}_LOD3_color.png"), .8
            g.j["materials"] = [leaf]
        leaf["pbrMetallicRoughness"] = pbr
        path = os.path.join(HERE, kind, f"{kind}_LOD{n}.glb")
        g.write(path)
        print(f"{path}: {os.path.getsize(path) / 1e6:.2f} MB")


if __name__ == "__main__":
    write(sys.argv[1])
