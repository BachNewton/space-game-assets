# Changes since release v2

For engineers who already load these assets. The notes of release v3 come from this list.

- **The contract**: `contract.json` is the one file for whoever builds the engine: one JSON Schema for `catalog/catalog.json`, schemas for the other content files, the guides, and an example of each kind. Its number `contract` rises when a format changes. Everything in `catalog/catalog.json` is checked against it.
- **New in the catalog**: `new_game` at the top says where a game begins. A room's `layout_rooms` names the rooms of the floor plan that its model fills, a station's `docks` says which dock is for a starship and which for shuttlecraft,
  and a culture's `trade_with` how it trades at the start. The order in which stories move on, docking step by step, doors, reach and eye height are written down (`catalog/README.md`, `docking-standard.md`, `building-a-game.md`).
- **Plants** are new, a folder `plants/` and a kind `plant` of the catalog: an elm in four shapes with three lighter versions, aspidistra, lily, pothos, tulips, violets, daisies, periwinkle as ground cover, pots and vases;
  a birch in two shapes with three lighter versions, fern, moss, and lettuce, chard, basil and tomato at several ages, each with a lighter version; a flowering cherry and hazel shrubs; cut branches for a vase or a bowl; grass and turf; a huge climber for a wall or a pipe;
  stones, driftwood, and `soil_bed`, a tile of soil for beds. `pots/pots.glb` also holds a water bowl with a lid (`bowl_dark`) and a tin for a sprout (`ration_tin`).
  from other worlds, the Oshene `tallyfan`, the Amarit `nightpod`, the Selvane `duskscroll`, the Lorune `marginmoss` in its case, and the Hallin `hearthlichen` on its stone and `lampbean`.
  `nightpod` and `duskscroll` have a fourth state `_shut`, and `lampbean` a fourth state `_unlit`.
  All but trees, shrubs, cut branches, stones and wood come fresh, thirsty and dead. Wind is in `COLOR_1`, and light goes through the leaves (`plants/README.md`).
- **Rooms of the Common Resolve** (`common_resolve_bridge`, `_engine_room`, `_medical_bay`): new look. Every lamp carries its settings for three states in its extras:
  normal, `alert` and `power_loss` (`interior-standard.md`). Gone: in the bridge `Planters`, `Collision_Planter_P`, `Collision_Planter_S`; in the medical bay `Collision_Tub_P`,
  `Collision_Tub_S`, `Tub_Pebbles_01`, `Tub_Pebbles_02` and `Plant_15` to `Plant_20`.
  The stand-in corridors are gone as well, because the ship gets real hallways: `Corridor` (`Corridors` in the engine room), `Lamp_Corridor_01` and `Lamp_Corridor_02`. `Ship_Origin` moved in all
  three, so place them by that marker. Doors slide about 5.5 cm further.
- **New room**: `common_resolve_briefing`, next to the bridge, with the clip `Hologram_Off`. Its glass is `Screen_Display` (the wall), `Screen_Place_01` to `_09` (one before each `Seat_nn` at the table), `Screen_Map`,
  `Screen_Slate_nn`, `Screen_Presenter_nn`, `Screen_Wall_nn` and `Screen_Door_01`, with the new ids `mission` and `keys_briefing` of `ui/instruments/instruments.json`.
- **New room**: `common_resolve_security`, with two cells, lockers and a watch desk. Whoever is searched stands at `Stand_05`, and whoever writes it down uses `Interact_04`.
  Its glass is `Screen_Watch_nn` (the desk), `Screen_Cell_01` and `_02` (inside the cells), `Screen_Record_01` and `_02`, `Screen_Slate`, `Screen_Wall_nn` and `Screen_Door_nn`, with the new ids `cells`, `weapons`, `record`, `cell_call` and `keys_security`.
  The engine room has new lamps at its desk, `Lamp_Desk_01` to `_03`, on `DeskLight`.
- **New rooms**: `common_resolve_officer_quarters` and `common_resolve_crew_quarters`, with `Ship_Origin` to place them by. Hide `View_Room_Officer_Quarters` and `View_Room_Crew_Quarters` of the ship where they are shown. Doors `Door_30` and `Door_31` of the hallways close them.
  Clips: `Shutters_Close` in both; `Bedroom_Door_Open` and `Seat_01_Turn` to `Seat_03_Turn` in the officer's; `Bunk_01_Open` to `Bunk_12_Open` (the curtains) and `Washroom_Door_Open` in the crew's.
  Markers: `Seat_01` to `_15` and `Bed_01`, or `Seat_01` to `_19` and `Bed_01` to `_12`; `Entry_01` and `Interact_01` to `_03` in both. Their glass is `Screen_Desk_nn`, `Screen_Bed_nn`, `Screen_Wall_nn` and `Screen_Door_nn`,
  with the new ids `duties`, `watches`, `rest` and `room` of `ui/instruments/instruments.json`.
