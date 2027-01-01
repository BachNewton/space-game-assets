# Changes since release v2

For engineers who already load these assets. The notes of release v3 come from this list.

- **One file**: `catalog/catalog.json` now also holds the guides (`guides`), the JSON Schemas (`formats`, `formats_built`), the other data files (`data`, by path) and instructions for an agent (`start`). `entries` is as before.
- **Rooms of the Common Resolve** (`common_resolve_bridge`, `_engine_room`, `_medical_bay`): new look. Every lamp carries its settings for three states in its extras:
  normal, `alert` and `power_loss` (`interior-standard.md`). Gone: in the bridge `Planters`, `Collision_Planter_P`, `Collision_Planter_S`; in the medical bay `Collision_Tub_P`,
  `Collision_Tub_S`, `Tub_Pebbles_01`, `Tub_Pebbles_02` and `Plant_15` to `Plant_20`.
  The stand-in corridors are gone as well, because the ship gets real hallways: `Corridor` (`Corridors` in the engine room), `Lamp_Corridor_01` and `Lamp_Corridor_02`. `Ship_Origin` moved in all
  three, so place them by that marker. Doors slide about 5.5 cm further.
- **New room**: `common_resolve_briefing`, next to the bridge, with the clip `Hologram_Off`.
- **New room**: `common_resolve_security`, with two cells, lockers and a watch desk. Whoever is searched stands at `Stand_05`, and whoever writes it down uses `Interact_04`.
  The engine room has new lamps at its desk, `Lamp_Desk_01` to `_03`, on `DeskLight`.
- **The three officers** have 48 body movements. `Hand_L` and `Hand_R` sit inside the closed fist. `Talk` begins and ends in the pose of `Idle`.
  New clothes, hair, faces and bodies; Moss is clearly a woman now, with hair to the jaw. `Tunic`, `Trousers` and some badges have blend shapes named `Fold_…`, which every body clip moves, so import blend shapes and their weights. Short hair has a
  material of its own, `HairClose`. Cloth uses `KHR_materials_sheen`, and bone weights are 16-bit normalized numbers.
- **Weapons, scanners and tools**: `Grip_Main` and `Grip_Off` follow one rule (`universe-guide.md`, section 10). Put an item under `Hand_R` so that its `Grip_Main` lies exactly on it.
  15 items changed. The Brannoc crew's hand markers still point the old way.
- **Catalog**: format version 3. Every planet and moon has its whole orbit, tilt, seasons, light, air, ground and composition, described in `catalog/schema/built/world.json`. `values.model_faults` names known faults of a model, such as a blocked marker.
- **Sky**: 48,505 stars, each with its own place in space, and nebulae to fly into (`shared/sky/README.md`), without bloom. The stars are invented and spread like those near the Sun.
- **Anomalies** (`shared/sky/anomalies/README.md`) are new: a black hole, a pulsar, two stars that share gas, a planet without a sun, a young system, and the Still Field. Each is a shader and an entry of the
  new kind `anomaly`, with its dangers and what a player can find out. `star-map.json` has their places under `anomalies`. The Still Field's `values.field` is a rule of motion to program.
- **The rogue planet can be landed on** (`shared/sky/anomalies/rogue_planet/`): a globe, a moon, a crack with a way down past the layers of ice to a vein of old salt, and a dark plain with a ridge of ice, each with lighter versions `_LOD1` and `_LOD2`.
  New to wire: `surface` in its catalog entry, `rogue_ground.glsl` for ice, salt, glow and vapor, and `ROGUE_VAPOR` in `rogue_planet.glsl`. The costs of all anomalies are given as counted work (triangles, draw calls, pixels, reads) instead of milliseconds.
- **Story**: quests, conversations, scenes, characters and remembered facts have their format now, as kinds of the catalog with their schemas (`catalog/README.md`, section "Stories"). Every line of text has its own id
  in `catalog/text/en.json`. There are no stories in it yet, so build the reader against the schemas.
  Keep a diary of what the player does from the first minute (`did`, the table of deeds in `catalog/README.md`): stories ask for it much later.
