"""The science of a planet or moon for the catalog: orbit, turning, seasons, light, air, ground and what it is made of.

catalog.py calls facts(). Orbits, sizes and tilts come from the system's own data (system_data.json). What that lacks follows from it by the
rules below, the same way every time. An entry may overrule atmosphere, surface and axis_leans_toward_deg where its story says something else.
"""
import hashlib
import math

SUN_W, EARTH_KG, AU_KM = 3.828e26, 5.972e24, 1.496e8
GIANTS = ("gas", "icegiant")
# shares of the surface: what it is, and how far each world may stray from it
SURFACE = {"rock": dict(rock=.55, dust=.45), "desert": dict(sand=.55, rock=.3, dust=.15), "ice": dict(ice=.8, rock=.1, frost=.1), "lava": dict(rock=.75, lava=.15, glass=.1),
           "ocean": dict(water=.85, ice=.1, rock=.05), "living": dict(water=.55, soil=.3, rock=.1, ice=.05)}
SEASONS = ((5, "none"), (15, "mild"), (30, "clear"), (91, "harsh"))


def luck(i, what, low=0., high=1.):
    """A number between low and high that is always the same for this world and this question."""
    return low + (high - low) * int(hashlib.sha256(f"{i} {what}".encode()).hexdigest()[:8], 16) / 0xffffffff


def shares(d):
    """Rounded shares that add up to exactly 1, largest first."""
    d = {k: x for k, x in d.items() if x > .00005}
    all_, big = sum(d.values()), max(d, key=d.get)
    out = {k: round(x / all_, 4) for k, x in d.items()}
    out[big] = round(out[big] + 1 - sum(out.values()), 4)
    return dict(sorted(out.items(), key=lambda p: (-p[1], p[0])))


def made_of(kind, density, mass):
    """Shares of the whole mass. Its density, without the squeeze of its own weight, says how much is iron, rock and ice."""
    if kind == "gas":
        m = mass / EARTH_KG                                                          # gas alone would be this dense (fitted to Jupiter and Saturn), and whatever is denser holds rock and ice
        gas, core = 1242 * (m / 318) ** .656, 6000
        heavy = (1 / gas - 1 / density) / (1 / gas - 1 / core)
        heavy = min(.8, max(.04, 1.2 / m ** .5, heavy))                              # young or warm ones are puffed up, and light ones most, so a low density doesn't mean that there is none
        return dict(hydrogen=.783 * (1 - heavy), helium=.217 * (1 - heavy), rock=heavy / 2, ice=heavy / 2)
    if kind == "icegiant":
        return dict(ice=.63, rock=.22, hydrogen=.11, helium=.04)
    plain = density / (1 + .35 * min(mass / EARTH_KG, 2) ** .7)
    iron, rock, ice = 7500, 3300, 1000
    if plain >= rock:
        v = min(.95, (plain - rock) / (iron - rock))
        return dict(iron=v * iron, rock=(1 - v) * rock)
    v = min(.95, (rock - plain) / (rock - ice))
    return dict(ice=v * ice, rock=(1 - v) * rock * .9, iron=(1 - v) * rock * .1)


def atmosphere(i, kind, air, t, g):
    if kind in GIANTS:
        methane, helium = (.0005, luck(i, "he", .1, .14)) if kind == "gas" else (luck(i, "ch4", .015, .03), luck(i, "he", .14, .19))
        return {"pressure_bar": 1, "gases": dict(hydrogen=1 - helium - methane, helium=helium, methane=methane)}
    if air == "breathable":
        bar = min(1.8, max(.65, g ** .5 * luck(i, "bar", .85, 1.2)))
        oxygen = luck(i, "o2", .19, .23) / bar                                      # people need its pressure, not its share
        return {"pressure_bar": round(bar, 2), "gases": dict(nitrogen=1 - oxygen - .0104, oxygen=oxygen, argon=.01, carbon_dioxide=.0004)}
    if air == "thin":
        if kind == "ocean":
            return {"pressure_bar": round(luck(i, "bar", .1, .35), 2), "gases": dict(nitrogen=.8, carbon_dioxide=.13, oxygen=.04, argon=.03)}
        dioxide = luck(i, "co2", .72, .95)
        return {"pressure_bar": round(luck(i, "bar", .03, .25), 3), "gases": dict(carbon_dioxide=dioxide, nitrogen=.85 * (1 - dioxide), argon=.15 * (1 - dioxide))}
    return {"pressure_bar": 0, "gases": {}}


def surface(i, kind):
    if kind in GIANTS:
        return {}
    return {k: x * luck(i, k, .7, 1.3) for k, x in SURFACE[kind].items()}