- **The counselor's room** is part of `common_resolve_medical_bay`, as nodes `Counsel_…`, with `Seat_Counselor`, `Seat_Guest_01` and `_02`, lamps of its own and `Door_34` of the hallways. In the floor plan it is `Room_Counsel`. Its clock has hands to turn,
  `Counsel_Clock_Hour` and `Counsel_Clock_Minute`. The bay's cove light has twelve lamps, `Lamp_Cove_01` to `_12`; the first four are shorter and moved.
- **Medical bay**: its glass can be drawn on, like the bridge's: `Screen_Medics_nn` (the desk), `Screen_Bed_01` to `_06` (the heart of whoever lies at `Bed_nn`) with `Screen_Keys_01` to `_06` beside them, `Screen_Treatment_nn`,
  `Screen_Scanner` (it moves with the scanner), `Screen_Care_nn` (the care room, `Bed_07`), `Screen_Bench`, `Screen_Visitor`, `Screen_Wall` and `Screen_Door_nn`. New ids in `ui/instruments/instruments.json`: `body`, `ward`, `keys_bed` and `keys_medical`.
  The material `Displays` is only on these panes now. Small labels, and the keys on the beds, have `Lit labels`.
- **Plants in rooms** are named for their kind, `Plant_<kind>_<nn>`, and carry the name of their shape in the extra `plant`. In the medical bay these replace `Plant_01` to `Plant_14`. New there: a daisy in a closed glass beside a bed (`Plant_daisy_01`, `Glass_daisy_01`).
  One part, `GardenLedge_Pebbles`, replaces `GardenLedge_Pebbles_01` to `_12`.
- **`night`** is a fourth light setting on the lamps of both quarters and of the counselor's room.
- **The three officers** have 48 body movements. `Hand_L` and `Hand_R` sit inside the closed fist. `Talk` begins and ends in the pose of `Idle`.
  New clothes, hair, faces and bodies; Moss is clearly a woman now, with hair to the jaw. `Tunic`, `Trousers` and some badges have blend shapes named `Fold_…`, which every body clip moves, so import blend shapes and their weights. Short hair has a
  material of its own, `HairClose`. Cloth uses `KHR_materials_sheen`, and bone weights are 16-bit normalized numbers.
- **The people of the first day** have their own models: `common-resolve/crew/officer_sarkis.glb`, `officer_brandt.glb`, `officer_koskinen.glb`, `officer_lindqvist.glb`, and `common-resolve/civilians/human_anton.glb` and `human_nare_child.glb`.
  `officer_ochre.glb` is Ruiz, with a built left hand (`Hand_Shell`, `Hand_Metal`, `Hand_Grip`). Hair is made of narrow strips and single hairs with alpha, up to 60,000 triangles a person.
- **Everybody's stance** is new: `Idle` lasts 8 to 14 seconds and differs from person to person, with resting hands and feet under the hips. `Seated`, `Talk` and `Listen` follow it. Trousers fall in folds over the shoe. Slate's tunic is a grayer blue.
- **New people**: `common-resolve/crew/officer_park.glb` (Joon Park) and `officer_aalto.glb` (Ines Aalto); `common-resolve/civilians/human_teen_child.glb`, `human_father.glb` (with a built right hand) and `human_nare_night_child.glb` (Nare in pajamas and socks).
  `human_resident` and `human_townsperson` are made anew: the nodes of the apron, the cap and the arm bands are gone.
- **New clips of single people**: `Kneel`, `Seated_Floor`, `Seated_Floor_Listen` and `Seated_Knit`, the last with `common-resolve/equipment/knitting.glb`. New nodes `Socks` and `Bandage_R` (`building-a-game.md`, "The body").
- **Physics for what hangs loose**, where a person has it: bones `Sway_<what>_<nn>` with the numbers of `VRMC_springBone` 1.0 in their extras, capsules in `extras.sway_body` of the hips, and loose cloth in `TEXCOORD_1` with
  `extras.cloth`. It is optional: everything looks right without it (`building-a-game.md`, "Importing").
