# Building a game with these assets

For AI agents, and for people, in any engine. If you are changing the assets themselves, read [CLAUDE.md](CLAUDE.md) instead.

**Permission first.** The assets aren't free to use: a game needs written permission from the owner (`LICENSE.md`). If you don't know whether the people you work
for have it, ask them before you build on this.

## Get everything

A release's zips hold only models and textures. The data, shaders, screens, fonts and guides are in Git, so you need both, from the same release:

    git clone --depth 1 --branch <release> https://github.com/BachNewton/space-game-assets
    cd space-game-assets
    gh release download <release> --repo BachNewton/space-game-assets --dir downloads --pattern "*.zip"
    # unzip every file into this folder; the paths inside already start with the right folder names

- Keep this as its own folder beside the game and import from it. Don't unzip it over a game project.
- Leave out the two `third-party-*` zips. They are only for making new assets.
- Stay on one release. Names still change between releases: `changes.md` lists what changed since the one before.

## Read in this order

1. **`contract.json`**: what every piece of content looks like and what an engine does with it. It is all that an engine's builder needs: it holds this guide, the other guides named here, the formats as
   one JSON Schema, and an example of each kind. Its first lines, `start`, say what is where.
   Then **`catalog/catalog.json`**, the content that follows the contract: one entry for every thing in the game, with its text, numbers, files, size, named points and clips. It is large, so query it with a script instead of reading it.
   `catalog/README.md` explains each field.
2. **`animations.json`**: the clips that every asset of a kind has.
3. The guide for what you are working on:

| Work | Read |
|---|---|
| Ship and station interiors, doors, lifts, lights | `interior-standard.md`, `floor-plans/<ship>.json` |
| Docking | `docking-standard.md` |
| Weapons, shields, damage, movement | `universe-guide.md`, sections 3, 11 and 10 |
| People and crowds | `people-kits.md` |
| Star systems: orbits, seasons, air, ground | `catalog/README.md` ("Planets and moons"), `catalog/schema/built/world.json` |
| Quests, conversations, scenes, and saving what was decided and done | `catalog/README.md` ("Stories", with the diary of deeds), `catalog/schema/story.json` |
| Worlds seen from orbit | `shared/ground/README.md` |
| Stars, nebulae | `shared/sky/README.md` |
| Black hole, pulsar and the other four anomalies: drawn by shaders. The rogue planet also has models: globe, moon and two places to land | `shared/sky/anomalies/README.md`, kind `anomaly` in the catalog (`surface` for the rogue planet) |
| Asteroids, debris | `shared/README.md` |
| Goods, crates, how to fill them and the tags that say what is in them, shop counter | `trade/README.md` |
| Mining: deposits, loose pieces, tools | `mining/README.md` |
| Fire, beams, engines, transporter, weather | `effects/README.md` |
| What the player sees: consoles and other glass, menus, icons, fonts | `ui/style.md`, `ui/instruments/instruments.json`, `ui/screens/*.json`, `ui/tokens.json` |

The rest is for the people who make the assets. To see any model, open https://bachnewton.github.io/space-game-assets/.

## Build it once for each kind

- **Write code for a kind, never for one ship.** All ships share their clips, kinds of markers and rooms, and so do all stations, people and weapons. Wire up
  one, then loop over the catalog. If you are typing the name of a ship into code, stop: read it from the entry.
- **First person, always.** No camera behind the ship or the person. The HUD is small and holds only what the world can't say. The player flies from the seat at the helm (`Seat_nn`), reads the glass on the console, and hears the crew. `ui/style.md`, "Through your own eyes", says where each thing is shown.
- **The player is the first officer.** They can help at any station and are responsible for none. A friend who joins is a guest aboard the same ship, a close friend of the first officer, and captain of a ship of their own, as in the sandbox mode (`game-design.md`): two ships with a player each are in the same place, and either player can go aboard the other. No story happens on the friend's ship
  (`story-guide.md`, "A friend comes"). The world, the story and the saved game are the host's. Write down for each deed (`did`) which player did it.
