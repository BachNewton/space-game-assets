"""Shared star system generator: checks the physics, then builds explorable bodies and a data file.

    python star_system.py my_system.json                      physics check only, seconds, no Blender
    python run_blender.py star_system.py my_system.json       check, then build and render every body
    python build_system.py my_system.json                     the same, faster: paints first, so no Blender slot is held
    python run_blender.py star_system.py my_system.json Name  rebuild only the named bodies (plus "views" for renders)

The spec format is explained in universe-guide.md, section 7. Everything is written beside the spec:
system_data.json, bodies/<name>.glb and renders/25_system.png, 26_home_day.png, 27_home_night.png.
Bodies are spheres of radius 1 with north along +Z in Blender (+Y in glTF); radius_km in the data gives the true size.
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
PAINT = next((a[6:] for a in sys.argv if a.startswith('paint=')), None)
if PAINT:
    import world_detail as wd  # noqa: E402

try:
    import bpy
except ImportError:
    bpy = None

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
SPEC_PATH = os.path.abspath(args[0])
ONLY = {a for a in args[1:] if not a.startswith(('paint=', 'painted='))}
HERE = os.path.dirname(SPEC_PATH)
spec = json.load(open(SPEC_PATH, encoding="utf-8"))
SEED = spec.get("seed", 1)

G, AU, DAY = 6.674e-11, 1.496e11, 86400.0
SUN_M, SUN_R, EARTH_M, EARTH_R = 1.989e30, 6.957e8, 5.972e24, 6.371e6
SOLID = ("living", "ocean", "rock", "desert", "ice", "lava")
problems, notes = [], []


# ---------------------------------------------------------------- physics
def star_facts(s):
    m = s["mass_sun"]
    lum = s.get("luminosity_sun", .23 * m ** 2.3 if m < .43 else m ** 4 if m < 2 else 1.4 * m ** 3.5)
    rad = s.get("radius_sun", m ** .8 if m < 1 else m ** .57)
    temp = 5772 * (lum / rad ** 2) ** .25
    return {"name": s["name"], "mass_kg": m * SUN_M, "radius_km": rad * SUN_R / 1e3, "luminosity_sun": lum, "temperature_k": temp,
            "class": next(c for c, t in zip("OBAFGKM", (30000, 10000, 7500, 6000, 5200, 3700, 0)) if temp >= t),
            "habitable_zone_au": [.95 * math.sqrt(lum), 1.67 * math.sqrt(lum)], "lifetime_gyr": 10 * m / lum}


def default_radius(kind, m):
    if kind == "gas":
        return 11.0 * (m / 318) ** (.05 if m > 100 else .45)
    if kind == "icegiant":
        return 3.9 * (m / 15) ** .4
    return (m ** .27 if m >= 1 else m ** .30) * (1.18 if kind in ("ice", "ocean") else 1)


def body_facts(b, parent, star, rng, parent_body=None):
    m, r = b["mass_earth"], b.get("radius_earth") or default_radius(b["kind"], b["mass_earth"])
    a = b["orbit_km"] * 1e3 if parent_body else b["au"] * AU
    sun_a = parent_body["au"] if parent_body else b["au"]
    period = 2 * math.pi * math.sqrt(a ** 3 / (G * (parent + m * EARTH_M)))
    albedo = b.get("albedo", {"ice": .55, "gas": .34, "icegiant": .3, "living": .3, "ocean": .28, "lava": .1}.get(b["kind"], .2))
    warm = 278.5 * star["luminosity_sun"] ** .25 / math.sqrt(sun_a) * (1 - albedo) ** .25
    t = warm + b.get("greenhouse_k", 0) + b.get("tidal_heat_k", 0)
    lock = (parent_body is not None and a < 60 * (parent_body["mass_earth"] ** (1 / 3)) * 1e7) or (not parent_body and b["au"] < .5 * (star["mass_kg"] / SUN_M) ** (1 / 3) * .9)
    lock = b.get("tidally_locked", lock)
    return {"name": b["name"], "kind": b["kind"], "orbits": parent_body["name"] if parent_body else star["name"],
            "mass_kg": m * EARTH_M, "radius_km": r * EARTH_R / 1e3, "gravity_g": m / r ** 2, "density_kg_m3": 5514 * m / r ** 3,
            "escape_velocity_km_s": 11.19 * math.sqrt(m / r), "mean_temperature_c": t - 273.15,
            "orbit": {"semi_major_axis_km": a / 1e3, "eccentricity": b.get("ecc", .01), "inclination_deg": b.get("inclination_deg", round(rng.uniform(0, 2), 2)),
                      "ascending_node_deg": round(rng.uniform(0, 360), 1), "periapsis_deg": round(rng.uniform(0, 360), 1),
                      "mean_anomaly_deg": round(rng.uniform(0, 360), 1), "period_days": period / DAY},
            "tidally_locked": lock, "day_hours": period / 3600 if lock else b.get("day_hours", 24), "axial_tilt_deg": 0 if lock and not parent_body else b.get("tilt_deg", 0 if lock else 15),
            "rings": b.get("rings"), "moons": [], "model": f"bodies/{slug(b['name'])}.glb"}


def slug(name):
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")


def spacing(inner, outer, central):
    """Gap between neighbouring orbits in mutual Hill radii; 3.5 is the bare minimum, 8 is safe for ages."""
    a1, a2 = inner["orbit"]["semi_major_axis_km"], outer["orbit"]["semi_major_axis_km"]
    hill = ((inner["mass_kg"] + outer["mass_kg"]) / (3 * central)) ** (1 / 3) * (a1 + a2) / 2
    return (a2 * (1 - outer["orbit"]["eccentricity"]) - a1 * (1 + inner["orbit"]["eccentricity"])) / hill


def drift(planets, mass, orbits=400):
    """Integrates the planets' pull on each other and returns the largest fractional change in orbit size."""
    k = len(planets)
    if k < 2:
        return 0.0
    m = np.array([mass, *(p["mass_kg"] for p in planets)])
    x, v = np.zeros((k + 1, 3)), np.zeros((k + 1, 3))
    a0 = np.array([p["orbit"]["semi_major_axis_km"] * 1e3 for p in planets])
    for i, p in enumerate(planets):
        e, f = p["orbit"]["eccentricity"], math.radians(p["orbit"]["mean_anomaly_deg"])
        r = a0[i] * (1 - e * e) / (1 + e * math.cos(f))
        h = math.sqrt(G * (mass + p["mass_kg"]) / (a0[i] * (1 - e * e)))
        tilt = math.radians(p["orbit"]["inclination_deg"])
        turn = lambda q: np.array([q[0], q[1] * math.cos(tilt), q[1] * math.sin(tilt)])
        x[i + 1], v[i + 1] = turn((r * math.cos(f), r * math.sin(f))), turn((-h * math.sin(f), h * (e + math.cos(f))))
    v -= (m[:, None] * v).sum(0) / m.sum()

    def pull(x):
        d = x[None] - x[:, None]
        q = (d ** 2).sum(-1)
        np.fill_diagonal(q, np.inf)
        return G * (m[None, :, None] * d / q[..., None] ** 1.5).sum(1)

    dt = min(p["orbit"]["period_days"] for p in planets) * DAY / 60
    acc, worst = pull(x), 0.0
    for step in range(orbits * 60):
        v += acc * dt / 2
        x += v * dt
        acc = pull(x)
        v += acc * dt / 2
        if step % 200 == 0:
            r, w = x[1:] - x[0], v[1:] - v[0]
            a = 1 / (2 / np.linalg.norm(r, axis=1) - (w ** 2).sum(1) / (G * (mass + m[1:])))
            worst = max(worst, float(np.max(np.abs(a / a0 - 1))) if np.all(a > 0) else 9.9)
    return worst


