# Everything the game needs

Engineers build the engine and plug these assets in. If they would have to make something themselves, it belongs on this list.

**Ready**: exists for every culture and passes the checks. **Being raised**: exists, and is being rebuilt to the realistic standard set by the
Common Resolve captain and bridge. **Planned**: agreed, not started. **Missing**: nothing exists.
**Later**: wanted, but not to be started now.

## Seen

| Asset | State |
|---|---|
| Starships, small craft, stations, civilian ships | Ready |
| Derelicts, satellites, beacons, debris, asteroids | Ready |
| Breakaway sections: starships, shuttlecraft and stations that come apart where they are hit | Being made for the Common Resolve first. Each starship has one fixed damaged model and one wreck until then |
| Scorch, dent and hole decals, shared by everyone | Missing |
| Shields, beams and torpedoes on shuttlecraft and stations, as `universe-guide.md` section 3 divides them | Beams on 3 shuttlecraft and 4 stations; no shields, no torpedoes |
| Crew, civilians, spacesuits, equipment | Being raised |
| Bridge, medical bay, engine room | Being raised |
| The other rooms, hallways and lifts (`interior-standard.md`) | Planned |
| Walkable space stations, eleven rooms each (`interior-standard.md`) | Planned, *Open Door* first. Stations have bays on the outside today, not yet measured against the cargo bay rule |
| Airlocks and handholds on the outside of stations | On *Quiet Address* (airlocks only) and *Returning Place*; missing on the other 11 |
| Wall maps in each culture's style | Planned |
| Star systems and capitals from orbit | Ready; worlds need sharper detail in low orbit |
| City quarters, wild places, systems that are nobody's home, points of interest (`universe-guide.md` 20 to 23) | Planned |
| People of all ages, and crowds (`universe-guide.md` 24) | Planned |
| Star backdrop: a list of stars with real positions, and a picture of the galaxy's band | Planned |
| Nebulae to fly into, as 3D clouds | Planned; today's are flat cards |
| Explosions, and the starships' shields, beams, torpedoes and tractor beams | Ready |
| Engine glow and trails, faster-than-light jump, transporter, hand weapon fire, sparks, smoke, fire, dust, weather | Missing as effects ready to use |

## Heard

Sound will be part of this repo, but not yet: finish what is seen first.

| Asset | State |
|---|---|
| Sound effects: ships, weapons, doors, consoles, footsteps, equipment, impacts | Later |
| Background sound of every room, city, wild place and nebula | Later |
| Music: a main theme, one for each culture, and calm, tense and battle versions | Later |
| Voices: crew lines, computer voices, greetings, crowds | Later |

## On the screen

| Asset | State |
|---|---|
| Flight and battle display, targeting, scanning, hailing, dialogue, map, inventory, menus | Missing |
| Icons for every ship, item, action, status and culture | Missing |
| Lettering: a readable font, and each culture's own script as a font | Missing; scripts exist only as pictures on consoles and signs |
| Portraits and pictures of every item, ship and world | Missing; can be made from the models |

## Written

| Asset | State |
|---|---|
| Cultures, their history, ships and relations | Ready |
| Names of people, ships and places, in each culture's style | Missing |
| Descriptions of every item, ship, world and place | Missing |
| Dialogue and missions | Missing |

## What makes it plug in

| Asset | State |
|---|---|
| The same names, clips and markers on everything of one kind | Ready |
| Collision shapes | On 276 of 737 files; check which of the rest need one |
| Lighter versions for a distance (`universe-guide.md`, section 1) | Only asteroids, capitals and *Unanimous* have them, in three older arrangements. Missing on all other ships, stations, people, satellites, debris and worlds |
| A tool that makes lighter versions and compares them with the full model | Missing; to be made with the new Common Resolve |
| Where people can walk, sit, take cover and appear | Partly: markers exist in rooms |
| Shaders: worlds, stars, nebulae, shields, holograms, glass | Partly: a recipe for worlds |
| Lamps in every room, with color, strength and size | Missing |
| Walls and floors with real thickness | Missing in many rooms |
| Proof that it works in a real game engine | Started: the `space-game` project runs release v2 in Godot; the realistic models are untested |
| A logo and an app icon for the game | Missing |
