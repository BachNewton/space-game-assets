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

1. **`catalog/README.md`**, then load **`catalog/catalog.json`**: one entry for every thing in the game, with its text, numbers, files, size, named points and clips.
   It is large, so query it with a script instead of reading it.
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
- **The player is the first officer.** They can help at any station and are responsible for none. A friend who joins is the captain of another ship: two bridges, two crews, and either can go aboard the other
  (`story-guide.md`, "A friend comes"). The host's world and story count. Write down for each deed (`did`) which player did it.
- **Names depend on who speaks.** A people and its home world have a name of their own and names that others use (`language` of a `culture`, `names` of a `world`). Show the name that belongs to whoever drew the chart or made the sign. `say` is the pronunciation for voices.
- **Not every people uses the transporter,** and some ships have no pads: `transporter` of a `culture` (`use`, `pads`). The room exists on every ship all the same.
- **What a people thinks of changed genes and of implants:** `body` of a `culture` (`genes`, `implants`, each with `use` and `view`; `with_guests`, `doubt`, `seen`).
- **Tell the player that something was noted, and never what follows.** After an answer with `noted: true`, or a deed from `noted_deeds` of the catalog, play the sound of a pen and add `note` to the player's notes.
- **Some glass is 3D** (`format` in `ui/instruments/instruments.json`): draw the real models there, in their lighter versions, in the colors of the glass.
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
- **Extensions used:** `KHR_materials_emissive_strength`, `KHR_materials_specular`, `KHR_materials_clearcoat`, `KHR_materials_sheen` (the soft edge of wool; without it cloth only looks a little plainer), and `KHR_lights_punctual`, which the files with real lamps require.
- **Node extras** hold what each lamp in a room does in an alert and in a power loss. Many importers drop them. If yours does, read them from the `.glb` itself.
- **Clips** use linear and step keys. Keep the steps. Some mirrored parts have a negative scale.
- **Import blend shapes and their animation for people.** The body clips also move shapes named `Fold_…` on the clothes. Without them, cloth doesn't fold and thighs come through the
  tunic. To bend a joint yourself, work out the weights from `extras.folds` of the mesh.
- **Triangles are counted for a modern dedicated graphics card.** Where `files` has `lod`, switch by the share of the screen's height: `_LOD1` below 30%, `_LOD2` below 8%,
  `_LOD3` below 2%. Only the full model has markers and collision.
- **Textures:** turn on GPU compression such as BC7. The largest worlds need about 800 MB of graphics memory without it.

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
| `Port_nn` | Docking. Two ships are docked when two of these meet face to face. The standard has medium and large ports too, which no model has yet |
| `Muzzle`, `Launcher`, `Main`, `RCS`, `Tractor`, `FTL` | Where shots, exhaust, thrust and beams start |
| `Seat`, `Stand` | Where a person goes |
| `AirlockPlug` | Fills an opening in the hull. Hide it when the room behind it is loaded |
| `Hand_R`, `Hand_L`, `Grip_Main`, `Grip_Off` | Held things: put the item under `Hand_R` so that its `Grip_Main` lies exactly on it |
| `Ship_Origin` in a room | Where the ship's own origin lies. Line the two up and the room sits in its hull. A room without it hasn't been fitted yet |

`marker_directions` in the catalog says which way each kind points: along its own +Z, with +Y up. Markers move with the clips, so read the node while the game runs.

## Mistakes that are easy to make

- **Adding a top speed.** Ships fly by Newton's laws: engines change velocity, and nothing slows a ship down. Only turning has a greatest rate.
- **Looking for a closing clip.** `…_Open`, `…_Extend` and `…_Deploy` are played backward to close.
- **Expecting walking clips to move the person.** They stay in place, and the game moves the body. Match its speed to the steps, and blend between clips yourself.
- **Adding bloom or painted halos.** The sky and the effects are made to look right without them.
- **Mixing axes.** `floor-plans/*.json` and the guides use Blender's axes: front -Y, up +Z. A point `(x, y, z)` there is `(x, z, -y)` in a model.
  `star-map.json` and the stars convert the same way. A floor plan with a field `axes` has its decks across the hull: apply that first. The catalog already uses the model's axes.
- **Showing a secret.** A point of interest's `secret` is what there is to find out. Show it only once the player has earned it.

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
