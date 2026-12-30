"""How the worlds are lit in pictures and films, and a pattern for the game's own shader: air that thickens toward the rim and
reddens at sunset, clouds that shade the ground, city lights only at night. dress() once, then sun(direction) for every new sun."""
import bpy
import math
import os
import numpy as np
from mathutils import Vector

_suns = []
SHELL = 1.025


def air_profile(n=512):
    """Opacity of the air by |cosine| of the angle between the view and the air shell: 0 at the shell's edge, 1 at the middle of the disc."""
    c = np.linspace(0, 1, n)
    b = SHELL * np.sqrt(1 - c * c)
    mu = np.sqrt(np.clip(1 - b * b, 0, 1))
    disc, sky = 1 - np.exp(-.058 / (mu + .055)), (1 - math.exp(-.058 / .055)) * np.exp(-(b - 1) / .0055)
    return np.where(b < 1, disc, sky) * np.clip(c / .06, 0, 1)


GROUND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "shared", "ground")
# close-up layers: picture, size of one tile in km, height of its relief in km (exaggerated, as the whole globe's is)
FAR = .25                                        # strength of the globe's relief seen from far off: at full strength mountains stand up like wrinkles
LAYERS = {"hills": (190, 3.0), "mountains": (330, 11), "forest": (120, 1.6), "dunes": (150, 1.6), "snow": (170, 1.5), "sea": (70, .22), "craters": (420, 9),
          "ice": (380, 4), "lava": (240, 4), "streamers": (6000, 17), "clouds": (640, 2.6), "puffs": (1500, 3), "granules": (60000, 0), "city": (95, 0)}


