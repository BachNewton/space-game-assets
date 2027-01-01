# The catalog

Everything in the game has one entry here: ships, people, worlds, weapons, goods, places. A game reads the entries and needs no code for a
single thing by name, so new content is a new entry.

**For engineers:** read `catalog.json`, and only that. **To add or change content:** edit a file in `entries/`, then run
`python tools/catalog.py`. All numbers are starting values; `balance.md` explains them.

## What is where

| | |
|---|---|
| `entries/<kind>/<id>.json` | What people write: names, text and choices. One file for each thing. The script never changes these |
| `catalog.json` | What the game reads. The script builds it: the same entries, plus what it measured in the models and worked out. Don't edit it |
| `schema/<kind>.json` | A JSON Schema for the files in `entries/`: every field of a kind, with its limits and what it means |
| `schema/built/<kind>.json` | The same for `values` in `catalog.json`, which the game reads. Worlds have one so far |
| `balance.json`, `balance.md` | The few numbers from which ships, prices and weapons follow, and why |
| `versions.json` | The version, what changed in it, and the retired ids |
| `duels.py` | Simple fights that test the balance |

## An entry in `catalog.json`

`{"about", "version", "counts", "retired", "marker_directions", "entries": {id: entry}}`. Every entry has:

| Field | Meaning |
|---|---|
| `id` | Never changes, even if the name or the file does. Save games and quests store only ids |
| `kind`, `culture` | `culture` is the id of a culture, or `none` |
| `name`, `short`, `long` | Text for players |
| `state` | `ready`, `being_remade`, or `planned`: there is no model yet, and `look` says what it should be |
| `values` | The numbers and links of its kind |
| `files` | Paths from the top of the repo: `model`, and where they exist `lod` (lighter versions, nearest first), `sections` and `sections_data` (the ship in parts that break away), `shield`, `damaged`, `wreck`, `beam`, `torpedo`, `tractor_beam`, `layout` (floor plan), `ground`, `picture` |
| `size_m`, `center_m` | Width, height and length in meters, in the model's rest pose, and where the middle of that box is |
| `markers` | Named points in the model: `position` in meters from its origin and `rotation` as a quaternion x, y, z, w, both in the model's own space (Y up, front +Z), with parents and scale worked in. See below |
| `clips` | Animations: `seconds`, and whether it is a `loop` |
| `scan` | What a player learns at a `glance`, from a `scan` and from a `study` |

A field that is missing doesn't exist for that thing. Some kinds have more:

- **World:** `system`, `orbit` and facts from the system's data. Its model has a radius of 1; use `radius_km`. `materials` says how rich the
  ground is, from 0 to 1. `hazards` and `can_land` are ready to use.
- **Point of interest:** `secret` is what there is to find out. Nothing else in the catalog gives it away, so show it only when it is earned.
- **Culture:** `hail` (first words over the radio: friendly, wary, hostile) and `relations` with every neighbor, from `star-map.json`.
- **Ship, craft, station:** see "Flight" below. `shield`, `hull` with its `sections`, `beam`, `torpedo`, `tractor`, `flight`, `crew`, `rooms`. `damage` is for one
  mount and one shot. `model_lacks` lists what its model still needs, and `model_faults` what is wrong in it.
- **Good, material:** `made_by`, `wanted_by` and `banned_by` are cultures. Prices are in marks.
- **Clothing:** `kit` is the people kit that holds it and `node` is the part to show.

Another entry is always named by its id. Ignore fields and kinds that you don't know: more will come.

### Planets and moons

`schema/built/world.json` describes every field of a world's `values`, with its type and limits, and the script checks every world against it. In short:

- **`orbit`** is a full ellipse: half axis, nearest and farthest point, eccentricity, three angles, the place at time zero and the period. Planets are measured
  to the plane of their system, moons to their planet's equator.
- **`rotation`**: one turn against the stars, the day from noon to noon, the tilt of the axis and the direction in which it leans. That direction stays the same all
  year, which makes the seasons. `same_side_to` names what the world always shows one face.
