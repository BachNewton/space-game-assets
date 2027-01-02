# Interior standard

Players walk around the inside of every starship and every space station. Engineers wire up one ship and one station, and the same code runs all of them. So the rooms,
their names and the way they connect are the same everywhere, while the layout, shapes and style belong to each culture.
Where another guide in this project differs on interiors, this file wins.

## The rooms

Every ship has all twelve. A small crew gets small rooms, not fewer.

| Name | What it is |
|---|---|
| `Room_Bridge` | The bridge |
| `Room_Briefing` | Briefing room, next to the bridge: one shared door, or one short hallway |
| `Room_Engine` | Engine room |
| `Room_Medical` | Medical bay |
| `Room_Commons` | Common area: dining and recreation in one room |
| `Room_Crew_Quarters` | Shared bunks, with a shared living space |
| `Room_Officer_Quarters` | For an officer or the captain: a private bedroom and a private living space |
| `Room_Cargo` | Cargo bay, where the shuttlecraft is kept beside other cargo |
| `Room_Airlock` | Airlock, with spacesuits and tools |
| `Room_Security` | Brig and weapons storage in one security room |
| `Room_Science_Lab` | Science lab |
| `Room_Transporter` | Transporter room, where guests are welcomed aboard, whether they beam in or come through the docking port. A people that refuses the transporter has the room without pads |

A second room of a kind adds a number: `Room_Airlock_02`. One crew quarters and one officer quarters stand for the rest of the
cabins on a large ship. Extra rooms of a culture's own are welcome, with `other` as their kind.

## Getting around

- A player can walk from any room to every other room.
- The connecting pieces are `Hallway_nn`, `Lift_nn`, `Ladder_nn` and `Door_nn`. Use the ones the ship needs: a ship with one deck
  needs no lift. Each kind of piece behaves the same on every ship.
- **How the badly hurt get to the medical bay** follows from what a people thinks of the transporter (`care.to_medical` in `catalog/entries/culture/`). Most beam them straight to a bed, so their ship needs no route for it.
  Where somebody may have to be carried (`carried`, `as_they_wrote`), a way without ladder, crawlway or hatch leads from every room to the medical bay. `carry` in the layout file promises it.
- **Whether everybody can get everywhere is for each people to decide** (`care.ships`, and `universe-guide.md` section 31). Where it is `for_everybody`, every room can be reached without stairs, ladder or crawlway: by a lift at least
  2.05 m long inside, or a slope of at most 1:12. `step_free` in the layout file promises it. Everywhere else the ship shows what they do instead, or that nobody thought of it.
- **Who serves aboard decides what has to fit** (`company`, and section 32): the more peoples in a crew, the more seats, beds, handles and doors are made for more than one body.
- If a ship has a lift, a ladder or stairs also reach every deck, for when the power is out.
- Hallways are at least 1.2 m wide everywhere and 2.2 m high. Doors are 1.2 m wide and 2.2 m high unless the layout file says otherwise.
- Lifts are closed cars, so a ride may cover any distance.
- **A damaged ship stays walkable.** All twelve rooms, and a route between them, lie in the core section, which never breaks away
  (`universe-guide.md`, section 11). Where the layout can't manage that, each way into a section that can be lost has a door at the joint, which
  seals when the section goes, and the bridge is never behind one.
- `python tools/run_blender.py --shape tools/walk_test.py <ship folder>` sends a person through the finished ship, from every room to every other, and names each step, hole and narrow place. `from=<folder>` tries files that lie elsewhere first.
- A person who walks for the first time finds every room by signs alone: a lift's list names the rooms of each deck, and at a crossing a sign with arrows hangs across the way, large enough to read from 5 m without stopping.

## Which way is down

Cultures make gravity in different ways (`universe-guide.md`, section 1), and a player feels it in how they get around. The layout file says
which way is down in each part of a ship, so the same code runs them all.