- **History**: every world has `lore` (history, people, geology, name_origin), and events that several worlds share are entries of the kind `event`.
- **Worlds**: `surface` can hold `sulfur`, and a gas giant's `made_of` follows from its density. Eleven worlds locked to their star have no axial tilt any more: Pretext, Caveat, Pounce, Cinder, Soot, Slag, Cairn, Granted,
  Shoal, Farthing and Skint. The moon Interest circles backward (`inclination_deg` 178.1). In `effects/weather.json`, Crucible has no air and Stillhammer no lightning. Sweetheart Deal, Tarn, Quench, Second Hand, Sealing
  and Brinewell have weather now.
- **New culture** `idrin`, the administrators of the Mandate: planned, no model yet.
- **Co-op:** a player who joins a friend's world is the captain of a different ship, and may come aboard the friend's ship.
- **Instruments have a `format`,** 2D or 3D, and the reason for it. `draw` says how an engine puts each on a pane, and `depth` how deep a 3D one is.
- **Touch panels are instruments now:** `keys_<desk>` for eight desks, `sliders` and `door`, with one part for each key.
- **Instruments drawn larger.** `ship` is the real outline of the Common Resolve, lying with her bow to the right, with the new parts `areas` (`sphere`, `petals`, `tanks`, `engines`, `coil`). `target` has `their_shield_port` and `their_shield_starboard`.
  On `flight`, `drift` lies on the view ahead: 90 degrees to the side, 30 up and down. `around`, `shields` and `bearing` are seen from behind and above, bow away from the viewer.
- **Bridge of the Common Resolve**: every pane of glass is a node of its own, `Screen_<station>_<nn>`, with `shows`, `format`, `width_m` and `height_m` in its extras and its own `TEXCOORD_1` (`interior-standard.md`, "Glass that shows something").
  The material `Displays` is no longer part of the consoles, the wall fittings and the plot table. `surface` of a lamp can hold a `*`: `Screen_Helm_*/Displays` means all panes of that station.
  New: `DeskControls`, and `Stand_04` at the plot table. The chairs at the helm and at operations turn by 70 degrees, the others by 75.
- **People are directed** (`catalog/README.md`, "Directing people"; `building-a-game.md`, "Making people speak and move"). In a dialogue, `clip` and `face` of a node are gone. New: `performance` (cues), `waiting`, `setting`, `if_left`, and `marked`, the line with its marks.
  A scene has no `length_s` and no `at_s` any more: acts come in order, with `with`, `after` and `wait_s`, and a spoken act has an `id`, which is also the id of its line. `walk_to`, `play` and `look_at` are now one act, `cue`. `day` of a character says where they are by watch.
  `performance` in `catalog.json` has expressions, mouth shapes by sound, limits for eyes and head, and how lively each species is.
- **`noted`, `note` and `noted_deeds`:** what a later story asks about. The player gets a quiet sign for it.
- **Transporters:** each `culture` says in `transporter` whether it uses them and who the pads are for. With `pads: none` the room `Room_Transporter` has no `Pad_nn`.
- **Genes and implants:** each `culture` says in `body` what may be changed in a person, and how it shows.
- **Names and languages.** Each `culture` has `language` (sound, own name, names that others use, words that stay untranslated), and each home world has `names`.
- **`meanwhile`** in a dialogue says what goes on around a decision, for as long as the player thinks.
- **The world never freezes, and nothing rushes the player.** The story's hours pass only through the new effect `pass_hours`. No timers. Scenes have lost `view` and `camera`: everything is seen through the player's eyes.
- **First person only.** There is no camera behind the ship or the person, and the HUD is small (`ui/style.md`, "Through your own eyes"). Flight, battle, docking, scans, maps, cargo and trade have no screens:
  they happen in the world, on the glass of consoles, tables, wrists and beds (`ui/instruments/instruments.json`).
