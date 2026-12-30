"""Shared capital city generator: one JSON spec in, one city seen from orbit out.

    python capital_city.py my_city.json                          map only, no Blender: writes map_day.png and map_night.png
    python run_blender.py capital_city.py my_city.json draft     rough model and half-size pictures (named *_draft.png)
    python run_blender.py capital_city.py my_city.json           full build and four pictures
    ... my_city.json orbit night                                 only the named pictures: orbit telescope night landmark
    ... my_city.json noviews                                     model only

Start with the map until the plan is right, then draft, then full. Give run_blender.py full paths to both files.
Put the spec in <culture>/capital/. Beside it appear capital.glb and capital_data.json; pictures 50 to 53 go to
<culture>/renders/. The tool reloads capital.glb, checks it ("RELOAD OK") and takes every picture from the reloaded file.
Fix every line that says PROBLEM.

THE MODEL. Metres, true size, sea level at 0, +Y north in Blender (-Z in glTF). Nodes LOD0, LOD1 and LOD2 lie on top of
each other: show one at a time. The tile's rim fades to clear. Night lights are the materials' emissive channel: the game
multiplies it by 0 by day and 1 at night. Everything needed to use the file is written in capital_data.json.

SPEC. Only "name" is required. Distances in km unless the name says _m, angles in degrees counterclockwise from east,
positions are [east, north] from the city center, colors are linear RGB 0 to 1. Smallest useful spec:
    {"name": "Port Example", "seed": 3, "setting": "coast", "layout": "crescent"}

Place
  system_data     path to the home system's system_data.json, for world and position (default ../home-system/system_data.json)
  lat, lon        only if there is no system_data
  setting         coast desert ice twilight canyon lakes volcanic
  layout          radial      avenues from one center          grid      straight blocks, hard city edge
                  rings       bent, organic rings              crescent  wraps around a bay
                  linear      along the river, canyon or crack terraces  steps up a central hill, or canyon walls
                  islands     islands joined by bridges        domes     clusters under glass, joined by roads
                  buried      sparse surface buildings on natural ground (use "vents" and "mounds")
  tile_km 28, radius_km 5     keep radius under about a quarter of the tile
  seed, layout_angle_deg, aspect (grid height / width), spokes (number of radial avenues), wobble and twist (rings),
  crescent_deg (how far around the bay), linear_width_km (depth of the city each side), edge "soft" or "hard"
  clusters        islands, domes, buried: a number, or [{"name", "at", "radius_km"}]; the first is the center
  centers         [{"name", "at", "radius_km", "height" 0-1, "layout"}]; the first is the main one, others are second downtowns
  districts       [{"name", "at", "kind"}], kind: center civic harbor industry homes garden. Blocks join the nearest one;
                  industry gets low halls, garden gets lower buildings and more park
  towns 7, town_layout "round" or "grid", farmsteads 420

Ground: "terrain": {...}
  sea_deg         direction of open sea (coast, twilight; also lakes, for the main lake)
  bay_km, bay_at, coast_km (distance to the shoreline), coast_rough_m, sea true (adds a sea to desert or volcanic)
  river           [[x, y], ...] to draw it yourself; otherwise river_m (width, 0 for none), river_turn_deg, river_offset_km,
                  run_deg (direction of a canyon, ice crack or linear river)
  relief_m (hill height), calm 0-1 (how much hills remain inside the city), peaks 0-1 (pale summits), growth 0-1 (wild plants),
  shelf_m (how fast water darkens), wet 0-1 (lakes), wind_deg and salt (desert), crack_km (ice), dark_deg (twilight, frosty side),
  volcano_at, lava_flows, floor_m, wall_m, depth_m, steps (canyon; depth_m and steps also shape terraces)
  "farm": {"share" 0-1, "style" "fields" or "pivots" (round irrigated fields)}

Buildings
  height_m [14, 320]          lowest and tallest ordinary buildings
  profile         peak (tallest downtown) flat ring edge (tallest by the water) steps (planned zones) clusters. ring_at 0-1
  height_variety  0 for uniform, .35 normal
  density 0-1 (share of blocks built), cover 0-1 (buried), paved_share 0-1 (0 keeps the natural ground),
                  dome_alpha .16 (glass of the domes)
  buildings       {"high", "mid", "low", "industry"}: each mixes families by weight, such as {"towers": 3, "domes": 1}:
                  towers slabs domes spires courtyards stepped mounds prisms halls houses vents blades facets
  blocks          {"length_m" 175, "depth_m" 130, "rows_per_avenue" 5, "per_avenue" 5 (grid), "setback_m" (from the river)}
  roads           {"style" avenues canals sunken tubes none, "exits" 6 or "exits_deg" [...], "avenue_m", "street_m", "highway_m",
                  "water_cost" 7 (higher avoids bridges), "longest_crossing_m" 1500}
  parks           {"share" 0-0.5, "river" true, "places": [{"name", "at", "size_km" [w, h], "angle_deg"}]}
  harbor          false, or {"piers" 8, "sailing" 8, "arc_deg" [from, to] measured from sea_deg} (coast and lakes)
  spaceport       {"name", "at", "style" star field grid platforms pits, "radius_km" 1.1, "pads" 14, "busy" 0-1, "angle_deg"}
                  "at" is found for you if missing; give it if the choice looks wrong
  ships           arrow slab disc blade prism pod facet
  triangle_budget 385000: the tallest and most central blocks are modelled first, the rest stay painted on the ground

Color and light
  palette         any of: walls [3 colors] glass roofs [3] accent street paved park pad ship glow window, and for the ground
                  deep shallow shore low mid high rock peak wild fields [3]
  lights          {"color", "second", "pattern" streets blocks avenues sparse soft vents, "strength" 1, "lit_windows" .34,
                  "cracks" 0-1 (glow of ice cracks), "exposure" (pictures only)}

Landmarks
  landmarks       [{"name", "at", "radius_m", "height_m", "shape", "angle_deg", "island" true (raises it from the water with a
                  causeway), "note"}], shape: spire dome arch ring pyramid monolith custom
  Landmark file   <spec name>_landmarks.py beside the spec (or "landmark_file"). For shape "custom" write a function named after the
                  landmark, "The Open Hand" -> def the_open_hand(api, lm). Build in metres around (0, 0) with the ground at z = 0:
                    g = api.Geo(seed)       g.box, g.lathe, g.dome, g.loft, g.beam, g.face  (see class Geo)
                    api.add("name", g)      also takes a bmesh; its material index picks from api.cells (set your own list)
                    api.material(name, color, metal, rough, glow, strength, alpha)   for add(..., material=...)
                  Colors for Geo: the names in api.swatches. An optional extras(api) adds more, with x and y from the city center and
                  api.ground(x, y) for height. Keep all landmarks together under about 25,000 triangles.
                  Example: common-resolve/capital/commonhold_landmarks.py

Pictures: "views": {"telescope": {"target" [x, y], "width_km", "azimuth" (where the camera stands), "elevation", "lens", "height_m",
"sun" [azimuth, elevation], "night" true, "lod" 0-2}}, the same for orbit, night and landmark. "sun_color" matches your star.
"""
import heapq
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
import time

import numpy as np

try:
    import bpy
except ImportError:
    bpy = None

START = time.time()
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
SPEC_PATH = os.path.abspath(args[0])
OPTS = set(args[1:])
VIEWS = ("orbit", "telescope", "night", "landmark")
bad = OPTS - {"draft", "views", "noviews", *VIEWS}
if bad:
    sys.exit(f"unknown option {bad}; use draft, views, noviews or any of {VIEWS}")
DRAFT = "draft" in OPTS
HERE = os.path.dirname(SPEC_PATH)
spec = json.load(open(SPEC_PATH, encoding="utf-8"))
SEED = int(spec.get("seed", 1))
F32 = np.float32
say = lambda *a: print(f"[{time.time() - START:5.1f}s]", *a, flush=True)
slug = lambda name: re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def opt(path, default):
    d = spec
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- palettes
GROUND = {   # deep and shallow water, shore, lowland, midland, highland, bare rock, peak, wild growth, three field colors
    "coast": dict(deep=(.010, .040, .075), shallow=(.035, .150, .170), shore=(.42, .36, .25), low=(.085, .130, .045), mid=(.120, .145, .060), high=(.150, .140, .080),
                  rock=(.20, .18, .15), peak=(.62, .64, .66), wild=(.022, .055, .020), fields=((.17, .19, .06), (.27, .23, .10), (.075, .14, .04))),
    "desert": dict(deep=(.03, .10, .10), shallow=(.16, .30, .27), shore=(.72, .67, .58), low=(.44, .29, .16), mid=(.50, .33, .18), high=(.36, .22, .13),
                   rock=(.24, .14, .09), peak=(.58, .48, .38), wild=(.17, .16, .08), fields=((.10, .17, .05), (.16, .19, .07), (.25, .20, .10))),
    "ice": dict(deep=(.008, .045, .070), shallow=(.05, .22, .28), shore=(.62, .72, .78), low=(.66, .73, .78), mid=(.72, .78, .82), high=(.60, .68, .75),
                rock=(.34, .42, .50), peak=(.86, .89, .91), wild=(.50, .60, .68), fields=((.55, .64, .70), (.60, .68, .73), (.5, .6, .67))),
    "twilight": dict(deep=(.010, .018, .040), shallow=(.05, .07, .11), shore=(.20, .16, .15), low=(.070, .045, .055), mid=(.095, .060, .062), high=(.13, .10, .10),
                     rock=(.14, .12, .13), peak=(.50, .50, .56), wild=(.035, .015, .032), fields=((.10, .035, .05), (.06, .03, .07), (.13, .07, .06))),
    "canyon": dict(deep=(.02, .10, .11), shallow=(.07, .22, .20), shore=(.45, .33, .21), low=(.38, .23, .13), mid=(.42, .22, .12), high=(.48, .29, .16),
                   rock=(.33, .15, .085), peak=(.56, .40, .27), wild=(.09, .11, .045), fields=((.10, .16, .05), (.17, .19, .07), (.28, .22, .10))),
    "lakes": dict(deep=(.014, .045, .055), shallow=(.05, .13, .125), shore=(.22, .21, .15), low=(.075, .115, .060), mid=(.10, .125, .075), high=(.13, .13, .095),
                  rock=(.19, .19, .18), peak=(.55, .57, .58), wild=(.020, .045, .026), fields=((.13, .16, .08), (.19, .19, .11), (.08, .13, .07))),
    "volcanic": dict(deep=(.012, .035, .050), shallow=(.05, .12, .12), shore=(.075, .065, .060), low=(.075, .085, .040), mid=(.085, .072, .055), high=(.060, .052, .048),
                     rock=(.045, .040, .038), peak=(.20, .17, .155), wild=(.030, .048, .018), fields=((.12, .13, .04), (.17, .13, .06), (.07, .10, .035))),
}
CITY = dict(walls=((.68, .67, .64), (.50, .51, .53), (.60, .52, .42)), glass=(.17, .23, .28), roofs=((.46, .45, .42), (.30, .31, .33), (.36, .20, .13)), accent=(.45, .27, .11),
            street=(.085, .088, .095), paved=(.27, .265, .25), park=(.060, .120, .035), pad=(.24, .245, .25), ship=(.66, .67, .70), glow=(.25, .50, 1.0), window=(1.0, .72, .42))
SETTING = spec.get("setting", "coast")
if SETTING not in GROUND:
    sys.exit(f"setting must be one of {list(GROUND)}")
LAYOUT = spec.get("layout", "radial")
if LAYOUT not in ("radial", "grid", "rings", "crescent", "linear", "terraces", "islands", "domes", "buried"):
    sys.exit("layout must be radial, grid, rings, crescent, linear, terraces, islands, domes or buried")
raw = {**GROUND[SETTING], **CITY, **spec.get("palette", {})}
unknown = set(raw) - set(GROUND[SETTING]) - set(CITY)
if unknown:
    sys.exit(f"unknown palette entries {unknown}")
PAL = {k: np.array(v, F32) for k, v in raw.items()}

# ---------------------------------------------------------------- sizes and centers
TILE = 1000.0 * spec.get("tile_km", 28)
HALF, CORE = TILE / 2, TILE / 2 * .65
RADIUS = 1000.0 * spec.get("radius_km", 5)
rng = np.random.default_rng(SEED)
km = lambda p: np.array(p, float) * 1000
unit = lambda deg: np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])
centers = [dict(name=c.get("name", "Center" if i == 0 else f"Quarter {i}"), at=km(c.get("at", (0, 0))), r=1000.0 * c.get("radius_km", spec.get("radius_km", 5) * (1 if i == 0 else .35)),
                height=c.get("height", 1 if i == 0 else .6), layout=c.get("layout")) for i, c in enumerate(spec.get("centers", [{}]))]
SEA = unit(opt("terrain.sea_deg", 200))                       # points out to sea
BAY_R = 1000.0 * opt("terrain.bay_km", 2.6 if LAYOUT == "crescent" else 1.5)
BAY = km(opt("terrain.bay_at", None)) if opt("terrain.bay_at", None) else SEA * (BAY_R + 450 + (RADIUS * .27 if LAYOUT in ("domes", "buried") else 0))
COAST_AT = 1000.0 * opt("terrain.coast_km", -7 if LAYOUT == "islands" else (BAY @ SEA + BAY_R * .45) / 1000)
RELIEF = opt("terrain.relief_m", {"coast": 260, "desert": 130, "ice": 60, "twilight": 420, "canyon": 160, "lakes": 130, "volcanic": 420}[SETTING])
RIVER_W = opt("terrain.river_m", {"coast": 190, "desert": 0, "ice": 320, "twilight": 120, "canyon": 130, "lakes": 90, "volcanic": 60}[SETTING])


class Frame:
    """A square north-up raster centred on the city. Row 0 is the south edge, which is how Blender stores images."""

    def __init__(self, half, n):
        self.half, self.n, self.px = half, n, 2 * half / n
        self.a = ((np.arange(n) + .5) * self.px - half).astype(F32)
        self.x, self.y = self.a[None, :], self.a[:, None]

    def take(self, src, g):
        """Bilinear resampling of a raster that belongs to frame src onto this frame."""
        q = np.clip((self.a + src.half) / src.px - .5, 0, src.n - 1.001)
        i = q.astype(np.int32)
        f = (q - i).astype(F32)
        m = g[:, i] * (1 - f) + g[:, i + 1] * f
        return m[i] * (1 - f[:, None]) + m[i + 1] * f[:, None]

    def at(self, g, x, y):
        qx, qy = (np.clip((np.asarray(v, float) + self.half) / self.px - .5, 0, self.n - 1.001) for v in (x, y))
        i, j = qx.astype(int), qy.astype(int)
        u, v = qx - i, qy - j
        return (g[j, i] * (1 - u) + g[j, i + 1] * u) * (1 - v) + (g[j + 1, i] * (1 - u) + g[j + 1, i + 1] * u) * v

    def window(self, x0, x1, y0, y1):
        i0, i1 = max(0, int((x0 + self.half) / self.px)), min(self.n, int((x1 + self.half) / self.px) + 2)
        j0, j1 = max(0, int((y0 + self.half) / self.px)), min(self.n, int((y1 + self.half) / self.px) + 2)
        if i0 >= i1 or j0 >= j1:
            return None
        return (slice(j0, j1), slice(i0, i1)), self.a[None, i0:i1], self.a[j0:j1, None]

    def lines(self, items, reach=0.0):
        """Distance to the edge of the nearest line and distance travelled along it. items: (points, width)."""
        d, t = np.full((self.n, self.n), 1e5, F32), np.zeros((self.n, self.n), F32)
        for pts, width in items:
            run, r = 0.0, width / 2 + max(reach, 3 * self.px)
            for p, q in zip(pts[:-1], pts[1:]):
                e = q - p
                length = math.hypot(*e)
                w = self.window(min(p[0], q[0]) - r, max(p[0], q[0]) + r, min(p[1], q[1]) - r, max(p[1], q[1]) + r) if length > 1e-6 else None
                if w:
                    s, x, y = w
                    k = np.clip(((x - p[0]) * e[0] + (y - p[1]) * e[1]) / length ** 2, 0, 1)
                    dist = np.hypot(x - p[0] - k * e[0], y - p[1] - k * e[1]) - width / 2
                    near = dist < d[s]
                    d[s] = np.where(near, dist, d[s])
                    t[s] = np.where(near, run + k * length, t[s])
                run += length
        return d, t


# ---------------------------------------------------------------- noise
def perlin(x, y, seed):
    r = np.random.default_rng(seed + SEED * 7919)
    perm, ang = r.permutation(1024).astype(np.int32), r.uniform(0, 2 * np.pi, 1024)
    gx, gy = np.cos(ang).astype(F32), np.sin(ang).astype(F32)
    x, y = np.asarray(x, F32), np.asarray(y, F32)
    ix, iy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    fx, fy = x - ix, y - iy
    u, v = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            k = perm[(perm[(ix + dx) & 1023] + iy + dy) & 1023]
            out = out + (gx[k] * (fx - dx) + gy[k] * (fy - dy)) * (u if dx else 1 - u) * (v if dy else 1 - v)
    return out


def fbm(x, y, size, seed, octaves=5, gain=.5):
    """About -1..1; size is the width in metres of the largest features."""
    c, s, total, amp = .8, .6, 0, 1.0
    x, y = x / size, y / size
    for o in range(octaves):
        total = total + amp * perlin(x + 31.7 * o, y - 12.9 * o, seed + 101 * o)
        x, y, amp = (x * c - y * s) * 2.03, (x * s + y * c) * 2.03, amp * gain
    return total * 1.5


def grain(F, size, seed):
    """Fast value noise for fine texture, 0..1."""
    r = np.random.default_rng(seed + SEED * 31)
    g = r.random((512, 512)).astype(F32)
    q = F.a / size
    i = np.floor(q).astype(np.int32)
    f = (q - i).astype(F32)
    f = f * f * (3 - 2 * f)
    m = g[:, i & 511] * (1 - f) + g[:, (i + 1) & 511] * f
    return m[i & 511] * (1 - f[:, None]) + m[(i + 1) & 511] * f[:, None]


def cells(x, y, size, seed, edges=False):
    """Nearest jittered point: returns its id, plus the distance to the boundary with the next one when edges is set."""
    r = np.random.default_rng(seed + SEED * 17)
    jx, jy = r.uniform(.12, .88, (64, 64)).astype(F32), r.uniform(.12, .88, (64, 64)).astype(F32)
    x, y = np.broadcast_arrays(np.asarray(x, F32) / size, np.asarray(y, F32) / size)
    ix, iy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    b1, b2, who = np.full(x.shape, 9, F32), np.full(x.shape, 9, F32), np.zeros(x.shape, np.int32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            a, b = (ix + dx) & 63, (iy + dy) & 63
            d = np.hypot(ix + dx + jx[b, a] - x, iy + dy + jy[b, a] - y)
            near = d < b1
            if edges:
                b2 = np.where(near, b1, np.minimum(b2, d))
            who = np.where(near, a * 64 + b, who)
            b1 = np.where(near, d, b1)
    return (who, (b2 - b1) * size / 2) if edges else who


# ---------------------------------------------------------------- lines
def resample(p, step):
    p = np.asarray(p, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    t = np.linspace(0, s[-1], max(2, int(s[-1] / step) + 1))
    return np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], 1)