- **Children** are a kind of their own: their files end in `_child.glb`, and they have every clip of an adult except fighting and weapons.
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
- **Co-op:** a player who joins a friend's world is a guest aboard the same ship, and can have a ship of their own, of which they are the captain. Only the host saves.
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
- **The injured and the disabled:** each `culture` says in `care` how they are treated, how somebody hurt gets to the medical bay, and whether its ships are built for everybody.
- **Mixed crews:** each `culture` says in `company` how many of other peoples serve aboard, and which. A layout file can promise `carry` and `step_free`.
- **Names and languages.** Each `culture` has `language` (sound, own name, names that others use, words that stay untranslated), and each home world has `names`.
- **`meanwhile`** in a dialogue says what goes on around a decision, for as long as the player thinks.
- **The world never freezes, and nothing rushes the player.** The story's hours pass only through the new effect `pass_hours`. No timers. Scenes have lost `view` and `camera`: everything is seen through the player's eyes.
- **First person only.** There is no camera behind the ship or the person, and the HUD is small (`ui/style.md`, "Through your own eyes"). Flight, battle, docking, scans, maps, cargo and trade have no screens:
  they happen in the world, on the glass of consoles, tables, wrists and beds (`ui/instruments/instruments.json`).
- **Effects** (`effects/README.md`) and **menus, instruments, icons and fonts** (`ui/style.md`) are new. None has been tried in a game engine.
- **Lighter versions for a distance**: asteroids, containers, deposits, loose ore, debris, torpedoes, satellites, beacons, derelicts and civilian ships have `<name>_LOD1.glb`, `_LOD2` and some `_LOD3` beside the full
  model. An asteroid no longer holds its versions inside: its node `<name>_LOD0` is now `<name>`, and `<name>_LOD1` and `<name>_LOD2` are files.
- **Naehal** (`hallin_elder`, `long-winter/civilians/hallin_elder.glb`) is a new model of 28.4 MB and 207,992 triangles, in the detail of the crew, with three lighter versions. Gone: the materials `Plum felt robe`, `Cream knit stole`, `Amber sash`, `Felt slippers` and `Fleece lining`, the nodes `HallinElder` and `HallinElderRig`, the combined bones `fingers_L` and `fingers_R` (each finger has its own),
  his color variants (`files.tones`), and the character's `stand_in`. New: nodes `hallin_elder_Head`, `Hands`, `Coat`, `Trousers` and `Shoes`; materials `Skin` (the head) and `Skin_Hands` (everything else that is bare), `Fur`, `Cornea` and `InnerLid` (a clear second lid, two parts under one name); the 27 face shapes and all clips of the crew. His rig is `OfficerRig`, like everybody's in the crew.
  Three clips that only he has: `Seated_Hand_Rest`, `Seated_Press` and `Seated_Listen`, for a table 0.74 m high (`building-a-game.md`, "The body").