rng = np.random.default_rng(SEED)
star = star_facts(spec["star"])
system = {"system": spec["system"], "star": star, "planets": [], "home": spec["home"],
          "how_to_use": "Distances in km, angles in degrees, times in days. Inclinations of planets are to the system plane, of moons to the "
                        "planet's equator. Mean anomaly is at time zero and grows by 360 degrees every period. Scale sizes and distances "
                        "separately if travel needs to feel shorter."}
planet_specs = sorted(spec["bodies"], key=lambda b: b["au"])
look_of, all_bodies = {}, []
for b in planet_specs:
    p = body_facts(b, star["mass_kg"], star, rng)
    hill = p["orbit"]["semi_major_axis_km"] * (1 - p["orbit"]["eccentricity"]) * (p["mass_kg"] / (3 * star["mass_kg"])) ** (1 / 3)
    look_of[b["name"]] = b
    all_bodies.append(p)
    for c in sorted(b.get("moons", []), key=lambda c: c["orbit_km"]):
        q = body_facts(c, p["mass_kg"], star, rng, b)
        look_of[c["name"]] = c
        all_bodies.append(q)
        p["moons"].append(q)
        roche = 2.44 * p["radius_km"] * (p["density_kg_m3"] / q["density_kg_m3"]) ** (1 / 3)
        if not roche * 1.1 < c["orbit_km"] < .4 * hill:
            problems.append(f"{c['name']}: orbit {c['orbit_km']:,.0f} km must lie between {roche * 1.1:,.0f} and {.4 * hill:,.0f} km")
        if q["mass_kg"] > 3e-4 * p["mass_kg"] and b["kind"] in ("gas", "icegiant"):
            notes.append(f"{c['name']} is unusually heavy for a moon that formed with {b['name']}; its history should say it was captured")
    for u, w in zip(p["moons"], p["moons"][1:]):
        if spacing(u, w, p["mass_kg"]) < 6:
            problems.append(f"{u['name']} and {w['name']} orbit too close together ({spacing(u, w, p['mass_kg']):.1f} mutual Hill radii, need 6)")
    if b.get("rings") and b["rings"]["outer"] > 2.6:
        problems.append(f"{b['name']}: rings reach {b['rings']['outer']} planet radii; beyond about 2.5 they would gather into moons")
    system["planets"].append(p)
for u, w in zip(system["planets"], system["planets"][1:]):
    gap = spacing(u, w, star["mass_kg"])
    if gap < 8:
        problems.append(f"{u['name']} and {w['name']} orbit too close together ({gap:.1f} mutual Hill radii, need 8)")
if spec.get("companion"):
    c = spec["companion"]
    system["companion"] = {**star_facts(c), "separation_au": c["separation_au"], "model": f"bodies/{slug(c['name'])}.glb"}
    if planet_specs[-1]["au"] > .25 * c["separation_au"]:
        problems.append(f"{c['name']} is too close: planets need to stay within a quarter of its {c['separation_au']} AU distance")
