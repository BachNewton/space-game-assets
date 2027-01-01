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
| `balance.json`, `balance.md` | The few numbers from which ships, prices and weapons follow, and why |
| `duels.py` | Simple fights that test the balance |

## An entry in `catalog.json`

`{"about", "version", "counts", "entries": {id: entry}}`. Every entry has:

| Field | Meaning |
|---|---|
| `id` | Never changes, even if the name or the file does. Save games and quests store only ids |
| `kind`, `culture` | `culture` is the id of a culture, or `none` |
| `name`, `short`, `long` | Text for players |
| `state` | `ready`, `being_remade`, or `planned`: there is no model yet, and `look` says what it should be |
| `values` | The numbers and links of its kind |
| `files` | Paths from the top of the repo: `model`, and where they exist `lod` (lighter versions, nearest first), `sections` and `sections_data` (the ship in parts that break away), `shield`, `damaged`, `wreck`, `beam`, `torpedo`, `tractor_beam`, `layout` (floor plan), `ground`, `picture` |
| `size_m` | Width, height and length in meters, in the model's rest pose |
| `markers` | Named points in the model, in meters from its origin (Y up). `universe-guide.md` says what each name means |
| `clips` | Animations: `seconds`, and whether it is a `loop` |
| `scan` | What a player learns at a `glance`, from a `scan` and from a `study` |

A field that is missing doesn't exist for that thing. Some kinds have more:

- **World:** `system`, `orbit` and facts from the system's data. Its model has a radius of 1; use `radius_km`. `materials` says how rich the
  ground is, from 0 to 1. `hazards` and `can_land` are ready to use.
- **Point of interest:** `secret` is what there is to find out. Nothing else in the catalog gives it away, so show it only when it is earned.
- **Culture:** `hail` (first words over the radio: friendly, wary, hostile) and `relations` with every neighbor, from `star-map.json`.
- **Ship, craft, station:** `shield`, `hull` with its `sections`, `beam`, `torpedo`, `tractor`, `flight`, `crew`, `rooms`. `damage` is for one
  mount and one shot. `model_lacks` lists what its model still needs.
- **Good, material:** `made_by`, `wanted_by` and `banned_by` are cultures. Prices are in marks.
- **Clothing:** `kit` is the people kit that holds it and `node` is the part to show.

Another entry is always named by its id. Ignore fields and kinds that you don't know: more will come.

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