def facts(i, w, planet, star, air, own, r3):
    """w is the body, planet the one it circles (itself for a planet), own what its entry overrules."""
    o, moon, kind = w["orbit"], w is not planet, w["kind"]
    a, e, far = o["semi_major_axis_km"], o["eccentricity"], planet["orbit"]["semi_major_axis_km"]
    pe, turn, locked = planet["orbit"]["eccentricity"], w["day_hours"], bool(w["tidally_locked"])
    year_h = planet["orbit"]["period_days"] * 24
    noon = None if abs(1 / turn - 1 / year_h) < 1e-9 or (locked and not moon) else 1 / abs(1 / turn - 1 / year_h)
    lean = w["axial_tilt_deg"]
    swing = ((1 + pe) / (1 - pe)) ** 2 - 1                                            # how much more light at the nearest point than at the farthest
    sun = planet["axial_tilt_deg"] if moon else lean                                 # a moon circles its planet's equator, so the star wanders in its sky as in the planet's
    seasons = next(n for most, n in SEASONS if min(sun, 180 - sun) < most)
    light = star["luminosity_sun"] * SUN_W / (4 * math.pi * (far * 1000) ** 2)
    out = {
        "orbit": {"semi_major_axis_km": a, "nearest_km": r3(a * (1 - e)), "farthest_km": r3(a * (1 + e)), "eccentricity": e, "inclination_deg": o["inclination_deg"], "ascending_node_deg": o["ascending_node_deg"],
                  "periapsis_deg": o["periapsis_deg"], "mean_anomaly_deg": o["mean_anomaly_deg"], "period_days": round(o["period_days"], 4)},
        "rotation": {"period_hours": round(turn, 4), "noon_to_noon_hours": r3(noon) if noon else None, "axial_tilt_deg": lean,
                     "axis_leans_toward_deg": own.get("axis_leans_toward_deg", round(luck(i, "axis", 0, 360), 1)) if lean else 0, "same_side_to": ("planet" if moon else "star") if locked else None},
        "seasons": {"from_tilt": seasons, "from_distance_percent": round(100 * swing)},
        "light": {"watts_m2": r3(light), "star_width_deg": r3(math.degrees(2 * math.atan(star["radius_km"] / far)))},
        "atmosphere": own.get("atmosphere") or atmosphere(i, kind, air, w["mean_temperature_c"], w["gravity_g"]),
        "surface": own.get("surface") or surface(i, kind), "made_of": shares(made_of(kind, w["density_kg_m3"], w["mass_kg"]))}
    for k in ("surface",):
        out[k] = shares(out[k]) if out[k] else {}
    air_ = out["atmosphere"]
    out["atmosphere"] = {"pressure_bar": air_["pressure_bar"], "gases": shares(air_["gases"]) if air_["gases"] else {}}
    if w.get("rings"):
        r = w["rings"]
        paint = r.get("color", [.8, .75, .68])                                       # may be above 1 in the data, to make a ring bright
        out["rings"] = {"inner_km": round(r["inner"] * w["radius_km"]), "outer_km": round(r["outer"] * w["radius_km"]), "opacity": r.get("opacity", .8), "color": [round(x / max(1, *paint), 3) for x in paint]}
    return out


def doubts(v):
    """What can't be true together, in words."""
    k, a, t, s = v["world_kind"], v["atmosphere"], v["temperature_c"], v["surface"]
    bar, gas = a["pressure_bar"], a["gases"]
    o2 = bar * gas.get("oxygen", 0)
    if v["air"] == "breathable" and not .16 <= o2 <= .32:
        yield f"its air is called breathable, but oxygen presses with {o2:.2f} bar. People need 0.16 to 0.32"
    if v["air"] == "breathable" and bar * gas.get("carbon_dioxide", 0) > .01:
        yield "its air is called breathable, but holds too much carbon dioxide"
    if v["air"] == "none" and bar > .006 and k not in GIANTS:
        yield f"its air is called none, but has {bar} bar"
    if v["air"] == "thin" and not .006 < bar < .6:
        yield f"its air is called thin, but has {bar} bar"
    if s.get("water", 0) > .02 and (bar < .0061 or t > 100):
        yield "it has open water, which would boil away there"
    if v["rotation"]["same_side_to"] == "star" and v["rotation"]["axial_tilt_deg"]:
        yield "it always shows its star the same side, and such a world loses its tilt. Set it to 0 in the system's data"
    if bar and v["escape_velocity_km_s"] < .8:
        yield "it is too small to hold any air"