names = [b["name"] for b in all_bodies]
if len(set(map(slug, names + [star["name"]]))) != len(names) + 1:
    problems.append("every body needs a different name")
home = next((b for b in all_bodies if b["name"] == spec["home"]), None)
if home is None:
    sys.exit(f"home '{spec['home']}' is not one of the bodies")
low, high = spec.get("home_temperature_c", [-10, 35])
if not low <= home["mean_temperature_c"] <= high:
    problems.append(f"home averages {home['mean_temperature_c']:.0f} C, outside {low} to {high}; move it, or change its air (greenhouse_k) or tidal heat")
if not .3 <= home["gravity_g"] <= 2.2:
    problems.append(f"home gravity {home['gravity_g']:.2f} g is outside what walking people could live with")
if home["escape_velocity_km_s"] < 4.5:
    problems.append(f"home is too small to hold air (escape velocity {home['escape_velocity_km_s']:.1f} km/s, need 4.5)")
if star["lifetime_gyr"] < 2.5 and not spec["star"].get("settled_later"):
    problems.append(f"{star['name']} lives only {star['lifetime_gyr']:.1f} billion years, too short for people to evolve there")
if not problems:
    change = drift(system["planets"], star["mass_kg"])
    system["orbit_drift"] = change
    if change > .05:
        problems.append(f"orbits changed by {100 * change:.1f}% in the stability run; spread the planets out")
print(f"{spec['system']}: {star['class']}-type star, {star['temperature_k']:.0f} K, habitable zone {star['habitable_zone_au'][0]:.2f}-{star['habitable_zone_au'][1]:.2f} AU")
for b in all_bodies:
    print(f"  {'  - ' if b['orbits'] != star['name'] else ''}{b['name']} ({b['kind']}): {b['radius_km']:,.0f} km, {b['gravity_g']:.2f} g, "
          f"{b['mean_temperature_c']:.0f} C, year {b['orbit']['period_days']:.1f} d, day {b['day_hours']:.0f} h{' locked' if b['tidally_locked'] else ''}")
for t in notes:
    print("NOTE", t)
for t in problems:
    print("PROBLEM", t)
print("PHYSICS", "FAILS" if problems else f"OK, largest orbit change {100 * system['orbit_drift']:.2f}%")
if problems:
    sys.exit(1)


# ---------------------------------------------------------------- surfaces
def grid(w):
    h = w // 2
    lon = (np.arange(w) + .5) / w * 2 * np.pi - np.pi
    lat = (np.arange(h) + .5) / h * np.pi - np.pi / 2
    lat, lon = np.meshgrid(lat, lon, indexing="ij")
    return lat.astype(np.float32), lon.astype(np.float32), np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1).astype(np.float32)


def noise(p, seed):
    """Smooth 3D value noise in -1..1, so nothing pinches at the poles or shows a seam."""
    r = np.random.default_rng(seed)
    table, perm = r.uniform(-1, 1, 4096).astype(np.float32), r.permutation(4096).astype(np.int32)
    i = np.floor(p).astype(np.int32)
    f = p - i
    f = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                key = perm[(perm[(perm[(i[..., 0] + dx) & 4095] + i[..., 1] + dy) & 4095] + i[..., 2] + dz) & 4095]
                wx = f[..., 0] if dx else 1 - f[..., 0]
                wy = f[..., 1] if dy else 1 - f[..., 1]
                wz = f[..., 2] if dz else 1 - f[..., 2]
                out = out + table[key] * wx * wy * wz
    return out


if PAINT:                                        # the same noise, worked out on the graphics card
    noise = lambda p, seed: wd.vnoise(wd.T(p), seed).cpu().numpy()


def fbm(p, seed, octaves=6, gain=.5):
    total, amp = 0, 1.0
    for o in range(octaves):
        total = total + amp * noise(p * 2 ** o + 17.3 * o, seed + o)
        amp *= gain
    return total


