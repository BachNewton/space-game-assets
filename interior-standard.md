# Interior standard

Players walk around the inside of every starship. Engineers wire up one ship, and the same code runs all of them. So the rooms,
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
| `Room_Transporter` | Transporter room, where guests are welcomed aboard, whether they beam in or come through the docking port |

A second room of a kind adds a number: `Room_Airlock_02`. One crew quarters and one officer quarters stand for the rest of the
cabins on a large ship. Extra rooms of a culture's own are welcome, with `other` as their kind.

## Getting around

- A player can walk from any room to every other room.
- The connecting pieces are `Hallway_nn`, `Lift_nn`, `Ladder_nn` and `Door_nn`. Use the ones the ship needs: a ship with one deck
  needs no lift. Each kind of piece behaves the same on every ship.
- If a ship has a lift, a ladder or stairs also reach every deck, for when the power is out.
- Hallways are at least 1.2 m wide everywhere and 2.2 m high. Doors are 1.2 m wide and 2.2 m high unless the layout file says otherwise.
- Lifts are closed cars, so a ride may cover any distance.
- **A damaged ship stays walkable.** All twelve rooms, and a route between them, lie in the core section, which never breaks away
  (`universe-guide.md`, section 11). Where the layout can't manage that, each way into a section that can be lost has a door at the joint, which
  seals when the section goes, and the bridge is never behind one.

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

## Transporters

They work as in Star Trek. The room has a raised platform with marked pads and an operator's console. People and cargo beam to and
from places that have no pad, within range, but never through raised shields.

## The layout file

`floor-plans/<ship folder>.json` says what is where. The game reads it, so no layout is written into code. Meters.

| Field | Holds |
|---|---|
| `ship` | the ship's folder |
| `axes` | optional, for ships whose decks lie across the hull: `x`, `y` and `z` of the plan as unit vectors in the ship's Blender axes. Normally x is port, y is aft, z is up |
| `decks` | `id` (`Deck_01` ...), `name`, `floor` (height of the floor) |
| `gravity` | one entry for each part with its own down: `id`, `kind` (`made`, `spin`, `tether`, `thrust` or `none`), `strength` in g, `holds` (ids of its rooms and connectors), and `down` as a unit vector or, for a spin, `axis` (two points) and `floor_radius`. Without this field, the whole ship has made gravity of 1 g, down toward the decks |
| `rooms` | `id`, `kind`, `deck`, `outline` (corner points `[x, y]`, in order), `height`, and `source`: `model` (a finished room file, named in `file`), `rebuilt` (that file, once it is changed to match), `ship` (already part of the ship's model) or `new`. Optional `floor`, if it isn't the deck's; `craft` for the cargo bay; `note` |
| `connectors` | `id`, `kind` (`hallway`, `lift`, `ladder`), `outline`, `height`; `deck` for a hallway, `stops` (deck ids) for the others. Optional `floor`, and `source` as for rooms. A hallway that slopes or steps has a `slope`: two points `[x, y, floor]`, its two ends. Its `height` is then the headroom |
| `doors` | `id`, `between` (two ids), `at` (`[x, y]`), `deck`. Optional `width`, `height`, and `floor` if it isn't the deck's |
| `ports` | the docking ports that open into the ship: `id` (the marker's name in the ship's model, such as `Port_01`), `opens_to` (a hallway or room), `at` (`[x, y]` on that wall), `deck`, and `floor` if it isn't the deck's. A medium or large port that is still to be built names the small port in its middle: `around` |
| `hull_changes` | `part`, `room`, `change`: hull parts that cut into a room and what to do about each |

`kind` of a room is its name in small letters without `Room_`: `bridge`, `crew_quarters`.

## The check

    python tools/floor_plan.py <ship folder>            # checks the layout inside the real hull and draws it
    python tools/floor_plan.py <ship folder> --rooms    # where the finished rooms, doors, airlocks and bays already are

It draws `floor-plans/<ship folder>.png` and stops with an error if a room is missing or can't be reached, if rooms overlap or stick out of the hull,
if no docking port leads to the transporter room, if a door touches only one side, if a hallway is too narrow, or if a hull part cuts into a room and isn't listed in `hull_changes`.