def soften(p, step, rounds):
    p = resample(p, step)
    for _ in range(rounds):
        p[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
    return p


def main_river():
    """The river, canyon or ice crack the city lives by. Given in km in terrain.river, or made up."""
    given = opt("terrain.river", None)
    if given:
        return soften(km(given), 220, 12)
    if RIVER_W <= 0 and SETTING != "canyon":
        return None
    t = np.linspace(-62000, 62000, 420)
    r = np.random.default_rng(SEED + 40)
    wave = sum(a * np.sin(t / w + r.uniform(0, 6.3)) for a, w in ((1000, 4100), (420, 1500), (1700, 11000)))
    if SETTING in ("canyon", "ice") or LAYOUT == "linear":
        d = unit(opt("terrain.run_deg", 25))
        wave = wave - np.interp(0, t, wave) + 1000 * opt("terrain.river_offset_km", 0)
        return resample(t[:, None] * d + wave[:, None] * np.array([-d[1], d[0]]), 220)
    end = SEA * (COAST_AT + 900) if LAYOUT == "islands" else BAY if SETTING in ("coast", "twilight", "lakes") else SEA * 62000      # comes down from inland and ends in the bay
    d = -unit(opt("terrain.sea_deg", 200) + opt("terrain.river_turn_deg", 28))
    s = np.linspace(0, 62000, 280)
    wave = np.interp(s, t + 62000, wave) * smooth(800, 9000, s)
    return resample(end + s[:, None] * d + wave[:, None] * np.array([-d[1], d[0]]), 220)


RIVER = main_river()


# clusters: islands, domes and buried quarters are separate patches linked by roads
def clusters():
    given = opt("clusters", None)
    if isinstance(given, list):
        return [dict(at=km(c["at"]), r=1000.0 * c["radius_km"], name=c.get("name")) for c in given]
    n = int(given or {"islands": 9, "domes": 8, "buried": 9}[LAYOUT])
    r = np.random.default_rng(SEED + 50)
    got = [dict(at=centers[0]["at"], r=RADIUS * .27, name=None)]
    for _ in range(4000):
        if len(got) >= n:
            break
        size, dist = RADIUS * r.uniform(.11, .22), RADIUS * r.uniform(.3, 1.15)
        p = centers[0]["at"] + unit(r.uniform(0, 360)) * dist
        if LAYOUT == "buried" and RIVER is not None and np.min(np.hypot(*(RIVER - p).T)) > RADIUS * .42:
            continue
        if LAYOUT != "islands" and (SETTING in ("coast", "twilight") or opt("terrain.sea", False)) and (p @ SEA + size > COAST_AT - 500 or np.hypot(*(p - BAY)) < BAY_R + size):
            continue
        if all(np.hypot(*(p - g["at"])) > (size + g["r"]) * 1.22 + 120 for g in got):
            got.append(dict(at=p, r=size, name=None))
    return got


CLUSTERS = clusters() if LAYOUT in ("islands", "domes", "buried") else []
landmarks = [dict(name=m["name"], at=km(m["at"]), r=float(m.get("radius_m", 220)), h=float(m.get("height_m", 400)), shape=m.get("shape", "spire"), angle=float(m.get("angle_deg", 0)),
                  island=m.get("island", False), note=m.get("note", "")) for m in spec.get("landmarks", [])]
VOLCANO = km(opt("terrain.volcano_at", (-7.5, 6.5)))
flats = []                                                    # (x, y, radius) kept level for the spaceport, landmarks and towns


def terrain(F):
    """Height in metres, S = rough distance inland from the nearest water (negative in it), and masks for special ground."""
    x, y, extra = F.x, F.y, {}
    away = np.min([np.hypot(x - c["at"][0], y - c["at"][1]) / c["r"] for c in centers], axis=0)
    calm = opt("terrain.calm", .16) + (1 - opt("terrain.calm", .16)) * smooth(.75, 2.1, away)
    low = Frame(F.half, max(64, F.n // 4))
    big = fbm(x, y, 9500, 1, 7)
    hills = np.clip(.42 + .62 * big, 0, 1.4) ** 1.7
    if SETTING in ("twilight", "volcanic"):
        hills = .45 * hills + .75 * (1 - np.abs(fbm(x, y, 7000, 3, 6))) ** 3
    S = np.full((F.n, F.n), 9000, F32)
    H = 8 + RELIEF * calm * hills
    stream = None
    if RIVER is not None:                                     # coarse far away, exact beside the water
        near = F.lines([(RIVER, 0)], 500)[0]
        stream = np.where(near < 480, near, F.take(low, low.lines([(RIVER, 0)], 7000)[0]))
    if SETTING in ("coast", "twilight") or (SETTING in ("desert", "volcanic") and opt("terrain.sea", False)):
        along = x * SEA[0] + y * SEA[1]
        rough = fbm(x, y, 5200, 9, 6)
        S = COAST_AT - along + rough * opt("terrain.coast_rough_m", 1500)
        S = np.maximum(S, fbm(x, y, 4200, 12, 5) * 1500 - 850 - 1500 * smooth(2500, 0, along - COAST_AT) - 4000 * smooth(BAY_R * 1.9, BAY_R * 1.2, np.hypot(x - BAY[0], y - BAY[1])))
        if BAY_R > 0 and LAYOUT != "islands":
            S = np.minimum(S, np.hypot(x - BAY[0], y - BAY[1]) - BAY_R + 260 * fbm(x, y, 1700, 14, 4))
            mouth = BAY + SEA * BAY_R                         # open water from the bay out to sea
            across = np.abs((x - mouth[0]) * -SEA[1] + (y - mouth[1]) * SEA[0])
            S = np.minimum(S, np.where(along > BAY @ SEA, across - BAY_R * .55 + 200 * rough, 9000))
    elif SETTING == "lakes":
        S = 2300 * (fbm(x, y, 6800, 9, 6) + .40 - .22 * opt("terrain.wet", .5) * 2)
        S = np.minimum(S, np.hypot(x - BAY[0], y - BAY[1]) - BAY_R + 900 * fbm(x, y, 3200, 14, 5))
    if SETTING == "desert":
        d = unit(opt("terrain.wind_deg", 30))
        u, v = x * d[0] + y * d[1], (-x * d[1] + y * d[0]) / 3.2
        bend = 500 * fbm(x, y, 3500, 21, 3)
        dunes = (1 - np.abs(perlin((u + bend) / 620, v / 620, 22) * 1.6)) ** 2 * smooth(-.1, .5, fbm(x, y, 8000, 23, 3)) * calm
        mesa = smooth(.28, .40, fbm(x, y, 6000, 24, 6)) * calm
        H = H + 42 * dunes + RELIEF * 1.1 * mesa
        extra["mesa"] = mesa
    if SETTING == "ice":
        wx, wy = x + 1300 * fbm(x, y, 5000, 25, 4), y + 1300 * fbm(x, y, 5000, 26, 4)
        _, edge = cells(wx, wy, opt("terrain.crack_km", 5.2) * 1000, 27, True)
        extra["crack"] = np.exp(-(edge / 55) ** 2)
        H = H + 26 * np.exp(-((edge - 170) / 90) ** 2) - 14 * extra["crack"] + 7 * fbm(x, y, 700, 28, 3)
    if SETTING == "volcanic":
        r = np.hypot(x - VOLCANO[0], y - VOLCANO[1]) * (1 + .12 * fbm(x, y, 3000, 29, 4))
        H = H + 1500 * np.exp(-r / 2700) * (1 + .1 * fbm(x, y, 900, 30, 4))
        H = np.where(r < 620, np.minimum(H, 1050 + .25 * r), H)
        flows = []
        q = np.random.default_rng(SEED + 31)
        for k in range(int(opt("terrain.lava_flows", 4))):
            a, p, line = q.uniform(0, 360), VOLCANO, []
            if np.dot(unit(a), -VOLCANO / np.hypot(*VOLCANO)) > .72:
                a += 90                                       # nobody builds below a lava flow
            for step in range(26):
                line.append(p)
                a += q.uniform(-24, 24)
                p = p + unit(a) * q.uniform(180, 330)
            flows.append((soften(line, 90, 4), q.uniform(50, 110)))
        extra["lava"] = smooth(25, -25, F.lines(flows, 60)[0]) + smooth(330, 210, r) if flows else smooth(330, 210, r)
    if SETTING == "canyon":
        floor, wall, deep, n = (opt("terrain." + k, v) for k, v in (("floor_m", 1100), ("wall_m", 1900), ("depth_m", 620), ("steps", 5)))
        d = stream * (1 - .42 * smooth(floor, floor * 2.5, stream) * np.clip(fbm(x, y, 3000, 33, 5) + .25, 0, 1))
        t = np.clip((d - floor) / wall, 0, 1) * n
        H = 14 + deep * (np.floor(t) + smooth(.70, .96, t - np.floor(t))) / n + (H - 8) * smooth(n * .9, n, t)
        extra["wall"] = smooth(0, .1, t) * smooth(n, n - .1, t)
    if LAYOUT == "terraces" and SETTING != "canyon":
        c, n = centers[0], int(opt("terrain.steps", 7))
        t = np.clip(1 - np.hypot(x - c["at"][0], y - c["at"][1]) / (c["r"] * 1.02), 0, 1) * n
        H = np.maximum(H * smooth(0, 1, 1 - t / n), 6) + opt("terrain.depth_m", 420) * (np.floor(t) + smooth(.0, .22, t - np.floor(t))) / n * (t > 0)
    coast_up = smooth(0, 2600, S)
    H = np.where(S < 8000, 3 + np.minimum(np.maximum(S, 0) * .02, 9) + H * coast_up, H)
    for c in CLUSTERS if LAYOUT == "islands" else []:
        d = np.hypot(x - c["at"][0], y - c["at"][1])
        s = c["r"] * (1.08 + .42 * fbm(x - c["at"][0], y + c["at"][1] * 3, c["r"] * 2.1, 35, 4)) - d
        H = np.where(s > S, 3 + np.clip(s, 0, 500) * .03 + RELIEF * .12 * np.clip(s / c["r"], 0, 1), H)
        S = np.maximum(S, s)
    if stream is not None and RIVER_W > 0:
        inland = S
        s = stream - RIVER_W / 2 * (1 + .35 * fbm(x, y, 1500, 36, 3))
        H = np.minimum(H, 2 + np.maximum(s, 0) * (.05 if SETTING != "ice" else .3)) if SETTING != "canyon" else np.minimum(H, 6 + np.maximum(s, 0) * .06 + 600 * (s > floor * .8))
        S = np.minimum(S, s)
        extra["river"] = np.where(inland > -40, s, 9000)
    for m in landmarks:
        if m["island"]:
            s = m["r"] * 1.35 - np.hypot(x - m["at"][0], y - m["at"][1])
            H = np.where(s > S, 4 + np.minimum(np.maximum(s, 0) * .1, 6), H)
            S = np.maximum(S, s)
    for fx, fy, fr, fz in flats:
        d = np.hypot(x - fx, y - fy)
        k = smooth(fr * 1.7, fr, d)
        H = mix(H, fz, k)
        S = np.maximum(S, np.where(d < fr * 1.15, fr * 1.15 - d, -1e9))
    H = np.where(S < 0, np.minimum(H, 2 if SETTING != "canyon" else 8), H)
    return H.astype(F32), S.astype(F32), {k: np.broadcast_to(v, S.shape).astype(F32) for k, v in extra.items()}


M = Frame(HALF, 400)                                          # a coarse look first, to site the port and towns
H, S, extra = terrain(M)
gy, gx = np.gradient(H, M.px)
slope = np.hypot(gx, gy)
land_at = lambda p: float(M.at(S, p[0], p[1]))

# ---------------------------------------------------------------- spaceport and towns: where they fit
port = dict(style=opt("spaceport.style", "star"), r=1000.0 * opt("spaceport.radius_km", 1.1), pads=int(opt("spaceport.pads", 14)), angle=float(opt("spaceport.angle_deg", rng.uniform(0, 90))),
            busy=opt("spaceport.busy", .7), name=opt("spaceport.name", "Spaceport"))
if port["style"] not in ("star", "field", "grid", "platforms", "pits"):
    sys.exit("spaceport.style must be star, field, grid, platforms or pits")
if opt("spaceport.at", None):
    port["at"] = km(spec["spaceport"]["at"])
else:
    best = None
    for _ in range(3000):
        p = unit(rng.uniform(0, 360)) * rng.uniform(.9, 1.35) * (RADIUS + port["r"])
        if max(abs(p)) > CORE - port["r"] * 1.2:
            continue
        clear = min([np.hypot(*(p - c["at"])) - c["r"] - port["r"] for c in CLUSTERS] or [9e9])
        s = land_at(p)
        score = min(s, port["r"] * 1.3) * (-1 if port["style"] == "platforms" and SETTING != "ice" else 1) - 9000 * float(M.at(slope, *p)) + min(clear, 300) * 5 - .1 * np.hypot(*p)
        if best is None or score > best[0]:
            best = (score, p)
    port["at"] = best[1]
if port["style"] != "platforms":
    flats.append((*port["at"], port["r"], max(6, float(M.at(H, *port["at"])))))
towns, want = [], int(spec.get("towns", 7))
for _ in range(1500):
    if len(towns) >= want:
        break
    p = rng.uniform(-.70, .70, 2) * HALF                      # clear of the fading rim
    away = min(np.hypot(*(p - c["at"])) / c["r"] for c in centers)
    if away > 1.35 and land_at(p) > 450 and M.at(slope, *p) < .12 and np.hypot(*(p - port["at"])) > port["r"] * 2 and all(np.hypot(*(p - t["at"])) > 2600 for t in towns):
        towns.append(dict(at=p, r=rng.uniform(300, 720), name=f"Town {len(towns) + 1}"))
for m in landmarks:
    if not m["island"]:
        flats.append((*m["at"], m["r"], max(5, float(M.at(H, *m["at"])))))
M = Frame(HALF, 700 if DRAFT else 1400)
H, S, extra = terrain(M)
gy, gx = np.gradient(H, M.px)
slope = np.hypot(gx, gy)
say("terrain ready")

# ---------------------------------------------------------------- street fabric
BLOCK = float(opt("blocks.length_m", 175))
DEPTH = float(opt("blocks.depth_m", 130))
STREET = float(opt("roads.street_m", 20))
AVENUE = float(opt("roads.avenue_m", 38))
found, avenues = [], []                                       # candidate blocks (x, y, angle, width, depth, patch) and avenue lines


def weave(at, us, vs, patch, every=5, block=None):
    """Lays blocks and avenues over a curved grid. at(u, v) gives the ground position; avenues follow us and every n-th row."""
    block = block or BLOCK
    wide = (AVENUE - STREET) / 2
    for k in range(len(vs) - 1):
        lo = STREET / 2 + (wide if k % every == 0 else 0)
        hi = STREET / 2 + (wide if (k + 1) % every == 0 else 0)
        vm = (vs[k] + vs[k + 1]) / 2
        for i in range(len(us) - 1):
            u = np.linspace(us[i], us[i + 1], 13)
            p = at(u, np.full(13, vm))
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
            m = max(1, round(s[-1] / block))
            if s[-1] < 55:
                continue
            for j in range(m):
                a, b = s[-1] * j / m + (AVENUE if j == 0 else STREET) / 2, s[-1] * (j + 1) / m - (AVENUE if j == m - 1 else STREET) / 2
                if b - a < 30:
                    continue
                ua, uc, ub = np.interp([a, (a + b) / 2, b], s, u)
                q = at(np.array([ua, ub, uc, uc]), np.array([vm, vm, vs[k], vs[k + 1]]))
                e, f = q[1] - q[0], q[3] - q[2]
                deep = math.hypot(*f)
                c = q[2] + f * ((deep + lo - hi) / 2 / deep)
                found.append((c[0], c[1], math.atan2(e[1], e[0]), math.hypot(*e), deep - lo - hi, patch))
    fine = np.linspace(vs[0], vs[-1], 60)
    for u in us:
        avenues.append((patch, at(np.full(60, u), fine)))
    for k in range(0, len(vs), every):
        n = 24 * len(us)
        avenues.append((patch, at(np.linspace(us[0], us[-1], n), np.full(n, vs[k]))))


def disc(at, r, patch, spokes, inner=90., arc=None, wobble=0., twist=0., every=5, step=None, block=None):
    q = np.random.default_rng(SEED + 60 + patch)
    ph = q.uniform(0, 6.3, 3)
    shape = lambda t: 1 + wobble * (np.sin(2 * t + ph[0]) * .6 + np.sin(3 * t + ph[1]) * .5 + np.sin(5 * t + ph[2]) * .3)

    def place(t, v):
        rr = v * mix(1, shape(t), np.clip(v / r, 0, 1))
        return np.stack([at[0] + rr * np.cos(t + twist * v / r), at[1] + rr * np.sin(t + twist * v / r)], 1)

    vs, v = [inner], inner
    while v < r:
        v += (step or DEPTH + STREET) * (q.uniform(.88, 1.14) if wobble else 1)
        vs.append(v)
    a0, a1 = arc or (0, 2 * math.pi)
    turn = math.radians(opt("layout_angle_deg", 0)) if not arc else 0
    weave(place, np.linspace(a0, a1, spokes + 1) + turn, vs, patch, every, block)


def grid(at, w, h, angle, patch, every=5, across=5):
    a = unit(angle)
    b = np.array([-a[1], a[0]])
    us, vs = np.arange(-w, w + 1, BLOCK * across), np.arange(-h, h + 1, DEPTH + STREET)
    weave(lambda u, v: at + u[:, None] * a + v[:, None] * b, us - us.mean(), vs - vs.mean(), patch, every)


def strip(line, first, rows, reach, patch):
    """Rows of blocks on both sides of a line, no further than reach from the city center."""
    p = soften(line, 200, 30)
    keep = np.hypot(*(p - centers[0]["at"]).T) < reach
    k0, k1 = np.argmax(keep), len(keep) - np.argmax(keep[::-1])
    p = p[k0:k1]
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    t = np.gradient(p, axis=0)
    t /= np.hypot(*t.T)[:, None]
    normal = np.stack([-t[:, 1], t[:, 0]], 1)
    us = np.linspace(0, s[-1], max(2, round(s[-1] / (BLOCK * 5))) + 1)
    for side in (1, -1):
        def place(u, v, side=side):
            f = lambda g: np.stack([np.interp(u, s, g[:, 0]), np.interp(u, s, g[:, 1])], 1)
            return f(p) + f(normal) * (v * side)[:, None]
        weave(place, us, first + np.arange(rows + 1) * (DEPTH + STREET), patch, opt("blocks.rows_per_avenue", 4))


SPOKES = int(spec.get("spokes", 14))
EVERY = int(opt("blocks.rows_per_avenue", 5))
patches = [dict(name=c["name"], at=c["at"], r=c["r"], town=False) for c in centers]
order = sorted(range(1, len(centers)), key=lambda i: -centers[i]["r"])


def lay(kind, c, i):
    r = c["r"]
    if kind == "radial":
        disc(c["at"], r * 1.45, i, SPOKES if i == 0 else 8, every=EVERY)
    elif kind == "rings":
        disc(c["at"], r * 1.45, i, SPOKES if i == 0 else 7, wobble=opt("wobble", .16), twist=opt("twist", .5), every=EVERY)
    elif kind == "grid":
        grid(c["at"], r * 1.4, r * 1.4 * opt("aspect", 1), opt("layout_angle_deg", 0), i, EVERY, int(opt("blocks.per_avenue", 5)))
    elif kind == "crescent":
        mid = math.atan2(-SEA[1], -SEA[0])
        span = math.radians(opt("crescent_deg", 230)) / 2
        disc(BAY, BAY_R + r * 1.45, i, SPOKES, inner=BAY_R + 70, arc=(mid - span, mid + span), every=EVERY)
    elif kind == "linear" or (kind == "terraces" and SETTING == "canyon"):
        if RIVER is None:
            sys.exit("layout linear needs terrain.river_m above 0")
        first = RIVER_W / 2 + opt("blocks.setback_m", 90)
        strip(RIVER, first, int(opt("linear_width_km", r * .55 / 1000) * 1000 / (DEPTH + STREET)), r * 1.9, i)
    elif kind == "terraces":
        n = int(opt("terrain.steps", 7))
        disc(c["at"], r * 1.35, i, SPOKES, step=r * 1.02 / n / max(1, round(r * 1.02 / n / (DEPTH + STREET))), inner=r * 1.02 / n * .5, every=EVERY)


if CLUSTERS:
    patches = [dict(name=c["name"] or f"{ {'islands': 'Island', 'domes': 'Dome', 'buried': 'Warren'}[LAYOUT]} {i + 1}", at=c["at"], r=c["r"], town=False) for i, c in enumerate(CLUSTERS)]
    for i, c in enumerate(CLUSTERS):
        disc(c["at"], c["r"] * (1.12 if LAYOUT == "islands" else .90), i, max(5, int(c["r"] / 150)), wobble=.12 if LAYOUT != "domes" else 0, twist=.25 if LAYOUT != "domes" else 0, every=4)
else:
    lay(LAYOUT, centers[0], 0)
    for i in order:
        lay(centers[i]["layout"] or ("radial" if LAYOUT in ("crescent", "linear", "terraces") else LAYOUT), centers[i], i)
for t in towns:
    patches.append(dict(name=t["name"], at=t["at"], r=t["r"], town=True))
    if spec.get("town_layout", "grid" if LAYOUT == "grid" else "round") == "grid":
        grid(t["at"], t["r"] * 1.2, t["r"] * .9, opt("layout_angle_deg", 0), len(patches) - 1, 4, 3)
    else:
        disc(t["at"], t["r"] * 1.4, len(patches) - 1, 5, inner=60, wobble=.2, twist=.4, every=9, block=130)

# how built-up any place is
HARD = spec.get("edge", "hard" if LAYOUT == "grid" else "soft") == "hard"


def spread(x, y):
    """0 at the heart of the city, 1 at its usual edge."""
    if CLUSTERS:
        return np.min([np.hypot(x - c["at"][0], y - c["at"][1]) / c["r"] * .92 for c in CLUSTERS], axis=0)
    out = []
    for i, c in enumerate(centers):
        dx, dy = x - c["at"][0], y - c["at"][1]
        if i == 0 and (LAYOUT == "linear" or (LAYOUT == "terraces" and SETTING == "canyon")):
            near = np.min(np.hypot(np.asarray(x)[..., None] - RIVER[:, 0], np.asarray(y)[..., None] - RIVER[:, 1]), axis=-1)
            out.append(np.hypot(np.hypot(dx, dy) / (c["r"] * 1.6), near / (opt("linear_width_km", c["r"] * .55 / 1000) * 1000)))
        elif HARD:
            a = math.radians(opt("layout_angle_deg", 0))
            out.append(np.maximum(np.abs(dx * math.cos(a) + dy * math.sin(a)) / c["r"], np.abs(dy * math.cos(a) - dx * math.sin(a)) / c["r"] / opt("aspect", 1)))
        else:
            out.append(np.hypot(dx, dy) / c["r"])
    return np.min(out, axis=0)


def density(x, y):
    r = spread(x, y)
    if HARD:
        return np.where(r < 1.0, 1 - .55 * r, 0)
    return np.exp(-(1.18 * r * (1 + .22 * fbm(np.asarray(x, F32), np.asarray(y, F32), 3200, 41, 3))) ** 2.2)


B = np.array([f[:5] for f in found], float)
patch = np.array([f[5] for f in found], int)
in_town = np.array([p["town"] for p in patches])[patch]
dens = density(B[:, 0], B[:, 1]).astype(float)
for i, p in enumerate(patches):
    if p["town"]:
        q = patch == i
        dens[q] = .55 * np.exp(-(np.hypot(B[q, 0] - p["at"][0], B[q, 1] - p["at"][1]) / p["r"]) ** 2)

# ---------------------------------------------------------------- main roads
links = []                                                    # roads between clusters: nearest neighbours first, plus a few loops
if CLUSTERS:
    joined, rest = [0], list(range(1, len(CLUSTERS)))
    dist = lambda a, b: np.hypot(*(CLUSTERS[a]["at"] - CLUSTERS[b]["at"]))
    while rest:
        a, b = min(((a, b) for a in joined for b in rest), key=lambda q: dist(*q))
        links.append((a, b))
        joined.append(b)
        rest.remove(b)
    for a in range(len(CLUSTERS)):
        for b in sorted(range(len(CLUSTERS)), key=lambda b: dist(a, b))[1:3]:
            if (a, b) not in links and (b, a) not in links and dist(a, b) < RADIUS * .75:
                links.append((a, b))


def highways():
    """Finds natural routes from the city's avenues to the tile edge, the spaceport and the towns: gentle slopes, short bridges."""
    n = 170
    G = Frame(HALF, n)
    s, z = G.take(M, S), G.take(M, H)
    a, b = np.gradient(z, G.px)
    cost = 1 + 22 * np.clip(np.hypot(a, b), 0, .6) + opt("roads.water_cost", 7) * (s < 0) + 1.2 * (np.abs(s) < 120) + .5 * G.take(M, (.5 + .5 * fbm(M.x, M.y, 2500, 44, 3)).astype(F32))
    cost[np.hypot(G.x - port["at"][0], G.y - port["at"][1]) < port["r"] * .95] += 30
    for m in landmarks:
        cost[np.hypot(G.x - m["at"][0], G.y - m["at"][1]) < m["r"]] += 30
    cost = cost.tolist()
    gate = {}
    pts = np.concatenate([resample(v, 100) for _, v in avenues]) if avenues else np.zeros((1, 2))
    pts = pts[(M.at(S, *pts.T) > 20) & (density(*pts.T) > .33)]
    if CLUSTERS or not len(pts):
        pts = np.array([c["at"] for c in CLUSTERS] or [centers[0]["at"]])
    best, came = np.full((n, n), 1e18).tolist(), {}
    heap = []
    for p in pts:
        c = tuple(np.clip(((p[::-1] + HALF) / G.px).astype(int), 0, n - 1).tolist())
        if c not in gate:
            gate[c] = p
            best[c[0]][c[1]] = 0
            heap.append((0.0, c))
    heapq.heapify(heap)
    steps = [(i, j, math.hypot(i, j)) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j] + [(i, j, math.hypot(i, j)) for i in (-2, -1, 1, 2) for j in (-2, -1, 1, 2) if abs(i) != abs(j)]
    while heap:
        d, c = heapq.heappop(heap)
        if d > best[c[0]][c[1]]:
            continue
        for i, j, w in steps:
            e = (c[0] + i, c[1] + j)
            if 0 <= e[0] < n and 0 <= e[1] < n:
                v = d + w * (cost[c[0]][c[1]] + cost[e[0]][e[1]]) / 2
                if v < best[e[0]][e[1]]:
                    best[e[0]][e[1]], came[e] = v, c
                    heapq.heappush(heap, (v, e))
    goals = [t["at"] for t in towns] + [port["at"] + (centers[0]["at"] - port["at"]) / np.hypot(*(centers[0]["at"] - port["at"])) * port["r"]]
    exits = opt("roads.exits_deg", None)
    if exits is None:
        exits = (np.arange(int(opt("roads.exits", 6))) * 360 / max(1, int(opt("roads.exits", 6))) + rng.uniform(0, 60)).tolist()
    for a in exits:
        d = unit(a)
        p = d / max(abs(d)) * HALF * .985
        if land_at(p) > 0:
            goals.append(p)
    lines = []
    for g in goals:
        c = tuple(np.clip(((np.array(g)[::-1] + HALF) / G.px).astype(int), 0, n - 1).tolist())
        path = [np.array(g)]
        while c in came:
            c = came[c]
            path.append(np.array([G.a[c[1]], G.a[c[0]]], float))
        path[-1] = gate.get(c, path[-1])
        if len(path) > 1:
            path = soften(path, 110, 9)
            if CLUSTERS or (M.at(S, *path.T) < 0).sum() * 110 < opt("roads.longest_crossing_m", 1500):
                lines.append(path)
    return lines


ROAD_STYLE = opt("roads.style", "avenues")
HIGHWAY = float(opt("roads.highway_m", 46))
roads = [] if ROAD_STYLE == "none" else highways()
for a, b in links:
    p, q = CLUSTERS[a]["at"], CLUSTERS[b]["at"]
    d = (q - p) / np.hypot(*(q - p))
    bend = np.array([-d[1], d[0]]) * np.hypot(*(q - p)) * rng.uniform(-.07, .07)
    t = np.linspace(0, 1, 30)[:, None]
    roads.append(resample(p + (q - p) * t + bend * 4 * t * (1 - t), 60))
for m in landmarks:                                           # an island landmark gets its own causeway to the nearest shore on the city side
    if m["island"]:
        d = centers[0]["at"] - m["at"]
        if np.hypot(*d) < 1:
            continue
        d = d / np.hypot(*d)
        t = np.arange(0, 9000, 20.)
        on = M.at(S, m["at"][0] + d[0] * t, m["at"][1] + d[1] * t)
        far = np.argmax((t > m["r"] * 1.5) & (on > 135))
        roads.append(resample([m["at"] + d * m["r"], m["at"] + d * t[far]], 60))


def split(line, longest):
    """Cuts a line at the water: returns the parts on land and the crossings worth a bridge."""
    p = resample(line, 18)
    wet = M.at(S, *p.T) < 6
    dry, spans, i = [], [], 0
    while i < len(p):
        j = i
        while j + 1 < len(p) and wet[j + 1] == wet[i]:
            j += 1
        if not wet[i] and j > i:
            dry.append(p[i:j + 1])
        elif wet[i] and i > 0 and j < len(p) - 1:
            length = np.hypot(*np.diff(p[i - 1:j + 2], axis=0).T).sum()
            if length < longest:
                spans.append(p[max(0, i - 3):j + 4])
        i = j + 1
    return dry, spans


bridges, paved, taken = [], [], []


def add_bridge(span, width):
    mid = span[len(span) // 2]
    if all(np.hypot(*(mid - b)) > 260 for b in taken):
        taken.append(mid)
        bridges.append((span, width))
        return True
    return False


for line in roads:
    dry, spans = split(line, 9000 if CLUSTERS or any(m["island"] for m in landmarks) else 2600)
    paved += [(p, HIGHWAY, 0) for p in dry]
    for s in spans:
        add_bridge(s, HIGHWAY)
say(f"{len(found)} candidate blocks, {len(roads)} roads")

# ---------------------------------------------------------------- which blocks get built, and as what
O = Frame(HALF, int(TILE / 12))
used = O.lines([(p, w + 14) for p, w, c in paved if c == 0] + [(p, w + 20) for p, w in bridges], 0)[0] < 0
used |= O.take(M, S) < 14
used |= np.hypot(O.x - port["at"][0], O.y - port["at"][1]) < port["r"] * 1.06
for m in landmarks:
    used |= np.hypot(O.x - m["at"][0], O.y - m["at"][1]) < m["r"] * 1.08
if SETTING == "volcanic":
    used |= O.take(M, extra["lava"]) > .1
greens = []
for g in opt("parks.places", []):
    greens.append(dict(name=g["name"], at=km(g["at"]), size=km(g["size_km"]), angle=math.radians(g.get("angle_deg", 0))))


def in_green(x, y, grow=0.):
    out = np.zeros(np.broadcast(x, y).shape, bool)
    for g in greens:
        dx, dy, c, s = x - g["at"][0], y - g["at"][1], math.cos(g["angle"]), math.sin(g["angle"])
        out |= (((dx * c + dy * s) / (g["size"][0] / 2 + grow)) ** 4 + ((dy * c - dx * s) / (g["size"][1] / 2 + grow)) ** 4) < 1
    return out


used |= in_green(O.x, O.y, 10)
patchy = .5 + .5 * fbm(B[:, 0].astype(F32), B[:, 1].astype(F32), 1500, 45, 3)
along = O.at(np.minimum(O.lines([(p, w) for p, w, c in paved], 700)[0], 2000), B[:, 0], B[:, 1])
reach = dens + .16 * np.exp(-np.maximum(along, 0) / 230) * (dens > .015)        # the city stretches out along its roads
wanted = (reach + rng.uniform(-.05, .05, len(B)) > .10 + .42 * np.clip(patchy, 0, 1) ** 1.5) | in_town if not HARD else dens > .02
if not CLUSTERS:                                              # each quarter keeps its own street pattern
    for i, c in enumerate(centers[1:], 1):
        d = np.hypot(B[:, 0] - c["at"][0], B[:, 1] - c["at"][1]) / c["r"]
        wanted &= np.where(patch == i, d < .72, (d > .60) | (patch > i))
if LAYOUT == "buried":
    wanted &= rng.random(len(B)) < opt("cover", .55)
wanted &= rng.random(len(B)) < opt("density", 1.0) + dens * (1 - opt("density", 1.0))
wanted &= M.at(slope, B[:, 0], B[:, 1]) < (.30 if SETTING != "canyon" else .16)
wanted &= np.max(np.abs(B[:, :2]), axis=1) < HALF * .84
keep = []
lattice = np.stack(np.meshgrid(np.linspace(-.5, .5, 7), np.linspace(-.5, .5, 7)), -1).reshape(-1, 2)
for i in np.where(wanted)[0]:
    x, y, a, w, d = B[i]
    if d < 25:
        continue
    c, s = math.cos(a), math.sin(a)
    for size in (1, .72):                                     # squeeze beside a diagonal road before giving up
        e = lattice * (w * size, d * size)
        ii = ((x + e[:, 0] * c - e[:, 1] * s + HALF) / O.px).astype(int).clip(0, O.n - 1)
        jj = ((y + e[:, 0] * s + e[:, 1] * c + HALF) / O.px).astype(int).clip(0, O.n - 1)
        if used[jj, ii].sum() <= 1:
            used[jj, ii] = True
            B[i, 3:5] = w * size, d * size
            keep.append(i)
            break
keep = np.array(keep, int)
B, patch, dens, in_town, patchy = B[keep], patch[keep], dens[keep], in_town[keep], patchy[keep]
N = len(B)
for owner, line in avenues:                                   # avenues survive only along blocks of their own quarter
    q = patch == owner
    if not q.any():
        continue
    line = resample(line, 40)
    gap = np.min(np.hypot(line[:, 0, None] - B[q, 0], line[:, 1, None] - B[q, 1]) - np.minimum(B[q, 3], B[q, 4]) / 2, axis=1)
    ok = gap < STREET * .6 + AVENUE * .6 + 18
    wet = M.at(S, *line.T) < 6
    for run in np.split(np.arange(len(line)), np.where(np.diff(ok.astype(int)) != 0)[0] + 1):
        if not ok[run[0]] and 0 < run[0] and run[-1] < len(line) - 1 and len(run) < 26 and wet[run].any():
            ok[run] = True                                    # carry on across the river
    for run in np.split(np.arange(len(line)), np.where(np.diff(ok.astype(int)) != 0)[0] + 1):
        if ok[run[0]] and len(run) > 6:
            dry, spans = split(line[run], 900 if RIVER is None else max(700, RIVER_W * 3))
            paved += [(p, AVENUE, 1) for p in dry if len(p) > 5]
            for w in spans:
                add_bridge(w, AVENUE)
if N < 60:
    sys.exit(f"PROBLEM only {N} blocks fit; the city sits on water, steep ground or too small a radius")

# districts
kinds = {"center", "harbor", "industry", "homes", "garden", "civic"}
districts = [dict(name=d["name"], at=km(d["at"]), kind=d.get("kind", "homes")) for d in spec.get("districts", [])]
if any(d["kind"] not in kinds for d in districts):
    sys.exit(f"district kind must be one of {kinds}")
if not districts:
    if CLUSTERS:
        districts = [dict(name=p["name"], at=p["at"], kind="center" if i == 0 else "homes") for i, p in enumerate(patches) if not p["town"]]
    else:
        districts = [dict(name="Center", at=centers[0]["at"], kind="center")] + [dict(name=c["name"], at=c["at"], kind="civic") for c in centers[1:]]
        for i, n in enumerate(("East", "North", "West", "South")):
            districts.append(dict(name=n + " Side", at=centers[0]["at"] + unit(i * 90 + 20) * RADIUS * .75, kind=("homes", "garden", "homes", "industry")[i]))
        districts = [d for d in districts if land_at(d["at"]) > 0]
near = np.stack([np.hypot(B[:, 0] - d["at"][0], B[:, 1] - d["at"][1]) for d in districts], 1)
home = np.argmin(near, 1)
town_group = len(districts)
home[in_town] = town_group
kind = np.array([d["kind"] for d in districts] + ["homes"])[home]

# parks take whole blocks, in clumps, so streets still run around them
green_noise = fbm(B[:, 0].astype(F32), B[:, 1].astype(F32), 900, 46, 2) + .25 * rng.random(N) + .35 * (kind == "garden") - .4 * (kind == "industry")
if "river" in extra:
    green_noise = green_noise + .5 * (M.at(extra["river"], B[:, 0], B[:, 1]) < 170)
share = opt("parks.share", .12)
is_park = green_noise > np.quantile(green_noise, 1 - min(share, .8)) if share > 0 else np.zeros(N, bool)

LOW, HIGH = (float(v) for v in spec.get("height_m", (14, 320)))
profile = spec.get("profile", "peak")
r = spread(B[:, 0], B[:, 1])
if profile == "peak":
    p = np.max([c["height"] * np.exp(-(np.hypot(B[:, 0] - c["at"][0], B[:, 1] - c["at"][1]) / (c["r"] * .42)) ** 2) for c in centers], axis=0)
elif profile == "flat":
    p = np.full(N, .42)
elif profile == "ring":
    p = np.exp(-((r - opt("ring_at", .45)) / .14) ** 2)
elif profile == "edge":                                       # tallest beside the water or the canyon
    p = np.exp(-np.maximum(M.at(S, B[:, 0], B[:, 1]) - 100, 0) / 420) * np.exp(-r ** 2)
elif profile == "steps":
    p = np.ceil(np.clip(1 - r, 0, 1) * 4) / 4
elif profile == "clusters":
    p = np.clip(1 - r, 0, 1) ** 1.2
else:
    sys.exit("profile must be peak, flat, ring, edge, steps or clusters")
wild = opt("height_variety", .35)
p = np.clip(p * (1 + wild * rng.normal(0, 1, N) + .5 * wild * fbm(B[:, 0].astype(F32), B[:, 1].astype(F32), 1100, 48, 2)), 0, 1.05)
if wild > 0:
    p = np.where((rng.random(N) < .03 * wild) & (dens > .4), np.maximum(p, .62), p)
p = np.where(in_town | (kind == "industry"), np.minimum(p, .12), np.where(kind == "garden", p * .6, p))
lofty = p
tall = LOW + (HIGH - LOW) * p ** (2.1 if profile == "peak" else 1.5)
tier = np.where(tall > .40 * HIGH, 2, np.where(tall > .13 * HIGH, 1, 0))

FAMILIES = ("towers", "slabs", "domes", "spires", "courtyards", "stepped", "mounds", "prisms", "halls", "houses", "vents", "blades", "facets")
mixes = {"high": {"towers": 1}, "mid": {"towers": 1, "courtyards": 1}, "low": {"courtyards": 1, "houses": 2}, "industry": {"halls": 1}, **spec.get("buildings", {})}
for k, v in mixes.items():
    if k not in ("high", "mid", "low", "industry") or set(v) - set(FAMILIES):
        sys.exit(f"buildings.{k}: use high, mid, low, industry, each mixing {FAMILIES}")
family = np.empty(N, object)
clump = np.clip(.5 + .7 * fbm(B[:, 0].astype(F32), B[:, 1].astype(F32), 1300, 47, 2) + .25 * rng.uniform(-1, 1, N), 0, .999)     # neighbours resemble each other
for name, q in (("high", tier == 2), ("mid", tier == 1), ("low", tier == 0), ("industry", kind == "industry")):
    names, weight = list(mixes[name]), np.cumsum(list(mixes[name].values())) / sum(mixes[name].values())
    family[q] = np.array(names, object)[np.searchsorted(weight, clump[q], side="right").clip(0, len(names) - 1)]
tier[kind == "industry"] = 0
seed_of = rng.integers(0, 1 << 30, N)

# the ground mesh: fine squares under the city, wider ones toward the edge
fine = 62 if DRAFT else 152
rim = 1 - (1 - np.linspace(0, 1, 13 if DRAFT else 25)[1:]) ** 1 if DRAFT else np.linspace(0, 1, 25)[1:] ** 1.25
LINES = np.concatenate([-(CORE + (HALF - CORE) * rim[::-1]), np.linspace(-CORE, CORE, fine + 1), CORE + (HALF - CORE) * rim])
gu, gv = np.meshgrid(LINES, LINES)
GZ = M.at(H, gu, gv).astype(F32)


def ground(x, y):
    """Height of the ground mesh as drawn, so nothing floats."""
    x, y = np.clip(np.asarray(x, float), -HALF, HALF - .01), np.clip(np.asarray(y, float), -HALF, HALF - .01)
    i, j = np.searchsorted(LINES, x, side="right") - 1, np.searchsorted(LINES, y, side="right") - 1
    u, v = (x - LINES[i]) / (LINES[i + 1] - LINES[i]), (y - LINES[j]) / (LINES[j + 1] - LINES[j])
    return (GZ[j, i] * (1 - u) + GZ[j, i + 1] * u) * (1 - v) + (GZ[j + 1, i] * (1 - u) + GZ[j + 1, i + 1] * u) * v


# ---------------------------------------------------------------- the spaceport and harbor, as plain lists
pads, aprons, sheds = [], [], []                              # pads (x, y, radius), painted slabs (x, y, w, d, angle), buildings (x, y, w, d, height, angle)
pa, pr, pc = math.radians(port["angle"]), port["r"], port["at"]
local = lambda u, v: pc + np.array([u * math.cos(pa) - v * math.sin(pa), u * math.sin(pa) + v * math.cos(pa)])
n = port["pads"]
if port["style"] == "star":
    outer = max(5, round(n * .62))
    for i in range(n):
        ring, k, m = (.80, i, outer) if i < outer else (.47, i - outer, n - outer)
        a = 2 * math.pi * (k + (.5 if ring < .6 else 0)) / m
        pads.append((*local(ring * pr * math.cos(a), ring * pr * math.sin(a)), min(pr * .135, pr * ring * math.sin(math.pi / m) * .78)))
        if i < outer:
            aprons.append((*local(ring * pr / 2 * math.cos(a), ring * pr / 2 * math.sin(a)), ring * pr, 26, pa + a))
elif port["style"] == "field":
    for v in (-.72, .72):
        aprons.append((*local(0, v * pr), pr * 1.35, 70, pa))
        aprons += [(*local(u * pr, v * pr * .75), 34, pr * .42, pa) for u in (-.5, 0, .5)]
    aprons.append((*local(0, 0), pr * 1.6, pr * .82, pa))
    m = (n + 1) // 2
    for i in range(n):
        pads.append((*local(((i // 2) - (m - 1) / 2) * pr * 1.5 / m, (.24 if i % 2 else -.24) * pr), min(pr * .60 / m, 95)))
    sheds += [(*local((k - 1) * pr * .5, 0), pr * .40, 70, 38, pa) for k in range(3)]
elif port["style"] == "grid":
    m = math.ceil(math.sqrt(n * 1.5))
    q = math.ceil(n / m)
    cell = min(1.40 * pr / m, 1.15 * pr / q)
    aprons.append((*local(0, 0), cell * m + 60, cell * q + 60, pa))
    pads += [(*local((i % m - (m - 1) / 2) * cell, (i // m - (q - 1) / 2) * cell), cell * .37) for i in range(n)]
    sheds += [(*local((k - 1.5) * pr * .36, -(cell * q / 2 + 95)), pr * .30, 80, 55, pa) for k in range(4)]
elif port["style"] == "platforms":
    for i in range(n):
        a, d = i * 2.39996, pr * math.sqrt((i + .6) / n) * .92
        pads.append((*local(d * math.cos(a), d * math.sin(a)), pr / math.sqrt(n) * .50))
else:                                                         # pits
    for i in range(n):
        a, d = i * 2.39996 + .4, pr * math.sqrt((i + .35) / n) * .80
        pads.append((*local(d * math.cos(a), d * math.sin(a)), pr / math.sqrt(n) * .50))
docked = np.random.default_rng(SEED + 70).random(len(pads)) < port["busy"]
docked[:2] = True

piers, vessels, moles = [], [], []                            # piers (x, y, length, width, angle), vessels (x, y, angle, length, sailing)
if opt("harbor", SETTING in ("coast", "lakes") and LAYOUT != "islands"):
    q = np.random.default_rng(SEED + 71)
    lo, hi = opt("harbor.arc_deg", (100, 170)) if isinstance(spec.get("harbor"), dict) else (100, 170)
    base, t = opt("terrain.sea_deg", 200), np.arange(0, BAY_R * 2, 10.)
    for a in np.linspace(lo, hi, int(opt("harbor.piers", 8)) if isinstance(spec.get("harbor"), dict) else 8):
        d = unit(base + a)
        on = M.at(S, BAY[0] + d[0] * t, BAY[1] + d[1] * t)
        wet = np.where((on < 0) & (t < BAY_R * 1.4))[0]
        if not len(wet):
            continue
        shore = t[wet[-1]]
        length = min(BAY_R * q.uniform(.15, .22), 480)
        p, ang = BAY + d * (shore - length / 2 + 25), math.atan2(d[1], d[0])
        if any(np.min(np.hypot(*(line - p).T)) < length / 2 + 90 for line in roads):
            continue                                          # keep clear of bridges and causeways
        piers.append((*p, length + 50, 46, ang))
        for side in (-1, 1):
            if q.random() < .8:
                v = p - d * q.uniform(-.1, .15) * length + np.array([-d[1], d[0]]) * side * 48
                vessels.append((*v, ang, q.uniform(150, 300), False))
    for side in (-1, 1) if SETTING == "coast" else ():         # breakwaters guard the mouth
        mouth, s = BAY + SEA * BAY_R * .42, np.array([-SEA[1], SEA[0]]) * side
        out = np.arange(BAY_R * .25, BAY_R * 1.6, 15.)
        on = M.at(S, mouth[0] + s[0] * out, mouth[1] + s[1] * out) > 25
        if on.any() and out[np.argmax(on)] > BAY_R * .35:     # from the headland, leaving a gap for ships
            k = out[np.argmax(on)] / BAY_R
            c = np.array([mouth + s * BAY_R * mix(k, .17, u) + SEA * BAY_R * .22 * math.sin(u * 2.2) for u in np.linspace(0, 1, 12)])
            moles.append(soften(c, 60, 6))
    for _ in range(300):
        if sum(v[4] for v in vessels) >= int(opt("harbor.sailing", 8) if isinstance(spec.get("harbor"), dict) else 8):
            break
        p = BAY + SEA * q.uniform(-.4, 4.2) * BAY_R + np.array([-SEA[1], SEA[0]]) * q.normal(0, .5) * BAY_R
        if max(abs(p)) < CORE and land_at(p) < -160 and all(np.hypot(p[0] - v[0], p[1] - v[1]) > 500 for v in vessels) and all(np.hypot(*(p - m["at"])) > m["r"] * 2 for m in landmarks):
            vessels.append((*p, math.atan2(SEA[1], SEA[0]) + q.choice([0, math.pi]) + q.normal(0, .3), q.uniform(120, 260), True))
say(f"{N} blocks, {int(is_park.sum())} parks, tiers {np.bincount(tier, minlength=3).tolist()}, {len(bridges)} bridges, {len(piers)} piers")

# ---------------------------------------------------------------- lights
LA, LB = (np.array(opt("lights." + k, v), F32) for k, v in (("color", (1.0, .66, .32)), ("second", (.75, .85, 1.0))))
PATTERNS = {   # street, window, avenue, whole block, landmark and port strength
    "streets": (.55, .55, 1.0, .05), "blocks": (.35, .35, 1.0, .42), "avenues": (.05, .30, 1.0, .03), "sparse": (.05, .16, .22, .0), "soft": (.22, .35, .45, .16), "vents": (.0, .10, .10, .0)}
pattern = opt("lights.pattern", "streets")
if pattern not in PATTERNS:
    sys.exit(f"lights.pattern must be one of {list(PATTERNS)}")
L_STREET, L_WINDOW, L_AVENUE, L_BLOCK = (v * opt("lights.strength", 1.0) for v in PATTERNS[pattern])
PAVE = opt("paved_share", 0.0 if LAYOUT == "buried" else 1.0)


def paint(F, city=True, bake=False):
    """Colors the ground: nature, fields, streets, blocks, roads, port and water, and draws the night lights to match."""
    if city:
        h, s = F.take(M, H), F.take(M, S)
        ex = {k: F.take(M, v) for k, v in extra.items()}
    else:
        h, s, ex = terrain(F)
    dy, dx = np.gradient(h, F.px)
    steep = np.hypot(dx, dy)
    n1, n2, n3 = grain(F, 420, 50), grain(F, 95, 51), grain(F, 23, 52)
    wide = F.take(M, fbm(M.x, M.y, 4200, 53, 5).astype(F32)) if city else fbm(F.x, F.y, 4200, 53, 5)
    top = max(RELIEF * 1.2, 1) if SETTING != "volcanic" else 1300
    e = np.clip(h / top + .16 * wide, 0, 1.2)[..., None]
    col = mix(PAL["low"], PAL["mid"], smooth(.05, .4, e))
    col = mix(col, PAL["high"], smooth(.4, .8, e))
    col = mix(col, PAL["peak"], smooth(.88, 1.1, e) * opt("terrain.peaks", {"coast": .0, "lakes": .0, "canyon": .4, "desert": .45}.get(SETTING, 1.0)))
    cliff = smooth(.22, .55, steep)
    if "wall" in ex:
        cliff = np.maximum(cliff, .55 * ex["wall"])
        band = .5 + .5 * np.sin(h / 17 + 2 * wide)
        col = col * (1 - .22 * (band * ex["wall"])[..., None])
    col = mix(col, PAL["rock"], (cliff * (.75 + .25 * n2))[..., None])
    urban = F.take(M, np.clip(1.5 - spread_map, 0, 1).astype(F32)) if city else np.zeros_like(h)
    trees = smooth(.02, .16, wide + .35 * (n1 - .5) + .5 * opt("terrain.growth", .5) - .33) * smooth(.5, .2, steep) * (s > 45)
    trees = trees * (1 - .75 * smooth(.3, .9, urban))
    col = mix(col, PAL["wild"], (trees * (.60 + .4 * n3))[..., None])
    farm = opt("farm.share", {"coast": .6, "desert": .25, "ice": 0, "twilight": .3, "canyon": .3, "lakes": .45, "volcanic": .35}[SETTING])
    if farm > 0:
        half = Frame(F.half, F.n // 2) if F.px < 12 else F
        x, y = np.broadcast_arrays(half.x, half.y)
        who = cells(x + 260 * (grain(half, 900, 54) - .5), y + 260 * (grain(half, 900, 55) - .5), 1050, 56)
        q = np.random.default_rng(SEED + 57)
        turn, wdt, lng = q.uniform(0, np.pi, 4096).astype(F32), q.uniform(85, 170, 4096).astype(F32), q.uniform(240, 520, 4096).astype(F32)
        c, k = np.cos(turn)[who], np.sin(turn)[who]
        if opt("farm.style", "fields") == "pivots":           # round irrigated fields in dry land
            u, v = x * 1.0, y * 1.0
            a, b = np.floor(u / 620), np.floor(v / 620)
            edge = np.hypot(u - (a + .5) * 620, v - (b + .5) * 620) - 275
        else:
            u, v = (x * c + y * k) / wdt[who], (y * c - x * k) / lng[who]
            a, b = np.floor(u), np.floor(v)
            edge = -np.minimum(np.minimum(u - a, 1 - u + a) * wdt[who], np.minimum(v - b, 1 - v + b) * lng[who]) + 7
        lot = ((a.astype(np.int64) * 7349 + b.astype(np.int64) * 9151 + who * 613) % 4096).astype(np.int32)
        tone = q.random((4096, 2)).astype(F32)
        near = half.take(M, spread_map) if city else np.hypot(half.x, half.y) / RADIUS
        fw = half.take(M, fbm(M.x, M.y, 5200, 58, 4).astype(F32)) if city else fbm(half.x, half.y, 5200, 58, 4)
        ok = smooth(-.12, .05, fw + (farm - .5) * 1.5 - .22 * np.maximum(near - 1.6, 0)) * (half.take(F, s) > 60) * smooth(.14, .07, half.take(F, steep)) * smooth(.62, .5, half.take(F, e[..., 0])) * smooth(.45, .6, near)
        ok = ok * (tone[lot, 1] < .9)
        for m in landmarks:
            ok = ok * (np.hypot(half.x - m["at"][0], half.y - m["at"][1]) > m["r"] * 1.6)
        f = PAL["fields"][(tone[lot, 0] * 2.999).astype(int)] * (.80 + .4 * tone[lot, 1])[..., None]
        f = f * (1 - .13 * (np.sin(u * wdt[who] / 7 if opt("farm.style", "fields") == "fields" else edge / 9) > 0))[..., None]
        inside = np.clip(.5 - edge / half.px, 0, 1)
        f = mix(PAL["wild"] * .5 + PAL["low"] * .5, f, inside[..., None]) if opt("farm.style", "fields") == "fields" else f
        if opt("farm.style", "fields") == "pivots":
            ok = ok * inside
        if half is not F:
            f, ok = f.repeat(2, 0).repeat(2, 1), ok.repeat(2, 0).repeat(2, 1)
        col = mix(col, f, (np.clip(ok, 0, 1) * .92)[..., None])
    col = col * (.80 + .22 * n1 + .18 * n3)[..., None]
    glow_a, glow_b, fire = np.zeros_like(h), np.zeros_like(h), np.zeros_like(h)
    if "crack" in ex:
        q = np.clip(ex["crack"], 0, 1)
        col = mix(col, PAL["shallow"] * .6 + PAL["deep"] * .4, (q * .85)[..., None])
    if SETTING == "twilight":                                 # frost gathers on the side facing the dark
        d = unit(opt("terrain.dark_deg", 90))
        q = smooth(.1, .9, (F.x * d[0] + F.y * d[1]) / HALF + .35 * wide) * .65
        col = mix(col, PAL["peak"] * .8, q[..., None])
    sand = smooth(70, 12, s + 30 * (n2 - .5)) * (.9 if SETTING != "canyon" else .5)
    if opt("terrain.salt", SETTING == "desert"):
        sand = np.maximum(sand, smooth(900, 100, s + 500 * wide) * .75)
    col = mix(col, PAL["shore"] * (.85 + .3 * n3[..., None]), sand[..., None])

    if city:
        # greens
        g = in_green(F.x, F.y)
        if "river" in ex and share > 0 and opt("parks.river", True):
            g |= (ex["river"] < 110) & (urban > .5) & (ex["river"] > 0)
        turf = PAL["park"] * (.85 + .5 * n2)[..., None]
        turf = mix(turf, PAL["wild"], (smooth(.45, .62, n1 * .5 + n3 * .3 + n2 * .3) * .85)[..., None])
        path = np.abs(np.sin(F.x / 120 + 2.2 * n1 * 3) + np.cos(F.y / 140 + n1 * 5)) < .09
        turf = np.where(path[..., None], PAL["paved"], turf)
        if share > 0 and PAVE > .3:                           # open ground inside the city is lawn
            col = mix(col, turf, (smooth(.55, .8, urban) * smooth(20, 60, s) * .85)[..., None])
        col = np.where(g[..., None], turf, col)
        hashy = np.random.default_rng(SEED + 59).random(4096).astype(F32)
        px = F.px
        if bake:                                              # flat tile: draw the shadows that the missing buildings would throw
            for i in np.where((tall > 45) & ~is_park)[0]:
                x, y, a, w, d = B[i]
                off = min(tall[i], 420) * .8
                win = F.window(x - w - off, x + w + off, y - w - off, y + w + off)
                if win:
                    q, xx, yy = win
                    m = np.maximum(np.abs(xx - x - off * .4) - w * .3 - off * .4, np.abs(yy - y + off * .35) - d * .3 - off * .35)
                    col[q] *= (1 - .55 * np.clip(.5 - m / px, 0, 1))[..., None]
        roofs = PAL["roofs"]
        for i in range(N):                                    # each block: pavement, lots, roofs, lights
            x, y, a, w, d = B[i]
            m = (w + d) * .42 + STREET + 2 * px if abs(math.sin(2 * a)) > .2 else max(w, d) / 2 + STREET + 2 * px
            win = F.window(x - m, x + m, y - m, y + m)
            if not win:
                continue
            q, xx, yy = win
            c, k = math.cos(a), math.sin(a)
            u, v = (xx - x) * c + (yy - y) * k, (yy - y) * c - (xx - x) * k
            edge = np.maximum(np.abs(u) - w / 2, np.abs(v) - d / 2)
            lot, around = np.clip(.5 - edge / px, 0, 1), np.clip(.5 - (edge - STREET * .62) / px, 0, 1)
            wet = s[q] > 4
            col[q] = mix(col[q], PAL["street"], (around * wet * PAVE)[..., None])
            sd = int(seed_of[i])
            if is_park[i]:
                col[q] = mix(col[q], turf[q], (lot * PAVE)[..., None])
                glow_a[q] += around * (1 - lot) * L_STREET * .7
                continue
            tone = .80 + .4 * hashy[sd & 4095]
            base = mix(PAL["paved"], PAL["park"], (tier[i] == 0) * min(.95, .50 + .6 * (1 - dens[i])) * (share > 0) if kind[i] != "industry" else 0) * tone
            nu, nv = max(1, round(w / (44 if tier[i] == 0 else 62))), max(1, round(d / (40 if tier[i] == 0 else 58)))
            uu, vv = (u / w + .5) * nu, (v / d + .5) * nv
            iu, iv = np.floor(uu).astype(int), np.floor(vv).astype(int)
            hh = hashy[(iu * 131 + iv * 717 + sd) & 4095]
            fu, fv = uu - iu - .5, vv - iv - .5
            fill = .30 + .12 * hh
            roof = np.clip(.5 - np.maximum((np.abs(fu) - fill) * w / nu, (np.abs(fv) - fill) * d / nv) / px, 0, 1) * (hh > .08)
            shade = np.clip(.5 - np.maximum((np.abs(fu - .10) - fill) * w / nu, (np.abs(fv + .10) - fill) * d / nv) / px, 0, 1)
            patchc = base * (1 - .45 * shade * (1 - roof))[..., None]
            patchc = mix(patchc, roofs[np.where(hh > .58, len(roofs) - 1, (hh * 97).astype(int) % len(roofs)) if tier[i] == 0 and kind[i] != "industry" else (hh * 97).astype(int) % len(roofs)] * (.75 + .5 * hh)[..., None], roof[..., None])
            col[q] = mix(col[q], patchc, (lot * wet * np.maximum(PAVE, roof * .9))[..., None])
            power = min(1.15, .16 + .55 * dens[i] ** 1.3 + .55 * lofty[i])
            lamps = around * (1 - lot) * ((.45 + .75 * (np.cos(u * 2 * np.pi / 42) * np.cos(v * 2 * np.pi / 42) > .25)) if px < 9 else .75)
            window = lot * ((np.random.default_rng(sd).random(u.shape) > .955) * 1.3 if px < 9 else .06)
            glow_a[q] += (lamps * L_STREET + window * L_WINDOW * 1.6 + lot * L_BLOCK) * power * wet
            if hashy[(sd >> 7) & 4095] > .82:
                glow_b[q] += (window * L_WINDOW * 1.8 + lot * L_BLOCK * .5) * power
        # main roads
        colr = {"avenues": PAL["street"], "canals": PAL["shallow"] * .8, "sunken": PAL["street"] * .5, "tubes": PAL["paved"], "none": PAL["street"]}[ROAD_STYLE]
        for cls in (1, 0):
            use = [(p, w) for p, w, c in paved if c == cls]
            if not use or (PAVE < .3 and cls == 1):
                continue
            dd, tt = F.lines(use, 90)
            on = np.clip(.5 - dd / px, 0, 1)
            half_w = use[0][1] / 2
            tone = colr * (1.25 if cls == 0 else 1.0) * (.92 + .16 * n3[..., None])
            if ROAD_STYLE in ("avenues", "tubes"):            # planted middle strip on avenues, pale edges on highways
                mid = np.clip(.5 + (-dd - half_w * .72) / px, 0, 1)
                tone = mix(tone, PAL["park"] if cls == 1 and ROAD_STYLE == "avenues" and share > 0 else PAL["paved"] * 1.3, (mid * .8)[..., None])
            col = mix(col, tone, on[..., None])
            verge = np.clip(.5 - (dd - 16) / px, 0, 1) - on
            col = mix(col, PAL["paved"] if cls == 1 else PAL["low"] * .8, (verge * .45 * (urban > .2))[..., None])
            lamp = np.where(np.abs((tt / 48) % 1 - .5) < .18, 1.7, .28) if px < 11 else .93
            fade = mix(.40, 1.0, smooth(.2, .9, urban)) if cls == 0 else 1.0
            glow_a += np.maximum(on * lamp, .14 * np.exp(-np.maximum(dd, 0) / 26)) * L_AVENUE * fade * (.9 if cls else 1.05)
        # farmsteads: a few roofs and a light, near water, roads and fields
        q = np.random.default_rng(SEED + 61)
        for _ in range(int(spec.get("farmsteads", 420 if farm else 0))):
            x, y = q.uniform(-.92, .92, 2) * HALF
            if land_at((x, y)) < 90 or float(M.at(spread_map, x, y)) < 1.05 or M.at(slope, x, y) > .13:
                continue
            for _ in range(q.integers(2, 6)):
                win = F.window(x - 14, x + 14, y - 14, y + 14)
                if win:
                    col[win[0]] = PAL["roofs"][q.integers(len(PAL["roofs"]))]
                    glow_a[win[0]] += q.uniform(.1, .5) * min(1, L_AVENUE + .3)
                x, y = x + q.uniform(-60, 60), y + q.uniform(-60, 60)
        for m in landmarks:
            win = F.window(m["at"][0] - m["r"] * 1.2, m["at"][0] + m["r"] * 1.2, m["at"][1] - m["r"] * 1.2, m["at"][1] + m["r"] * 1.2)
            if win:
                qq, xx, yy = win
                d = np.hypot(xx - m["at"][0], yy - m["at"][1]) / m["r"]
                a = np.arctan2(yy - m["at"][1], xx - m["at"][0])
                stone = PAL["paved"] * (1.15 + .25 * (np.abs(np.sin(d * 14)) > .8))[..., None]
                lawn = ((d > .62) & (d < .90) & (np.abs(np.sin(4 * a)) > .25))[..., None] & (share > 0)
                col[qq] = mix(col[qq], np.where(lawn, turf[qq], stone), np.clip(.5 - (d - 1) * m["r"] / px, 0, 1)[..., None])
                glow_a[qq] += (.7 * np.exp(-((d - .95) / .05) ** 2) + .25 * (d < .6)) * min(1, L_AVENUE)
        # spaceport
        if port["style"] != "platforms":
            dd = np.hypot(F.x - pc[0], F.y - pc[1])
            ground_col = PAL["paved"] * .62 + PAL["low"] * .22
            if port["style"] in ("star", "pits"):
                col = mix(col, ground_col * (.9 + .2 * n2[..., None]), np.clip(.5 - (dd - pr) / px, 0, 1)[..., None] * max(PAVE, .0))
                ring = np.clip(.5 - (np.abs(dd - pr * .97) - 14) / px, 0, 1) * (PAVE > .3)
                col = mix(col, PAL["street"], ring[..., None])
                glow_b += ring * .5
            for x, y, w, d, a in aprons:
                m = math.hypot(w, d) / 2 + 20
                win = F.window(x - m, x + m, y - m, y + m)
                if win:
                    qq, xx, yy = win
                    u, v = (xx - x) * math.cos(a) + (yy - y) * math.sin(a), (yy - y) * math.cos(a) - (xx - x) * math.sin(a)
                    edge = np.maximum(np.abs(u) - w / 2, np.abs(v) - d / 2)
                    on = np.clip(.5 - edge / px, 0, 1)
                    col[qq] = mix(col[qq], PAL["pad"] * (.62 if min(w, d) < 100 else .85), on[..., None])
                    mark = (np.abs(v) < 3 + px / 3) & (np.sin(u / 14) > 0) & (min(w, d) < 100) & (edge < 0)
                    col[qq] = np.where(mark[..., None], .7, col[qq])
                    glow_b[qq] += np.clip(1 - np.abs(edge + 5) / (4 + px), 0, 1) * np.where(np.abs((u + v) / 60 % 1 - .5) < .25, 1.0, .1)
            for x, y, r_ in pads:
                win = F.window(x - r_ * 1.5, x + r_ * 1.5, y - r_ * 1.5, y + r_ * 1.5)
                if win:
                    qq, xx, yy = win
                    d = np.hypot(xx - x, yy - y)
                    col[qq] = mix(col[qq], PAL["pad"], np.clip(.5 - (d - r_ * 1.12) / px, 0, 1)[..., None] * (PAVE > .3))
                    glow_b[qq] += .30 * np.exp(-((d - r_) / (r_ * .3)) ** 2)
        # soft skyglow around built-up places
        spill = F.take(COARSE, haze)
        glow_a += spill ** 1.4 * (.05 + .06 * n2) * (L_STREET + L_WINDOW + L_BLOCK)
    # water last, so nothing paints over it
    depth = np.exp(np.minimum(s, 0) / opt("terrain.shelf_m", 420))
    sea = mix(PAL["deep"], PAL["shallow"], (depth ** 1.6 * (.75 + .5 * wide.clip(-.5, .5)))[..., None]) * (.95 + .1 * n1)[..., None]
    if "river" in ex:
        narrow = (smooth(RIVER_W, 0, np.abs(ex["river"])) * (s < 0) * (smooth(BAY_R * .9, BAY_R * 1.15, np.hypot(F.x - BAY[0], F.y - BAY[1])) if SETTING in ("coast", "twilight", "lakes") else 1))[..., None]
        sea = mix(sea, PAL["shallow"] * .55 + PAL["deep"] * .45, narrow * .6)
    wet = np.clip(.5 - s / max(F.px, 6), 0, 1)
    col = mix(col, sea, wet[..., None])
    glow_a, glow_b = glow_a * (1 - wet), glow_b * (1 - wet)
    if city:
        for x, y, a, length, sailing in vessels:              # wakes
            if sailing:
                m = length * 5
                win = F.window(x - m, x + m, y - m, y + m)
                if win:
                    qq, xx, yy = win
                    u, v = (xx - x) * math.cos(a) + (yy - y) * math.sin(a), (yy - y) * math.cos(a) - (xx - x) * math.sin(a)
                    back = np.clip(-(u - length * .4) / (length * 4), 0, 1)
                    arms = np.exp(-((np.abs(v) - back * length * .75) / (5 + 18 * back)) ** 2) + .6 * np.exp(-(v / (length * .10)) ** 2)
                    col[qq] = mix(col[qq], np.array([.55, .62, .64], F32), (np.clip(arms * (1 - back) ** 1.5 * (back > 0) * (back < 1) * .6, 0, 1) * wet[qq])[..., None])
        for x, y, length, w, a in piers:
            win = F.window(x - length, x + length, y - length, y + length)
            if win:
                qq, xx, yy = win
                u, v = (xx - x) * math.cos(a) + (yy - y) * math.sin(a), (yy - y) * math.cos(a) - (xx - x) * math.sin(a)
                glow_a[qq] += .45 * np.exp(-(np.maximum(np.maximum(np.abs(u) - length / 2, np.abs(v) - w / 2), 0) / 45) ** 2) * L_AVENUE
    if "lava" in ex:
        q = np.clip(ex["lava"], 0, 1)
        vein = q * (.35 + .9 * smooth(.35, .8, n2 * .6 + n3 * .4))
        col = mix(col, np.array([.05, .02, .015], F32), q[..., None])
        col = mix(col, np.array([1.0, .20, .03], F32), np.clip(vein, 0, 1)[..., None])
        fire = np.clip(vein, 0, 1)
    if "crack" in ex and city:                                # warm cracks shine a little where people keep them open
        glow_b = glow_b + .5 * ex["crack"] * smooth(1.35, .5, F.take(M, spread_map)) * opt("lights.cracks", 0.0) * (1 - wet)
    night = np.clip(glow_a, 0, 1.6)[..., None] * LA + np.clip(glow_b, 0, 1.4)[..., None] * LB + fire[..., None] * np.array([1.0, .22, .03], F32) * .9
    night = night * (np.max(night, axis=-1, keepdims=True) / .75) ** .75     # deepen the contrast between avenues and back streets
    rough = np.clip(mix(.90, .13 + .05 * n2, wet), 0, 1)
    if SETTING == "ice":
        rough = np.minimum(rough, .62)
    return np.clip(col, 0, 1).astype(F32), np.clip(night / 1.25, 0, 1).astype(F32), rough.astype(F32), h


spread_map = Frame(HALF, 128)
spread_map = M.take(spread_map, np.asarray(spread(*np.broadcast_arrays(spread_map.x, spread_map.y)), F32))
COARSE = Frame(HALF, 256)
haze = np.zeros((256, 256), F32)
np.add.at(haze, (((B[:, 1] + HALF) / COARSE.px).astype(int).clip(0, 255), ((B[:, 0] + HALF) / COARSE.px).astype(int).clip(0, 255)), ~is_park * dens.astype(F32))
for _ in range(5):
    haze = (haze + np.roll(haze, 1, 0) + np.roll(haze, -1, 0) + np.roll(haze, 1, 1) + np.roll(haze, -1, 1)) / 5
haze /= max(haze.max(), 1e-6)
to_srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)

if bpy is None:                                               # plain Python: just the maps, in seconds
    from PIL import Image
    day, night, _, _ = paint(Frame(HALF, 2048 if not DRAFT else 1024), bake=True)
    for name, img in (("map_day", day), ("map_night", night)):
        Image.fromarray((to_srgb(img[::-1]) * 255).astype(np.uint8)).save(os.path.join(HERE, name + ".png"))
    say("wrote map_day.png and map_night.png beside the spec; run through run_blender.py to build the model")
    sys.exit(0)

# ---------------------------------------------------------------- Blender: textures and materials
from mathutils import Matrix, Vector  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
TMP = tempfile.mkdtemp(prefix="capital_")
KEY = slug(spec["name"])


def image(name, rgb, alpha=None, data=False, quality=88):
    """JPEG when opaque, PNG when see-through, so the file stays small."""
    h, w = rgb.shape[:2]
    px = np.ones((h, w, 4), F32)
    px[..., :3] = rgb if data else to_srgb(rgb)
    if alpha is not None:
        px[..., 3] = alpha
    img = bpy.data.images.new(name, w, h, alpha=alpha is not None)
    if data:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG" if alpha is not None else "JPEG"
    path = os.path.join(TMP, name + (".png" if alpha is not None else ".jpg"))
    img.save(filepath=path, quality=quality)
    bpy.data.images.remove(img)
    img = bpy.data.images.load(path)
    img.name = name
    if data:
        img.colorspace_settings.name = "Non-Color"
    img.pack()
    return img


def material(name, color=None, rough=.6, metal=0.0, glow=None, strength=3.0, alpha=None, normal=None, orm=None):
    """color and glow are an image or an RGB value; alpha is True (from the color image) or a number."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    b.inputs["Emission Strength"].default_value = 0

    def feed(socket, value):
        if isinstance(value, bpy.types.Image):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image, t.extension = value, "EXTEND"             # no wrap-around at the tile edges
            nt.links.new(t.outputs["Color"], b.inputs[socket])
            return t
        b.inputs[socket].default_value = (*[float(v) for v in value], 1)

    t = feed("Base Color", color if color is not None else (.5, .5, .5))
    if glow is not None:
        feed("Emission Color", glow)
        b.inputs["Emission Strength"].default_value = strength
    if alpha is not None:
        if alpha is True:
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
        else:
            b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    if normal:
        t, k = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
        t.image, t.extension = normal, "EXTEND"
        nt.links.new(t.outputs["Color"], k.inputs["Color"])
        nt.links.new(k.outputs["Normal"], b.inputs["Normal"])
    if orm:
        t, k = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeSeparateColor")
        t.image, t.extension = orm, "EXTEND"
        nt.links.new(t.outputs["Color"], k.inputs["Color"])
        nt.links.new(k.outputs["Green"], b.inputs["Roughness"])
        nt.links.new(k.outputs["Blue"], b.inputs["Metallic"])
    m.use_backface_culling = alpha is None
    return m


# every building shares one picture: four window walls above, 32 plain swatches below
WALLS = ("wall_a", "wall_b", "wall_c", "glass")
SWATCHES = ("roof_a", "roof_b", "roof_c", "green", "accent", "glow", "metal", "dark", "stone_a", "stone_b", "stone_c", "paved", "pad", "ship", "ship_dark", "lamp",
            "street", "water", "pale", "earth", "rock", "bronze")
CELL = {n: (i * .25, .5, .25, .5) for i, n in enumerate(WALLS)}
CELL.update({n: ((i % 8) / 8, (i // 8) / 8, 1 / 8, 1 / 8) for i, n in enumerate(SWATCHES)})


def atlas():
    n = 1024
    q = np.random.default_rng(SEED + 80)
    col, glo, orm = np.zeros((n, n, 3), F32), np.zeros((n, n, 3), F32), np.zeros((n, n, 3), F32)
    yy, xx = np.mgrid[0:512, 0:256]
    for i, name in enumerate(WALLS):
        glass = name == "glass"
        base = PAL["glass"] * 1.5 if glass else PAL["walls"][i % len(PAL["walls"])]
        pane = (yy % 8 >= (1 if glass else 3)) & (xx % 8 >= (1 if glass else 2)) & (yy % 128 > 5)
        shade = q.random((64, 32)).repeat(8, 0).repeat(8, 1)
        busy = q.random((16, 8)).repeat(4, 0).repeat(4, 1) ** 1.5 * 2.2       # whole floors dark, others busy
        lit = (q.random((64, 32)) < opt("lights.lit_windows", .34) * busy).repeat(8, 0).repeat(8, 1)
        c = np.broadcast_to(base, (512, 256, 3)) * (.92 + .16 * q.random((512, 1)))[..., None]
        c = np.where(pane[..., None], PAL["glass"] * (.6 + .9 * shade)[..., None], c)
        s = (slice(512, 1024), slice(i * 256, i * 256 + 256))
        col[s] = c
        tint = np.where((shade > .9)[..., None], LB, LA) * .75 + PAL["window"] * .25
        glo[s] = tint * ((pane & lit) * (.35 + .65 * shade) + .05 + .10 * np.exp(-(yy % 512) / 40.))[..., None]
        orm[s] = np.stack([pane * 0., np.where(pane, .22, .62), np.where(pane, .5, 0.)], -1)
    w = PAL["walls"]
    flat = dict(roof_a=PAL["roofs"][0], roof_b=PAL["roofs"][1 % len(PAL["roofs"])], roof_c=PAL["roofs"][2 % len(PAL["roofs"])], green=PAL["park"], accent=PAL["accent"], glow=PAL["glow"] * .6,
                metal=(.45, .46, .48), dark=(.03, .032, .036), stone_a=w[0], stone_b=w[1 % len(w)], stone_c=w[2 % len(w)], paved=PAL["paved"], pad=PAL["pad"], ship=PAL["ship"], ship_dark=PAL["ship"] * .35,
                lamp=PAL["window"], street=PAL["street"], water=PAL["shallow"], pale=w[0] * .5 + .45, earth=PAL["low"], rock=PAL["rock"], bronze=(.50, .30, .13))
    for i, name in enumerate(SWATCHES):
        s = (slice((i // 8) * 128, (i // 8) * 128 + 128), slice((i % 8) * 128, (i % 8) * 128 + 128))
        k = np.ones((128, 128))
        if name.startswith("roof"):
            k = .82 + .3 * q.random((8, 8)).repeat(16, 0).repeat(16, 1)
        elif name in ("green", "earth"):
            k = .6 + .8 * q.random((32, 32)).repeat(4, 0).repeat(4, 1)
        col[s] = np.clip(np.array(flat[name])[None, None] * k[..., None], 0, 1)
        glo[s] = {"glow": PAL["glow"], "lamp": PAL["window"]}.get(name, LA * .012 if name[:4] in ("roof", "ston", "pave", "acce") else np.zeros(3))
        orm[s] = (0, {"metal": .35, "bronze": .35, "water": .12, "ship": .42}.get(name, .7), {"metal": .9, "bronze": .85, "ship": .3}.get(name, 0))
    return material(KEY + " buildings", image(KEY + "_buildings", col, quality=92), glow=image(KEY + "_buildings_lights", glo, quality=92), strength=3.6, orm=image(KEY + "_buildings_surface", orm, data=True, quality=92))


CITY_MAT = atlas()
CUSTOM = {}


# ---------------------------------------------------------------- shapes
def ring(r, n, z, rx=1.0, turn=0.0, cx=0., cy=0.):
    a = np.arange(n) * 2 * np.pi / n + turn
    return np.stack([cx + r * np.cos(a), cy + r * rx * np.sin(a), np.full(n, float(z))], 1)


def rect(w, d, z, cx=0., cy=0., angle=0.):
    p = np.array([(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)])
    c, s = math.cos(angle), math.sin(angle)
    return np.stack([cx + p[:, 0] * c - p[:, 1] * s, cy + p[:, 0] * s + p[:, 1] * c, np.full(4, float(z))], 1)


class Geo:
    """Collects simple shapes into one mesh. Every shape is a loft: a list of rings (N x 3 arrays) skinned one after another."""

    def __init__(self, seed=0):
        self.v, self.f, self.uv, self.smooth, self.tris = [], [], [], [], 0
        self.rng = np.random.default_rng(seed)

    def face(self, pts, cell, uv=None, soft=False):
        x, y, w, h = CELL[cell]
        k = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.f.append(tuple(range(k, k + len(pts))))
        if uv is None:                                        # swatches: any spot will do, spread a little for variation
            p = np.asarray(pts, float)
            q = (p[:, :2] - p[:, :2].min(0)) / max(np.ptp(p[:, 0]), np.ptp(p[:, 1]), 1e-6)
            uv = .08 + .84 * q
        self.uv += [(x + w * min(max(a, .01), .99), y + h * min(max(b, .01), .99)) for a, b in uv]
        self.smooth.append(soft)
        self.tris += len(pts) - 2

    def loft(self, rings, wall="wall_a", cap="roof_a", soft=False, bottom=False, closed=True):
        rings = [np.asarray(r, float) for r in rings]
        n = len(rings[0])
        windows = wall in WALLS
        for lo, hi in zip(rings[:-1], rings[1:]):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                pts = [lo[i], lo[j], hi[j], hi[i]]
                if np.allclose(hi[i], hi[j], atol=1e-3):
                    pts = pts[:3]
                elif np.allclose(lo[i], lo[j], atol=1e-3):
                    pts = [lo[i], hi[j], hi[i]]
                uv = None
                if windows:
                    w = min(np.hypot(*(lo[j] - lo[i])[:2]) / 128, .98)
                    a = math.floor(self.rng.uniform(0, 1 - w) * 32) / 32
                    b0, b1 = min(lo[i][2] / 256, .9), min(hi[i][2] / 256, .99)
                    if hi[i][2] > 256:
                        b0, b1 = lo[i][2] / max(r[0][2] for r in rings) * .98, hi[i][2] / max(r[0][2] for r in rings) * .98
                    uv = [(a, b0), (a + w, b0), (a + w, b1), (a, b1)]
                    uv = uv[:3] if len(pts) == 3 else uv
                self.face(pts, wall, uv, soft)
        if cap and not np.allclose(rings[-1][0], rings[-1][n // 2], atol=1e-3):
            self.face(rings[-1], cap)
        if bottom:
            self.face(rings[0][::-1], cap or wall)

    def box(self, w, d, h, cx=0., cy=0., z=0., angle=0., wall="wall_a", cap="roof_a", top=1.0):
        self.loft([rect(w, d, z, cx, cy, angle), rect(w * top, d * top, z + h, cx, cy, angle)], wall, cap)

    def lathe(self, profile, n=12, cx=0., cy=0., rx=1.0, wall="wall_a", cap="roof_a", soft=True, turn=0.):
        """profile: (radius, height) pairs from the ground up."""
        self.loft([ring(r, n, z, rx, turn, cx, cy) for r, z in profile], wall, cap, soft)

    def dome(self, r, h, cx=0., cy=0., z=0., n=12, rings=3, wall="glass", rx=1.0):
        t = np.linspace(0, math.pi / 2, rings + 1)
        self.lathe([(max(r * math.cos(a), 1e-4), z + h * math.sin(a)) for a in t], n, cx, cy, rx, wall, None)

    def beam(self, line, w, h, wall="metal", cap="metal"):
        """A bar that follows a line of 3D points; the points mark the middle of its top."""
        line = np.asarray(line, float)
        t = np.gradient(line, axis=0)
        s = np.stack([-t[:, 1], t[:, 0], t[:, 2] * 0], 1)
        s /= np.maximum(np.linalg.norm(s, axis=1), 1e-9)[:, None]
        low = np.array([0, 0, h])
        for i in range(len(line) - 1):
            a, b = line[i], line[i + 1]
            l0, r0, l1, r1 = a + s[i] * w / 2, a - s[i] * w / 2, b + s[i + 1] * w / 2, b - s[i + 1] * w / 2
            self.face([r0, r1, l1, l0], cap)
            self.face([r0 - low, r1 - low, r1, r0], wall)
            self.face([l1 - low, l0 - low, l0, l1], wall)

    def mesh(self, name, mat=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.array(self.uv, F32).ravel())
        me.polygons.foreach_set("use_smooth", self.smooth)
        me.materials.append(mat or CITY_MAT)
        if any(self.smooth):
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if any(f.smooth for f in v.link_faces)], dist=.01)
            bm.to_mesh(me)
            bm.free()
        me.update()
        return me


# ---------------------------------------------------------------- building families: one city block, 160 x 115 m
BW, BD = 160., 115.
NOMINAL = (max(LOW * 1.5, .055 * HIGH), .24 * HIGH, .68 * HIGH)
STRETCH = {"domes": (.75, 1.3), "mounds": (.7, 1.4), "houses": (.8, 1.3), "halls": (.8, 1.3), "vents": (.8, 1.4), "courtyards": (.6, 1.7)}


def make_block(fam, t, seed):
    g = Geo(seed)
    q, h = g.rng, NOMINAL[t]
    wall = lambda: ("wall_a", "wall_a", "wall_b", "wall_c", "glass")[q.integers(5)]
    roof = lambda: ("roof_a", "roof_a", "roof_b", "roof_c")[q.integers(4)]
    lots = lambda nx, ny, k=.78: [((i + .5) / nx * BW - BW / 2, (j + .5) / ny * BD - BD / 2, BW / nx * k, BD / ny * k) for i in range(nx) for j in range(ny)]
    if fam == "towers":
        if t == 2:
            g.box(BW * .92, BD * .92, h * .07, wall="wall_b", cap="green" if share > 0 else "paved")
            spots = [(-BW * .22, BD * .10, 1.0), (BW * .24, -BD * .12, q.uniform(.45, .8))] if q.random() < .7 else [(0, 0, 1.0)]
            for x, y, k in spots:
                r, w = q.uniform(25, 33) if len(spots) > 1 else q.uniform(34, 42), ("glass", "wall_a", "glass", "wall_c")[q.integers(4)]
                z0, style = h * .07, q.integers(4)
                if style == 0:                                # set back twice
                    for a, b, s in ((0, .55, 1), (.55, .84, .76), (.84, 1, .5)):
                        g.box(r * 1.7 * s, r * 1.7 * s, (b - a) * h * k, x, y, z0 + a * h * k, wall=w, cap="roof_a")
                elif style == 1:                              # tapering round tower with a lit crown
                    g.lathe([(r, z0), (r * .93, z0 + h * k * .6), (r * .62, z0 + h * k * .96)], 10, x, y, wall=w)
                    g.lathe([(r * .5, z0 + h * k * .96), (r * .5, z0 + h * k * .985)], 8, x, y, wall="glow", cap="roof_b")
                elif style == 2:                              # leaf-shaped plan
                    g.lathe([(r * 1.15, z0), (r * 1.05, z0 + h * k * .75), (r * .7, z0 + h * k)], 8, x, y, .55, wall=w, turn=.4)
                else:                                         # eight-sided shaft and mast
                    g.lathe([(r, z0), (r, z0 + h * k * .82), (r * .55, z0 + h * k * .9)], 8, x, y, wall=w, soft=False, turn=.39)
                    g.lathe([(2.5, z0 + h * k * .9), (.01, z0 + h * k * 1.08)], 4, x, y, wall="metal", cap=None)
        else:
            for x, y, w, d in lots(*((3, 2) if t else (4, 2))):
                if q.random() < .92:
                    g.box(w * q.uniform(.7, 1), d * q.uniform(.7, 1), h * q.uniform(.4, 1.05), x, y, wall=wall(), cap=roof())
    elif fam == "slabs":
        n = (3, 3, 2)[t]
        for j in range(n):
            y = ((j + .5) / n - .5) * BD
            g.box(BW * .90, BD / n * (.55 if t < 2 else .42), h * (1 if t == 2 else (.85 + .15 * (j % 2))), 0, y, wall="wall_a" if j % 2 else "wall_b", cap="roof_a")
        if t == 2:
            g.box(BW * .5, BD * .9, h * .22, 0, 0, wall="wall_c", cap="roof_b")
    elif fam == "domes":
        r = min(BD * .42, 50)
        if t:
            g.lathe([(r * 1.05, 0), (r * 1.05, h * .30)], 14, -BW * .16, 0, wall=wall(), cap="roof_a")
            g.dome(r, max(h * .70, r * .5), -BW * .16, 0, h * .30, 14, 4, ("pale", "roof_a", "roof_c")[q.integers(3)])
            for y in (-.26, .26):
                g.dome(BD * .2, h * .42, BW * .32, BD * y, 0, 10, 3, "roof_b")
        else:
            for x, y, w, d in lots(3, 2):
                g.dome(min(w, d) * q.uniform(.38, .52), h * q.uniform(.6, 1.1), x, y, 0, 9, 3, ("pale", "roof_a", "roof_b", "roof_c")[q.integers(4)])
    elif fam == "spires":
        for i, (x, y, w, d) in enumerate(lots(*((2, 1), (3, 2), (4, 2))[2 - t] if t < 2 else (2, 1), .8)):
            k, r = 1.0 if i == 0 else q.uniform(.45, .8), min(w, d) * .44
            g.lathe([(r, 0), (r * .72, h * k * .22), (r * .40, h * k * .62), (.01, h * k * 1.1)], 8 if t else 6, x, y, wall=("glass", "wall_a", "wall_b")[q.integers(3)], cap=None)
    elif fam == "courtyards":
        w, d, k = BW * .92, BD * .92, 24
        for x, y, a, b in ((0, -(d - k) / 2, w, k), (0, (d - k) / 2, w, k), (-(w - k) / 2, 0, k, d - 2 * k), ((w - k) / 2, 0, k, d - 2 * k)):
            g.box(a, b, h * q.uniform(.65, 1), x, y, wall=wall(), cap=("roof_c", "roof_c", "roof_a")[q.integers(3)])
        g.face(rect(w - 2 * k, d - 2 * k, 1.5), "green" if share > 0 else "paved")
        if t or q.random() < .4:
            g.box(20, 20, h * 1.4, (w / 2 - 14) * q.choice([-1, 1]), (d / 2 - 14) * q.choice([-1, 1]), wall="wall_a", cap="accent")
    elif fam == "stepped":
        n = 5 if t == 2 else 3
        for i in range(n):
            k = 1 - i / (n + .4)
            g.box(BW * .9 * k, BD * .9 * k, h / n, 0, 0, i * h / n, wall="wall_a" if i % 2 == 0 else "wall_c", cap="green" if share > 0 and i < n - 1 and t else "roof_a")
        if t == 2:
            g.box(10, 10, h * .10, z=h, wall="glow", cap="glow")
    elif fam == "mounds":
        for x, y, w, d in lots(*((3, 2) if t == 0 else (2, 1)), .95):
            r = min(w, d) * q.uniform(.42, .52)
            g.lathe([(r, 0), (r * .88, h * .45), (r * .5, h * .88), (r * .18, h)], 10, x, y, w / d if w < d else 1, wall=("earth", "roof_a", "roof_b", "pale")[q.integers(4)], cap="lamp")
    elif fam == "prisms":
        r = (17, 24, 27)[t]
        for i, j in ((0, 0), (1, 0), (-1, 0), (0, 1), (-1, 1), (1, -1), (0, -1), (2, 0), (-2, 0), (2, -1), (-2, 1))[:(9, 7, 6)[t]]:
            x, y = r * 1.74 * (i + j / 2) * 1.02, r * 1.5 * j * 1.02
            if q.random() < .9 or i == j == 0:
                z = h * (1 if i == j == 0 else q.uniform(.3, .85))
                g.lathe([(r, 0), (r, z), (r * .8, z + r * .25)], 6, x, y, wall=("wall_a", "wall_b", "wall_a", "glass")[q.integers(4)], cap=("roof_a", "roof_b", "roof_a", "accent")[q.integers(4)], soft=False, turn=math.pi / 6)
    elif fam == "halls":
        n = q.integers(2, 4)
        for j in range(n):
            y, w = ((j + .5) / n - .5) * BD, BD / n * .84
            z, x, l = h * q.uniform(.7, 1), BW * q.uniform(-.04, .04), BW * q.uniform(.75, .92)
            cap = roof()
            g.loft([[(x - l / 2, y - w / 2, 0), (x + l / 2, y - w / 2, 0), (x + l / 2, y + w / 2, 0), (x - l / 2, y + w / 2, 0)],
                    [(x - l / 2, y - w / 2, z * .7), (x + l / 2, y - w / 2, z * .7), (x + l / 2, y + w / 2, z * .7), (x - l / 2, y + w / 2, z * .7)]], "stone_b", None)
            g.loft([rect(l, w, z * .7, x, y), rect(l, w * .4, z, x, y)], cap, cap)
        if q.random() < .5:
            g.lathe([(6, 0), (4, h * 2.6)], 7, BW * .42, BD * .36, wall="stone_a", cap="dark")
    elif fam == "houses":
        for x, y, w, d in lots(4, 3, .62):
            if q.random() < .88:
                w, d, z = w * q.uniform(.8, 1.1), d * q.uniform(.8, 1.1), h * q.uniform(.45, .8)
                c = ("roof_c", "roof_c", "roof_a", "roof_b")[q.integers(4)]
                g.loft([rect(w, d, 0, x, y), rect(w, d, z * .6, x, y)], ("stone_a", "stone_c")[q.integers(2)], None)
                g.loft([rect(w * 1.05, d * 1.08, z * .6, x, y), rect(w * .7, .01, z, x, y)], c, None)
    elif fam == "vents":
        for x, y, w, d in lots(2, 1):
            r = min(w, d) * q.uniform(.25, .4)
            g.lathe([(r, 0), (r * .55, h * .7), (r * .45, h)], 10, x, y, wall=("earth", "rock", "stone_b")[q.integers(3)], cap="glow")
    elif fam == "blades":
        n = (5, 4, 3)[t]
        for i in range(n):
            x, k = ((i + .5) / n - .5) * BW * .9, 1 if i == n // 2 else q.uniform(.45, .85)
            w, d = BW / n * .30, BD * q.uniform(.5, .85)
            g.loft([rect(w, d, 0, x, 0), rect(w * .8, d * .8, h * k * .7, x, d * .04), rect(w * .35, d * .35, h * k, x, d * .16)], ("wall_a", "wall_b", "glass")[q.integers(3)], "roof_a")
    elif fam == "facets":
        for x, y, w, d in lots(*((2, 1) if t == 2 else (3, 2) if t else (4, 2)), .9):
            n = q.integers(4, 7)
            base = ring(1, n, 0, turn=q.uniform(0, 6)) * (1 + q.uniform(-.2, .1, n))[:, None]
            base = base * (w / 2, d / 2, 0) + (x, y, 0)
            top = base * .0 + (x + q.uniform(-.2, .2) * w, y + q.uniform(-.2, .2) * d, 0) + (base - (x, y, 0)) * q.uniform(.25, .65)
            top[:, 2] = h * q.uniform(.5, 1) * (1 + .22 * np.cos(np.arange(n) * 2 * np.pi / n + q.uniform(0, 6)))
            g.loft([base, top], ("glass", "wall_a", "wall_b", "wall_c")[q.integers(4)], ("roof_a", "roof_b")[q.integers(2)])
    return g


def hull(g, sections, cell="ship", soft=False):
    """A ship body lying along Y. sections: (y, half width, bottom, top)."""
    rings = []
    for y, w, a, b in sections:
        m = (a + b) / 2
        rings.append([(-w, y, m), (-w * .62, y, a), (w * .62, y, a), (w, y, m), (w * .55, y, b), (-w * .55, y, b)][::-1])
    g.loft(rings, cell, cell, soft, bottom=True)


def make_ship(style, seed):
    """Landed ships, about 100 m long, bow toward -Y, standing at z = 0."""
    g = Geo(seed)
    for x, y in ((-9, -18), (9, -18), (-11, 28), (11, 28)):
        g.box(3, 3, 9, x, y, wall="metal", cap="metal")
    if style == "arrow":
        hull(g, [(-50, 1, 9, 11), (-30, 8, 7, 16), (0, 13, 6, 21), (35, 12, 7, 22), (46, 8, 9, 18)])
        for s in (-1, 1):
            tip = [(s * 11, -8, 11), (s * 11, 38, 11), (s * 40, 46, 10), (s * 38, 30, 10)]
            up = [(x, y, z + 3) for x, y, z in tip]
            g.loft([tip[::-1] if s > 0 else tip, up[::-1] if s > 0 else up], "ship_dark", "ship")
            g.lathe([(5, 0), (5, 1)], 8, s * 40, 38, wall="accent")
            g.face([(s * 13.2, -14, 15), (s * 13.2, 26, 15), (s * 11.4, 26, 18), (s * 11, -14, 18)][::1 if s > 0 else -1], "lamp")
        g.box(16, 2, 8, 0, 47, 9, wall="glow", cap="glow")
        g.box(8, 20, 5, 0, 16, 20, wall="accent", cap="accent")
    elif style == "slab":
        hull(g, [(-50, 15, 8, 20), (-44, 18, 5, 28), (46, 18, 5, 28), (50, 14, 8, 24)])
        for y in (-30, -10, 10, 30):
            g.box(41, 5, 27, 0, y, 4, wall="ship_dark", cap="accent")
        g.box(22, 2, 12, 0, 51, 9, wall="glow", cap="glow")
    elif style == "disc":
        g.lathe([(16, 5), (42, 13), (45, 16), (40, 20), (18, 27), (8, 32)], 18, wall="ship", cap="glass")
        g.lathe([(45.5, 14.8), (45.5, 17)], 18, wall="lamp", cap=None)
        g.lathe([(10, 1), (15, 5)], 10, wall="glow", cap=None)
        g.box(12, 24, 7, 0, 40, 13, wall="accent", cap="accent")
    elif style == "blade":
        hull(g, [(-22, 1, 8, 46), (-8, 6, 5, 92), (14, 6, 5, 104), (26, 2, 10, 70)])
        for s in (-1, 1):
            hull(g, [(-6, 1, 6, 30), (6, 3, 5, 44), (18, 1, 6, 34)], "ship_dark")
            g.box(22, 5, 4, s * 12, 8, 4, wall="accent", cap="accent")
        g.box(1.5, 22, 60, 0, 3, 24, wall="lamp", cap="lamp")
    elif style == "prism":
        for x, z, a, b, c in ((0, 15, -50, 40, "ship"), (-14, 13, -28, 46, "ship_dark"), (14, 13, -36, 44, "ship"), (0, 27, -20, 34, "ship")):
            r = 8.3
            sec = lambda y, k=1.: [(x + r * k * math.cos(t), y, z + r * k * math.sin(t)) for t in -np.arange(6) * math.pi / 3]
            g.loft([sec(a, .55), sec(a + 5), sec(b)], c, "glow", False, True)
        g.box(33, 5, 3, 0, 6, 34, wall="accent", cap="accent")
    elif style == "pod":
        hull(g, [(-34, 5, 10, 18), (-26, 12, 5, 24), (10, 15, 4, 28), (32, 10, 7, 24), (38, 6, 10, 20)], "ship", True)
        for x, y in ((-24, 4), (22, 14), (-19, 30)):
            hull(g, [(y - 14, 3, 9, 14), (y - 8, 6, 6, 18), (y + 12, 6, 6, 18), (y + 16, 4, 8, 16)], "accent", True) if x == 22 else None
            g.box(abs(x), 6, 4, x / 2, y, 11, wall="ship_dark", cap="ship_dark")
            g.lathe([(6, 5), (7, 12), (4, 19)], 8, x, y, wall="ship_dark", cap="glow")
    elif style == "facet":
        a = np.array([(-6, -48, 10), (22, -10, 6), (26, 34, 7), (-4, 48, 8), (-30, 26, 6), (-16, -12, 7)], float)
        b = a * (.35, .45, 0) + (0, 6, 0)
        b[:, 2] = (14, 22, 34, 30, 26, 18)
        m = a * (1.06, 1.02, 1) + (0, 0, 5)
        g.loft([a, m, b], "ship", "ship_dark", False, True)
        g.box(3, 26, 3, 2, 10, 28, wall="glow", cap="glow", angle=.2)
    else:
        sys.exit("ships must be arrow, slab, disc, blade, prism, pod or facet")
    return g


# ---------------------------------------------------------------- scene tree
def empty(name, parent=None):
    o = bpy.data.objects.new(name, None)
    o.parent = parent
    scene.collection.objects.link(o)
    return o


def place(name, me, parent, x=0., y=0., z=0., angle=0., scale=(1, 1, 1)):
    o = bpy.data.objects.new(name, me)
    o.parent = parent
    o.location, o.rotation_euler, o.scale = (float(x), float(y), float(z)), (0, 0, float(angle)), [float(v) for v in scale]
    scene.collection.objects.link(o)
    me["drawn"] = me.get("drawn", 0) + 1
    return o


tris = lambda me: sum(len(p.vertices) - 2 for p in me.polygons)
drawn = lambda top: sum(tris(o.data) for o in top.children_recursive if o.type == "MESH")
root = empty(KEY)
lod = [empty(f"LOD{i}", root) for i in range(3)]

# ---------------------------------------------------------------- ground
fc = Frame(CORE, 1536 if DRAFT else 4096)
day, night, rough, h = paint(fc)
half = lambda a, k: a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, *a.shape[2:]).mean((1, 3))
say("core painted")
k = 1 if DRAFT else 2
small = Frame(CORE, fc.n // k)
mesh_h = np.zeros((small.n, small.n), F32)                    # what the mesh already shows, so the normal map only adds the rest
ii = np.searchsorted(LINES, small.a, side="right") - 1
ff = ((small.a - LINES[ii]) / (LINES[ii + 1] - LINES[ii])).astype(F32)
row = GZ[:, ii] * (1 - ff) + GZ[:, ii + 1] * ff
mesh_h = row[ii] * (1 - ff[:, None]) + row[ii + 1] * ff[:, None]
detail = half(h, k) - mesh_h + 2.2 * (grain(small, 60, 85) + .5 * grain(small, 28, 86)) * smooth(.4, .9, half(rough, k)) * (1 if SETTING != "ice" else .6)
dy, dx = np.gradient(detail, small.px)
nm = np.stack([-dx, -dy, np.ones_like(dx)], -1)
nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
orm = lambda r: np.stack([np.zeros_like(r), r, np.zeros_like(r)], -1)
ground_core = material(KEY + " ground", image(KEY + "_ground_day", day, quality=86), glow=image(KEY + "_ground_lights", night, quality=86), strength=4.5,
                       normal=image(KEY + "_ground_normal", nm * .5 + .5, data=True, quality=90), orm=image(KEY + "_ground_surface", orm(half(rough, k * 2)), data=True, quality=90))
del day, night, nm, detail
fw = Frame(HALF, 1024 if DRAFT else 2048)
day, night, rough, _ = paint(fw, bake=True)
far = (np.abs(fw.x / HALF) ** 4 + np.abs(fw.y / HALF) ** 4) ** .25 + .05 * F32(1) * (fbm(fw.x, fw.y, 4000, 88, 4))
fade = smooth(.985, .80, far)
fade[[0, -1], :] = fade[:, [0, -1]] = 0
flat_day, flat_night = half(day, 2), half(night, 2)
flat_fade = half(fade, 2)
inside = (np.maximum(np.abs(fw.x), np.abs(fw.y)) < CORE - 1200)
edge_day = np.where(inside[..., None], PAL["low"], day)
ground_rim = material(KEY + " ground edge", image(KEY + "_edge_day", edge_day, fade), glow=image(KEY + "_edge_lights", night * fade[..., None]), strength=4.5, alpha=True,
                      orm=image(KEY + "_edge_surface", orm(half(rough, 4)), data=True))
flat_mat = material(KEY + " flat", image(KEY + "_flat_day", flat_day, flat_fade), glow=image(KEY + "_flat_lights", flat_night * flat_fade[..., None]), strength=4.5, alpha=True,
                    orm=image(KEY + "_flat_surface", orm(half(rough, 4)), data=True))
say("edge painted")


def ground_mesh(name, step, part, mat, z=None):
    ln = LINES[::step]
    n = len(ln)
    u, v = np.meshgrid(ln, ln)
    zz = GZ[::step, ::step] if z is None else np.full((n, n), z)
    j, i = np.mgrid[0:n - 1, 0:n - 1]
    core = (np.abs((ln[i] + ln[i + 1]) / 2) < CORE) & (np.abs((ln[j] + ln[j + 1]) / 2) < CORE)
    corner = (np.abs((ln[i] + ln[i + 1]) / 2 / HALF) ** 4 + np.abs((ln[j] + ln[j + 1]) / 2 / HALF) ** 4) ** .25
    pick = {"core": core, "rim": ~(core & (np.maximum(np.abs(ln[i] + ln[i + 1]), np.abs(ln[j] + ln[j + 1])) / 2 < CORE - (CORE * 2 / fine * step) * .9)) & (corner < 1.06), "all": np.ones_like(core)}[part]
    a = (j * n + i)[pick]
    faces = np.stack([a, a + 1, a + n + 1, a + n], 1)
    if part == "rim":                                         # one row tucked under the core hides the seam
        near = np.maximum(np.abs(u), np.abs(v))
        zz = zz - 8 * (near < CORE - 1)
    ids, back = np.unique(faces, return_inverse=True)
    faces = back.reshape(faces.shape)
    co = np.stack([u.ravel(), v.ravel(), zz.ravel()], 1)[ids].astype(F32)
    gy, gx = np.gradient(zz.astype(float), ln, ln)
    nr = np.stack([-gx.ravel(), -gy.ravel(), np.ones(n * n)], 1)[ids]
    nr /= np.linalg.norm(nr, axis=1)[:, None]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel().astype(np.int32))
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    size = CORE if part == "core" else HALF
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", ((co[faces.ravel(), :2] + size) / (2 * size)).astype(F32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.normals_split_custom_set_from_vertices(nr.tolist())
    me.materials.append(mat)
    return me


for i, step in ((0, 1), (1, 2 if DRAFT else 4)):
    place(f"LOD{i}_Ground", ground_mesh(f"Ground_{i}", step, "core", ground_core), lod[i])
    place(f"LOD{i}_Ground_Edge", ground_mesh(f"Ground_Edge_{i}", step, "rim", ground_rim), lod[i])
me = bpy.data.meshes.new("Flat_Tile")
me.from_pydata([(-HALF, -HALF, 0), (HALF, -HALF, 0), (HALF, HALF, 0), (-HALF, HALF, 0)], [], [(0, 1, 2, 3)])
me.uv_layers.new(name="UVMap").data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
me.materials.append(flat_mat)
place("LOD2_Flat_Tile", me, lod[2])


# ---------------------------------------------------------------- landmarks
class Api:
    """What a landmark file gets. See 'Landmark file' at the top of this tool."""
    Geo, ring, rect, palette = Geo, staticmethod(ring), staticmethod(rect), PAL
    ground, swatches = staticmethod(ground), (*WALLS, *SWATCHES)

    def __init__(self, lm):
        self.lm, self.rng = lm, np.random.default_rng(SEED + 90)
        self.z = float(ground(*lm["at"]))
        self.nodes = [empty(f"LOD{i}_Landmark_{slug(lm['name'])}", lod[i]) for i in (0, 1)]
        for o in self.nodes:
            o.location, o.rotation_euler = (*lm["at"], self.z), (0, 0, math.radians(lm["angle"]))

    def material(self, name, color, metal=0., rough=.5, glow=None, strength=3.0, alpha=None):
        name = f"{KEY} {name}"
        if name not in CUSTOM:
            CUSTOM[name] = material(name, color, rough, metal, glow, strength, alpha)
        return CUSTOM[name]

    def add(self, name, shape, at=(0, 0, 0), angle=0., scale=(1, 1, 1), material=None, far=True):
        """shape is a Geo or a bmesh, in metres around the landmark's centre with the ground at z = 0; far also shows it in LOD1."""
        me = shape
        if isinstance(shape, Geo):
            me = shape.mesh(name, material)
        elif not isinstance(shape, bpy.types.Mesh):
            me = bpy.data.meshes.new(name)
            if not shape.loops.layers.uv:                     # plain bmesh faces take a color swatch by material index
                uv = shape.loops.layers.uv.new("UVMap")
                for f in shape.faces:
                    x, y, w, h = CELL[self.cells[f.material_index % len(self.cells)]]
                    for n, l in enumerate(f.loops):
                        a = 2 * math.pi * n / len(f.loops)
                        l[uv].uv = (x + w * (.5 + .3 * math.cos(a)), y + h * (.5 + .3 * math.sin(a)))
                    f.material_index = 0
            shape.to_mesh(me)
            me.materials.append(material or CITY_MAT)
        for i in range(2 if far else 1):
            place(f"LOD{i}_{slug(self.lm['name'])}_{name}", me, self.nodes[i], *at, angle, scale)
        return me

    cells = ("stone_a", "stone_b", "stone_c", "accent", "glow", "metal", "dark", "lamp")


def simple_landmark(api, lm):
    g, r, h = Geo(SEED), lm["r"], lm["h"]
    s = lm["shape"]
    if s == "spire":
        g.lathe([(r * .9, 0), (r * .9, 12), (r * .8, 14)], 24, wall="stone_a", cap="paved")
        g.lathe([(r * .42, 14), (r * .22, h * .14), (r * .13, h * .5), (r * .055, h * .86)], 12, wall="glass", cap="accent")
        g.lathe([(r * .10, h * .86), (r * .13, h * .89), (r * .10, h * .92)], 12, wall="glow", cap="accent")
        g.lathe([(r * .02, h * .92), (.01, h)], 6, wall="metal", cap=None)
        for i in range(6):
            a = i * math.pi / 3
            g.beam([(math.cos(a) * r * .75, math.sin(a) * r * .75, 14), (math.cos(a) * r * .35, math.sin(a) * r * .35, h * .16), (math.cos(a) * r * .12, math.sin(a) * r * .12, h * .34)], 12, 10, "stone_a", "stone_a")
    elif s == "dome":
        g.lathe([(r, 0), (r, h * .22), (r * .92, h * .26)], 32, wall="wall_a", cap="paved")
        g.dome(r * .86, h * .66, 0, 0, h * .26, 32, 7, "accent")
        g.lathe([(r * .10, h * .9), (r * .10, h * .97), (.01, h)], 12, wall="glow", cap=None)
        for i in range(12):
            a = i * math.pi / 6
            g.box(22, 22, h * .42, math.cos(a) * r, math.sin(a) * r, angle=a, wall="stone_a", cap="accent", top=.6)
    elif s == "arch":
        w, d = r * 1.5, r * .34
        for x in (-1, 1):
            g.box(r * .42, d, h * .80, x * (w / 2 - r * .21), 0, wall="wall_a", cap="roof_a", top=.94)
            g.box(8, d * 1.04, h * .74, x * (w / 2 - r * .45), 0, wall="glow", cap="glow")
        g.box(w * 1.06, d * 1.1, h * .20, 0, 0, h * .80, wall="wall_b", cap="roof_a")
        g.face([(-w * .5, -d * .3, h * .80), (-w * .5, d * .3, h * .80), (w * .5, d * .3, h * .80), (w * .5, -d * .3, h * .80)], "glow")
        g.box(w * .9, d * .4, 10, 0, 0, h, wall="accent", cap="accent")
    elif s == "ring":
        t = np.linspace(0, 2 * math.pi, 49)
        rows = [[((r * .8 + r * .1 * math.cos(b)) * math.cos(a), r * .09 * math.sin(b), h * .5 + (h * .5 - r * .1 + r * .1 * math.cos(b)) * math.sin(a)) for b in np.arange(8) * math.pi / 4] for a in t]
        g.loft(rows, "accent", None, True)
        for x in (-1, 1):
            g.box(r * .34, r * .5, h * .34, x * r * .8, 0, wall="stone_a", cap="stone_a", top=.6)
    elif s == "pyramid":
        n = 6
        for i in range(n):
            k = 1 - i / (n + .3)
            g.box(r * 1.4 * k, r * 1.4 * k, h * .9 / n, 0, 0, i * h * .9 / n, wall="wall_a", cap="accent" if i % 2 else "roof_a", top=.93)
        g.lathe([(r * .1, h * .9), (.01, h)], 4, wall="glow", cap=None, soft=False)
    elif s == "monolith":
        g.box(r * 1.3, r * 1.0, 16, wall="stone_a", cap="paved")
        g.loft([rect(r * .5, r * .22, 16), rect(r * .44, r * .19, h * .8), rect(r * .22, r * .16, h, r * .1)], "wall_a", "roof_a")
        g.box(5, r * .235, h * .72, 0, 0, 30, wall="glow", cap="glow")
    else:
        sys.exit(f"{lm['name']}: shape must be spire, dome, arch, ring, pyramid, monolith or custom")
    api.add("main", g)


custom = None
path = os.path.join(HERE, spec.get("landmark_file", os.path.splitext(os.path.basename(SPEC_PATH))[0] + "_landmarks.py"))
if os.path.exists(path):
    it = importlib.util.spec_from_file_location("landmarks", path)
    custom = importlib.util.module_from_spec(it)
    sys.dont_write_bytecode = True
    it.loader.exec_module(custom)
for m in landmarks:
    api = Api(m)
    if m["shape"] == "custom":
        fn = getattr(custom, slug(m["name"]), None)
        if fn is None:
            sys.exit(f"{path} needs a function {slug(m['name'])}(api, landmark)")
        fn(api, m)
    else:
        simple_landmark(api, m)
if hasattr(custom, "extras"):                                 # anything else the culture wants to add
    custom.extras(Api(dict(name="extras", at=np.zeros(2), r=1, h=1, angle=0, shape="custom", island=False, note="")))

# ---------------------------------------------------------------- spaceport, bridges, harbor
SHIPS = spec.get("ships", "arrow")
q = np.random.default_rng(SEED + 95)
for i in (0, 1):
    node = empty(f"LOD{i}_Spaceport_{slug(port['name'])}", lod[i])
    g = Geo(SEED + 3)
    z = float(ground(*pc))
    if port["style"] == "star":
        g.lathe([(pr * .20, 0), (pr * .20, 26), (pr * .15, 34)], 24, wall="glass", cap="roof_a")
        g.lathe([(pr * .05, 34), (pr * .035, 150), (pr * .07, 165), (pr * .07, 185), (pr * .03, 192)], 12, wall="wall_a", cap="accent")
        for k in range(outer):
            a = 2 * math.pi * k / outer + pa
            g.box(pr * .14, 24, 14, math.cos(a) * pr * .25, math.sin(a) * pr * .25, angle=a, wall="glass", cap="roof_a")
    elif port["style"] == "platforms":
        for x, y, r_ in pads[1:]:
            j = min(((math.hypot(x - a, y - b), a, b) for a, b, _ in pads if (a, b) != (x, y) and math.hypot(a - pc[0], b - pc[1]) < math.hypot(x - pc[0], y - pc[1])), default=None)
            if j:
                g.beam([(x - pc[0], y - pc[1], 52), (j[1] - pc[0], j[2] - pc[1], 52)], 16, 5, "stone_a", "paved")
    for x, y, w, d, hh, a in sheds:
        g.box(w, d, hh, x - pc[0], y - pc[1], angle=a, wall="glass", cap="roof_a")
    if port["style"] in ("grid", "field"):
        x, y = local(pr * .60, -pr * .74 if port["style"] == "grid" else 0) - pc
        g.lathe([(16, 0), (11, 120), (24, 135), (24, 150)], 10, x, y, wall="wall_b", cap="accent")
    if g.f:
        place(f"LOD{i}_Spaceport_Terminal", g.mesh(f"Terminal_{i}"), node, *pc, z)
    if i:
        continue
    pad = Geo(5)
    n = 24
    if port["style"] == "pits":
        pad.loft([ring(1.16, n, 0), ring(1.05, n, 34), ring(.97, n, 34)], "stone_b", None)
        pad.loft([ring(.97, n, 34), ring(.93, n, 3)], "dark", "pad")
        pad.loft([ring(1.05, n, 34.5), ring(.98, n, 35.5)], "glow", None)
    else:
        top = 55 if port["style"] == "platforms" else 5
        if top > 9:
            pad.loft([ring(.24, 10, -30), ring(.20, 10, top - 14)], "stone_b", None)
            pad.loft([ring(.24, n, top - 14), ring(1.0, n, top - 5)], "stone_b", None)
        pad.loft([ring(1.02, n, top - 7), ring(1.0, n, top)], "stone_a", "pad")
        pad.loft([ring(.88, n, top + .6), ring(.80, n, top + .7)], "glow", None)
        pad.loft([ring(.30, n, top + .6), ring(.26, n, top + .7)], "accent", None)
    pad = pad.mesh("Landing_Pad")
    ship_mesh = [make_ship(SHIPS, 1).mesh("Ship_" + SHIPS)]
    top = {"pits": 3, "platforms": 55}.get(port["style"], 5)
    spots = []
    for k, (x, y, r_) in enumerate(pads):
        zz = z if port["style"] != "platforms" else max(2, float(ground(x, y)))
        place(f"LOD0_LandingPad_{k + 1:02d}", pad, node, x, y, zz, 0, (r_, r_, 1))
        spots.append(dict(name=f"LandingPad_{k + 1:02d}", position=[x, y, zz + top], radius_m=r_, occupied=bool(docked[k])))
        if docked[k]:
            size = min(r_ * 1.6, 260) / 100 * q.uniform(.62, 1.0)
            place(f"LOD0_Ship_{k + 1:02d}", ship_mesh[0], node, x, y, zz + top, math.atan2(y - pc[1], x - pc[0]) + math.pi / 2 if port["style"] != "grid" else pa, (size,) * 3)

crossings = []
for i in (0, 1):
    node = empty(f"LOD{i}_Bridges", lod[i])
    for k, (span, width) in enumerate(bridges):
        length = float(np.hypot(*np.diff(span, axis=0).T).sum())
        line = resample(span, max(60, length / 24) if i == 0 else max(150, length / 6))
        c = line[len(line) // 2]
        t = np.linspace(0, 1, len(line))
        ends = [float(ground(*span[0])) + 3, float(ground(*span[-1])) + 3]
        rise = min(38, length * .05)
        z = np.interp(t, [0, 1], ends) + rise * np.sin(np.pi * t)
        p = np.column_stack([line - c, z])
        g = Geo(7)
        g.beam(p, width + 6, 6, "stone_a", "street")
        if i == 0:
            g.beam(p + (0, 0, 1.2), 3, 1, "lamp", "lamp")
            for a in np.arange(130, length - 100, 160):
                x, y, zz = (np.interp(a / length, t, p[:, d]) for d in range(3))
                g.box(12, 12, zz + 24, x, y, -24, wall="stone_b", cap="stone_b")
        if length > 330:
            tall_ = float(np.clip(length * .20, 70, 190))
            for a in np.linspace(0, 1, max(1, round(length / 700)) + 2)[1:-1]:
                x, y, zz = (np.interp(a, t, p[:, d]) for d in range(3))
                d = np.array([np.interp(min(1, a + .02), t, p[:, 0]) - np.interp(max(0, a - .02), t, p[:, 0]), np.interp(min(1, a + .02), t, p[:, 1]) - np.interp(max(0, a - .02), t, p[:, 1])])
                d /= np.hypot(*d)
                s = np.array([-d[1], d[0]]) * (width / 2 + 7)
                for sg in (-1, 1):
                    g.loft([rect(14, 14, zz - 24, x + s[0] * sg, y + s[1] * sg, math.atan2(d[1], d[0])), rect(8, 8, zz + tall_, x + s[0] * sg * .15, y + s[1] * sg * .15, math.atan2(d[1], d[0]))], "stone_a", "glow")
                    reach = min(length / max(1, round(length / 700)) * .42, 330)
                    for f in (.45, 1.0) if i == 0 else (1.0,):
                        e = np.array([x + d[0] * reach * f * sg, y + d[1] * reach * f * sg, zz])
                        u, v = np.array([x, y, zz + tall_ * (.7 + .28 * f)]), np.array([s[0], s[1], 0]) / (width / 2 + 7) * 1.6
                        g.loft([[e - v, e + v, e + (0, 0, 3)], [u - v, u + v, u + (0, 0, 3)]], "metal", None)
        place(f"LOD{i}_Bridge_{k + 1:02d}", g.mesh(f"Bridge_{k + 1:02d}_{i}"), node, *c, 0)
        if i == 0:
            crossings.append(dict(name=f"Bridge_{k + 1:02d}", position=[*c, float(z.max())], length_m=round(length)))

if piers or moles:
    node = empty("LOD0_Harbor", lod[0])
    pier = Geo(8)
    pier.box(1, 1, 7, z=-3, wall="stone_b", cap="paved")
    for x in (-.32, -.05, .22):
        pier.box(.17, .42, 14, x, 0, 4, wall="stone_a", cap="roof_c")
    pier = pier.mesh("Pier")
    boat = Geo(9)
    boat.loft([[(-.5, -.04, 0), (.36, -.07, 0), (.5, 0, 0), (.36, .07, 0), (-.5, .04, 0)], [(-.5, -.07, 9), (.36, -.075, 9), (.52, 0, 12), (.36, .075, 9), (-.5, .07, 9)]], "ship_dark", "pale")
    boat.loft([rect(.16, .10, 9, -.36, 0), rect(.13, .08, 26, -.36, 0)], "ship", "lamp")
    for k in range(3):
        boat.box(.13, .11, 7, -.18 + k * .16, 0, 9, wall=("accent", "stone_b", "stone_c")[k], cap=("accent", "roof_b", "stone_c")[k])
    boat = boat.mesh("Vessel")
    for k, (x, y, length, w, a) in enumerate(piers):
        place(f"LOD0_Pier_{k + 1:02d}", pier, node, x, y, 2, a, (length, w, 1))
    for k, (x, y, a, length, sailing) in enumerate(vessels):
        place(f"LOD0_Vessel_{k + 1:02d}", boat, node, x, y, 0, a, (length, length, length / 200))
    for k, line in enumerate(moles):
        g = Geo(10)
        p = np.column_stack([resample(line, 70), np.full(len(resample(line, 70)), 9.)])
        g.beam(p, 26, 14, "rock", "paved")
        g.lathe([(14, 5), (10, 40), (13, 42), (13, 50)], 8, p[-1, 0], p[-1, 1], wall="stone_a", cap="glow")
        place(f"LOD0_Breakwater_{k + 1}", g.mesh(f"Breakwater_{k + 1}"), node)

if LAYOUT == "domes":
    glass = material(KEY + " dome glass", (.55, .75, .85), .08, 0, LA * .30, .12, float(opt("dome_alpha", .16)))
    for i in (0, 1):
        g = Geo(11)
        g.dome(1, .42, n=32 if i == 0 else 16, rings=6 if i == 0 else 3, wall="glass")
        skin = g.mesh(f"Dome_Glass_{i}", glass)
        g = Geo(12)
        g.loft([ring(1.05, 32, 0), ring(1.02, 32, .025), ring(.985, 32, .025)], "stone_a", None)
        t = np.linspace(0, math.pi / 2, 8)
        for a in np.arange(10) * math.pi / 5 if i == 0 else []:
            g.beam([(math.cos(b) * math.cos(a) * 1.004, math.cos(b) * math.sin(a) * 1.004, .422 * math.sin(b)) for b in t[:-1]], .016, .004, "stone_a", "pale")
        frame = g.mesh(f"Dome_Frame_{i}")
        for k, c in enumerate(CLUSTERS):
            z = float(ground(*c["at"])) - 4
            for part, me in (("Frame", frame), ("Glass", skin)):
                place(f"LOD{i}_Dome_{k + 1:02d}_{part}", me, lod[i], *c["at"], z, k * .4, (c["r"],) * 3)

# ---------------------------------------------------------------- city blocks, nearest the budget
BUDGET = int(spec.get("triangle_budget", 385000) * (.45 if DRAFT else 1))
left = BUDGET - drawn(lod[0])
groups = [empty(f"LOD0_District_{slug(d['name'])}", lod[0]) for d in districts] + [empty("LOD0_District_towns", lod[0])]
library, simple = {}, Geo(13)
order = [i for i in np.argsort(-(tall * (.4 + dens) + 30 * dens)) if not is_park[i]]
built = 0
for i in order:
    fam, t = family[i], int(tier[i])
    key = (fam, t, int(seed_of[i]) % (3 if DRAFT else 6))
    if key not in library:
        g = make_block(fam, t, SEED * 100 + key[2])
        library[key] = (g.mesh(f"Block_{fam}_{('low', 'mid', 'tall')[t]}_{key[2] + 1}"), g.tris)
    me, count = library[key]
    if left < count:
        break
    left -= count
    x, y, a, w, d = B[i]
    c, k = math.cos(a), math.sin(a)
    ez = [float(ground(x + u * w * c - v * d * k, y + u * w * k + v * d * c)) for u, v in ((-.45, -.45), (.45, -.45), (.45, .45), (-.45, .45), (0, 0))]
    z = min(ez) - .5
    lo, hi = STRETCH.get(fam, (.55, 1.6))
    s = float(np.clip((tall[i] + max(ez) - z) / NOMINAL[t], lo, hi))
    flip = math.pi * (int(seed_of[i]) >> 9 & 1)
    place(f"{districts[home[i]]['name'] if home[i] < len(districts) else 'Town'}_{fam}_{built:04d}", me, groups[home[i]], x, y, z, a + flip, (w / BW, d / BD, s))
    if tall[i] > .16 * HIGH or i % 3 == 0:                    # LOD1: one plain shape per block, all in one mesh
        hh = NOMINAL[t] * s * (.78 if t else .6)
        top = .3 if fam in ("spires", "domes", "vents", "mounds") else .55 if fam in ("stepped", "facets", "blades") else .9
        if t == 2 and fam in ("towers", "blades", "spires"):
            w, d = w * .5, d * .55
        simple.loft([rect(w * .82, d * .8, z, x, y, a), rect(w * .82 * top, d * .8 * top, z + hh, x, y, a)], ("stone_a", "stone_b", "stone_c")[i % 3], ("roof_a", "roof_b", "roof_c")[i % 3])
    built += 1
if simple.f:
    place("LOD1_Buildings", simple.mesh("Buildings_Simple"), lod[1])
say(f"{built} of {len(order)} blocks modelled from {len(library)} shared meshes; the rest are painted on the ground")

# ---------------------------------------------------------------- write the files
cap = {"lat": spec.get("lat"), "lon": spec.get("lon")}
world = None
sysfile = os.path.join(HERE, spec.get("system_data", "../home-system/system_data.json"))
if os.path.exists(sysfile):
    sd = json.load(open(sysfile, encoding="utf-8"))
    world = sd["home"]
    found_ = next((c for c in sd.get("cities", []) if c.get("capital")), None)
    if found_ and cap["lat"] is None:
        cap = {"lat": found_["lat"], "lon": found_["lon"]}
if cap["lat"] is None:
    print("NOTE no latitude or longitude: give system_data, or lat and lon, in the spec")
bpy.ops.object.select_all(action="DESELECT")
for o in (root, *root.children_recursive):
    o.select_set(True)
glb = os.path.join(HERE, "capital.glb")
counts = [drawn(p) for p in lod]
for me in bpy.data.meshes:
    if "drawn" in me:
        del me["drawn"]
bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_animations=False, export_image_format="AUTO", export_yup=True)
size = os.path.getsize(glb) / 1e6
gl = lambda p: [round(float(p[0]), 1), round(float(p[2]) if len(p) > 2 else 0, 1), round(-float(p[1]), 1)]


def pin(p):
    """Position in glTF axes, plus latitude and longitude on the home world."""
    out = {"position": gl(p)}
    if cap["lat"] is not None and world:
        r = next((b["radius_km"] for b in _bodies(sd) if b["name"] == world), 6371) * 1000
        out["lat"] = round(cap["lat"] + math.degrees(p[1] / r), 5)
        out["lon"] = round(cap["lon"] + math.degrees(p[0] / r / math.cos(math.radians(cap["lat"]))), 5)
    return out


def _bodies(sd):
    for p_ in sd["planets"]:
        yield p_
        yield from p_["moons"]


data = {
    "name": spec["name"], "world": world, "latitude_deg": cap["lat"], "longitude_deg": cap["lon"], "model": "capital.glb", "units": "metres",
    "tile_size_m": TILE, "city_radius_m": RADIUS, "highest_point_m": round(float(max(GZ.max(), tall.max())), 1), "layout": LAYOUT, "setting": SETTING,
    "axes": "glTF axes: +Y up, north is -Z, east is +X, origin at sea level in the city center. Put the origin on the planet's surface at the latitude and longitude above.",
    "levels_of_detail": {"LOD0": {"triangles": counts[0], "use": "telescope and low orbit"}, "LOD1": {"triangles": counts[1], "use": "whole city in view"}, "LOD2": {"triangles": counts[2], "use": "distant, flat picture"},
                         "note": "All three sit in the file at once, on top of each other. Show exactly one of the nodes LOD0, LOD1 and LOD2."},
    "night_lights": {"how": "Every material's emissive channel is the night layer. Multiply it by 0 in daylight and 1 at night, blending through dusk.",
                     "materials": sorted(m.name for m in bpy.data.materials if m.use_nodes and m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value > 0), "color_linear": LA.tolist()},
    "landmarks": [{"name": m["name"], **pin((*m["at"], float(ground(*m["at"])))), "radius_m": m["r"], "height_m": m["h"], "node": f"LOD0_Landmark_{slug(m['name'])}", "about": m["note"]} for m in landmarks],
    "spaceport": {"name": port["name"], **pin((*pc, float(ground(*pc)))), "radius_m": pr, "pads": [{**p_, **pin(p_["position"]), "radius_m": round(p_["radius_m"], 1)} for p_ in spots]},
    "districts": [{"name": d["name"], "kind": d["kind"], **pin((*d["at"], float(ground(*d["at"])))), "blocks": int((home == i).sum())} for i, d in enumerate(districts)],
    "parks": [{"name": g_["name"], **pin((*g_["at"], float(ground(*g_["at"])))), "size_m": g_["size"].tolist()} for g_ in greens],
    "towns": [{"name": t_["name"], **pin((*t_["at"], float(ground(*t_["at"])))), "radius_m": round(t_["r"])} for t_ in towns],
    "bridges": [{**b_, "position": gl(b_["position"])} for b_ in crossings],
}
json.dump(data, open(os.path.join(HERE, "capital_data.json"), "w", encoding="utf-8"), indent=1, default=float)
say(f"MODEL {size:.1f} MB, triangles LOD0 {counts[0]:,} LOD1 {counts[1]:,} LOD2 {counts[2]}")
for name, ok in ((f"file is {size:.0f} MB, over 40", size <= 40), (f"LOD0 draws {counts[0]:,} triangles, over 400,000", counts[0] <= 400000)):
    if not ok:
        print("PROBLEM", name)
want = (len([o for o in root.children_recursive if o.type == "MESH"]), counts)
names = {o.name for o in root.children_recursive}

# ---------------------------------------------------------------- check the file by loading it again, then take the pictures from it
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=glb)
root = next(o for o in bpy.data.objects if o.parent is None)
lod = [bpy.data.objects[f"LOD{i}"] for i in range(3)]
got = (len([o for o in root.children_recursive if o.type == "MESH"]), [drawn(p) for p in lod])
lost = names - {o.name for o in root.children_recursive}
broken = [i_.name for i_ in bpy.data.images if i_.size[0] == 0]
print("RELOAD", "OK" if got == want and not lost and not broken else f"PROBLEM wanted {want}, got {got}, lost {sorted(lost)[:5]}, broken {broken}", f"{got[0]} mesh nodes, {len(bpy.data.meshes)} meshes, {len(bpy.data.materials)} materials", flush=True)
if "noviews" in OPTS:
    sys.exit(0)

root.scale = (.001,) * 3                                      # pictures are taken in kilometres
for p in lod[1:]:
    for o in (p, *p.children_recursive):
        o.hide_render = True
wideF = Frame(75000, 1024 if DRAFT else 2048)
day, night, rough, h = paint(wideF, city=False)
land = material("Surroundings", image("surroundings", day), glow=image("surroundings_lights", night), strength=4.5, orm=image("surroundings_surface", orm(half(rough, 2)), data=True))
n = 260
ax = np.linspace(-75000, 75000, n)
u, v = np.meshgrid(ax, ax)
z = wideF.at(h, u, v) - 12 - 260 * (np.maximum(np.abs(u), np.abs(v)) < CORE * 1.06)
me = bpy.data.meshes.new("Surroundings")
j, i = np.mgrid[0:n - 1, 0:n - 1]
a = (j * n + i).ravel()
me.from_pydata(np.stack([u.ravel(), v.ravel(), z.ravel()], 1) / 1000, [], np.stack([a, a + 1, a + n + 1, a + n], 1).tolist())
uv = me.uv_layers.new(name="UVMap")
idx = np.empty(len(me.loops), np.int32)
me.loops.foreach_get("vertex_index", idx)
uv.data.foreach_set("uv", np.stack([u.ravel()[idx] / 150000 + .5, v.ravel()[idx] / 150000 + .5], 1).astype(F32).ravel())
me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
me.materials.append(land)
scene.collection.objects.link(bpy.data.objects.new("Surroundings", me))

world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
sky = world.node_tree.nodes["Background"]
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
scene.collection.objects.link(sun)
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 16 if DRAFT else 48
scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Medium High Contrast"
scene.render.resolution_x, scene.render.resolution_y = (800, 450) if DRAFT else (1600, 900)
scene.use_nodes = True
nt = scene.node_tree
glare = nt.nodes.new("CompositorNodeGlare")
glare.glare_type, glare.quality = "BLOOM", "HIGH"
for name, value in (("Threshold", 1.0), ("Strength", .28), ("Size", .35)):
    glare.inputs[name].default_value = value
nt.links.new(nt.nodes["Render Layers"].outputs["Image"], glare.inputs[0])
nt.links.new(glare.outputs[0], nt.nodes["Composite"].inputs[0])
lit = [(m_.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"], m_.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value) for m_ in bpy.data.materials if m_.use_nodes and "Principled BSDF" in m_.node_tree.nodes]
OUT = os.path.abspath(os.path.join(HERE, spec["renders"])) if "renders" in spec else (os.path.join(HERE, "..", "renders") if os.path.isdir(os.path.join(HERE, "..", "renders")) else os.path.join(HERE, "renders"))
os.makedirs(OUT, exist_ok=True)


def shot(name, target, width, azimuth, elevation, lens=85, dark=False, sun_at=None, level=0):
    """width: kilometres across the middle of the picture; azimuth: compass direction the camera looks from, counted from east."""
    for i, p in enumerate(lod):
        for o in p.children_recursive:
            o.hide_render = i != level
    for s, v in lit:
        s.default_value = v * (opt("lights.exposure", 1.0) if dark else 0)
    glare.mute = not dark
    sky.inputs["Color"].default_value = (.68, .80, 1, 1)
    sky.inputs["Strength"].default_value = .012 if dark else .22
    az, el = sun_at or (azimuth + 40, 42)
    s = Vector((math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    sun.rotation_euler = s.to_track_quat("Z", "Y").to_euler()
    sun.data.energy, sun.data.angle, sun.data.color = (.05, .02, (.6, .75, 1)) if dark else (5.4, .01, spec.get("sun_color", (1, .95, .87)))
    d = width * lens / 36
    e = Vector((math.cos(math.radians(azimuth)) * math.cos(math.radians(elevation)), math.sin(math.radians(azimuth)) * math.cos(math.radians(elevation)), math.sin(math.radians(elevation))))
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = lens, d / 100, d * 20
    cam.location = Vector(target) + e * d
    cam.rotation_euler = e.to_track_quat("Z", "Y").to_euler()
    scene.render.filepath = os.path.join(OUT, name + ("_draft" if DRAFT else "") + ".png")
    bpy.ops.render.render(write_still=True)
    say("picture", scene.render.filepath)


up = lambda p, z=0: (p[0] / 1000, p[1] / 1000, (float(ground(*p)) + z) / 1000)
default = opt("terrain.sea_deg", 200) if SETTING == "coast" else 250
v = {k: dict(spec.get("views", {}).get(k, {})) for k in VIEWS}
mark = landmarks[0] if landmarks else dict(at=centers[0]["at"], r=400, h=HIGH)
settings = {
    "orbit": ("50_capital_orbit", dict(target=(0, 0), width_km=TILE / 1000 * .98, azimuth=default + 20, elevation=62)),
    "telescope": ("51_capital_telescope", dict(target=centers[0]["at"] / 1000, width_km=RADIUS / 1000 * .75, azimuth=default + 20, elevation=33, lens=200)),
    "night": ("52_capital_night", dict(target=(0, 0), width_km=TILE / 1000 * .80, azimuth=default + 20, elevation=62)),
    "landmark": ("53_capital_landmark", dict(target=mark["at"] / 1000, width_km=max(mark["r"] * 6, mark["h"] * 3.2) / 1000, azimuth=default + 40, elevation=24, lens=200, height_m=mark["h"] * .4)),
}
for k in VIEWS:
    if OPTS & set(VIEWS) and k not in OPTS:
        continue
    name, s = settings[k]
    s = {**s, **v[k]}
    shot(name, up(np.array(s["target"], float) * 1000, s.get("height_m", 0)), s["width_km"], s["azimuth"], s["elevation"], s.get("lens", 85), k == "night" or s.get("night", False), s.get("sun"), s.get("lod", 0))
say("CAPITAL DONE", spec["name"])