- **Keepsakes** (`trade/keepsakes/`) are new, things of one person that matter in a story: `hallin_player`, a recorder with the nodes `Body`, `Reel`, `Window` and `Key`, the clips `Press` and `Play` (loops), and the markers `Touch_Key`, `Sound_01` and `Grip_Main`; and `hallin_letters`, with the nodes `Body` and `Cord` and the marker `Grip_Main`.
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
- **Common Resolve**: a new ship under the same file name, `common_resolve.glb`. It is 240 m long: a sphere of homes behind six armor petals that close and spread, six tanks, an
  engineering block with two hangars, and the drive coil. Its place, axes and top node `CommonResolve` are as before. All clips of before are still there.
  - **New clips**: `Petal_01_Close` to `Petal_06_Close`, `Petal_01_Spread` to `Petal_06_Spread`, `Port_01_Extend` and `Port_02_Extend`.
  - **Engines**: `Drive_Ignite` stretches `EngineLight_nn` along the thrust only. The bells glow with the materials `Engine core` and `Engine rim`.
  - **Running lights**: the markers `RunningLight_01` to `_10` carry `color`, `candela` and, if they flash, `seconds_on` and `seconds_off` in their `extras`; `EngineLight_nn` carries `color` and
    `candela`. So a game can draw the ship as points of light from far away.
  - **Shield**: `effects/shield.glb` fits the new shape and has the blend shapes `Petals_Closed` and `Petals_Spread`.
  - **Damage**: `damage/common_resolve_sections.glb` and `.json` replace `common_resolve_damaged.glb` and `common_resolve_wreck.glb`, which are gone. 34 sections can be hurt or break
    away; `states` in the `.json` holds the two old looks and one between them. The file requires the glTF extension `KHR_mesh_quantization`.
  - **Shuttles arrive on a slope**: `Dock_01_Approach` and `Dock_02_Approach` lie 4.5 m above the ship's axis, `Dock_01_Hold` and `Dock_02_Hold` 13.4 m, so that a shuttle clears the sill of the hangar.
  - **At arm's length**: one connected handrail network leads from every airlock to the docking ports, hangars, beam turrets, launchers, tractor beams, tanks and the spine. Posts
    stand about 1.4 m apart, each with a ring for a tether. Every fifth has an amber sleeve, the marker `Grab_nn`, and mostly a sign with the way back to the airlock.
    The petals carry hooks for a tether and plate numbers, such as `3-12`: petal 3, plate 12. On their inside, lamps run along the ribs, and signs name each rib for whoever looks out of a window.
    All of it is in `Near_…` nodes, which a game leaves out beyond 100 m: `building-a-game.md`.
  - **Paint**: every plate and painted part has a second, fine picture that repeats, at 0.6 mm for each pixel. It uses `KHR_texture_transform` on the same picture places (`TEXCOORD_0`).
  - **Docking ports**: the collar is 6 m from the lobby when pulled in and 13 m when extended. People crouch through a lit gangway, `PortGangway_nn`, to the hatch `PortHatch_nn`.
  - **Inside**: both quarters reach out to the hull and have four wide windows each. Behind every other window lies a room 5 m deep, lit, dim or dark. The places of all rooms are in `floor-plans/common-resolve.json`.
  - **Shading is stored as bytes**: `COLOR_0` is 8 bits for each channel, normalized, instead of decimals. Any glTF importer reads both.

  Old and new names:

  | Old | New |
  |---|---|
  | `BayDoor_P_Fore`, `BayDoor_P_Aft` (and `_Panel`) | `BayDoor_01_Upper`, `BayDoor_01_Lower`: the door of each hangar now parts up and down |
  | `BayDoor_S_Fore`, `BayDoor_S_Aft` (and `_Panel`) | `BayDoor_02_Upper`, `BayDoor_02_Lower` |
  | `Collision_BayP_…`, `Collision_BayS_…`, `Collision_BayDoor_P_…`, `Collision_BayDoor_S_…` | `Collision_Bay_01_…`, `Collision_Bay_02_…`, `Collision_BayDoor_01_…`, `Collision_BayDoor_02_…` |
  | `AirlockDoor_nn_Panel`, `AirlockInnerDoor_nn_Panel` | `AirlockDoor_nn`, `AirlockInnerDoor_nn`: the door itself carries this name now, where a marker stood |
  | `Turret_nn` as a marker, with `Turret_nn_Gun` | `Turret_nn` and `Turret_nn_Gun` are the turret's own parts, 01 to 06, with `Turret_nn_Gun_Lights`. 07 to 10 are gone, and so are `Muzzle_07` to `_10` |
  | `Collision_AirlockFloor_nn`, `…BackA_nn`, `…BackB_nn`, `…WallA_nn`, `…WallB_nn` | `Collision_Airlock_nn_Floor`, `…_Back_a` to `_c`, `…_Wall_a`, `…_Wall_b`, `…_Front_a` to `_c`, `…_Roof` |
  | `Collision_Bow`, `_Core`, `_Mid`, `_Shoulder_…`, `_ArmP_…`, `_ArmS_…` | `Collision_Section_nn_…`, one set for each section |
  | `FTLCore`, `FTLCell_nn`, `FTLRail_P_nn`, `FTLRail_S_nn` | `FTLCore_01` to `_08` |
  | `RunningLights`, `Windows`, `CommonsSkylights` | `Lights` |
  | `Handrails` | `Near_Section_nn`, one for each section |
  | `AccessPlates`, `Airlocks`, `HangarFittings_nn`, `HangarShell`, `LifeboatHatches`, `MainEngines`, `PortsAndShieldNodes`, `ThrusterPods`, `TractorBase_nn`, `TractorMount_nn`, `WeaponMounts` | part of `Hull` |
  | `EngineLight_1` to `EngineLight_4` | `EngineLight_01` to `EngineLight_04` |
  | `Tractor_03`, `TractorVanes_03` | gone: there are two tractor beams |

  New: `Near_Section_nn`, `Near_Turret_nn`, `Near_AirlockDoor_nn`, `Near_PortReach_nn`, `Near_PortHatch_nn`, `Petal_nn` (and `_Lights`), `PetalRam_nn`, `PetalRod_nn`, `PortSleeve_nn`, `PortReach_nn`, `PortGangway_nn`, `PortHatch_nn`, `PortCover_nn_Left`, `PortCover_nn_Right`,
  `PortMedium_01`, `PortMedium_02`, `Port_nn_Light_Safe`, `Port_nn_Light_Unsafe`, `Bridge_Windows`, `View_Room_Science_Lab`, `View_Room_Officer_Quarters`, `View_Room_Crew_Quarters`,
  `View_Room_Commons`, `View_Room_Cargo` and `View_Room_Cargo_02` (the insides of the hangars, with their lamps and `Collision_Bay_nn_…` below them), `View_Hallway_02`, `View_Airlock_01` to `_04` (with `AirlockInnerDoor_nn` below it), `Lamp_Airlock_nn`, `Lamp_Bay_nn_mm`, `Lamp_Port_nn_mm`, and collision for petals, ports and hangar crates.
  More of: `Escape_nn` (28) and `Grab_nn` (254).