def ramp(x, stops):
    xs = [s[0] for s in stops]
    return np.stack([np.interp(x, xs, [s[1][c] for s in stops]) for c in range(3)], -1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


PALETTES = {   # deep water, shallow water, lowland, midland, highland, peak or ice
    "living": ((.012, .045, .13), (.03, .16, .24), (.10, .19, .06), (.24, .23, .11), (.30, .24, .17), (.82, .86, .90)),
    "ocean": ((.008, .05, .15), (.03, .22, .30), (.16, .24, .10), (.24, .26, .14), (.32, .30, .22), (.85, .89, .92)),
    "rock": ((.10, .10, .10), (.12, .12, .12), (.17, .165, .16), (.24, .235, .23), (.31, .30, .29), (.40, .39, .38)),
    "desert": ((.20, .11, .06), (.25, .15, .08), (.44, .26, .13), (.52, .33, .18), (.38, .22, .13), (.78, .72, .64)),
    "ice": ((.16, .30, .42), (.30, .46, .56), (.62, .70, .76), (.74, .80, .84), (.56, .62, .68), (.90, .93, .95)),
    "lava": ((1.0, .22, .03), (.55, .08, .02), (.05, .043, .042), (.09, .078, .075), (.13, .115, .11), (.20, .18, .17)),
}


def layout(b, w):
    """The settled shape of a world as a function of the point on the ball: continents, seas and big craters."""
    k, look = b["kind"], b.get("look", {})
    sd = SEED * 1000 + sum(map(ord, b["name"]))
    pits = []
    if k in ("rock", "ice", "lava") or look.get("craters"):
        r = np.random.default_rng(sd)
        for _ in range(int(look.get("craters", 260 if k == "rock" else 60 if k == "ice" else 20))):
            c = r.normal(size=3)
            c /= np.linalg.norm(c)
            pits.append((c.astype(np.float32), min(.012 / r.uniform(.03, 1) ** .7, .17)))

    def height(p):
        q = p * look.get("continent_scale", 1.6) + 9.1
        bend = np.stack([noise(q * 1.3 + 5 * i, sd + 60 + i) for i in range(3)], -1)
        h = fbm(q + .55 * bend, sd, 9 if w > 1024 else 8)
        ridge = (1 - np.abs(fbm(q * 2.3 + .3 * bend, sd + 20, 6))) ** 3
        h = h + .35 * ridge * smooth(-.1, .5, h)
        for c, size in pits:
            dot = p @ c
            if dot.max() < math.cos(min(2 * size, 3)):
                continue
            d = np.arccos(np.clip(dot, -1, 1)) / size
            h = h + np.where(d < 2, size * 2.6 * (np.exp(-((d - 1) / .16) ** 2) * .5 - .8 * (1 - smooth(.55, 1.0, d))), 0)
        return h, q, bend

    return height


def warmth(b, facts, p, lat, e, grain):
    mean = facts["mean_temperature_c"]
    if facts["tidally_locked"] and facts["orbits"] == star["name"]:                       # one side always faces the star
        temp = mean + 62 * (p[..., 0] - .25)
    else:
        temp = mean + b.get("look", {}).get("temperature_swing", 26) * (1.35 * np.cos(lat) ** 1.2 - .95)
    return temp - 38 * np.clip(e, 0, 1) + 4 * grain


def surface(b, facts, w):
    """Returns colour, height, water mask, night-light suitability and temperature maps of the layout, and its sea level and range."""
    lat, lon, p = grid(w)
    k, look = b["kind"], b.get("look", {})
    sd = SEED * 1000 + sum(map(ord, b["name"]))
    h, q, bend = layout(b, w)(p)
    area = np.cos(lat)
    order = np.argsort(h, axis=None)
    share = np.cumsum(area.ravel()[order])
    water = look.get("water", {"living": .65, "ocean": .93, "lava": .10}.get(k, 0))
    sea = h.ravel()[order[min(np.searchsorted(share, water * share[-1]), h.size - 1)]] if water > 0 else h.min() - 1e-3
    top = h.max() - sea
    e = np.where(h > sea, (h - sea) / top, (h - sea) / max(sea - h.min(), 1e-3))        # -1..0 under water, 0..1 land
    pal = [np.array(c) for c in look.get("palette", PALETTES[k])]
    col = ramp(e, ((-1, pal[0]), (-.25, pal[0] * .6 + pal[1] * .4), (-.001, pal[1]), (.0, pal[2]), (.25, pal[3]), (.6, pal[4]), (1, pal[4])))
    grain = fbm(p * 14, sd + 40, 5)
    col = col * (1 + (.16 if k != "lava" else .3) * grain[..., None] * (e > 0)[..., None])
    temp = warmth(b, facts, p, lat, e, grain)
    river = np.zeros_like(e)
    if k in ("living", "ocean"):
        dry = smooth(-.25, .45, fbm(q * 1.4 + 3, sd + 80, 5) + .5 * np.exp(-((np.abs(lat) - .45) / .16) ** 2) - .38)
        sand = np.array(look.get("desert_color", (.42, .31, .17)))
        green = (e > 0) * (e < .7)
        col = np.where(((green > 0))[..., None], col * (1 - .85 * dry[..., None]) + sand * .85 * dry[..., None], col)
        river = np.exp(-(fbm(q * 3.1 + .3 * bend, sd + 90, 4) / .018) ** 2) * (e > .004) * (e < .35) * (1 - .6 * dry)
        col = col * (1 - .7 * river[..., None]) + pal[1] * .7 * river[..., None]
        frost = smooth(1, -9, temp)[..., None]
        col = col * (1 - frost) + pal[5] * frost
    elif k != "lava":
        cap = smooth(.62, .95, e)[..., None] * (.8 if k != "rock" else .35)
        col = col * (1 - cap) + pal[5] * cap
    wet = (h <= sea) & (k in ("living", "ocean")) & (temp > -3)
    return np.clip(col, 0, 1), e, wet, river, temp, p, lat, lon, {"sea": float(sea), "top": float(top), "low": float(h.min())}


def star_color(t):
    t /= 100
    r = 1.0 if t <= 66 else 1.293 * (t - 60) ** -.1332
    g = .3901 * math.log(t) - .6318 if t <= 66 else 1.1299 * (t - 60) ** -.0755
    b = 1.0 if t >= 66 else 0 if t <= 19 else .5432 * math.log(t - 10) - 1.1963
    return np.clip(np.array([r, g, b]), 0, 1) ** 2.2


def settle(facts, b, maps, shore, size_w):
    """Places the capital, cities and towns where people would live, then draws their lights and the roads between them."""
    col, e, wet, river, temp, p, lat, lon, _ = maps
    s = spec.get("settlement", {})
    where = s.get("where", "coast")
    near = wet.astype(np.float32)
    for _ in range(3):
        for n in (4, 9):
            near = (near + np.roll(near, n, 1) + np.roll(near, -n, 1) + np.vstack([near[n:], near[-n:]]) + np.vstack([near[:n], near[:-n]])) / 5
    comfort = np.exp(-((temp - s.get("comfort_c", 16)) / s.get("comfort_range", 15)) ** 2)
    land = (e > .003) & ~wet
    draw = {"coast": .08 + 3 * near + 1.2 * river, "rivers": .06 + near + 5 * river, "highlands": .1 + 3 * smooth(.2, .55, e),
            "anywhere": np.ones_like(e), "water": np.ones_like(e)}[where]
    if where == "water":                         # floating or sea-floor cities
        land = np.ones_like(land)
    good = land * comfort * draw * np.cos(lat)
    if good.sum() <= 0:
        sys.exit("PROBLEM nowhere on the home world suits settlement; adjust comfort_c, water or temperature")
    r = np.random.default_rng(SEED + 5)
    cap = spec["capital"]
    a, o = math.radians(cap["lat"]), math.radians(cap["lon"])
    want = np.array([math.cos(a) * math.cos(o), math.cos(a) * math.sin(o), math.sin(a)])
    first = int(np.argmax(good / good.max() * np.exp(-(1 - p @ want) * 60) + 1e-12 * good))
    count = int(s.get("cities", 260))
    picks = np.concatenate([[first], r.choice(good.size, size=count * 8, p=good.ravel() / good.sum())])
    where_p, chosen = p.reshape(-1, 3), []
    for i in picks:
        if all(where_p[i] @ where_p[j] < math.cos(.018 if len(chosen) > 25 else .07) for j in chosen):
            chosen.append(int(i))
        if len(chosen) >= count:
            break
    kept = old.get("cities") or []              # cities stay where an earlier build put them, unless the spec asks for others
    same = len(kept) > 1 and abs(kept[0]["lat"] - cap["lat"]) < 25 and len(kept) <= count and kept[0]["name"] == cap["name"]
    if same and "settle" not in sys.argv:
        chosen = [min(e.shape[0] - 1, int((c["lat"] + 90) / 180 * e.shape[0])) * e.shape[1] + int((c["lon"] + 180) / 360 * e.shape[1]) % e.shape[1] for c in kept]
    size = np.array([1.35] + [1 / (n + 1.6) ** .62 for n in range(1, len(chosen))])
    h, w = size_w // 2, size_w
    light = np.zeros((h, w), np.float32)
    row = lambda y: np.clip((y * e.shape[0] / h).astype(int), 0, e.shape[0] - 1)
    column = lambda x: (x * e.shape[1] / w).astype(int) % e.shape[1]
    reach = s.get("sprawl", 1.0)

    def stamp(point, amount, width):
        la, lo = math.asin(max(-1, min(1, point[2]))), math.atan2(point[1], point[0])
        y, x = (la + math.pi / 2) / math.pi * h, (lo + math.pi) / (2 * math.pi) * w
        ry = max(2, int(width * 3.2))
        rx = max(2, int(ry / max(math.cos(la), .15)))
        ys = np.clip(np.arange(int(y) - ry, int(y) + ry + 1), 0, h - 1)
        xs = np.arange(int(x) - rx, int(x) + rx + 1) % w
        dy, dx = np.arange(-ry, ry + 1)[:, None], np.arange(-rx, rx + 1)[None] * math.cos(la)
        light[np.ix_(ys, xs)] += amount * np.exp(-((dy ** 2 + dx ** 2) / (width ** 2)))

    for i, z in zip(chosen, size):
        stamp(where_p[i], 1.4 * z ** .5, reach * w / 2048 * (1.0 + 4.5 * z))
        for _ in range(int(4 + 22 * z)):         # suburbs and satellite towns
            q = where_p[i] + r.normal(size=3) * (.008 + .022 * z) * reach
            stamp(q / np.linalg.norm(q), .30, reach * w / 2048 * 1.3)
    towns = r.choice(good.size, size=int(2.6 * s.get("towns", 5200)), p=good.ravel() ** 1.15 / (good.ravel() ** 1.15).sum())
    pull = where_p[r.choice(chosen, size=int(2.6 * s.get("towns", 5200)))]
    for i, c in zip(towns, pull):                # small towns: half anywhere pleasant, half thinning out around the cities
        q = where_p[i] if r.random() < .5 else c + r.normal(size=3) * .055 * r.random()
        stamp(q / np.linalg.norm(q), r.uniform(.16, .75) , w / 2048 * r.uniform(.4, 1.0))
    if s.get("roads", True):
        pts = where_p[chosen]
        for i in range(len(chosen)):
            for j in np.argsort(-(pts @ pts[i]))[1:4]:
                ang = math.acos(np.clip(pts[i] @ pts[j], -1, 1))
                if j < i or ang < .28:
                    line = np.linspace(0, 1, max(4, int(ang * w / 5)))[:, None]
                    t = line
                    line = pts[i] * (1 - line) + pts[j] * line
                    side, wave = np.cross(pts[i], pts[j]), np.random.default_rng(i * 997 + j)          # roads wander
                    side /= np.linalg.norm(side) + 1e-9
                    line = line + side * ang * sum(wave.normal() * .10 / k * np.sin(k * np.pi * t) for k in range(1, 9))
                    line /= np.linalg.norm(line, axis=1)[:, None]
                    py = np.clip(((np.arcsin(line[:, 2]) + np.pi / 2) / np.pi * h).astype(int), 0, h - 1)
                    px = ((np.arctan2(line[:, 1], line[:, 0]) + np.pi) / (2 * np.pi) * w).astype(int) % w
                    if where == "water" or land[row(py), column(px)].mean() > .8:
                        for q in line:
                            stamp(q, .022, w / 2048 * .38)
    ys, xs = np.nonzero(light > .004)            # streets and dark parks: only worked out where there is light
    la, lo = (ys + .5) / h * np.pi - np.pi / 2, (xs + .5) / w * 2 * np.pi - np.pi
    at = np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1).astype(np.float32)
    web = wd.web(at, SEED + 61)
    speck = np.random.default_rng(SEED + 6).random(len(at)) ** 3 * 1.6 + .3
    light[ys, xs] *= (.12 + 1.9 * smooth(.25, .8, web)) * speck
    light = np.clip(light * (1 if where == "water" else shore) * s.get("brightness", 1.0), 0, 1)
    system["cities"] = kept if same and "settle" not in sys.argv else [{"name": cap["name"] if n == 0 else f"City {n:03d}", "capital": n == 0, "relative_size": round(float(z), 3),
                         "lat": round(math.degrees(math.asin(where_p[i][2])), 2), "lon": round(math.degrees(math.atan2(where_p[i][1], where_p[i][0])), 2)}
                        for n, (i, z) in enumerate(zip(chosen, size))]
    return light


