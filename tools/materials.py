"""Tiling material sets that make surfaces look real under a game's lighting. Every ship can share them.

    python tools/materials.py [name ...]        makes the sets on the graphics card: shared/materials/<name>_{color,normal,orm}.jpg,
                                                sets.json (tile size and averages) and preview.jpg

In a Blender script:
    import materials
    materials.dress(material, "painted", color=(.56, .58, .60), rough=.45, metallic=0)
    materials.tile("painted")                   # meters that one repeat covers: UV = meters / tile

The color map is nearly neutral and averages out, so `color` is the color you see: each culture keeps its own. Roughness works the same way.
The maps are ordinary glTF: baseColor x factor, normal (+Y up), and occlusion, roughness and metal in red, green and blue.
Directional sets (brushed, wood, leaf, cloth ribs) run along U. Relief is in true millimeters; `relief` makes it stronger or weaker.
"""
import json
import math
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shared", "materials")
_sets = {}


def sets():
    if not _sets:
        path = os.path.join(OUT, "sets.json")
        if not os.path.exists(path):
            sys.exit("shared/materials is empty: run  python tools/materials.py  first")
        _sets.update(json.load(open(path)))
    return _sets


def tile(name):
    return sets()[name]["tile_m"]


def dress(m, name, color, rough=None, metallic=0.0, relief=1.0):
    """Gives a Blender material (Principled) one of the sets, wired so that the glTF export carries all of it."""
    import bpy
    s = sets()[name]
    nt = m.node_tree
    b, new, link = nt.nodes["Principled BSDF"], nt.nodes.new, nt.links.new

    def picture(kind, space):
        img = bpy.data.images.load(os.path.join(OUT, f"{name}_{kind}.jpg"), check_existing=True)
        img.colorspace_settings.name = space
        t = new("ShaderNodeTexImage")
        t.image = img
        return t.outputs["Color"]

    def times(value, by):
        n = new("ShaderNodeMath")
        n.operation = "MULTIPLY"
        link(value, n.inputs[0])
        n.inputs[1].default_value = by
        return n.outputs[0]

    mix = new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs["Factor"].default_value = 1
    link(picture("color", "sRGB"), mix.inputs["A"] if mix.inputs["A"].type == "RGBA" else mix.inputs[6])
    mix.inputs[7].default_value = (*[min(c / a, 1) for c, a in zip(color, s["mean_color"])], 1)
    link(mix.outputs[2], b.inputs["Base Color"])
    split = new("ShaderNodeSeparateColor")
    link(picture("orm", "Non-Color"), split.inputs[0])
    link(times(split.outputs["Green"], min((rough or s["mean_rough"]) / s["mean_rough"], 1)), b.inputs["Roughness"])
    link(times(split.outputs["Blue"], metallic), b.inputs["Metallic"])
    group = bpy.data.node_groups.get("glTF Material Output")
    if group is None:
        group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    out = new("ShaderNodeGroup")
    out.node_tree = group
    link(split.outputs["Red"], out.inputs["Occlusion"])
    bump = new("ShaderNodeNormalMap")
    bump.inputs["Strength"].default_value = relief
    link(picture("normal", "Non-Color"), bump.inputs["Color"])
    link(bump.outputs["Normal"], b.inputs["Normal"])
    m["tile_m"] = s["tile_m"]
    return m