- **Good Errand**: a new shuttle under the same file name, `good_errand.glb`, 11 m long, with an interior to walk through. Its front is still -Y (+Z in the file).
  - **Ways in**: a ramp at the stern that leads into an airlock, instead of a hatch in the side. `Hatch_Open` lowers it. The docking port `Port_01` is in the nose and no longer at the side; `CollarHatch_Open` opens it.
  - **Gone**: the markers `BoardingHatch` and `CollarHatch`. The halves of the hatch in the nose are `CollarHatch_P` and `CollarHatch_S`.
  - **Height**: its origin stands 2.55 m above the ground it lands on, not 2.26 m (marker `Gear_Contact`). `Dock_01_Rest` and `Dock_02_Rest` of the Common Resolve lie 0.25 m higher for that.
  - **New clips**: `Petal_01_Close` to `Petal_04_Close` (armor over the windows), `Gear_nn_Longer`, `Gear_nn_Shorter`, `Ramp_Higher` and `Ramp_Lower` for uneven ground, `Door_01_Open`, `Locker_01_Open`,
    `Locker_02_Open`, `Seat_03_Fold` to `Seat_08_Fold`, `Stretcher_01_Open`, `Stretcher_02_Open`.
  - **Instruments**: ten `Screen_…` panes that a game draws on, and real lamps for normal, alert and power loss.
  - **Breakaway sections**: `damage/good_errand_sections.glb` and `.json`, nine sections. **Shield**: `effects/good_errand_shield.glb`.
- **The Common Resolve can be walked from end to end.** New: `common_resolve_hallways` (all hallways, lifts, ladders, doors, signs and wall maps) and the rooms `common_resolve_transporter`, `common_resolve_airlock` (one for all four airlocks), `common_resolve_science_lab`,
  `common_resolve_commons` and `common_resolve_cargo` (the port hangar). Lift and ladder stops, port passages and pressure doors are nodes of their own (`building-a-game.md`, "Names that mean something"). What a story can show, hide or turn over in the rooms is
  in `building-a-game.md`, "What a story can change in a room".
  In the catalog the hallways are `files.hallways` of `human_ship`.
- **Lamps have a `priority`** and, where it is 1, `alone_cd`, in the hallways and these rooms: which lamps to keep when an engine can't burn them all, and how bright they are then (`interior-standard.md`).
- **Floor plan of the Common Resolve:** `Door_01` is 2.12 m high and `Door_13` 2.15 m, as in the finished rooms. `Hallway_02` has its bays in the outline. `hull_changes` has the line for `View_Room_Cargo`.
- **Wall maps** for any ship come from its floor plan: `tools/ship_map.py`.
- **Contract:** `stand_in` of a `character` may be missing. Then the model in `person` is their own.
- **The first stories** are in the catalog, all of them drafts. A new game begins with them, at 16:00 in the transporter room: `the_watch_list` (voyage), `the_kettle` (mystery), `the_day_that_is_missing` (detour) and `first_night` (crossing). Later come `the_tray` (detour), `the_second_call` (encounter),
  `casting_on` (bond), `the_quiet_sheet`, `the_other_ship` and `the_two_tones` (echoes), and `the_listening_watch` (voyage), which begins when the player has set a course for the world `human_planet_6_moon_1`. `python tools/play.py` plays them in the terminal.
  New in the format: the kind `thing`; `story` in every quest, with `holds`, `away` and `back`, `meets`, `if_passed`, `bond`, `noticed_when` and `echo_of`; `begins`, `branches` and `answers_of` in dialogues; an ending in a `branch` of a quest; `by_voice`; the conditions `speaks_to`, `talked` and `watch`;
  the effect `pass_until`; the deed `nights_under_way`; `silent` facts; `stays` in `holds`, when the player can't leave the room either; an entry of `day` without `room`, when somebody is in their own cabin and not to be seen; `appear` at their own `place`, which brings somebody back into their `day`. What an engine does for each of the seven kinds of stories is in `building-a-game.md`.