def dress(folder=None, close=True, radius=1.0):
    """radius: how large the ball is in the scene. folder: where the bodies' _ground.jpg pictures are. close=False leaves out the close-up layers."""
    _Look.radius = radius
    prof = air_profile()
    px = np.ones((1, len(prof), 4), np.float32)
    px[0, :, :3] = prof[:, None]
    im = bpy.data.images.new("air_profile", len(prof), 1, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(px.ravel())
    for m in list(bpy.data.materials):
        if m.use_nodes and not m.get("dressed"):
            b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b:
                m["dressed"] = True
                _Look(m, b, im, folder, close)


class _Look:
    def __init__(self, m, b, air, folder, close):
        self.t, self.m, self.b, self.close = m.node_tree, m, b, close
        self.made = {}
        tex = next((n for n in self.t.nodes if n.type == "TEX_IMAGE"), None)
        base = m
        for tail in (" lights", " clouds", " air"):
            if m.name.endswith(tail):
                base = bpy.data.materials.get(m.name[:-len(tail)]) or m
        self.kind, self.km = base.get("kind"), float(base.get("radius_km", 6000))
        if not self.kind:                                   # not part of a world
            return
        if m.name.endswith(" lights"):
            self.lights(tex)
        elif m.name.endswith(" air"):
            self.air(tex, air)
        elif m.name.endswith(" clouds"):
            self.clouds()
        elif m.name.endswith(" rings"):
            pass
        elif self.kind:
            self.ground(folder)

    # ---- small helpers
    def node(self, kind, **k):
        n = self.t.nodes.new("ShaderNode" + kind)
        for a, v in k.items():
            setattr(n, a, v)
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def put(self, v, socket):
        if isinstance(v, (int, float, tuple, list)):
            socket.default_value = v
        else:
            self.link(v, socket)

    def math(self, op, x, y=None, clamp=False):
        n = self.node("Math", operation=op, use_clamp=clamp)
        self.put(x, n.inputs[0])
        if y is not None:
            self.put(y, n.inputs[1])
        return n.outputs[0]

    def add(self, *v):
        r = v[0]
        for x in v[1:]:
            r = self.math("ADD", r, x)
        return r

    def mul(self, *v):
        r = v[0]
        for x in v[1:]:
            r = self.math("MULTIPLY", r, x)
        return r

    def step(self, v, lo, hi, a=0.0, b=1.0):
        n = self.node("MapRange", interpolation_type="SMOOTHSTEP")
        self.put(v, n.inputs["Value"])
        for k, x in (("From Min", lo), ("From Max", hi), ("To Min", a), ("To Max", b)):
            n.inputs[k].default_value = x
        return n.outputs["Result"]

    def mix(self, f, a, b):
        n = self.node("Mix", data_type="RGBA")
        c = [i for i in n.inputs if i.type == "RGBA"]
        self.put(f, n.inputs["Factor"])
        for v, s in ((a, c[0]), (b, c[1])):
            self.put((*v, 1) if isinstance(v, (tuple, list)) else v, s)
        return next(o for o in n.outputs if o.type == "RGBA")

    def scale(self, color, f):
        n = self.node("VectorMath", operation="SCALE")
        self.link(color, n.inputs[0])
        self.put(f, n.inputs["Scale"])
        return n.outputs[0]

    def lit(self, lo, hi):
        """0..1 across the edge between day and night."""
        geo, dot, rng = self.node("NewGeometry"), self.node("VectorMath", operation="DOT_PRODUCT"), self.node("MapRange")
        _suns.append(dot.inputs[1])
        self.link(geo.outputs["Normal"], dot.inputs[0])
        self.link(dot.outputs["Value"], rng.inputs["Value"])
        rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = lo, hi
        return rng.outputs["Result"]

    def near(self):
        """1 up close, 0 from far away. A game's smaller copies of each picture (mipmaps) do this by themselves."""
        if "near" not in self.made:
            self.made["near"] = self.step(self.node("CameraData").outputs["View Distance"], .5 * _Look.radius, 2.2 * _Look.radius, 1.0, 0.0)
        return self.made["near"]

    def layer(self, name):
        """Height and brightness of one close-up picture, laid over the ball at two sizes so its repeats don't show."""
        if name not in self.made:
            km, high = LAYERS[name]
            if name in ("streamers", "puffs"):              # storms sized to the giant
                fit = min(1.2, self.km / 58000)
                km, high = km * fit, high * fit
            elif name != "granules":
                km *= min(1, max(.35, self.km / 3000))
            file = {"puffs": "clouds"}.get(name, name) + ".png"          # puffs: the cloud picture, larger, for giants
            im = bpy.data.images.get(file) or bpy.data.images.load(os.path.join(GROUND, file))
            im.colorspace_settings.name, im.alpha_mode = "Non-Color", "CHANNEL_PACKED"
            hs, tones = [], []
            for k, turn in ((1.0, 0.0), (.217, .6)):
                co, mp = self.node("TexCoord"), self.node("Mapping")
                self.link(co.outputs["Object"], mp.inputs["Vector"])
                mp.inputs["Scale"].default_value = (self.km / km * k,) * 3
                mp.inputs["Rotation"].default_value = (turn, turn * .7, turn * 1.3)
                mp.inputs["Location"].default_value = (.37, .11, .73)
                x = self.node("TexImage", image=im, projection="BOX", projection_blend=.25)
                self.link(mp.outputs[0], x.inputs["Vector"])
                sep = self.node("SeparateColor")
                self.link(x.outputs["Color"], sep.inputs[0])
                hs.append(sep.outputs["Blue"])
                tones.append(x.outputs["Alpha"])
            self.made[name] = (*hs, *tones, high / self.km)
        return self.made[name]

    def blend(self, weights):
        """Joins layers by weight: total relief (in radii) and brightness around 0."""
        height, tone = 0.0, 0.0
        for name, w in weights:
            h1, h2, t1, t2, high = self.layer(name)
            height = self.add(height, self.mul(w, high, self.add(h1, self.mul(h2, 2.2))))
            tone = self.add(tone, self.mul(w, self.add(self.mul(self.math("SUBTRACT", t1, .5), 1.25), self.mul(self.math("SUBTRACT", t2, .5), 1.0))))
        return height, tone

    def bump(self, height):
        n = self.node("Bump")
        n.inputs["Distance"].default_value = 1
        old = self.b.inputs["Normal"].links
        if old:
            self.link(old[0].from_socket, n.inputs["Normal"])
        self.link(height, n.inputs["Height"])
        grazing = self.step(self.math("SUBTRACT", 1.0, self.node("LayerWeight").outputs["Facing"]), .03, .30)     # relief can't turn away from the eye at the horizon
        self.link(self.mul(self.near(), grazing), n.inputs["Strength"])
        if old and old[0].from_node.type == "NORMAL_MAP":
            self.link(self.mul(self.lerp(self.near(), FAR, 1.0), self.add(.15, self.mul(grazing, .85))), old[0].from_node.inputs["Strength"])
        self.link(n.outputs[0], self.b.inputs["Normal"])

    # ---- the parts of a world
    def ground(self, folder):
        b, m = self.b, self.m
        star = self.kind == "star"
        slot = b.inputs["Emission Color" if star else "Base Color"]
        col = slot.links[0].from_socket
        path = os.path.join(folder, m["ground"]) if folder and m.get("ground") else None
        if self.close and path and os.path.exists(path):
            x, sep = self.node("TexImage", image=bpy.data.images.load(path, check_existing=True), interpolation="Cubic"), self.node("SeparateColor")
            x.image.colorspace_settings.name = "Non-Color"
            self.link(x.outputs["Color"], sep.inputs[0])
            shore, green, bright = (sep.outputs[c] for c in ("Red", "Green", "Blue"))
            s = self.math("MULTIPLY_ADD", shore, 2.0)
            s.node.inputs[2].default_value = -1.0
            up = self.step(s, .30, .62)
            if self.kind in ("living", "ocean"):
                rag = self.layer("hills")
                s2 = self.add(s, self.mul(self.near(), self.add(self.mul(self.math("SUBTRACT", rag[0], .45), .12), self.mul(self.math("SUBTRACT", rag[1], .45), .26))))
                land, soft = self.step(s2, -.012, .012), self.step(s, -.10, .10)
                sea = self.math("SUBTRACT", 1.0, land)
                snow = self.whiteness(col)
                bare = self.math("SUBTRACT", 1.0, snow)
                low = self.math("SUBTRACT", 1.0, up)
                rest = self.math("MAXIMUM", self.math("SUBTRACT", self.math("SUBTRACT", 1.0, green), bright), 0.0)
                height, tone = self.blend([("mountains", self.mul(land, up)), ("snow", self.mul(snow, self.math("SUBTRACT", 1.0, self.mul(land, up)))), ("forest", self.mul(land, low, bare, green)),
                                           ("dunes", self.mul(land, low, bare, bright)), ("hills", self.mul(land, low, bare, rest)), ("sea", self.mul(sea, bare))])
                height = self.mul(height, self.step(self.math("ABSOLUTE", s2), .0, .14))          # no cliff along the shore
                edge = self.mul(self.near(), self.step(self.math("ABSOLUTE", s), .06, .30, 1.0, 0.0), bare)
                wet = self.mix(self.mul(edge, soft), col, tuple(m["shallow"]))
                dry = self.mix(self.mul(edge, self.math("SUBTRACT", 1.0, soft)), col, tuple(m["shore"]))
                col = self.mix(land, wet, dry)
                r = b.inputs["Roughness"].links
                if r:
                    close = self.mix(self.mul(self.near(), bare), r[0].from_socket, self.mix(land, (.38,) * 3, (.88,) * 3))
                    self.link(close, b.inputs["Roughness"])
            elif self.kind == "desert":
                low = self.math("SUBTRACT", 1.0, up)
                height, tone = self.blend([("mountains", up), ("dunes", self.mul(low, bright)), ("hills", self.mul(low, self.math("SUBTRACT", 1.0, bright)))])
            elif self.kind == "ice":
                height, tone = self.blend([("ice", 1.0), ("craters", .25)])
            elif self.kind == "lava":
                height, tone = self.blend([("lava", 1.0), ("mountains", self.mul(up, .8))])
                glow = b.inputs["Emission Color"].links                     # up close the glow gathers in the cracks
                if glow:
                    g = glow[0].from_socket
                    h1, h2 = self.layer("lava")[:2]
                    crack = self.add(self.step(h1, .22, .02), self.mul(self.step(h2, .22, .02), .8), .003)
                    crack = self.lerp(self.near(), 1.0, self.mul(crack, 1.9))
                    self.link(self.scale(g, crack), b.inputs["Emission Color"])
                    col = self.mix(self.mul(self.near(), self.step(shore, .56, .48)), col, (.045, .036, .034))
            else:
                height, tone = self.blend([("craters", 1.0)])
            col = self.scale(col, self.math("MAXIMUM", self.add(1.0, self.mul(self.near(), tone, 2.0)), .05))
            self.bump(height)
        elif self.close and self.kind in ("gas", "icegiant", "star"):
            height, tone = self.blend([("granules", 1.0)] if star else [("streamers", 1.0), ("puffs", .55 if self.kind == "gas" else .3)])
            col = self.scale(col, self.math("MAXIMUM", self.add(1.0, self.mul(self.near(), tone, 2.6 if star else 1.7 if self.kind == "gas" else 1.35)), .05))
            if not star:
                if self.kind == "gas":                    # deeper, darker lanes are ruddier
                    deep = self.node("VectorMath", operation="MULTIPLY")
                    self.link(col, deep.inputs[0])
                    deep.inputs[1].default_value = (.86, .62, .44)
                    col = self.mix(self.mul(self.near(), self.step(tone, .02, -.32), .75), col, deep.outputs[0])
                old = b.inputs["Normal"].links
                relief = old[0].from_node if old and old[0].from_node.type == "NORMAL_MAP" else None
                self.bump(height)
                if relief:                                # the globe's broad relief shows its squares up close
                    self.link(self.lerp(self.near(), 1.0, .12), relief.inputs["Strength"])
        cover = bpy.data.materials.get(m.name + " clouds")
        if cover:
            col = self.shade(col, cover)
        self.link(col, slot)

    def lerp(self, f, a, b):
        return self.add(self.mul(self.math("SUBTRACT", 1.0, f), a), self.mul(f, b))

    def whiteness(self, col):
        sep = self.node("SeparateColor")
        self.link(col, sep.inputs[0])
        return self.step(self.math("MINIMUM", self.math("MINIMUM", sep.outputs[0], sep.outputs[1]), sep.outputs[2]), .36, .58)

    def shade(self, col, cover):
        """The clouds' shadow: their picture, looked up a little toward the sun."""
        cloud = next(n for n in cover.node_tree.nodes if n.type == "TEX_IMAGE" and n.outputs["Alpha"].links).image
        co, tr = self.node("TexCoord"), self.node("VectorTransform", vector_type="NORMAL", convert_from="WORLD", convert_to="OBJECT")
        off, add, nor, sep = self.node("VectorMath", operation="SCALE"), self.node("VectorMath"), self.node("VectorMath", operation="NORMALIZE"), self.node("SeparateXYZ")
        _suns.append(tr.inputs[0])
        off.inputs["Scale"].default_value = .006
        for a, b in ((tr.outputs[0], off.inputs[0]), (co.outputs["Object"], add.inputs[0]), (off.outputs[0], add.inputs[1]), (add.outputs[0], nor.inputs[0]), (nor.outputs[0], sep.inputs[0])):
            self.link(a, b)
        uv, look = self.node("CombineXYZ"), self.node("TexImage", image=cloud, interpolation="Cubic")
        self.link(self.add(self.math("DIVIDE", self.math("ARCTAN2", sep.outputs[1], sep.outputs[0]), math.tau), .5), uv.inputs[0])
        self.link(self.add(self.math("DIVIDE", self.math("ARCSINE", sep.outputs[2]), math.pi), .5), uv.inputs[1])
        self.link(self.wander(uv.outputs[0]), look.inputs["Vector"])
        a = self.fray(look.outputs["Alpha"]) if self.close else look.outputs["Alpha"]
        return self.scale(col, self.math("SUBTRACT", 1.0, self.mul(a, .62)))

    def wander(self, uv):
        """Where to look in the globe's cloud picture: up close the lookup strays by up to 100 km, so thin streaks meander and tear."""
        if not self.close:
            return uv
        co, off, add = self.node("TexCoord"), self.node("CombineXYZ"), self.node("VectorMath")
        du, dv = 0.0, 0.0
        for size, stray in ((620, 230), (170, 60)):                  # km: smooth waves only, or the clouds shatter into crumbs
            n = self.node("TexNoise")
            n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = self.km / size, 0
            self.link(co.outputs["Object"], n.inputs["Vector"])
            sep = self.node("SeparateColor")
            self.link(n.outputs["Color"], sep.inputs[0])
            du = self.add(du, self.mul(self.math("SUBTRACT", sep.outputs[0], .5), stray / (math.tau * self.km)))
            dv = self.add(dv, self.mul(self.math("SUBTRACT", sep.outputs[1], .5), stray / (math.pi * self.km)))
        self.link(self.mul(self.near(), du), off.inputs[0])
        self.link(self.mul(self.near(), dv), off.inputs[1])
        self.link(uv, add.inputs[0])
        self.link(off.outputs[0], add.inputs[1])
        return add.outputs[0]

    def fray(self, a):
        """Breaks the soft cloud edge of the globe picture into billows and wisps up close."""
        h1, h2 = self.layer("clouds")[:2]
        co, gap = self.node("TexCoord"), self.node("TexNoise")                      # tears long streaks into separate clouds
        gap.inputs["Scale"].default_value, gap.inputs["Detail"].default_value = self.km / 260, 2
        self.link(co.outputs["Object"], gap.inputs["Vector"])
        a = self.mul(a, self.lerp(self.near(), 1.0, self.step(gap.outputs["Fac"], .38, .56, .28, 1.08)))
        ragged = self.add(self.mul(self.math("SUBTRACT", h1, .5), .75), self.mul(self.math("SUBTRACT", h2, .5), .75))
        x = self.add(a, self.mul(self.near(), ragged, self.step(a, .0, .12)))
        return self.lerp(self.near(), a, self.mul(self.step(x, .12, .72), .97))

    def clouds(self):
        b = self.b
        a = b.inputs["Alpha"].links[0].from_socket
        a.node.interpolation = "Cubic"
        if self.close:
            v = a.node.inputs["Vector"]
            self.link(self.wander(v.links[0].from_socket if v.links else self.node("TexCoord").outputs["UV"]), v)
            a2 = self.fray(a)
            height, tone = self.blend([("clouds", 1.0)])
            self.link(self.scale(b.inputs["Base Color"].links[0].from_socket, self.add(1.0, self.mul(self.near(), tone, .7))), b.inputs["Base Color"])
            old = b.inputs["Normal"].links
            relief = old[0].from_node if old and old[0].from_node.type == "NORMAL_MAP" else None
            self.bump(self.mul(height, self.step(a, .1, .8)))
            if relief:                                   # up close the globe's broad relief would turn whole cloud banks away from the sun
                self.link(self.lerp(self.near(), FAR, .22), relief.inputs["Strength"])
        else:
            a2 = a
        front = self.math("SUBTRACT", 1.0, self.node("NewGeometry").outputs["Backfacing"])     # beyond the horizon the shell shows its unlit inside
        self.link(self.mul(a2, front), b.inputs["Alpha"])
        b.inputs["Specular IOR Level"].default_value = .1
        if b.inputs["Base Color"].links:                 # light that soaks through, so no side of a cloud goes black by day
            self.link(b.inputs["Base Color"].links[0].from_socket, b.inputs["Emission Color"])
            self.link(self.mul(self.lit(-.08, .5), .22), b.inputs["Emission Strength"])

    def lights(self, tex):
        a = tex.outputs["Alpha"]
        if self.close:
            h1, h2 = self.layer("city")[:2]
            a = self.lerp(self.near(), a, self.mul(self.math("POWER", a, .7), self.add(self.mul(h1, 2.0), self.mul(h2, .8), .06)))
        self.link(self.math("MULTIPLY", a, self.lit(.06, -.10), True), self.b.inputs["Alpha"])

    def air(self, tex, profile):
        b = self.b
        lw, look, uv = self.node("LayerWeight"), self.node("TexImage", image=profile, extension="EXTEND"), self.node("CombineXYZ")
        uv.inputs[1].default_value = .5
        self.link(self.math("SUBTRACT", 1.0, lw.outputs["Facing"]), uv.inputs[0])
        self.link(uv.outputs[0], look.inputs["Vector"])
        thick = look.outputs["Color"]
        self.link(self.mul(thick, self.lit(-.11, .24)), b.inputs["Alpha"])
        color = self.mix(self.mul(thick, .55), tex.outputs["Color"], (.75, .88, 1))
        dusk = self.mul(self.math("SUBTRACT", 1.0, self.lit(-.10, .26)), .55)
        self.link(self.mix(dusk, color, (1.0, .36, .12)), b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = .95
        for l in list(b.inputs["Base Color"].links):
            self.t.links.remove(l)
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        b.inputs["Specular IOR Level"].default_value = 0


def sun(d):
    for s in _suns:
        s.default_value = Vector(d)