- **Names depend on who speaks.** A people and its home world have a name of their own and names that others use (`language` of a `culture`, `names` of a `world`). Show the name that belongs to whoever drew the chart or made the sign. `say` is the pronunciation for voices.
- **Not every people uses the transporter,** and some ships have no pads: `transporter` of a `culture` (`use`, `pads`). The room exists on every ship all the same.
- **What a people thinks of changed genes and of implants:** `body` of a `culture` (`genes`, `implants`, each with `use` and `view`; `with_guests`, `doubt`, `seen`).
- **How a people treats the injured and the disabled:** `care` of a `culture`. `to_medical` says how somebody who can't walk gets to the medical bay: `beamed` straight there, `carried`, or `as_they_wrote` (beamed only if they agreed beforehand). `ships` says whether every room can be reached without stairs.
- **Crews are mixed, more or less:** `company` of a `culture`. Fill a ship's rooms with `own_share` of its own people (0 to 1) and the rest from `others`, the most frequent first. Without `own_share` there is no such number: `mix` says why.
- **Tell the player that something was noted, and never what follows.** After an answer with `noted: true`, or a deed from `noted_deeds` of the catalog, play the sound of a pen and add `note` to the player's notes.
- **Every plant in a room is a part of its own**, `Plant_<kind>_<nn>` (`Counsel_Plant_<kind>_<nn>` in the counselor's room), with its origin where it leaves the soil. Its extras name what stands there: `plant`, such as `lily_small_thirsty`, one of the shapes in
  `plants/<kind>/<kind>.glb`. Show another state there, or take the plant away, as a story needs. `Plant_lily_01` in the crew quarters is the thirsty one.
- **Glass you can draw on.** In the bridge, the briefing room, the security room, the medical bay and the two quarters of the Common Resolve, each pane is a node `Screen_<station>_<nn>` (`Screen_PlotTable`, `Screen_Desk_nn`, `Screen_Bed_nn` beside `Bed_nn`, `Screen_Place_nn` before `Seat_nn` in the briefing room, `Screen_Cell_nn` inside a cell, `Screen_Medics_nn` on the medics' desk, `Screen_Door_nn`, `Screen_Wall_nn`). `shows` in its extras is an id of
  `ui/instruments/instruments.json`, and `TEXCOORD_1` runs from 0 to 1 over the whole pane, left to right and top to bottom. Until you draw there, it shows a picture of that instrument through `TEXCOORD_0`. `width_m` and `height_m` are its real size:
  a pane narrower than the drawing shows the middle of it, never a squeezed one.
- **Hours and dates come from your story.** No default picture in the quarters, the briefing room or the security room shows one. Write the hour to get up into `wake` of the glass `rest` (a bell stands there until you do), what is still to be done into `duty_1` to `duty_4` of `duties`,
  and put `now` of `watches` over the watch on duty.
- **The counselor's clock turns.** `Counsel_Clock_Hour` and `Counsel_Clock_Minute` in the medical bay each turn round their own Y axis. Without rotation a hand points to twelve. Clockwise is negative: -30 degrees for each hour, -6 for each minute.
  The file shows ten past ten.
- **Some glass is 3D** (`format` in the same file): draw the real models there, in their lighter versions, in the colors of the glass. `draw` in that file says how: the pane is a window into a small dark box behind it,
  `depth.behind` times the pane's height deep, and the console behind the pane is ignored. On the plot table the stars stand above the glass, up to `depth.above_m`.
  In the briefing room the node `Hologram` is a model of these stars over `Screen_Map`: hide it as soon as you draw the chart there.
- **The plan of a mission** is the glass `mission` in the briefing room: write the steps of your story into `step_1` to `step_4`, and draw the place into `goal`.
- **Keys on a desk** are glass too: `keys_<desk>`, `sliders` and `door`. Each has one part for each key, and `shows` of that part says what the key does.
- **No cursor.** Looking at a thing and pressing one button is the whole of it. On charts and targets each push of the stick jumps to the next thing (`ui/style.md`, "Controller first").
- **The world never freezes, and nothing rushes the player.** People go about their day without end, also during a talk. The story moves only when the player decides something, never because time went by: its hours and days pass
  through the effect `pass_hours`. No timers. Battles run in real time: the player gives a few large orders or takes the controls, and
  the crew handles the rest sensibly (`story-guide.md`, "Battles").
- **Don't build an economy.** No stock, purse, yield, crafting or prices that add up. Goods and materials are states of the world that stories change: `catalog/README.md`, "Stories".
- **Store only the catalog's `id`.** Names and file paths can change, and an id is never used again. Take paths from `files`, never build them yourself.
- **Expect gaps.** An entry with the state `planned` has no model yet. A field that is missing doesn't exist for that thing. `model_lacks` and `model_faults`
  say what is unfinished or wrong in a model. Skip what is missing and log it, and don't fail. `picture` files aren't in a release.
- **Don't make stand-ins for good.** If the game needs an asset that isn't here, report it (see the end).

## Importing

- **Format:** glTF 2.0 `.glb` with everything inside. Meters, Y up. A model's front is **+Z**, its own left (port) is +X. Many engines use another front, so turn
  models in one place, the importer, and not in each script.
- **Depth:** use a reversed floating-point depth buffer. A ship is hundreds of meters long and its rails stand millimeters off the hull, so an ordinary one flickers from afar.
- **Keep the node tree and the names.** Turn off any option that merges meshes, removes empty nodes or renames duplicates. Gameplay hangs on the empty nodes.
- **Extensions used:** `KHR_materials_emissive_strength`, `KHR_materials_specular`, `KHR_materials_clearcoat`, `KHR_materials_sheen` (the soft edge of wool; without it cloth only looks a little plainer), and `KHR_lights_punctual`, which the files with real lamps require. The Common Resolve also requires `KHR_texture_transform`: its fine pictures repeat at a scale of their own. Breakaway sections also require `KHR_mesh_quantization`: their normals and picture places are whole numbers, which takes half the memory. Load them with an importer that knows it, not with code of your own that expects floats.
- **Node extras** hold what each lamp in a room does in an alert and in a power loss, and in rooms where people live also at `night`, in the same words. Everybody sleeps at other hours, so set `night` for one room and not for the ship. Many importers drop them. If yours does, read them from the `.glb` itself.
- **Clips** use linear and step keys. Keep the steps. Some mirrored parts have a negative scale.
- **Import blend shapes and their animation for people.** The body clips also move shapes named `Fold_…` on the clothes. Without them, cloth doesn't fold and thighs come through the
  tunic. To bend a joint yourself, work out the weights from `extras.folds` of the mesh.
- **Hair and clothes that hang loose can move by physics,** for people near the player. It is optional: the clips already swing the hair, and everything looks right without it. Not tried in an engine yet, so expect to adjust the numbers.
  - Bones named `Sway_<what>_<nn>` are a chain, root first. The names in their `extras` (`stiffness`, `gravityPower`, `gravityDir`, `dragForce`, `hitRadius`) mean what they mean in `VRMC_springBone` 1.0, so a spring bone part for
    VRM can use them directly. Lengths are in meters. While you simulate a chain, ignore the clips' channels for its bones, and let it rest on the capsules in `extras.sway_body` of the hips (`bone`, `from`, `to` in that bone's own axes, `radius`).
  - A mesh with `cloth` in its `extras` can be simulated as cloth. The first number of `TEXCOORD_1` times `max_m` is how far a point may move from where the clip puts it, and `inward_m` how far it may sink toward the body along its
    normal. These are Unity's max distance and surface penetration, and Unreal's max distance and backstop. That `TEXCOORD_1` is no picture coordinate: don't use it for light maps.
- **Triangles are counted for a modern dedicated graphics card.** Where `files` has `lod`, switch by the share of the screen's height: `_LOD1` below 30%, `_LOD2` below 8%,
  `_LOD3` below 2%. Only the full model has markers and collision. Parts that change the outline still move, under the same node and clip
  names; a clip whose parts are too small to see is left out.
- **Plants in a room need their lighter versions.** The Commons has more triangles in its trees and ground cover than in everything else. Each `Plant_<kind>_<nn>` names its shape in the extra `plant`, and where `plants/<kind>/<kind>_LOD1.glb` exists it has
  the same shapes: take ground cover from it beyond 4 m, and trees by the share of the screen's height. With the extra `lod`, a plant in the room is that lighter version already.
- **Textures:** turn on GPU compression such as BC7. The largest worlds need about 800 MB of graphics memory without it.

## Walking through a ship or station

- **Which model fills which room:** a room's entry names them in `layout_rooms`, and its `place` has the floor plan in `files.layout`. Put the model where its `Ship_Origin` lands on the ship's origin.
- **A room, hallway, lift or ladder without a model** isn't made yet. Build plain walls, floor and ceiling from its `outline`, `height` and the plan's `doors`, so that the whole ship can be walked today. When its entry appears, that takes the place.
- **The Common Resolve.** Put the ship and its `files.hallways` at one point, without turning either, and each room so that its `Ship_Origin` lands there too: everything is then in its true place. Each `Hallway_nn`, `Lift_nn`, `Ladder_nn` and `Door_nn` is a node of its own with its
  meshes, lamps and collision below it, so hide or load them one by one, and show what the open doors let one see. `hull_changes` in the floor plan names the part of the ship to hide for each room.
- **One airlock stands for all four:** put `common_resolve_airlock.glb` where its `Ship_Origin_nn` lands on the ship's origin, `nn` being the airlock. The outer door belongs to the ship, and its inner face, `AirlockDoorFace_nn`, to the hallways. Play
  `Airlock_nn_Open` in both files at once.
- **More lamps than your engine can burn?** Each lamp's extras hold `priority`: 1 is kept, 2 fills in, 3 goes first. At most 16 lamps of priority 1 are within 12 m of a person in the same room, hallway, lift or ladder. When only these burn, give
  them `alone_cd` instead of the file's candela: they take over light from the others. The lamp's word for an alert or a power loss applies to it in the same way.
- **Doors:** match a door of the plan with a `Door_nn` in a model by where they are (within 1 m), not by number. They open by themselves for whoever comes within 2 m and close when nobody is there any more. Doors without a clip stay open.
- **Where the player appears in a room:** at `Entry_01`, looking along it; without one, just inside a door.
- **The player:** eyes at 1.65 m, crouching at 1.1 m. They can use an `Interact_nn` or a thing within 1.5 m that they look at, and speak to somebody within 2.5 m. These numbers are starting values.
- **Until there are recordings,** show a line for its number of letters divided by 14, in seconds, and never less than 1.5 s.

## The station Open Door

- **One file, `common-resolve/open_door.glb`, whole and cut into 28 sections.** Each `Section_<nn>_<what>` is a node that can be hidden or moved by itself. `Section_01_Heart` holds the walkable rooms, a way between them and one berth, and never breaks away. Load no second file when the station is hit.
- **Nodes named `Near_…` hold bolts, signs, grips and rounded corners.** Their extras say `visible_within_m`. Hide them beyond that distance; most of the small draw calls are in them.
- **`View_<Room>` is a stand-in that shows through the windows until the room itself is loaded.** When the room's own `.glb` is there, hide the node of the same name (`View_Promenade` for `Room_Promenade`). Rooms are placed by their `Ship_Origin`.
- **`Plant_<kind>_<nnn>` are empty nodes at the height of the soil.** Put a plant of that kind from `plants/` under each, at the identity.
- **A berth:** approach `PortMedium_<nn>`. `Berth_<nn>_Clamps_Close` holds the ship, `Berth_<nn>_Gangway_Extend` brings both gangways, `Berth_<nn>_Service_Extend` the lines. `Port_<nn>` rides on its gangway, so read its place after the clip. `Berth_<nn>_Light_Go_*` and `_Wait_*`: show one of the two.
- **`PortHatch_<nn>` has no clip.** Move or hide it once a ship has docked. `Port_<nn>_Light_Safe` and `_Unsafe`: show one of the two.
- **Airlocks work like a ship's:** `Airlock_<nn>_Open` is the outer door, `Airlock_<nn>_Inner_Open` the inner one. Never both at once. `Airlock_<nn>_Light_Safe` and `_Unsafe`: show one of the two. Two suits hang at `SuitRack_<nn>`.
- **The cargo bay:** fly along `BayApproach_<nn>`, through the field `BayField_01`, to a free `Pad_<nn>`. `BayDoor_01_Open` opens the door; `Bay_01_Light_Go` and `_Wait`: show one.
- **Attack and damage:** `Weapons_Deploy` raises the turrets, `Muzzle_<nn>` is where a beam starts, along -Y. `Shutters_Close` covers the Promenade's glass, `Bulkheads_Close` closes the passages, `BlastDoors_Close` the ways in from the berths. `Escape_<nnn>` are the lifeboats' hatches.

**The Promenade** (`open_door_promenade.glb`, the floor plan's `Room_Promenade`) can be walked, and so can Arrivals and the Register of the Missing (below). The other rooms are plain walls from the plan until their entries appear.

- **`Prop_<name>_<nn>` is an empty node where another of our things stands.** Its extras say which: `file`, from the folder that holds all assets, and `shape` where a file holds several things side by side. Load that file once, take that shape, set its own position to zero and put it under the node, at the identity. Several nodes share one file, so draw them as copies.
- **`Plant_<kind>_<nn>` works the same way.** To its `shape` add the state: `_fresh`, `_thirsty` or `_dead`. Trees have no state. Where the extras hold a `state`, begin with that one. Cut flowers and their vase stand at the same place.
- **`Notice_<nn>` (24 of them) are sheets that a game can fill** with a face and a name; their extras give the size. Empty, they show a gray picture and lines.
- **`<Shop>_Close`** lowers the shutter of `Parts`, `Provisions`, `Letters` and `Clothing`. At rest the shops are open.
- **Panes:** `Screen_Ships_01` and `_02` the board of ships (`station_board`), `Screen_Clinic_01` (`station_clinic`), `Screen_Security_01` (`station_security`) and `_02` (`station_calls`), one `Screen_<Shop>_01` each (`station_shop`), `Map_01_Screen` and `Map_02_Screen` (`ship_map`; `Map_nn_Here` is the mark for "you are here").
- Glass, shutters over the glass, and bulkheads belong to `open_door.glb`. Hide `View_Promenade` there when this room is loaded.

**Arrivals** (`open_door_arrivals.glb`, `Room_Arrivals`) is where everyone enters who comes through berth 1. `Door_19` leads to the berth, `Door_20` to the lift, `Door_22` to the Register of the Missing.

- The three gates stand where the scanners of `open_door.glb` are: `Scanner_<nn>` and its collision are the light that stops whoever still carries a weapon. Switch the collision off for everybody else.
- `Interact_Weapons` is the counter where weapons are left, `Interact_Water` the water, `Interact_Lost` the basket of lost things. `Stand_Desk_01` and `Stand_Welcome_01` are for the two people who receive visitors.
- **Panes:** `Screen_Ships_03` (`station_board`) and `Screen_Map_01` (`ship_map`).
- Hide `View_Arrivals` of `open_door.glb` when this room is loaded.

**The Register of the Missing** (`open_door_missing.glb`, `Room_Missing`) holds a card for everyone who is being looked for, sorted by people, and a wall for those who were found.

- **A certain person's card:** `Card_<People>_<nn>`, two in every bay (`Card_Human_01`), and `Card_Found_01` to `_08`. Each is a blank card with its place on the shelf, 0.15 m wide; the extras give its size. Its origin is the middle of its foot, its front is -Y. Draw the name on it, in the script of that people above and in Latin letters below. Hide every card that you don't use: its place then stays empty, as others do.
- **When that person is found,** hide the card in the bay and show a free `Card_Found_<nn>` with the same name, or move the card there, to that node's place and rotation. The place in the bay stays empty. Nobody fills it, and no message says so: whoever comes back sees it.
- **Who is not looked for here** shows as well: a few bays are almost empty, each for a reason of its own. No text explains it.
- `Interact_Register` is where the player asks for a name, and `Screen_Register_01` its glass (`station_register`). `Stand_Clerk_01` is the officer's place.
- Hide `View_Missing` of `open_door.glb` when this room is loaded.

## Landing on the rogue planet

It is the first world with ground to walk on. Its catalog entry `anomaly_rogue_planet` has `surface`: `globe`, `moon`, their `_lod`, and `points_of_interest` with latitude, longitude, `up`, `x_runs`, `model`, `lod` and `lod_from_m`.

- From space, draw the globe as a model and `rogue_planet.glsl` with `#define ROGUE_VAPOR` over it.
- The two places, `rogue_planet_crack.glb` and `rogue_planet_dark.glb`, have `Pad_01`, `LandingPath_01` to `_05`, `Stand_*` and `Interact_01`. Only the full models have markers. Change a whole place to its lighter version at once (`lod_from_m`), or gaps open between its parts.
- On the ground, `rogue_ground.glsl` makes the look. Its functions go by the name of the material:

| Material | Call |
|---|---|
| `frost`, `layers`, `bed`, `ice`, `salt_crust` | `rogueIce()` |
| `salt_old` | `rogueOldSalt()`, then `rogueIce()` |
| `salt` | `rogueSalt()`, and `rogueSaltThrough()` for each lamp, without that lamp's shadow |
| every material in the crack | `rogueGlowOn()` for the red light from the floor |
| a full-screen pass over the crack | `rogueVapor()` |

- `rogueSalt()` and `rogueOldSalt()` need the place as seen from the eye, from view space: 160 m from the origin, world coordinates are too coarse for them. `rogueSalt()` tells one crystal from another by its vertex color, so keep its 8 bits unchanged.
- It is dark there. The only lights are the stars, the glowing floor and what people bring. Give the player's lamp a shadow, and turn its brightness down at arm's length, as an eye would.
- `tools/anomaly_view/ground.js` shows all of this working.

## Names that mean something

| In the model | What to do with it |
|---|---|
| `Collision_…` | A convex shape for physics. Never draw it. Keep the pieces apart: one hull around them all closes every opening |
| `Trigger_…` | A volume that starts something. Never draw it |
| `Lamp_…` | A light, or the place of one |
| `Port_nn` | Docking. Two ships are docked when two of these meet face to face. Larger ones are `PortMedium_nn` and `PortLarge_nn`; so far only the Common Resolve has medium ones |
| `Muzzle`, `Launcher`, `Main`, `RCS`, `Tractor`, `FTL` | Where shots, exhaust, thrust and beams start |
| `Seat`, `Stand` | Where a person goes |
| `Door_nn`, `Door_Port_nn` | A door of the floor plan, and the door to a docking port. Clip `<name>_Open`. Three rooms bring leaves of their own: the node's extra `door_in_room` then names the door in that room's file |
| `Door_34_State` | The sign beside the counselor's door. It says free or in use, and nothing else |
| `Bulkhead_nn` | A pressure door across a hallway. It rests open and closes when a section is lost |
| `Throat_nn` | The passage from a lobby through the hull to a docking port |
| `Lift_nn_Stop_<deck>` | Where the car stands on that deck |
| `Lift_nn_Here_01`, `_02` | The lit frame around the present deck on the two lists in the car. Move it up or down with the car |
| `Lift_nn_Arrow_Up`, `_Down` | Which way the lift is about to push. Light one before it moves |
| `Map_nn_Screen`, `Map_nn_Here` | The glass of a wall map, with `TEXCOORD_1` from 0 to 1 over the pane, and the mark for "you are here" |
| `AirlockPlug` | Fills an opening in the hull. Hide it when the room behind it is loaded |
| `Hand_R`, `Hand_L`, `Grip_Main`, `Grip_Off` | Held things: put the item under `Hand_R` so that its `Grip_Main` lies exactly on it |
| `Ship_Origin` in a room | Where the ship's own origin lies. Line the two up and the room sits in its hull. A room without it hasn't been fitted yet |

`marker_directions` in the catalog says which way each kind points: along its own +Z, with +Y up. Markers move with the clips, so read the node while the game runs.

**On a ship, more names switch what is drawn.** So far only the Common Resolve has most of them:

- **Breakaway sections** (`<ship>/damage/<ship>_sections.glb`, with a `.json` beside it; so far the Common Resolve and its shuttle Good Errand have them): use this file in place of the whole ship
  once it takes damage. Put together it looks the same from 20 m on; round parts and handrails are a little simpler. Show or hide a node with everything below it:

  | Section `nn` is | Shown | Hidden |
  |---|---|---|
  | whole | `Section_nn_Hull`, `Section_nn_Lights` | `Section_nn_Hurt`, `Section_nn_Inside` |
  | whole, and a neighbor is gone | `Section_nn_Hull`, `Section_nn_Lights`, `Section_nn_Inside` | `Section_nn_Hurt` |
  | hurt | `Section_nn_Hurt`, `Section_nn_Inside` | `Section_nn_Hull`, `Section_nn_Lights` |
  | gone | nothing | the section's top node, such as `Section_08_Homes_TopPortFore` |

  A petal is built the same way: `Petal_nn` holds `Petal_nn_Hull`, `_Lights`, `_Hurt` and `_Inside`, each shown with its section's part of the same ending.
  In the `.json`, `joins` says which sections hold on to each other, `states` gives three ready looks (`damaged`, `heavily_damaged`, `destroyed`), `rooms` lists
  what lies in a section, `hull` says which part of `values.hull.sections` it counts toward (`core`, `bow`, `stern`, `port`, `starboard`), and `stops` lists the parts and clips that no longer work once it is hurt or gone. Turrets and their lights are among the `stops`.
- **`Near_…`**: handrails, tether rings, bolts, grips, signs, handwheels and racked suits, one node for each section and moving part: `Near_Section_07`, `Near_Turret_02`, `Near_AirlockDoor_01`.
  Show it only when the eye is closer to it than `visible_within_m` in its `extras`, in meters; from farther away these things are thinner than a pixel. Measure to the
  node's box, not to its origin. On the Common Resolve that saves four triangles out of ten and 247 draw calls. In the breakaway file each one hangs below its section or moving
  part and goes along when that breaks away. It belongs to both the whole and the hurt state; `Near_Section_nn_Intact` is the part that a hit tears off, and hides with `Section_nn_Hull`.
- **`View_…` and `Bridge_Windows`** on a ship are what you see through its windows from outside: painted rooms and the bridge's glass. Hide each one, with everything below it, as soon as the real room is loaded.
  `View_Airlock_nn` is the inside of an airlock with its inner door, `AirlockInnerDoor_nn`. The two suits on its rack, `SuitOnRack_mm`, hang below `Near_Section_nn`; hide them too if the
  real room brings its own. The markers `SuitRack_mm` and `Interact_Airlock_nn` hang below `View_Airlock_nn` and go with it.
- **Lamps that end in `_Light_Safe` and `_Light_Unsafe`**: show one of the two. Green means that there is air on the other side, red that there is none. Airlocks have them, and so do the small
  hatches of the Common Resolve's docking ports.
- **`RunningLight_nn`** and **`EngineLight_nn`** tell how far a ship is seen. A 30 cm lamp is smaller than a pixel from a few hundred meters, so draw a point of light at each one
  yourself: at least one pixel wide, its strength `candela` divided by the square of the distance in meters. 0.0000025 is as bright as the brightest stars, and a ship's steady running
  light has that at 20 km. Both `candela` and `color` (red, green, blue, linear) are in the node's `extras`. A running light shines into the half of space that its -Y points to (+Z in the
  file): red to port, green to starboard, white aft. One with `seconds_on` and `seconds_off` flashes; the others are steady. Never let anything flash more than three times a second. The
  drive shines aft, 60 degrees to each side; multiply it by the thrust, as `Drive_Ignite` does with its length. Hide the points of a section whose lights are out. So far only the
  Common Resolve and the Good Errand have these markers.
- **`Petal_nn_Close` and `Petal_nn_Spread`** (the Common Resolve's six armor petals): both clips start from the pose in the file, in which the petals stand 20 degrees open over the homes.
  `Petal_nn_Close` shuts a petal in 2 seconds: under attack, or in a storm of dust or radiation. `Petal_nn_Spread` opens it to 52 degrees in 4 seconds. Play that when the crew repairs the armor or
  the homes beneath it, when the ship shows trust at a meeting, or to give the radiators and windows the sun. A petal in one of the two clips goes back by playing it in reverse; never play both
  on one petal at the same time. Every petal moves alone, so one can close toward a shooter while the others stay.
- **`Petals_Closed` and `Petals_Spread`** are blend shapes of that ship's shield (`effects/shield.glb`), both 0 at rest. Move each from 0 to 1 together with the clips of the same name. Nothing moves them for you.
- **`Port_nn_Extend`** opens the armor in front of a docking port, then reaches out 7 m with the collar. Play it backward to pull in and close. The marker `Port_nn` moves with it.
- **Landing on uneven ground** (the Good Errand): after `Gear_Deploy`, `Gear_nn_Longer` and `Gear_nn_Shorter` move one foot down or up by as much as `reach_m` in the `extras` of `Gear_nn` says.
  Play each only as far as the ground below that foot needs: both clips run evenly, so half a clip is half the way. That levels the shuttle on slopes of up to 10 degrees. Tilt the nodes
  `Gear_nn_Foot` to the ground yourself, up to `foot_tilt_deg`. After `Hatch_Open`, `Ramp_Lower` and `Ramp_Higher` do the same for the foot of the ramp (`foot_lower_m`, `foot_higher_m` of `Ramp`).
- **The Good Errand's two ways in** lead to one aisle. The ramp at the stern (`Hatch_Open`) opens the airlock, and `Door_01_Open` the cabin: never open both where there is no air. The docking
  port is in the nose, `Port_01`; `CollarHatch_Open` opens it once two collars have met. `Petal_01_Close` to `Petal_04_Close` shut the armor over the windows in 2 seconds; they leave the port and the ramp free.
  `Seat_03_Fold` to `Seat_08_Fold` fold a seat up. Three on one side make room for a stretcher: then `Stretcher_01_Open` (port) or `Stretcher_02_Open`, and somebody lies at `Bed_01` or `Bed_02`.

## What a story can change in a room

A node whose `extras` hold `states` has them as its possible looks, and one with `"shown": false` stays hidden, with everything below it and its collision, until a story shows it.

| In the Common Resolve's rooms | What to do with it |
|---|---|
| `Air_Good_Inner`, `Air_None_Inner`, `Air_Good_Outer`, `Air_None_Outer` (airlock) | The lamps beside its two doors. Show one of each pair. `Screen_Air` is the gauge |
| `Airlock_Depressurize` | The lever, the gauge and the vent while the air goes. Play it backward to let air in. Open a door only when both of its sides are equal |
| `Locker_nn_Suit`: `there`, `gone` | The suit in a locker. Hide it when somebody puts it on. That happens at `Stand_nn`, in front of the open doors (`Locker_nn_Open`) |
| `Find_Unlit` and what is named `Find_Unlit_…` (science lab) | The find of the first story, and its notes on the wall. To put another find in, hide all of them and place yours at `Find_Place_01` (held in the chamber), a slice of it at `_02` (on the sample table), and its picture at `_03` (above the table, where `Screen_Table` shows it with depth). The other questions on the wall are true of any voyage and stay |
| `Cup_<person>`: `there`, `gone`, `turned` (Commons) | Everybody aboard has a cup on the wall. `gone`: hide it, its owner is drinking from it. `turned`: the owner has died. Set the rotation to `turned` and raise it by `turned_up_m`. Nobody explains it unless asked. `Cup_Place_First_Officer` is the empty place where the player's cup goes |
| `Table_Two_Second`: `there`, `gone` (Commons) | The second place laid at the table for two |
| `Load_Nobodys`, `Load_Broken_Seal` (cargo bay) | Two loads that raise questions, both hidden until a story uses them. With `Load_Broken_Seal`, hide `Field_06_Straps`, which lie in its place |
| `Mouth_Shut_nn`, `Mouth_Field_nn` (cargo bay) | The signs beside the mouth. Show `Shut` while the bay doors are closed, `Field` while they are open and the field holds the air |
| `Field_nn` (cargo bay) | The six numbered places for loads, `size_m` large. 6 is kept free |
| `Crane_Travel`, `Crane_Cross`, `Crane_Lower`, `Hoist_Raise` (cargo bay) | The crane's three movements, which may run at the same time, and the hoist up to the gallery. Hang a load on `Crane_Hook_Load` |

## Seven ways in which a story holds the player

Every quest says in `story` which it is. The fields are in `catalog/README.md`, "Stories", and `tools/play.py` is a small reader that does all of it.

- **crossing**: once it has begun, close every way out of the place and keep other quests from starting, until it ends. Let the player save and stop at any moment.
- **voyage**: let go of the player at every step without `holds`, and let somebody say the line in `back` when they return after a day or more.
- **detour**: show no mark and no message before the player has found it.
- **encounter**: bring it to the player. If they go on their way, end it with `if_passed`, and say nothing about it.
- **bond**: move it only through hours that the player chooses to spend with that person.
- **mystery**: write nothing down before `noticed_when` is true, and give no hint that there is something.
- **echo**: begin it when one of `echo_of` is true, and leave it to the player to recognize what it comes from.

What the first stories ask of a game:

- Nobody can set a course before the fact `course_handed_over` is true. Afterward every world on the chart can be chosen, and arriving there is the deed `visited`. `the_listening_watch` begins with it.
- A quest that asks for a `watch` of the day needs a way to let time go by, such as a chair or a bed.
- People can be away from the ship: `appear` with `at` puts them beside the player there, and `appear` at their own `place` brings them home. Somebody in `with` of a dialogue who didn't come along isn't shown.
- If the fact `third_clamp` is `player_held`, the player's right hand is in a bandage for three weeks.

- `the_six` begins with the deed `visited` at the station `human_ice_station`, which has no model yet.

**Battles in a story are a draft of ours** (`catalog/README.md`, "Battles"). The final format is yours to propose. What we need an engine to be able to do:

- **Seven orders**, spoken to a person at a post from anywhere aboard, and seen at once in what the ship does: stand between, keep a distance, follow, tow, aim at a ship or a part of it, hold fire, break off. Without a new order the crew goes on with the last one.
- **Three questions** that a story asks: how a ship's shield and hull are (in three words each), how near it is to another ship, and whether an order was given.
- **One effect:** a named section of a ship is damaged, can be seen from outside and in its rooms, and stays so.
- **Talk in the middle of it.** A dialogue runs while the battle goes on around the player, for as long as they think. Nothing is decided by how long that takes.
- **No game over.** Leaving, doing nothing and losing each lead on.

A `thing` is what the player looks at and handles without a conversation. Show what `looks` describes, with the words in `reads` really on it, and offer its `uses` only while the player is looking at it.

## Plants

- `plants/<kind>/<kind>.glb` holds all shapes of a kind as nodes side by side. Take one and set its translation to zero.
- All but trees, shrubs, cut branches, stones, driftwood, pots and soil come as `<shape>_fresh`, `_thirsty` and `_dead`: show one. Who cares for a plant, and who has stopped, is a part of stories.
- `COLOR_1` holds how far each part sways in moving air. Tell your importer to keep it, and keep the covered share of a leaf's cut-out the same in each mipmap. Light through leaves is `KHR_materials_diffuse_transmission`; where a leaf's picture holds stalks and fruit, its small picture lets none through.
- Cut branches stand at the same place as `vase_tulip`, or at the node `Stand_bowl_dark` of the water bowl `bowl_dark`, whose lid `bowl_dark_Lid` can be left away. A sprout (`basil_sprout`) goes into `ration_tin`.
- `nightpod` opens only in the dark: show `<shape>_shut` while a lamp burns near it and `<shape>_fresh` a while after the light is gone. `nightpod_wall_fresh` has a dark rectangle of shut pods, which a player sees only then.
- `tallyfan_row_a` and `_row_b` are the same bed on two sides of a wall, and only `_row_b` shows a missed day. Each stands on the node `Soil_tallyfan_tray` of `tallyfan_tray`.
- `duskscroll` feels warmth: show `_shut` while somebody stands within about 2 m, and `_fresh` some minutes after the last one left. A shut one in a room that looks empty tells that it is not. It stands at `Stand_bowl_dark`.
- `marginmoss_band_<state>` goes to the same place as `marginmoss_case`. Its glass is the node `marginmoss_case_Lid`: move it up by 0.2 m to take it off.
- `hearthlichen_crust_<state>` goes to the same place as `hearthlichen_stone`, with its crust (+Z) toward the fire.
- `lampbean_row_<state>` stands on `Soil_lampbean_tray` of `lampbean_tray`. `_unlit` is a bed whose lamp has been out for days. The leaves reach 0.27 m above the foot of the tray, and 0.37 m without light.
- Trees and shrubs have `_LOD1` to `_LOD3`; ground cover, grass, food plants and the huge climber `_LOD1`, with the same nodes. Lay a bed with `soil_bed` of `plants/soil/soil.glb`, a tile of 1 x 1 m, and put the plants on it. Details: `plants/README.md`.

## Making people speak and move

What is played when stands in the data (`catalog/README.md`, "Directing people"). `performance` in `catalog/catalog.json` holds the numbers named here. None has been tried in an engine, so change what looks wrong.

**The mouth.** Every head has 15 mouth shapes, `viseme_sil` to `viseme_U`.

- Drive them from the timing of the voice, which comes with the sound or is worked out from it: sounds or visemes, each with its time. Nothing about mouths is stored in the lines. `visemes` says which sounds (IPA) belong to which shape; `h` has none and takes the shape of the next sound.
- Fade each shape in a little before its sound and out into the next one, and keep their sum at 1 or below. `viseme_PP` and `viseme_FF` must be reached fully, because everybody sees lips that don't close.
- No voice yet: guess the sounds from the text. `Mouth_Talk` is only for people too far away to be understood.
- A translation has another voice and its own timing. Nothing else changes.

**The marks.** Where a line has `marked`, take out the brackets before anyone speaks or reads it, and keep their places. A text-to-speech service usually reports the time of a mark (`<mark name="ask"/>` in SSML). For a recording, find the word. Failing both, take the share of the letters before the mark. If a mark is
missing, play its cue in the middle of the line.

**The face,** from the bottom up:

1. The expression: `expressions` times `strengths`, faded over about a third of a second. An expression that jumps looks like a mask.
2. While speaking, multiply `smile` and `frown` by the values in `mixing`, or the lips can't close.
3. The blink goes over everything. For the lids take the larger of `blink` and the blink of the expression, and reduce `eyes_wide` and `squint` by as much as the eye is closed. No shape above 1. People also blink when their eyes jump far and at the end of a thought.
4. Hair and extras of the people's kits have the same shapes. Drive all parts together.

**Eyes and head.**

- The eyes go first, the head follows a moment later. Below `look.eyes_alone_below_deg` only the eyes move. One `look_…` shape at 1 is `look.eyes_deg`; people who haven't been remade turn a little less.
- The neck and head turn up to `look.head_deg` from the chest, on top of the clip. Beyond that the whole person turns with `Turn_L` or `Turn_R`, and who sits lets it go. Nobody looks through their own shoulder.
- `player` is the one who is spoken to: their eyes, not the middle of their body. In co-op it is the one who answered last, and others who listen look at whoever speaks.

**The body.**

- Legs and hips play where somebody is: `Idle`, `Seated`, `Walk`. Gestures go on top, from `chest` to the fingers, neck and head, as the **difference** to the first pose of `Idle`, so that they also fit somebody seated. Blend the `Fold_…` shapes of the clothes by the same share.
- **Clips of single people.** `Kneel` (on one knee, one hand on the other) and `Seated_Floor` (knees drawn up; the origin is the floor under the hips) loop. In `Seated_Floor_Listen` the left ear is at a wall. `Seated_Knit` is played on a `Seat_` marker:
  hang `Work` of `common-resolve/equipment/knitting.glb` on `Hand_L` and its `Needle_R` on `Hand_R`. Look for the clip in the model and use `Seated` or `Crouch` when it isn't there.
- **Parts to hide.** `Socks` are inside the shoes: hide `Shoes`, and lower the model by about 2 cm, for somebody in socks. `Bandage_R` on Ruiz covers a burned right hand: hide it when the hand is well.
- **At a table.** Some people sit with a thing before them that their story needs. They have `Seated_Hand_Rest` (loops: the right hand lies flat on the thing), `Seated_Press` (the forefinger presses its key; begins and ends in the first pose of `Seated_Hand_Rest`) and `Seated_Listen` (loops: the head bows a little).
  In the person's movement file each of these clips says how high the table must be (`table_top_m`), where the thing stands, measured from the person's origin (`thing_xyz_m`, X to the person's left, Y to the back, Z up, as in Blender), how large it is, where its key is, and when it is pressed and let go (`presses_at_s`, `lets_go_at_s`). Play the thing's own `Press` clip then.
- A gesture that has begun may end. To cut it short, fade out over about 0.3 s. If a hand holds something, only the other arm gestures.
- `manner` gives each species its measure: multiply how often people blink, glance and shift by `life`, and how often and how far default gestures go by `gesture`. The clips themselves already have the right size for their species, so don't shrink a clip that a cue names.
- To a marker: find a way, walk at the speed of the clip (`speed_mps` in the file that the person's `files.movement` names), stop in front, and turn the way the marker points. `sit` begins `stand_in_front_m` before the seat. If the place is taken, use the nearest free one of its kind.
  A person whom nobody can see may simply be there.
- Skip a cue that can't be played, and log it. The line goes on.

**Breaking off.** The player may walk away, interrupt, or lose the connection, at any word.

- The voice ends at the end of the word, the mouth goes to `viseme_sil`, faces ease to neutral, and a gesture fades out. People who walk or hand something over finish that.
- Then `if_left`, or the default. Keep the node, and whether its line was heard to the end.
- All of this belongs to the picture. What a node `does` counts once, when its line begins, and never depends on a cue.

**How far.** Beyond `distance_m.mouth_and_eyes` drop mouth, blinks and eyes; beyond `distance_m.expression` the whole face. Gestures, looks of the head and where people stand matter as far as a person can be seen. Whoever speaks to the player always has a full face.

## Mistakes that are easy to make

- **Adding a top speed.** Ships fly by Newton's laws: engines change velocity, and nothing slows a ship down. Only turning has a greatest rate.
- **Looking for a closing clip.** `…_Open`, `…_Extend` and `…_Deploy` are played backward to close.
- **Expecting walking clips to move the person.** They stay in place, and the game moves the body. Match its speed to the steps, and blend between clips yourself.
- **Adding bloom or painted halos.** The sky and the effects are made to look right without them.
- **Mixing axes.** `floor-plans/*.json` and the guides use Blender's axes: front -Y, up +Z. A point `(x, y, z)` there is `(x, z, -y)` in a model.
  `star-map.json` and the stars convert the same way. A floor plan with a field `axes` has its decks across the hull: apply that first. The catalog already uses the model's axes.
- **Showing a secret.** A point of interest's `secret` is what there is to find out. Show it only once the player has earned it.
- **Walking upright through a docking port.** People crouch through small ports (`docking-standard.md`). On the Common Resolve that goes for `PortMedium_nn` too: the medium collar is a
  stronger hold for larger partners, and people still pass through the small hatch in its middle.
- **Opening the hatch too early.** `PortHatch_nn` has no clip. Hide it, or swing it aside, once two ships are joined and `Port_nn_Light_Safe` shows.
- **Showing all parts of a section at once.** Whole and hurt surfaces then lie in each other and flicker.

## Check your import before you build on it

Load the entry `human_ship` and compare it with the catalog:

1. Its size in meters matches `size_m`. If it is 100 times off, the units are wrong.
2. Every node named in `markers` exists, at its `position`. If they are mirrored or turned, fix the axes now.
3. The `Main_nn` markers are at the back and point backward, and `Port_nn` points straight out of the hull.
4. Every clip in `clips` is there, with the same length.
5. No `Collision_` or `Trigger_` shape can be seen.

Then run the same five checks on every entry that has a model, in a script, and keep that script: it finds what a new release changed.

## When something is wrong or missing

Don't repair a model in the game project, because the next release would undo it. Tell the people you work for, and with their yes open an issue at
https://github.com/BachNewton/space-game-assets/issues with the release, the entry's `id`, the node or clip, and what you expected.