- **`seasons`** says it in words: how strong the tilt makes them, and how much more light falls at the nearest point of the orbit. A moon shares its planet's tilt.
- **`light`**: how strong the star shines there and how wide it stands in the sky.
- **`air`** is the short answer for the rules of the game. **`atmosphere`** has pressure and gases, **`surface`** what the ground is, **`made_of`** the whole world.
  Shares add up to 1.
- **Order:** the planets of a system count outward from the star in `worlds`, each followed by its moons. `around` names what a world circles.

Orbits, sizes and tilts come from `<culture>/home-system/system_data.json`. `tools/world_facts.py` works out the rest the same way every time, and an entry can overrule air,
ground and the lean of the axis where its story needs it. The script refuses what can't be, such as an open sea without air.

## Flight

- **Speed has no limit.** Nothing in this catalog is a greatest speed, and a game must not add one. Engines change velocity; without them it stays as it is.
- `flight.acceleration_ms2` has `forward`, `back`, `sideways`, `up` and `down`, in the ship's own directions. `thrust_kn` is the force forward.
- `flight.turn` has `pitch`, `yaw` and `roll`, each with `acceleration_deg_s2` and `greatest_deg_s`. Only turning has a greatest rate. It is a choice about
  handling, so change it freely.
- `speed_ly_day` is how fast a journey between stars goes, for the star map. It has nothing to do with flight.
- **A torpedo** starts with its ship's velocity plus `launch_speed_relative_ms`, the way the launcher points. Its engine gives `acceleration_ms2` along
  its nose for `burn_s`, and its nose turns by up to `turn_deg_s`. It steers only by pushing. After `burn_s` it coasts on, unguided.
- **`range_m` of a torpedo** is the effective range against a ship that doesn't flee: about where it burns out. It doesn't vanish there.

## Markers

- **Direction:** a marker's own +Z (-Y in Blender) points the way that `marker_directions` says for its kind, and its +Y is up. `Muzzle_03` is of the kind `Muzzle`,
  and `Dock_01_Rest` of the kind `Dock_Rest`. For a kind that isn't listed use only the position.
- **They move:** these are the places at rest. Guns, launchers and docking ports move with their clips, so read the node in the model while it plays.
  Some guns and launchers rest inside the hull until `Weapons_Deploy` has played, and one tractor beam until `Tractor_Deploy` has. That is by design.

## Versions and saved games

- `version` rises with any change that could break a reader: a field that is gone, renamed or means something else, another unit, or a retired id. New
  entries, kinds and fields, and new numbers, don't raise it.
- **An id is never used again.** `retired` lists each one that ended: `id`, `replaced_by` (an id or null) and the `version`. Saved games follow it. The script
  refuses to build if an id vanishes without being there.

## Adding something

1. `python tools/catalog.py --new good good_salt_fish` starts an entry with every field that its kind needs.
2. Replace every TODO. In text, write `{human_ship}` where another thing's name belongs; the script puts in the name. So a name is written once,
   in its own entry, and a new name reaches every text.
3. `python tools/catalog.py` builds and checks. Fix what it calls a PROBLEM; a NOTE is only for your information.

- **Ids** say what a thing is and never hold its name: `human_shuttle`, `stelk_planet_3_moon_1`, `good_heat_pack`.
- **Text** is short, serious, curious and hopeful, and true to the universe guide.
- **The model** is written once, as `model`. Lighter versions, sections, shields and pictures are found beside it by name. Use `files` only for what
  that misses.
- **Values that follow from others** aren't written. For a ship give the build, the crew and how it splits its power. `set` overrules one value.
- **A new kind** is a folder in `entries/` and a schema with the same name.

## What the script checks

Missing or overlong text, dead paths, ids used twice, links to nothing, values out of range, power that doesn't add up, hand weapons too strong or too
weak, names written into other texts, world names that differ from the system's data, and models that have no entry yet.

It remembers what it measured in `.cache.json`, so only changed models are read again. A model that is missing or half written keeps its last
measurements. `--check` writes nothing. `--show <id>` prints one finished entry.