def every_body():
    todo = [({"kind": "star", "name": star["name"]}, star)] + [(look_of[f["name"]], f) for f in all_bodies]
    if spec.get("companion"):
        todo.append(({"kind": "star", "name": system["companion"]["name"]}, system["companion"]))
    return todo


out = os.path.join(HERE, "system_data.json")
old = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else {}
if bpy is None:
    system["cities"] = old.get("cities", [])
    if PAINT:
        for b, f in every_body():
            if not ONLY or f["name"] in ONLY:
                wd.paint(b, f, globals(), PAINT, os.path.join(HERE, "bodies"))
    json.dump(system, open(out, "w", encoding="utf-8"), indent=1, default=float)
    print("wrote", out, "(run it through run_blender.py to build the bodies)")
    sys.exit(0)

# ---------------------------------------------------------------- Blender: models
import subprocess  # noqa: E402
import tempfile  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
PAINTED = next((a[8:] for a in sys.argv if a.startswith('painted=')), None)
TEMP = PAINTED or tempfile.mkdtemp()
os.makedirs(os.path.join(HERE, "bodies"), exist_ok=True)
os.makedirs(os.path.join(HERE, "renders"), exist_ok=True)
to_srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)


def image(name, rgb, alpha=None):
    h, w = rgb.shape[:2]
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = to_srgb(rgb)
    if alpha is not None:
        px[..., 3] = np.clip(alpha, 0, 1)
    img = bpy.data.images.new(name, w, h, alpha=alpha is not None)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    return img