| Gravity | How the inside is laid out | How a player gets around |
|---|---|---|
| Made | Flat decks. Two parts of a ship may have different downs; they meet at a marked doorway, where a player turns from one to the other | Walk |
| Spin, by turning | Floors curve up ahead and behind, and following one all the way leads back to the start. Ladders and lifts run inward to the middle | Walk in the outer part. Weight fades on the way in, and the middle is for floating |
| Spin, on a tether | Two halves, each with its own flat decks, and down points away from the other half | Walk in each half. A lift car runs along the tether. Reeled in, the halves dock and a door joins them |
| Thrust | Decks stacked like a tower, with the engine at the bottom | Walk under way, mostly by ladder and lift. Float when the engine is off |

- **Any ship can become weightless**: a spin stops, an engine shuts down, a gravity plate loses power. So every hallway and room, on every ship,
  can be crossed by floating: rails or grips within reach all along, nothing heavy left loose, and doors that open either way.
- Ladders and lifts work with and without weight. A lift says which way it is about to push.
- Changing gravity takes time and gives warning: lights, and something that visibly starts to drift or swing.
- Where weight is light or changes, show it: hanging lamps, plants, water, hair and cloth follow the real down.
- People have clips for floating, pushing off, catching a grip and landing on their feet, besides walking.
- A map draws a turning part unrolled into a strip, marks where its ends join, and shows which way is down.
- Guests from a ship with another kind of gravity arrive where there is some weight, or are met by someone who helps them.

## Walls and lamps

The game computes each room's light in advance, from the room's `.glb`. So every surface faces the people in the room, and the lamps are in the file.

**Walls are solid.** Outer walls, floors, ceilings and bulkheads are closed, 10 to 20 cm thick, measured away from the room. The back is plain, and
window and door openings have closed edges. In the build script, before the export:

    solid_room.close(root)        # tools/solid_room.py: turns what shows its back, gives outer sheets a back

`python tools/run_blender.py tools/inside_out.py <room.glb>` measures it: less than 1% may show its back. Run Blender's `recalc_face_normals` only on closed
bodies. It guesses on open sheets, and double-sided materials hide a wrong guess.

**Nothing flickers, from the first build.** Whatever lies on a surface says so: `with layers.on(bm, wall):` or `layers.lay(sign, on=wall)`, and `layers.step()` where a helper
takes a distance. `tools/layers.py` knows how far is enough for the size of the model. `interior_kit.py` checks each part as it is made and names both parts and the line that made it.

**Every lamp that a room visibly has shines.** Each is a standard glTF light (`KHR_lights_punctual`) named `Lamp_<area>_<nn>`, at most about 40 lit at once in a room, with long
rows summed up. It shines along its -Z, in candela, with a range in meters. `tools/room_lamps.py` makes them from the glowing parts of the model and says how.
The node's `extras` hold what glTF has no place for:

| Extra | Holds |
|---|---|
| `shape` | `strip`, `panel`, `disc` or `point` |
| `width_m`, `length_m`, `length_axis` | its real size, and the local axis (`X` or `Y`) that the length runs along |
| `surface` | what glows there, as `node/material`. Its glow is this lamp's light, so count only one of them. `Screen_Helm_*/Displays` means every node whose name starts like that |
| `alert`, `power_loss` | what it does in these two settings, in one word from the table below |
| `night` | only in rooms where people live or rest: what it does while somebody sleeps or the light is turned down, in the same words. Without it the lamp stays as it is |
| `full_cd` | only on a lamp that is dark in the normal setting: its candela for `on` and `flash` |
| `priority` | 1, 2 or 3: which lamps to keep when an engine can't burn them all. Of priority 1, at most 16 are within 12 m of a person in the same room, hallway, lift or ladder, in each light setting. 3 is a faint line whose own glow shows where it is |
| `alone_cd` | only on priority 1: its candela when only these lamps burn. They then hold nearly all of the light |

`python tools/lamp_priority.py <room.glb>` writes the last two into a finished file. `export()` of `interior_kit.py` does it by itself.

**A planter** is filled by `tools/clay_bed.py`: one sheet with the picture `pebbles` of `shared/materials`, a hollow for each plant, and single stones only at the front edge and, dark and wet, at the foot of each plant.

**Plants and loads come from their own files.** A build script leaves an empty node with the extra `plant` (a shape from `plants/`) or `model` (a file, with `pictures` to put on its materials), and `python tools/plant_in.py <room.glb>` puts each one in, every
shape stored once. Run it after `finish.py`, and again when a plant changes.