- **Effects** (`effects/README.md`) and **menus, instruments, icons and fonts** (`ui/style.md`) are new. None has been tried in a game engine.
- **Lighter versions for a distance**: asteroids, containers, deposits, loose ore, debris, torpedoes, satellites, beacons, derelicts and civilian ships have `<name>_LOD1.glb`, `_LOD2` and some `_LOD3` beside the full
  model. An asteroid no longer holds its versions inside: its node `<name>_LOD0` is now `<name>`, and `<name>_LOD1` and `<name>_LOD2` are files.
- **Trade** (`trade/README.md`) is new: 39 goods, 14 kinds of money, 38 crate loads, a shop counter, a price board, and 58 containers. Each of 13 peoples builds its crates in four sizes that all stack on each other.
  Every container has the clip `Open`, its place for cargo is the marker `Load_01`, and the next crate stands at `Stack_01`.
  **Tags** (`trade/tags/`) hang on the markers `Tag_01` and `Tag_02` of every container: their materials `Field_Owner`, `Field_Contents` and `Field_Handling` take a picture each (`trade/README.md`, "Tags").
- **Mining** (`mining/README.md`) is new: 75 deposits, each material whole, half mined and used up, in the ground and in asteroids (sulfur only in the ground), 13 packed materials, loose pieces of each, and five tools.
  The drill aims at the markers `Ore_nn`. Deposits carry no warning signs: somebody aboard or the hand scanner says what they are.
- **Catalog, trade and mining**: every good, currency and material has its model now. New kinds: `container` (size, room, load in kilograms, and in `suits` the dangers it is made for) and `market` (the counter and the price board).
  A good's `files.load` is a tray full of it, and `values.load` says the crate size and the number of pieces. A material's `files` hold `deposit_ground`, `deposit_asteroid` (each whole, half, empty, in that order)
  and `pieces`. `files.sign` is the picture of a good or material for a tag, `files.tag` the tag of a container, `files.load_cold` and `files.load_fragile` a load for those two crates. No id was renamed or retired.
- **The economy is a few states, and no amounts** (`supply`, `trade_with`, `terms` of a deal, in `catalog/README.md`). Gone from the catalog: how rich a world or asteroid is in a material (`materials` is a list of ids now),
  `mining.hardness` and `mining.kg_per_m3`, `cost_marks_per_day` of ships, and the price factors in `balance.json`. `price` stays, as what people usually pay.
- **How each people lives with plenty and want** is in its entry: `values.economy` (`runs_on`, `way`, `standing`, `lacks`). Background: `universe-guide.md`, section 26.
- **Gone**: `unanimous_LOD1.glb` and `unanimous_LOD2.glb`.
- **Renamed worlds**: now Touchstone, Anneal, Vigil, Quota, Contingency, Abstention, Acquiescence and Firstfire.

## Coming next, not in the repo yet

- **Common Resolve**: a new hull with petals of armor that open and close, a shield to match, and sections that break away. Node names and places change.
- **More rooms for it**: officer quarters, crew quarters, transporter room, hallways and lifts. The places in `Ship_Origin` belong to the new hull.
- **File names**: eleven ships and places get new names, among them `good_errand` (First Duty), `day_trip` (Landfall) and `slow_and_certain` (Long Haul).
- **The first stories** are in the catalog, all of them drafts: the quests `the_watch_list`, `the_kettle`, `the_day_that_is_missing` and `first_night`, with their people, conversations, scenes, facts and things. A new game begins with them, at 16:00 in the transporter room. `python tools/play.py` plays them in the terminal.
  New in the format: the kind `thing`; `story` in every quest, with `holds`, `away` and `back`, `meets`, `if_passed`, `bond`, `noticed_when` and `echo_of`; `begins` and `branches` in dialogues; an ending in a `branch` of a quest; `by_voice`; the conditions `speaks_to` and `talked`; the effect `pass_until`; the deed
  `nights_under_way`; `silent` facts. What an engine does for each of the seven kinds of stories is in `building-a-game.md`.