# ================================================================ making the maps
def make(names):
    import numpy as np
    import torch
    from PIL import Image, ImageDraw
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from ground_tiles import D, N, X, Y, cells, fb, smooth
    os.makedirs(OUT, exist_ok=True)
    one = torch.ones_like(X)
    fx, fy = torch.meshgrid(torch.fft.fftfreq(N, 1 / N, device=D), torch.fft.fftfreq(N, 1 / N, device=D), indexing="xy")

    def grain(lx, ly, seed):
        """Seamless noise with features lx by ly long, as shares of the tile. Average 0, spread 1."""
        r = torch.Generator(device=D).manual_seed(seed)
        w = torch.fft.fft2(torch.randn(N, N, generator=r, device=D))
        h = torch.fft.ifft2(w * torch.exp(-2 * math.pi ** 2 * ((fx * lx / 2.5) ** 2 + (fy * ly / 2.5) ** 2))).real
        return (h - h.mean()) / h.std()

    def scratches(n, length, seed, width=1, slant=math.tau):
        """Fine marks at random angles (within `slant`), 0 to 1, wrapping at the edges."""
        r = np.random.default_rng(seed)
        im = Image.new("L", (N, N))
        d = ImageDraw.Draw(im)
        for _ in range(n):
            x, y = r.uniform(0, N, 2)
            a, l, v = r.uniform(-.5, .5) * slant, r.exponential(length) * N, int(r.uniform(40, 255))
            bend = r.uniform(-.3, .3)
            p = [(x + math.cos(a + bend * t) * l * t, y + math.sin(a + bend * t) * l * t) for t in (0, .25, .5, .75, 1)]
            for ox in (-N, 0, N):
                for oy in (-N, 0, N):
                    d.line([(q + ox, s + oy) for q, s in p], fill=v, width=width)
        return torch.tensor(np.asarray(im).copy(), device=D).float() / 255

    def blur(h, px):
        return torch.fft.ifft2(torch.fft.fft2(h) * torch.exp(-2 * (math.pi * px / N) ** 2 * (fx ** 2 + fy ** 2))).real

    def weave(n, seed, size):
        """Plain weave with n threads each way: height 0 to 1, a random tone for each thread, and which way the top thread runs."""
        r = torch.Generator(device=D).manual_seed(seed)
        wob = grain(.05, .05, seed + 9) * .12
        u, v = X * n + wob, Y * n + torch.roll(wob, 77, 0)
        i, j = u.floor().long() % n, v.floor().long() % n
        a, b = (u - u.floor() - .5) * 2, (v - v.floor() - .5) * 2
        up = ((i + j) % 2).float() * 2 - 1
        warp = (1 - a ** 2).clamp(min=0).sqrt() * (.55 + .45 * up * torch.cos(b * math.pi / 2))
        weft = (1 - b ** 2).clamp(min=0).sqrt() * (.55 - .45 * up * torch.cos(a * math.pi / 2))
        t1, t2 = torch.rand(n, generator=r, device=D)[i], torch.rand(n, generator=r, device=D)[j]
        top = warp > weft
        return torch.maximum(warp, weft), torch.where(top, t1, t2), top

    def joint(per, half, soft):
        """1 in the lines of a grid with `per` fields each way, `half` wide, else 0. Shares of the tile."""
        d = torch.minimum(((X * per + .5) % 1 - .5).abs(), ((Y * per + .5) % 1 - .5).abs()) / per
        return 1 - smooth(half, half + soft, d), d

    rgb = lambda t, r=0., g=0., b=0.: torch.stack([t * (1 + r), t * (1 + g), t * (1 + b)], -1)     # noqa: E731

    # each returns tile in meters, pixels, tint, height in millimeters, roughness, metal, note
    def painted():
        h = .012 * grain(.006, .006, 1) + .05 * grain(.12, .12, 2)
        s = scratches(130, .02, 3)
        t = 1 + .012 * fb(X, Y, 3, 4, 5) - .05 * smooth(.6, 1, s) * .6 + .006 * grain(.002, .002, 5)
        return 1.0, 1024, rgb(t), h - .006 * s, .5 + .06 * fb(X, Y, 4, 6, 6) + .03 * grain(.01, .01, 7) + .12 * s, one, "sprayed paint on metal or panel: light orange peel, hairline marks"

    def brushed():
        h = .0016 * grain(.25, .0012, 11) + .0012 * grain(.08, .0025, 12)
        t = 1 + .008 * grain(.3, .0015, 13) + .008 * fb(X, Y, 3, 14, 5)
        s = scratches(70, .03, 15, slant=.5)
        return .5, 1024, rgb(t), h - .008 * s, .45 + .025 * grain(.25, .0015, 16) + .02 * fb(X, Y, 3, 17, 6) + .1 * s, one, "brushed metal, brushed along U: rails, trims, handles"

    def cast():
        d1, d2, _ = cells(X, Y, 90, 21)
        h = .010 * grain(.012, .012, 22) + .008 * grain(.0035, .0035, 23) - .03 * (1 - smooth(0, .5, d1)) * (grain(.05, .05, 24) > .8)
        return .5, 1024, rgb(1 + .025 * fb(X, Y, 4, 25, 6)), h, .55 + .035 * fb(X, Y, 5, 26, 6) + .02 * grain(.004, .004, 27), one, "cast or bead-blasted metal: brackets, machinery, housings"

    def composite():
        d1, d2, who = cells(X, Y, 150, 31)
        edge = smooth(.0, .35, d2 - d1)
        h = .055 * edge + .02 * grain(.02, .02, 32)
        t = 1 + .05 * (who - .5) * edge + .03 * fb(X, Y, 4, 33, 5) - .05 * (1 - edge)
        return .3, 1024, rgb(t), h, .62 + .05 * fb(X, Y, 4, 34, 6) + .06 * (1 - edge), one, "molded composite with a fine leather grain: consoles, trims, soft-touch parts"

    def cloth():
        h, tone, top = weave(110, 41, .2)
        t = .80 + .26 * (tone - .5) + .16 * h + .05 * grain(.004, .004, 42) + .04 * fb(X, Y, 3, 43, 4)
        return .2, 1024, rgb(t, .01 * (tone - .5), 0, .05 * (tone - .5)), .35 * h + .03 * grain(.003, .003, 44), .88 - .08 * h, one, "woven upholstery, about 2 mm threads: seats and benches"

    def deck():
        rib = lambda A, B, s: (.5 + .5 * torch.cos(A * math.tau * 160 + .5 * torch.sin(B * math.tau * 80))) ** .6 * (.72 + .28 * torch.sin(B * math.tau * 80 + math.pi * torch.floor(A * 160)))     # noqa: E731
        half = ((X * 2).floor() + (Y * 2).floor()) % 2 == 0                        # every other tile is laid a quarter turn round
        h = torch.where(half, rib(X, Y, 0), rib(Y, X, 0))
        line, d = joint(2, .0008, .0012)
        tone = torch.where(half, one * .985, one * 1.015)
        fleck = smooth(1.6, 2.4, grain(.0035, .0035, 51))
        t = tone * (.80 + .20 * h) * (1 + .05 * fb(X, Y, 4, 52, 6) + .02 * grain(.003, .003, 53)) + .22 * fleck
        return 1.0, 2048, rgb(t * (1 - .45 * line)), .9 * h * (1 - line) + .05 * grain(.004, .004, 54), .86 - .08 * h + .04 * fb(X, Y, 3, 55, 5), one, "ribbed woven deck covering in 0.5 m tiles laid quarter-turned"

    def carpet():
        h = blur(grain(.005, .005, 61) * .5 + .5 * grain(.009, .009, 62), 1.2)
        t = .85 + .09 * h + .05 * grain(.0025, .0025, 63) + .05 * fb(X, Y, 3, 64, 5)
        return .5, 1024, rgb(t), .26 * h, .93 - .03 * h, one, "short cut pile: paths and inlays"

    def wall_panel():
        line, d = joint(1, .0016, .0012)
        inner = smooth(.012, .016, d) - smooth(.022, .026, d)                     # a pressed step inside the edge
        bolts = 0 * X
        for cx in (.05, .5, .95):
            for cy in (.05, .5, .95):
                if (cx, cy) != (.5, .5):
                    r = torch.hypot(X - cx, Y - cy)
                    slot = (((X - cx) + (Y - cy)).abs() < .0012) & (r < .0055)
                    bolts = bolts + (1 - smooth(.0070, .0082, r)) * (1 - .8 * slot) - .5 * (smooth(.0082, .0088, r) - smooth(.0098, .0106, r))
        s = scratches(90, .02, 71)
        h = -2.5 * line + .7 * smooth(.020, .026, d) + 1.0 * bolts + .014 * grain(.005, .005, 72) + .05 * grain(.1, .1, 73) - .006 * s
        t = (1 + .014 * fb(X, Y, 3, 74, 5) - .03 * s) * (1 - .55 * line) * (1 - .12 * bolts.clamp(0, 1)) * (1 - .04 * inner)
        return 1.2, 2048, rgb(t), h, .5 + .06 * fb(X, Y, 4, 75, 6) + .12 * s + .2 * line - .12 * bolts.clamp(0, 1), one, "painted wall panel 1.2 m square, with joints and eight quarter-turn fasteners"

    def ceiling():
        line, d = joint(1, .0025, .002)
        n = 48
        a, b = (X * n) % 1 - .5, (Y * n) % 1 - .5
        hole = (1 - smooth(.17, .23, torch.hypot(a, b))) * (d > .052).float()
        h = -2.0 * line + .5 * smooth(.006, .012, d) - 1.2 * hole + .012 * grain(.008, .008, 82)
        return .6, 1024, rgb((1 + .012 * fb(X, Y, 3, 81, 5)) * (1 - .6 * line) * (1 - .72 * hole)), h, .62 + .05 * fb(X, Y, 4, 83, 5) + .2 * hole, one, "perforated sound-absorbing ceiling panel, 0.6 m square"

    def wood():
        warp = .012 * fb(X, Y, 2, 91, 4)
        v = Y + warp
        ring_ = .5 + .5 * torch.sin(v * math.tau * 14 + 3 * fb(X, Y, 2, 92, 3))
        fine, pore = grain(.35, .0016, 93), smooth(1.5, 2.3, grain(.035, .0014, 94))
        t = .80 + .13 * ring_ ** 2 + .045 * fine + .05 * fb(X, Y, 2, 95, 4) - .24 * pore
        return .6, 1024, torch.stack([t, t * (1.02 - .06 * ring_), t * (1.05 - .14 * ring_)], -1), .008 * fine - .05 * pore, .48 + .05 * pore + .03 * fine + .06 * fb(X, Y, 3, 96, 5), one, "oiled wood-like composite, grain along U: rails, console edges, arms"

    def leaf():
        vein = smooth(.75, 1, torch.cos(Y * math.tau * 40 + .4 * fb(X, Y, 3, 101, 3)))
        t = .86 + .10 * vein + .09 * fb(X, Y, 3, 102, 6) + .03 * grain(.05, .004, 103)
        return .3, 512, torch.stack([t * (1 + .10 * vein), t, t * .95], -1), -.10 * vein + .03 * grain(.03, .01, 104), .5 + .06 * fb(X, Y, 4, 105, 5), one, "living leaf, veins along U"

    def knit():
        across, down = 24, 32                    # stitches in the tile: columns of leaning loops that look like a V
        wob = .03 * grain(.06, .06, 111)
        a = ((X * across + wob) % 1 - .5) * 2     # -1 to 1 over a column, loops lean towards its middle
        h, tone = torch.full_like(X, -.2), torch.zeros_like(X)
        r = torch.Generator(device=D).manual_seed(112)
        rand = torch.rand(down, across * 2, generator=r, device=D)
        col = (((X * across + wob).floor().long() % across) * 2 + (a > 0).long())
        v = Y * down + torch.roll(wob, 99, 1)
        for k in (-1, 0, 1):
            row = v.floor() + k
            q = v - row - .5                      # along the wale, from the loop's middle
            dx, dy = a.abs() - .50 - .26 * q, q
            z = (1 - (dx / .52) ** 2 - (dy / .86) ** 2).clamp(min=0).sqrt()
            ply = .05 * torch.cos((dy * 2.6 + dx * 1.7) * math.tau)
            z = torch.where(z > 0, z + .18 * q + ply * z, torch.full_like(z, -.2))
            tone = torch.where(z > h, rand[row.long() % down, col], tone)
            h = torch.maximum(h, z)
        t = .74 + .20 * h.clamp(0, 1) + .08 * (tone - .5) + .05 * grain(.004, .004, 113)
        return .1, 1024, rgb(t), .42 * h.clamp(min=0) + .015 * grain(.004, .004, 114), .92 - .05 * h.clamp(0, 1), one * 0, "knitted wool, 4 mm stitches, wales along V: sweaters, caps, cardigans"

    def canvas():
        h, tone, top = weave(150, 121, .1)
        slub = grain(.06, .003, 122) * top + grain(.003, .06, 123) * ~top
        t = .84 + .12 * (tone - .5) + .10 * h + .03 * slub + .04 * grain(.12, .12, 124)
        return .1, 1024, rgb(t), .16 * h + .012 * slub, .86 - .05 * h, one * 0, "tight cotton canvas, 0.7 mm threads: aprons, work jackets, bags"

    def pebbles():
        r, size = np.random.default_rng(131), 300.                                # millimeters
        px = N / size
        h, tone, warm = (np.full((N, N), v, np.float32) for v in (-9., .8, 0.))
        put = []
        for R, tries in ((11.5, 260), (7.5, 2000), (4.6, 14000)):                  # three sizes: the big ones first, the small ones between them
            for _ in range(tries):
                x, y = r.uniform(0, size, 2)
                R_ = R * r.uniform(.86, 1.14)
                if all(math.hypot((x - u + size / 2) % size - size / 2, (y - v + size / 2) % size - size / 2) > .76 * (R_ + q) for u, v, q in put):
                    put.append((x, y, R_))
        for x, y, R in put:
            a, long_, sink, e1, e2 = r.uniform(0, math.pi), r.uniform(1.0, 1.28), r.uniform(-.45, .05) * R, r.uniform(0, 6.3), r.uniform(.03, .09)
            k = int(R * 1.5 * px) + 2
            i, j = np.arange(int(x * px) - k, int(x * px) + k + 1), np.arange(int(y * px) - k, int(y * px) + k + 1)
            u, v = np.meshgrid(i / px - x, j / px - y)
            c, d = (u * math.cos(a) + v * math.sin(a)) / long_, v * math.cos(a) - u * math.sin(a)
            t = np.arctan2(d, c)
            q = np.hypot(c, d) / (R * (1 + e2 * np.sin(2 * t + e1) + .5 * e2 * np.sin(3 * t + 2 * e1)))          # never quite round
            z = np.where(q < 1, sink - .35 * R + .9 * R * np.sqrt(np.clip(1 - q ** 2.3, 0, 1)), -99)
            at = np.ix_(j % N, i % N)
            top = z > h[at]
            h[at], tone[at], warm[at] = np.where(top, z, h[at]), np.where(top, r.uniform(.66, 1.0), tone[at]), np.where(top, r.uniform(-.05, .05), warm[at])
        h, tone, warm = (torch.tensor(q, device=D) for q in (h, tone, warm))
        pore = smooth(1.5, 2.4, grain(.004, .004, 132))
        t = tone * (.22 + .78 * smooth(-8, 1, h)) * (1 + .10 * grain(.02, .02, 133)) * (1 - .25 * pore)
        h = blur(h, 1.5) + .05 * grain(.006, .006, 134) - .15 * pore
        return .3, 1024, rgb(t, warm, 0, -warm), h, .93 + .03 * grain(.01, .01, 135), one * 0, "fired clay pebbles in three sizes, as plants on a ship are grown in"

    recipes = [painted, brushed, cast, composite, cloth, deck, carpet, wall_panel, ceiling, wood, leaf, knit, canvas, pebbles]
    path = os.path.join(OUT, "sets.json")
    table = json.load(open(path)) if os.path.exists(path) else {}
    for f in recipes:
        name = f.__name__
        if names and name not in names:
            continue
        size, px, tint, h, rough, metal, note = f()
        step = size * 1000 / N                                                    # millimeters per pixel
        sx = (torch.roll(h, -1, 1) - torch.roll(h, 1, 1)) / (2 * step)
        sy = (torch.roll(h, -1, 0) - torch.roll(h, 1, 0)) / (2 * step)
        n = torch.stack([-sx, sy, one], -1)
        n = n / n.norm(dim=-1, keepdim=True)
        low = blur(h, 1.5 / step) - h                                             # deeper than what lies around it: less light
        occ = (1 - .55 * (low / (.25 + low.abs())).clamp(min=0)).clamp(0, 1)
        shrink = lambda a: torch.nn.functional.interpolate(a.permute(2, 0, 1)[None], (px, px), mode="area")[0].permute(1, 2, 0) if px < N else a     # noqa: E731
        tint = tint / tint.reshape(-1, 3).quantile(.995) if tint.numel() < 1.6e7 else tint / tint[::4, ::4].reshape(-1).quantile(.995)
        tint, n = shrink(tint.clamp(0, 1)), shrink(n)
        n = n / n.norm(dim=-1, keepdim=True)
        orm = shrink(torch.stack([occ, rough.clamp(.04, 1), metal], -1))
        to8 = lambda a: Image.fromarray((a.clamp(0, 1) * 255 + .5).byte().cpu().numpy(), "RGB")     # noqa: E731
        srgb = torch.where(tint <= .0031308, tint * 12.92, 1.055 * tint.clamp(min=1e-6) ** (1 / 2.4) - .055)
        for kind, a, q in (("color", srgb, 80 if px > 1024 else 86), ("normal", n / 2 + .5, 76 if px > 1024 else 84), ("orm", orm, 74 if px > 1024 else 80)):
            to8(a).save(os.path.join(OUT, f"{name}_{kind}.jpg"), quality=q, subsampling=0 if kind == "normal" else 2, optimize=True)
        table[name] = dict(tile_m=size, pixels=px, mean_color=[round(float(c), 4) for c in tint.mean((0, 1))], mean_rough=round(float(orm[..., 1].mean()), 4), what=note,
                           steepest=round(float(torch.hypot(sx, sy)[::4, ::4].reshape(-1).quantile(.99)), 3))
        print(name, table[name], round(sum(os.path.getsize(os.path.join(OUT, f"{name}_{k}.jpg")) for k in ("color", "normal", "orm")) / 2 ** 20, 2), "MB", flush=True)
    json.dump(table, open(path, "w"), indent=1)
    sheet = Image.new("RGB", (4 * 420, 4 * 420))                                  # lit from the top left, each repeated twice
    for k, name in enumerate(table):
        c, n, o = (np.asarray(Image.open(os.path.join(OUT, f"{name}_{q}.jpg")).resize((512, 512), Image.LANCZOS), float) / 255 for q in ("color", "normal", "orm"))
        lit = np.clip(((n * 2 - 1) @ (np.array([-.55, .5, .67]))), 0, 1)[..., None] * c ** 2.2 * .9 * o[..., :1]
        im = Image.fromarray((np.clip(np.tile(lit, (2, 2, 1)), 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).crop((300, 300, 710, 710))
        sheet.paste(im, (k % 4 * 420, k // 4 * 420))
    sheet.save(os.path.join(OUT, "preview.jpg"), quality=92)


if __name__ == "__main__":
    make(sys.argv[1:])