**Three light settings.** The file holds the normal one. For the others, the game gives each lamp what its word says:

| Word | The lamp |
|---|---|
| `same` | stays as it is in the normal setting |
| `dim` | falls to a quarter |
| `red` | turns red (1, 0.06, 0.03), at three times its strength. Only faint lamps have this word |
| `off` | goes dark |
| `on`, `flash` | shines, or flashes, at `full_cd` |

What glows at a lamp (`surface`) changes with it. A ready but dark lamp shows 5% of its full glow, and the file holds that.

In an alert, general light falls and the thin line high on the walls turns red, but the work lights stay: people have to see what they do. In a power loss,
only what has a battery is left: screens, the lights in steps and stairs, the lamps over a patient, and a few emergency lamps by the ways out and the
emergency gear. They must be enough to walk by.

**Night.** Rooms where people live have a fourth setting, `night`. General light goes off, a canopy or a lamp at a bed stays, and work light falls to a quarter, so that whoever gets up finds the way. In the counselor's room it is what the dial by the door does.

## Glass that shows something

**Every pane is a part of its own,** so that a game can draw on it: `Screen_<station>_<nn>`, numbered as its user reads: upper row first, left to right. A single one, such as a table, has no number. `TEXCOORD_1` runs from 0 to 1 over the whole
pane, left to right and top to bottom; `TEXCOORD_0` shows the baked picture until the game draws its own. Its `extras` say what the picture is (`shows`, an id of `ui/instruments/instruments.json`), whether it is flat or has depth (`format`, `2D` or `3D`) and how large the pane is
(`width_m`, `height_m`). `glass.part()` in `tools/glass.py` does this in a build script, and `python tools/glass.py <room.glb>` checks that each pane can be read from its seat. Nothing stands in front of a pane, nor within 1.2 m over a table that shows a 3D picture. Glass that shows something is black and only its picture
glows, or it turns gray under the work lights. What the pictures look like is in `ui/style.md`, and how an engine draws one on a pane, flat or with depth, in `draw` of `instruments.json`.
**No default picture in a room where people live shows an hour or a date,** because a story may say otherwise. The picture leaves the place for it, and its part in `instruments.json` says so (`wake` in `rest`). A clock with hands has one node for each, `…Clock_Hour` and `…Clock_Minute`,
with the origin in the middle of the dial. Without rotation they point to twelve, and they turn round their own Y (Z in Blender), clockwise negative. Panes in quarters are named by the place they belong to: `Screen_Desk`, `Screen_Bed` with the number of its `Bed_nn`, `Screen_Wall`, `Screen_Door`.

A desk has four keys for its own work (`keys_<desk>`), the three `sliders` once, and something to take hold of that no other desk has.

## Coming aboard

- At least one docking port has a walkable route into the ship, and that route leads to the transporter room. It may use hallways,
  lifts and ladders, but guests never cross another room on the way.
- Shorter is better: put the transporter room near the port where the hull allows.
- Other ports may open wherever they are useful, such as a cargo port into the cargo bay.

## Maps on the walls

Crew and players find their way with maps of the ship, drawn from its layout file so that they always match.

- A map hangs in every hallway, and beside every lift and ladder on each deck. Its frame is a part named `Map_nn`, with a flat
  screen named `Map_nn_Screen` that the game can draw on.
- It shows every deck, with the rooms named and a "you are here" mark on the deck and at the spot where it hangs.
- The look is the culture's own: its colors, lettering, frame and way of drawing. The room names stay readable to the player.
- `python tools/ship_map.py <ship folder> <folder>` draws them from the layout file.

## Space stations

**Three ways in, on every station** (two where a people refuses the transporter): by transporter, by docking a starship, and by landing a shuttlecraft in the cargo bay. Each works for
visitors of every culture.

Every station has all eleven rooms:

| Name | What it is |
|---|---|
| `Room_Arrivals` | Where the starship berths open into the station, and visitors are met |
| `Room_Transporter` | Transporter room |
| `Room_Cargo` | Cargo bay, where shuttlecraft land beside the cargo |
| `Room_Promenade` | The heart of the station: shops, a place to eat, people from everywhere, and a view |
| `Room_Control` | The control room, which runs traffic and defense |
| `Room_Meeting` | Meeting room for talks between cultures, where no side sits above another |
| `Room_Medical` | Medical bay |
| `Room_Airlock` | Airlock for spacewalks, with spacesuits and tools |
| `Room_Security` | Brig and weapons storage |
| `Room_Guest_Quarters` | Where visitors stay |
| a name of its own, kind `other` | One room that only this culture would build |

- The airlock works like a ship's, with the same clips. Outside it, handholds lead to the places that need repair, and a person in a suit can come in
  from space through it.
- All three ways in, and the airlock, lead to the promenade by hallway, lift or ladder, without crossing another room. Everything else is reached from there.
- The rest of the station is seen, not walked: through windows, over railings, behind closed doors. What a player sees from inside matches
  the outside.
- Everything else in this file holds for stations too: getting around, gravity, maps, transporters and damage. A station has a layout file of its own, `floor-plans/<station>.json`.

**The cargo bay**
- Any culture's shuttlecraft can fly in, land, and leave again. The way in is at least 14 m wide and 9 m high, with a clear pad 18 m long behind it and
  nothing in the path. That takes the widest (*Every Courtesy*, 10.1 m wide and 13 m long) and the tallest (*Second Notice*, 7.1 m).
- A force field holds the air in and lets craft through, so the bay stays walkable while one lands. A door closes behind it.
- At least two pads: one for the station's own craft, one always free for a guest. Markers: `Pad_nn` in the middle of the pad on the floor, -Y the way the craft's nose
  points when parked, and `BayApproach_nn` outside, in line with the way in, -Y along the flight path into the bay.
- Cargo has its own space, with the means to move it, and never stands on a pad or in the way of a hatch.

## Transporters

They work as in Star Trek. The room has a raised platform with marked pads and an operator's console. People and cargo beam to and
from places that have no pad, within range, but never through raised shields.

**Not everybody steps onto one.** Each people has its own answer to who it is that arrives (`transporter` in `catalog/entries/culture/`, and `universe-guide.md` section 28), and the room shows it:

- `pads` is `for_all`: the platform is the middle of the room.
- `for_guests`: it is there, cared for and hardly worn. Their own way in, from the docking port, is the one with the scuffed floor.
- `none`: no platform and no console. The room keeps its name, place and doors, so that every ship is wired alike. What stands in the middle is how this people receives a guest, such as a fire. Nobody can be beamed aboard from here, though a ship of others can
  still fetch somebody out.
- Every ship that has pads also has a way to come and go without them, close by, and nobody has to ask twice for it.

## The layout file

`floor-plans/<ship folder>.json` says what is where. The game reads it, so no layout is written into code. Meters.