def picture(key, what, data=False):
    """A painted picture, or None if this body has none of that kind."""
    path = next((x for x in (os.path.join(TEMP, f"{key}_{what}.{e}") for e in ("jpg", "png")) if os.path.exists(x)), None)
    if path is None:
        return None
    img = bpy.data.images.load(path)
    img.name = f"{key}_{what}"
    if data:
        img.colorspace_settings.name = "Non-Color"
    img.pack()
    return img


def material(name, img=None, rough=.8, glow=0.0, alpha=False, normal=None, rough_img=None, color=(0, 0, 0), light=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Base Color"].default_value = (*color, 1)
    if img:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        if alpha:
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
            m.surface_render_method = "BLENDED"
        if glow:
            nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = glow
    if normal:
        t, n = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
        t.image = normal
        nt.links.new(t.outputs["Color"], n.inputs["Color"])
        nt.links.new(n.outputs["Normal"], b.inputs["Normal"])
    return m


def ball(name, radius, mat, parent, cols=128):
    rows = cols // 2
    at = lambda i, j: 0 if j == 0 else 1 + (rows - 1) * cols if j == rows else 1 + (j - 1) * cols + i % cols
    v = [(0, 0, -radius)]
    for j in range(1, rows):
        lat = math.pi * j / rows - math.pi / 2
        v += [(radius * math.cos(lat) * math.cos(o), radius * math.cos(lat) * math.sin(o), radius * math.sin(lat))
              for o in (2 * math.pi * i / cols - math.pi for i in range(cols))]
    v.append((0, 0, radius))
    f, uvs = [], []
    for j in range(rows):
        for i in range(cols):
            c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if j == 0:
                c = [(i + .5, 0), (i + 1, 1), (i, 1)]
            elif j == rows - 1:
                c = [(i, j), (i + 1, j), (i + .5, rows)]
            f.append([at(int(x), y) for x, y in c])
            uvs += [(x / cols, y / rows) for x, y in c]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    uv = me.uv_layers.new(name="UVMap")
    for loop, w in zip(uv.data, uvs):
        loop.uv = w
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.parent = parent
    ob.visible_shadow = name == "Surface"
    bpy.context.collection.objects.link(ob)
    return ob


def rings(b, parent):
    r = b["rings"]
    w = 4096
    x = np.linspace(0, 1, w)
    rg = np.random.default_rng(SEED + 77)
    d = np.interp(x * 60, np.arange(61), rg.uniform(.15, 1, 61)) * np.interp(x * 9, np.arange(10), rg.uniform(.35, 1, 10)) * np.interp(x * 700, np.arange(701), rg.uniform(.6, 1, 701))
    d *= .85 + .15 * rg.random(w)
    for _ in range(3):
        d *= 1 - .92 * np.exp(-((x - rg.uniform(.15, .9)) / rg.uniform(.004, .018)) ** 2)
    a = np.repeat((d * smooth(0, .04, x) * smooth(1, .96, x) * r.get("opacity", .85))[None], 8, 0)
    c = np.array(r.get("color", (.62, .55, .45))) * (.75 + .5 * np.repeat(d[None], 8, 0))[..., None]
    me = bpy.data.meshes.new("Rings")
    seg = 160
    v = [(q * math.cos(t), q * math.sin(t), 0) for t in (2 * math.pi * i / seg for i in range(seg + 1)) for q in (r["inner"], r["outer"])]
    me.from_pydata(v, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(seg)])
    uv = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        uv.data[loop.index].uv = (loop.vertex_index % 2, (loop.vertex_index // 2) / seg)
    me.materials.append(material(slug(b["name"]) + " rings", image(slug(b["name"]) + "_rings", np.clip(c, 0, 1), a), .9, alpha=True))
    ob = bpy.data.objects.new("Rings", me)
    ob.parent = parent
    bpy.context.collection.objects.link(ob)


def build(b, facts):
    root = bpy.data.objects.new(slug(facts["name"]), None)
    bpy.context.collection.objects.link(root)
    key, is_home = slug(facts["name"]), facts["name"] == spec["home"]
    info = json.load(open(os.path.join(TEMP, key + "_info.json")))
    if b["kind"] == "star":
        m = material(key, picture(key, "color"), glow=1.5)
        bs = m.node_tree.nodes["Principled BSDF"]          # it only glows: light falling on it would wash it out to white
        for l in list(bs.inputs["Base Color"].links):
            m.node_tree.links.remove(l)
        bs.inputs["Base Color"].default_value = (0, 0, 0, 1)
        bs.inputs["Specular IOR Level"].default_value = 0
    else:
        m = material(key, picture(key, "color"), .75, normal=picture(key, "normal", True))
        nt, bs = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        rough, glow = picture(key, "rough", True), picture(key, "glow")
        if rough:
            t, sep = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeSeparateColor")
            t.image = rough
            nt.links.new(t.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
        if glow:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = glow
            nt.links.new(t.outputs["Color"], bs.inputs["Emission Color"])
            bs.inputs["Emission Strength"].default_value = 3
    for k, v in info.items():
        m[k] = v
    ball("Surface", 1, m, root, 256)
    lights, clouds = picture(key, "lights"), picture(key, "clouds")
    if lights:
        ball("NightLights", 1.0008, material(key + " lights", lights, glow=3.0, alpha=True), root, 256)
    if clouds:
        ball("Clouds", 1.004, material(key + " clouds", clouds, .95, alpha=True, normal=picture(key, "cloud_relief", True)), root, 256)
    air = b.get("look", {}).get("air", {"living": (.25, .48, 1), "ocean": (.25, .55, 1), "gas": (.8, .7, .55), "icegiant": (.4, .7, .9)}.get(b["kind"]))
    if air:                                      # thin shell; the game should fade it in toward the rim
        ball("Atmosphere", 1.025, material(key + " air", image(key + "_air", np.broadcast_to(np.array(air, float), (8, 16, 3)), np.full((8, 16), .07)), 1, alpha=True), root, 192)
    if b.get("rings"):
        rings(b, root)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (root, *root.children):
        o.select_set(True)
    path = os.path.join(HERE, "bodies", key + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=False, export_extras=True)
    print("BODY", facts["name"], [o.name.split(".")[0] for o in root.children], f"{os.path.getsize(path) / 1e6:.1f} MB")
    for o in (root, *root.children):
        o.hide_render = True
    return root


system["cities"] = old.get("cities", [])
star["model"] = f"bodies/{slug(star['name'])}.glb"
todo = every_body()
wanted = [f["name"] for _, f in todo if (not ONLY or f["name"] in ONLY)] if ONLY != {"views"} else []
if wanted and not PAINTED and subprocess.call(["python", os.path.abspath(__file__), SPEC_PATH, "paint=" + TEMP, *wanted]):
    sys.exit("PROBLEM painting the worlds failed; it needs the normal Python with torch")
system["cities"] = json.load(open(out, encoding="utf-8")).get("cities", [])
roots = {}
for b, f in todo:
    if ONLY and f["name"] not in ONLY and not ("views" in ONLY):
        continue
    if "views" in ONLY and f["name"] not in ONLY and os.path.exists(os.path.join(HERE, f["model"])):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, f["model"]))
        new = set(bpy.data.objects) - before
        roots[f["name"]] = next(o for o in new if o.parent is None)
        for o in new:
            o.hide_render = True
        continue
    roots[f["name"]] = build(b, f)
json.dump(system, open(out, "w", encoding="utf-8"), indent=1, default=float)
if ONLY and "views" not in ONLY:
    sys.exit(0)

# ---------------------------------------------------------------- pictures
world = bpy.data.worlds.new("Space")
scene.world = world
world.use_nodes = True
nt = world.node_tree
co, vo, ra = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexVoronoi", "ShaderNodeValToRGB"))
vo.inputs["Scale"].default_value = 130
ra.color_ramp.elements[0].position, ra.color_ramp.elements[0].color = .03, (.9, .95, 1, 1)
ra.color_ramp.elements[1].position, ra.color_ramp.elements[1].color = .07, (.004, .006, .012, 1)
nt.links.new(co.outputs["Generated"], vo.inputs["Vector"])
nt.links.new(vo.outputs["Distance"], ra.inputs["Fac"])
nt.links.new(ra.outputs["Color"], nt.nodes["Background"].inputs["Color"])
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
bpy.context.collection.objects.link(sun)
tone = star_color(star["temperature_k"])
sun.data.energy, sun.data.angle, sun.data.color = 4.5, .01, tuple(.45 + .55 * tone)
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 32
scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Medium High Contrast"
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
import world_look  # noqa: E402


def show(names):
    for n, r in roots.items():
        for o in (r, *r.children_recursive):
            o.hide_render = n not in names


def shot(name, loc, target, lens=50):
    cam.location, cam.data.lens, cam.data.clip_end = loc, lens, 5000
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


world_look.dress(os.path.join(HERE, "bodies"))
place = lambda r, loc, size, tilt=0: setattr(r, "matrix_world", Matrix.Translation(loc) @ Matrix.Rotation(math.radians(tilt), 4, "X") @ Matrix.Diagonal((size, size, size, 1)))
capital = next(c for c in system["cities"] if c["capital"])
face = math.radians(capital["lon"])
h_root, h_tilt = roots[spec["home"]], home["axial_tilt_deg"]
show({spec["home"]})
place(h_root, (0, 0, 0), 1)
still = home["tidally_locked"] and home["orbits"] == star["name"]
around = (face + math.pi) % (2 * math.pi) - math.pi                 # the capital's angle from the point under the star
for name, off in (("26_home_day", .6), ("27_home_night", 2.45)):    # turn the sun, keep the capital in view
    d = Vector((math.cos(face + off), math.sin(face + off), .22)).normalized()
    if still:                                                       # this world always shows its star one side: move the camera instead
        d = Vector((1, 0, 0))
        face = around + math.copysign(.6, around) * (-1 if name == "26_home_day" else 1)
    world_look.sun(d)
    sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    a = math.radians(max(-35, min(35, capital["lat"] * .7)))
    shot(name, (4.0 * math.cos(face) * math.cos(a), 4.0 * math.sin(face) * math.cos(a), 4.0 * math.sin(a)), (0, 0, 0), 36)

# every body in order from the star, sizes compressed so the small ones can be seen
d = Vector((-.62, -.62, .42)).normalized()
world_look.sun(d)
sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
show(set(roots))
shown = lambda km: (km / 6371) ** .42
x, spots = 0.0, []
for p in system["planets"]:
    s = shown(p["radius_km"])
    wide = s * (p["rings"]["outer"] if p["rings"] else 1)
    x += wide
    spots.append((p["name"], (x, 0, 0), s, p["axial_tilt_deg"]))
    z = -wide * (.45 if p["rings"] else 1) - .35
    for q in p["moons"]:
        t = shown(q["radius_km"]) * .8
        z -= t
        spots.append((q["name"], (x, 0, z), t, 0))
        z -= t + .18
    x += wide + .55
big = 3.2 * (star["radius_km"] / 696000) ** .3
spots.append((star["name"], (-big - .8, 0, 0), big, 0))
if system.get("companion"):
    spots.append((system["companion"]["name"], (-big - .8, 6, big + 1.6), big * .45, 0))
for n, loc, s, tilt in spots:
    place(roots[n], loc, s, min(tilt, 60) + (18 if look_of.get(n, {}).get("rings") else 0))
left, right = -big * 1.5 - .8, x
bottom = min(l[2] - s for _, l, s, _ in spots if l[0] > -1)
mid, span = (left + right) / 2, max(right - left, (max(big, -bottom) + big) * 1.4)
# a soft glow around the star, for this picture only
scene.use_nodes = True
t = scene.node_tree
gl = t.nodes.new("CompositorNodeGlare")
gl.glare_type = "BLOOM"
for k, v in (("Threshold", 1.1), ("Strength", .35), ("Size", .55)):
    if k in gl.inputs:
        gl.inputs[k].default_value = v
src, out = next(n for n in t.nodes if n.type == "R_LAYERS"), next(n for n in t.nodes if n.type == "COMPOSITE")
t.links.new(src.outputs["Image"], gl.inputs["Image"])
t.links.new(gl.outputs["Image"], out.inputs["Image"])
shot("25_system", (mid, -span * 1.55, (big + min(bottom, -big)) / 2 + span * .10), (mid, 0, (big + min(bottom, -big)) / 2), 50)
print("SYSTEM OK", spec["system"], len(all_bodies), "bodies,", len(system["cities"]), "settlements, capital at", capital["lat"], capital["lon"])
