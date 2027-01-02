# The catalog

**Our inventory: one entry for every thing that we have made or plan for the game**, such as ships, people, worlds, clothes, goods and places, with its name, its text, its files and what was measured in them. The website and our tools read it.

- **It is no format for the game.** How content gets into the game is up to the engineers ([issue 1](https://github.com/fore5fire/stellar-engine/issues/1)). Once they have said which form suits them, one script turns this into it. Until then, design none.
- **Stories aren't in it.** They are written as scripts in `stories/`.
- **Numbers for fights, flight and speed are first guesses**, not decisions: `damage`, `shield`, `hull`, `crew`, `power` and the like. The real ones come from playing the sandbox. Sizes, markers and clips are measured.

**To add or change something:** edit a file in `entries/`, then run `python tools/catalog.py`.

## What is where

| | |
|---|---|
| `entries/<kind>/<id>.json` | What people write: names, text and choices. One file for each thing. The script never changes these |
| `catalog.json` | The same entries in one file, plus what the script measured in the models and worked out. The script builds it. Don't edit it |
| `schema/<kind>.json` | A JSON Schema for the files in `entries/`: every field of a kind, with its limits and what it means |
| `schema/built/<kind>.json` | The same for `values` in `catalog.json`. Worlds and anomalies have one so far |
| `balance.json`, `balance.md` | The few numbers from which ships and weapons follow, and why |
| `versions.json` | The version, what changed in it, and the retired ids |
| `duels.py` | Simple fights that test the balance |
| `performance.json` | What the face does for each expression and each sound, and how far eyes and head turn. `catalog.json` holds it under `performance` |
| `examples/<kind>/<id>.json` | How something is written, checked like an entry. Never in `catalog.json` |

## An entry in `catalog.json`

`{"about", "version", "counts", "retired", "marker_directions", "performance", "entries": {id: entry}}`. Every entry has:

| Field | Meaning |
|---|---|
| `id` | Never changes, even if the name or the file does. Everything else refers to ids |
| `kind`, `culture` | `culture` is the id of a culture, or `none` |
| `name`, `short`, `long` | Text for players |
| `state` | `ready`, `being_remade`, or `planned`: there is no model yet, and `look` says what it should be |
| `values` | The numbers and links of its kind |
| `files` | Paths from the top of the repo: `model`, and where they exist `lod` (lighter versions, nearest first), `sections` and `sections_data` (the ship in parts that break away), `hallways` (the hallways, lifts, ladders and doors of a ship), `shield`, `damaged`, `wreck`, `beam`, `torpedo`, `tractor_beam`, `layout` (floor plan), `ground`, `picture` |
| `size_m`, `center_m` | Width, height and length in meters, in the model's rest pose, and where the middle of that box is |
| `markers` | Named points in the model: `position` in meters from its origin and `rotation` as a quaternion x, y, z, w, both in the model's own space (Y up, front +Z), with parents and scale worked in. See below |
| `clips` | Animations: `seconds`, and whether it is a `loop` |
| `scan` | What a player learns at a `glance`, from a `scan` and from a `study` |

A field that is missing doesn't exist for that thing. Some kinds have more:

- **World:** `system`, `orbit` and facts from the system's data. Its model has a radius of 1; use `radius_km`. `materials` says what lies in
  its ground. `hazards` and `can_land` are ready to use.
- **Event:** something that matters to more than one world. `years_ago` is when it began, `lasted_years` how long it took, `peoples` whom it happened to. It has no model.
- **Anomaly:** one of six places in space, drawn by a shader: `files.shader`, `files.numbers`, and `shared/sky/anomalies/README.md`. The rogue planet also has models: `surface` names its globe, moon, lighter versions and the two places to land, with latitude and longitude. `dangers` says what harms a ship within how many km, and
  `differs_from_nature` where the game departs from nature. `evidence` is how a player finds out each thing. `position_ly` and `neighbors` come from `star-map.json`. The Still Field's `field` is its rule, ready to program.
- **Point of interest:** `secret` is what there is to find out. Nothing else in the catalog gives it away, so show it only when it is earned.
- **Culture:** `economy` is how things and work move among them, what gives a person standing, and what they lack. `hail` (first words over the radio: friendly, wary, hostile) and `relations` with every neighbor, from `star-map.json`.
- **Ship, craft, station:** see "Flight" below. `shield`, `hull` with its `sections`, `beam`, `torpedo`, `tractor`, `flight`, `crew`, `rooms`. `damage` is for one
  mount and one shot. `model_lacks` lists what its model still needs, and `model_faults` what is wrong in it.
- **Good, material:** `made_by`, `wanted_by` and `banned_by` are cultures. `price`, in marks, is what people there usually pay: for talk, signs and the price board. The player has no account, and nothing is added up.
  A material's `found` says on which kinds of worlds and asteroids it lies, the most common first.
- **Good:** `files.load` is a tray full of it, and `values.load` the size of crate that it fills and how many pieces it holds. A good without them travels on its own.
  `files.load_cold` and `files.load_fragile` are the same good laid out for the crates `container_cold` and `container_fragile`.
- **Good, material:** `files.sign` is its picture for the tag on a crate.
- **Material:** `files.deposit_ground` and `files.deposit_asteroid` are where it is mined, each as whole, half mined and used up, in that order. `files.pieces` are the loose
  lumps, each a node `Piece_nn`.
- **Container:** `size` is its place on the shared grid; `suits` names the values of a good's `danger` that it is made for. Set a good's load on its marker `Load_01`. `files.tag` is the tag that its people hang on it, on the marker `Tag_01`:
  whose it is, what is in it, how to treat it (`trade/README.md`, "Tags").
- **Market:** the counter and the price board. `screens` says what a game draws on each blank screen material.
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
- **`air`** is the short answer for the rules of the game. **`atmosphere`** has pressure and gases, **`surface`** what the ground is (rock, sand, ice, lava, sulfur and so on), **`made_of`** the whole world.
  Shares add up to 1.
- **Order:** the planets of a system count outward from the star in `worlds`, each followed by its moons. `around` names what a world circles.

Orbits, sizes and tilts come from `<culture>/home-system/system_data.json`. `tools/world_facts.py` works out the rest the same way every time, and an entry can overrule air,
ground and the lean of the axis where its story needs it. The script refuses what can't be, such as an open sea without air.

Every world has `lore`, which stands beside its `values`.

- **`history`**: one to four lines, oldest first, each with `years_ago` and `what` happened there. Years count back from the game's present, and null means that
  nobody knows. A line with `event` is that world's part in something larger: the id of an entry of the kind `event`.
- **`people`**: how many are `living_there`, `who` (ids of cultures, most numerous first) and `how`. 0 where people only come and go.
- **`geology`**: how the world came to be as it is. **`name_origin`**: why it is called that.

### Lore and its way to the player

All lore reaches the player one day (`story-guide.md`, "No lore without a way to the player"). Nobody flags what doesn't yet: the script counts it, and lists it in `stories/lore-waiting.md`, by people and place.

**Whoever tells a piece says so, in the entry that tells it.** Nothing is written beside the lore itself:

    "tells": [{"lore": "hallin:word.hennul", "at": "the_list", "how": "She says the word once and turns the list over. From then on the player has been trusted with it."}]

- `lore` is the address of the piece: the id, a colon, and what it is, such as `brannoc:fears`, `kesh_planet_2:history.91`, `human_officer_b:long`. The list shows them, and `python tools/lore_told.py brannoc oath` prints the full text of every waiting piece that holds the word.
- `at` is the place where it happens: a node of a dialogue, the `id` of a spoken act, a step of a quest, `day_1` of a character, or a marker of a room, ship, place or thing that has a model. So something that is only read on a screen is told by the room where that screen hangs.
- `how` says what the player sees, hears or does there, and what it changes for them.
- **The script checks** that the piece and the place exist, that a name or word is really spoken there, and that no text about a thing counts as its own way to the player. Whether it is felt, only a reader can judge. While the telling entry is a `draft` or isn't `ready`, the piece counts as told in a draft.
- **What counts as lore:** of a people everything in `values` but its colors, money and numbers, with each name and each untranslated word a piece of its own; of a world each line of history, `people`, `geology`, `name_origin` and names; every `secret`; and `long` of events, persons, characters,
  capitals, stations, derelicts, ships, rooms, goods, clothes, tools, containers and the like, because it says how people live.
- **What doesn't:** numbers; `short` and `look`; `long` of worlds, places, effects, debris, asteroids, nebulae and anomalies, which says what one sees there; `scan`, which the player hears by scanning; `hail`, which is spoken already.
- **Crew profiles** stay where they are. Each heading of a `crew-profile.md` is a piece, as `long-winter/crew-profile.md:life_aboard`, except those that hold measures, the bridge and other rooms. Renaming a heading changes its address.
- A first idea for a waiting piece goes into `stories/lore-ideas.json`, in a few words.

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

## Versions and ids

- `version` rises with any change that could break a reader: a field that is gone, renamed or means something else, another unit, or a retired id. New
  entries, kinds and fields, and new numbers, don't raise it.
- **An id is never used again.** `retired` lists each one that ended: `id`, `replaced_by` (an id or null) and the `version`. The script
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
- **The year of an event** is written once, in `entries/event/<id>.json`. In a world's history write `{"event": "<id>", "what": "..."}` and say what it meant there; the
  script fills in `years_ago`. What concerns one world alone gets its own `years_ago` and no event. `after` names events that must be older. Add `"before_ships": true` to a
  line that is older than the first ships of its people, such as an impact.
- **A new kind** is a folder in `entries/` and a schema with the same name.

## What the script checks

Missing or overlong text, dead paths, ids used twice, links to nothing, values out of range, power that doesn't add up, hand weapons too strong or too
weak, names written into other texts, world names that differ from the system's data, and models that have no entry yet. For lore (`tools/lore.py`): years out of order,
events before their causes, people on a world before they had ships, fewer people on a world than in its capital, and words that give a secret away. That last test finds
only repeated words, so read the secret yourself too.

For stories in the old form (`tools/story_check.py`): conversations that nobody can leave, parts that nobody can reach, a choice where every answer may be closed, steps and optional tasks that can't be finished with what the player can do by then, endings
nobody reaches, two things starting at once, rooms, markers, clips and people that don't exist, and facts that nothing ever asks for.
It checks logic and never the writing.

For directing (`tools/performance.py`): clips that a person's model lacks, markers that a room lacks, cues for people who aren't there, words that the line doesn't hold, marks that a translation lacks, a performance without an intent, scenes that guess at seconds, and a day with a watch that nothing fits.

It remembers what it measured in `.cache.json`, so only changed models are read again. A model that is missing or half written keeps its last
measurements. `--check` writes nothing. `--show <id>` prints one finished entry.