| Field | Holds |
|---|---|
| `ship` | the ship's folder |
| `axes` | optional, for ships whose decks lie across the hull: `x`, `y` and `z` of the plan as unit vectors in the ship's Blender axes. Normally x is port, y is aft, z is up |
| `decks` | `id` (`Deck_01` ...), `name`, `floor` (height of the floor) |
| `gravity` | one entry for each part with its own down: `id`, `kind` (`made`, `spin`, `tether`, `thrust` or `none`), `strength` in g, `holds` (ids of its rooms and connectors), and `down` as a unit vector or, for a spin, `axis` (two points) and `floor_radius`. Without this field, the whole ship has made gravity of 1 g, down toward the decks |
| `rooms` | `id`, `kind`, `deck`, `outline` (corner points `[x, y]`, in order; clear from the floor to 1.8 m, while walls may lean in above that), `height`, and `source`: `model` (a finished room file, named in `file`), `rebuilt` (that file, once it is changed to match), `ship` (already part of the ship's model) or `new`. Optional `floor`, if it isn't the deck's; `craft` for the cargo bay; `note` |
| `connectors` | `id`, `kind` (`hallway`, `lift`, `ladder`), `outline`, `height`; `deck` for a hallway, `stops` (deck ids) for the others. Optional `floor`, and `source` as for rooms. A hallway that slopes or steps has a `slope`: two points `[x, y, floor]`, its two ends. Its `height` is then the headroom |
| `doors` | `id`, `between` (two ids), `at` (`[x, y]`), `deck`. Optional `width`, `height`, and `floor` if it isn't the deck's |
| `ports` | the docking ports that open into the ship: `id` (the marker's name in the ship's model, such as `Port_01`), `opens_to` (a hallway or room), `at` (`[x, y]` on that wall), `deck`, and `floor` if it isn't the deck's. A medium or large port that is still to be built names the small port in its middle: `around`. A port whose collar lies more than 4 m from the wall has a `gangway`: `part` (the gangway's name in the ship's model), `length` in meters, and `reason`, why it is that long. `tools/floor_plan.py` then checks that a crouching person gets through and can stand upright inside |
| `step_free` | `true`: every room can be reached without stairs, ladder or crawlway. The check fails if one can't. For peoples whose `care.ships` is `for_everybody` |
| `carry` | `true`: somebody can be carried from every room to the medical bay without a ladder, crawlway or hatch. The check fails if not. Stairs are allowed: they are a connector of the kind `ladder` with `"stairs": true` |
| `hull_changes` | `part`, `room`, `change`: hull parts that cut into a room and what to do about each |

`kind` of a room is its name in small letters without `Room_`: `bridge`, `crew_quarters`.

## The check

    python tools/floor_plan.py <ship folder>            # checks the layout inside the real hull and draws it
    python tools/floor_plan.py <ship folder> --rooms    # where the finished rooms, doors, airlocks and bays already are

It draws `floor-plans/<ship folder>.png` and stops with an error if a room is missing or can't be reached, if rooms overlap or stick out of the hull,
if no docking port leads to the transporter room, if a door touches only one side, if a hallway is too narrow, or if a hull part cuts into a room and isn't listed in `hull_changes`.

## Where somebody can talk

On the Common Resolve the medical bay has a private room where the ship's counselor sees people. Not every culture has one: whether care for the mind has a room, who gives it and who hears of it follow from what a
people values. Where a culture has no such room, don't add one. Show what it has instead, or what is missing.

| Ship | What there is | Why |
|---|---|---|
| Common Resolve | A counselor, and a room of their own beside the medical bay, with its own door to the corridor so that nobody has to pass the beds | Years away from home, and a history of wars that nobody talked about in time |
| Open Horizon | No room and no title: two seats in the shared garden that everybody leaves free when somebody sits there | Troubles are carried together, and a closed door would seem unkind |
| Still Reckoning | A small, exact room without instruments or records | They measure everything twice. Here they agree not to |
| Unspoken Answer | A room with a screen between two seats. Neither side knows who the other is | What is told can be used, so it is told to nobody in particular |
| Oathkeeper's Anvil | None. It is said aloud at the hearth, before the names of the dead | Grief belongs to the clan. Whoever can't say it there has nowhere else to go |
| Borrowed Fortune | None. The one who has the night watch listens | Five partners, one galley, and nobody who would call it care |
| Compound Interest | A paneled room in the House of Care | Care is never entered in a ledger, and this least of all |
| Long Winter | A warm room for a whole rescue team at once, used after every rescue, whether they want to or not | They lost good people to what came afterward |
| Standing Order | An office for the "fitness interview", with a desk, a file and a second chair that is lower | It looks like help, and the file goes to the commander |
| Lamp Unbroken | The best room aboard, with a light that whoever comes in may turn down themself | Everybody aboard was once held somewhere where they couldn't |
| Second Memory | A quiet room where what is said can be kept, or given back and forgotten | Memory is their life's work, so they know what it costs |
| Foregone Conclusion | A booth where one reads the founders' answers aloud. Nobody listens | The question must have been foreseen |
| Unanimous | Nothing | They don't see what it would be for |

Where there is a room: two or three good seats at an angle and not face to face, nothing between them but perhaps a low table, a light that can be dimmed, a window or something else to look at, a thick door, and
a sign outside that says only whether it is free. It looks like a place to sit and never like an examination room. It is part of the medical bay's model. Seats are `Seat_Counselor` and `Seat_Guest_01` to `_03`; the doors are numbered like all others. In the
floor plan it is the room `Room_Counsel`, of the kind `counsel`.

**What is said there stays there.** The first officer learns at most that somebody isn't fit for duty, and never why. Stories rely on that.