- **Battles in stories, as a draft:** the kind `battle`, the conditions `ship` (with `shield`, `hull` or `near`) and `ordered`, and the effect `damage`. `start` can begin a battle. What we need an engine to be able to do is in `building-a-game.md`, and the fields in `catalog/README.md`.
- **Two more stories:** `the_six` (voyage), at the planned station `human_ice_station`, and `nine_days` (encounter) with the battle `the_gate`. `the_listening_watch` and `the_six` now wait to begin while another story holds the player, so their `starts_when` has an `all` around `visited`.
- **The station Open Door is new** (`common-resolve/open_door.glb`): new shape, 728 m tall, two starship berths, a cargo bay with two pads, two airlocks, homes behind every window. Same path, origin and axes.
  Gone: `Berth_01` and `Berth_02` (use `PortMedium_01` and `_02`), `Hangar_*`, `HangarNodes_*`, `BayField_02`, `Dock_03` to `Dock_06` (`_Approach`, `_Hold`, `_Rest`; `Dock_01` and `Dock_02` stay, one for the starship at each berth), `Trigger_05`, `Trigger_06`, `Berth_*_Clamp_*_Jaw`, `Berth_*_ClampSocket_*`, `Berth_*_GangwayFrames`, `Berth_*_Tunnel`, `Berth_*_Boom`, `Garden*`, `Hull`, `HullFittings`, `Tower`, `Windows`, `RunningLights`, `Reactor`, and all old
  `Collision_*`. Gone materials: `Displays`, `Display force field`, `Leaves`.
  `Berth_<nn>_Clamp_<n>`, `Berth_<nn>_Gangway_P/S`, `Berth_<nn>_ServiceArm_P/S` and `SensorRing` are meshes themselves now and move with the same clips.
  New clips: `Airlock_<nn>_Open`, `Airlock_<nn>_Inner_Open`, `BayDoor_01_Open`, `Shutters_Close`, `Bulkheads_Close`, `BlastDoors_Close`, `Weapons_Deploy`, `Scan`.
  New markers: `PortMedium_`, `BayApproach_`, `Pad_`, `Airlock_`, `Interact_Airlock_`, `SuitRack_`, `Escape_`, `Muzzle_`, `RCS_`, `Tractor_`, `Plant_`. New parts: `Section_`, `Near_`, `View_`, `PortHatch_`, `*_Light_Safe/_Unsafe`, `*_Light_Go/_Wait`.
  Real lamps: `Lamp_Airlock_*`, `Lamp_Bay_*`, `Lamp_Gangway_*`.
- **New room: the Promenade of Open Door** (`open_door_promenade.glb`, `human_promenade` in the catalog), with `Prop_`, `Plant_` and `Notice_` nodes, the clips `<Shop>_Close`, and the new ids `station_board`, `station_clinic`, `station_security`, `station_calls`, `station_shop` and `ship_map` of `ui/instruments/instruments.json`.
- **New rooms: Arrivals and the Register of the Missing of Open Door** (`open_door_arrivals.glb` and `open_door_missing.glb`, `human_arrivals` and `human_register` in the catalog), with `Prop_`, `Plant_`, `Card_<People>_<nn>`, `Card_Found_<nn>`, `Interact_Weapons`, `Interact_Water`, `Interact_Lost` and `Interact_Register`. In the floor plan `Room_Arrivals` is 5.2 m high and `Room_Missing` has a bay with windows.
- **Plants can name the state to begin with:** the extra `state`, `fresh`, `thirsty` or `dead`.
- **New glass `station_register`** in `ui/instruments`: one asks for a missing person by people, letter and a short list. Its part `answer` is empty at rest.
  A room's `layout_rooms` now works for stations too. `human_station` has 1 bay, with two pads.

## Coming next, not in the repo yet

- **File names**: eleven ships and places get new names, among them `good_errand` (First Duty), `day_trip` (Landfall) and `slow_and_certain` (Long Haul).
