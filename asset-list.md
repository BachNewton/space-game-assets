# Everything the game needs

Engineers build the engine and plug these assets in. If they would have to make something themselves, it belongs on this list.

**Ready**: exists for every culture and passes the checks. **Being raised**: exists, and is being rebuilt to the realistic standard set by the
Common Resolve captain and bridge. **Planned**: agreed, not started. **Missing**: nothing exists.
**Later**: wanted, but not to be started now.

## First: the small sandbox

What the first playable version needs (`game-design.md`). It goes before everything else on this page.

| For | What we have | What is missing |
|---|---|---|
| The ship: Common Resolve | Hull, all twelve rooms, passages and lifts, captain and crew | The sections in which it is hit, light enough to load |
| The shuttlecraft: Good Errand | Cockpit, hull | Its new shape in full detail, one walkable inside with seats for a team |
| The station: Open Door | Outside, docking, Arrivals, Promenade, Register of the Missing | Medical ward, security room, cargo bay and a resident's home |
| One star system with a place to land | Worlds and star from orbit | The place itself: ground, plants, weather, a landing spot with its flight path, something worth finding |
| Walking, using and fighting, in first person | Basic movements | The player's own arms and hands; movements for using things, hand to hand fighting, shooting from cover, being wounded, carrying somebody |
| Companions | The crew | Three or four people without a story of their own, ready for an away mission |
| The other side in a fight | Hand weapons and their effects | Five Brannoc, as `stories/the-fire-on-verity.md` describes them: Hadrek, Asta, Tyra, Gorm, Ruk |
| One conversation | Halla Brandt, and a first draft (`stories/trial-conversation.md`) | Her gestures and looks; the voices |
| Something to scan, and one away mission | The science tool; the mission in writing, `stories/the-fire-on-verity.md` | The things and movements that stand at its end, and the old forest warden |

## Seen

| Asset | State |
|---|---|
| Starships, small craft, stations, civilian ships | Ready |
| Derelicts, satellites, beacons, debris, asteroids | Ready |
| Breakaway sections: starships, shuttlecraft and stations that come apart where they are hit | Ready for the Common Resolve and its shuttle Good Errand. Each other starship has one fixed damaged model and one wreck until then |
| Scorch, dent and hole decals, shared by everyone (`effects/marks.json`) | Ready as shaders; untested in a game engine |
| Shields, beams and torpedoes on shuttlecraft and stations, as `universe-guide.md` section 3 divides them | Beams on 3 shuttlecraft and 4 stations; no shields, no torpedoes |
| Crew, civilians, spacesuits, equipment | Being raised |
| Idrin person, the Mandate's administrator: model | Missing |
| First-person arms and hands for every species, bare, in uniform and in a spacesuit | Missing |
| Movements for playing: hand to hand attacks, block, dodge and stagger, aim and shoot from cover, climb a ladder, press, pull, pick up, carry, use a tool, scan, mine | Missing or being made; `tools/clips.py` has the list |
| Gestures for talking, for the upper body, on top of standing, sitting and walking (list below) | Missing |
| Small things that hands hold in a scene: cup, tray, folder, letter, drawing, knitting | Missing; without an entry in the catalog nobody can hold or hand them over |
| Player characters: a choice of faces, bodies, hair and clothes, so that two players on one ship look different | Partly: the people's kits |
| Shuttlecraft cockpits that hold up in first person, with working controls | Ready for the Good Errand. Missing for the others; their cabins are simple |
| Bridge, medical bay, engine room | At the new standard on the Common Resolve; the other 12 ships are to follow |
| Briefing room, security room | Ready on the Common Resolve; missing on the other 12 ships |
| Officer's quarters, crew quarters | Ready on the Common Resolve; missing on the other 12 ships |
| Transporter room, airlock, science lab, commons, cargo bay, hallways, lifts and ladders | Ready on the Common Resolve, which can be walked from end to end; its starboard cargo bay is the shuttle bay. Missing on the other 12 ships |
| Walkable space stations, eleven rooms each (`interior-standard.md`) | *Open Door* is ready outside, with its Promenade, Arrivals and the Register of the Missing; its other rooms are to follow. The other 12 stations are planned, and their bays are not yet measured against the cargo bay rule |
| Airlocks and handholds on the outside of stations | On *Quiet Address* (airlocks only) and *Returning Place*; missing on the other 11 |
| Wall maps in each culture's style | Planned |
| Star systems and capitals from orbit | Ready; worlds need sharper detail in low orbit |
| City quarters, wild places, systems that are nobody's home, points of interest (`universe-guide.md` 20 to 24), each with a landing spot and flight path for a shuttlecraft | Planned |
| People of all ages, and crowds (`universe-guide.md` 25) | Planned |
| Star backdrop: 48,505 invented stars, each with its own place in space, and a picture of the galaxy's band (`shared/sky/`) | Ready; untested in a game engine |
| Nebulae to fly into, as 3D clouds: four kinds (`shared/nebulae/volumes/`) | Ready; untested in a game engine, and without a place on the star map |
| Space anomalies: black hole, pulsar, two stars that share gas, rogue planet, young system, Still Field (`shared/sky/anomalies/`) | Ready as shaders with data; the rogue planet also as models, with two places to land. Untested in a game engine |
| Mining: 13 raw materials in the ground and in asteroids, whole and broken, a hand drill, a ship's mining beam and its collector (`mining/`) | Ready |
| Trade: 39 goods with their crates and containers, tags that say what is in them, 14 kinds of money, a shop counter and a price board (`trade/`) | Ready |
| Ground vehicles and cargo handlers | Missing; a few machines stand in bays |
| Day and night on the ground: sky, sun, clouds and stars for each world, and lit windows, lamps and signs in cities | Planned with the cities and wild places |
| Explosions, and the starships' shields, beams, torpedoes and tractor beams | Ready |
| Engine exhaust, faster-than-light jump, shield hits, transporter, hand weapon fire with impacts (`effects/`) | Ready as shaders; untested in a game engine |
| Torpedo and beam hits on a hull, venting air, burning torn sections, damage marks (dent, scorch, molten hole), sparks, electrical arcs, stun, room smoke, fire with and without gravity, steam, extinguisher, breath, dust motes (`effects/`) | Ready as shaders; untested in a game engine |
| Mining beam, drill, breaking rock, tractor beam, scan, rain, snow, sandstorm, ash, fog, lightning (with the weather of 69 worlds), glass, holograms, bay field, a star's surface and corona, thruster puffs (`effects/`) | Ready as shaders; untested in a game engine |
| Landing effects: dust, snow, spray, and dust without air (`effects/`) | Ready as shaders; untested in a game engine |

### Gestures

Everybody has `Talk`, `Talk_Firm` and `Listen` once they are remade; the rest of acting is missing. Most are additive: made as the difference to the first pose of `Idle`, from the chest up, and played over standing, sitting and walking. Not additive, because the whole body or a second person takes part: `Hand_Over`, `Take`, `Touch_Shoulder`, `Shoulder_Touched`, `Lean_On_Table` and `Lean_On_Wall`. A few small variants of the
first five matter more than any single one further down. "Elsewhere" names only what follows from what is already written about a people; where it is empty, nobody has decided, and whoever makes the clip for another people asks first.

| Clip | For | Priority | Elsewhere |
|---|---|---|---|
| `Nod` | Yes; I heard you; go on. Small, once | 1 | |
| `Shake_Head` | No; I can't believe it. Small | 1 | |
| `Shrug` | I don't know; it's not up to me | 1 | |
| `Open_Hands` | I have nothing to hide; that's all I know | 1 | |
| `Look_Over_Shoulder` | Is anybody listening? Somebody who was called | 1 | |
| `Hand_Over`, `Take` | A thing passes from one person to another. Two people, one height | 1 | Hand to hand is how the Brannoc swear a price, so it binds them |
| `Point`, `Point_Seated` | That one, over there, or on a chart | 2 | |
| `Arms_Crossed` | Waiting, closed, cold. Loops | 2 | |
| `Hand_To_Face` | Thinking, tired, ashamed. Variants: brow, mouth, neck | 2 | |
| `Wipe_Hands` | Coming from work; buying a moment. Loops | 2 | |
| `Lean_On_Table` | Over a chart; worn out; taking up space. Loops, fitted to the height of the table | 2 | |
| `Hand_On_Chest` | I mean it; thank you. Different from `Greeting`: without the bow | 3 | The Brannoc do it when they speak of an oath |
| `Touch_Shoulder`, `Shoulder_Touched` | I'm here. Two people | 3 | From one of the Joined it is a threat, whatever they mean by it |
| `Lean_On_Wall` | Off duty, listening from the side. Loops | 3 | |

## Heard

Sound will be part of this repo, but not yet: finish what is seen first.

| Asset | State |
|---|---|
| Sound effects: ships, weapons, doors, consoles, footsteps, equipment, impacts | Later |
| Background sound of every room, city, wild place and nebula | Later |
| Music: a main theme, one for each culture, and calm, tense and battle versions | Later |
| Voices: every line of the story, crew reports, computer voices, greetings, crowds. Spoken by a text-to-speech model, with one voice for each character. Still to do: choose the model and its license, give each character a voice, and write how the names are pronounced | Later |
| An accent of its own for each people, the same in every voice and every line | To explore later: can a text-to-speech model hold a made-up accent? Ways to try: a reference recording for each people, spelling out the sounds, a model trained on a few voices. Test one people with two voices and twenty lines, and listen for drift. `language` in `catalog/entries/culture/` already says how each people sounds (`sound`) and how its words are said (`say`) |

## On the screen

| Asset | State |
|---|---|
| What the glass in a ship shows: flight, docking, shields, their ship, chart and more, 18 pictures with their moving parts (`ui/instruments/`) | Ready; only in the human colors |
| Glass that an engine can draw on, in every room, shuttlecraft, suit and device: a part of its own with its own coordinates | Missing |
| Each people's and home world's own name, what others call it, and words that stay untranslated | Ready as a starting place. The same for capitals, stations and other worlds: missing |
| Enough for a battle that goes on around a decision: different hits, shakes, sparks, smoke, failing lamps, ways to brace, stumble and call out, seen from every seat | Partly: effects and clips exist, and haven't been counted and tried together on the bridge |
| Battles in the story format: who is there, what each side wants, the large orders, and the decisions in the middle | Missing |
| Every ship, shuttlecraft and station checked from far, near and right at the hull (`universe-guide.md` section 13) | Missing. Done for the Common Resolve and the Good Errand |
| Signs, maps and chart tables with a people's own name first | Missing |
| The sign that something was noted: a small page and the line | Ready as a screen (`ui/screens/noted.json`). Its sound: later |
| The HUD at the helm, at the weapons and on a spacewalk: ring, bracket, arrow; the dot of a raised weapon; which way | Missing |
| The 3D instruments: around us, course, our ship, shields, their ship, bearing, world, star chart | Flat pictures ready; how they look in 3D: missing |
| The player's notes, a strip of light for the shots on each weapon, an air ring on the wrist of each suit | Missing |
| Menus, settings, controls, answers in a talk, the HUD on foot: 18 screens with their data (`ui/screens/`) | Ready; untested in a game engine |
| Icons: 377, for every kind of thing, action, status and danger, and an emblem for each culture (`ui/icons/`) | Ready |
| Controller, keyboard and mouse pictures, our own design, and menus laid out for a controller first (`ui/`) | Ready; untried with a real controller |
| Lettering: a readable font with Latin, Greek and Cyrillic letters, and each culture's own script as a font (`ui/fonts/`) | Ready; the scripts are not on consoles and signs yet |
| Portraits and pictures of every item, ship and world | Missing; can be made from the models |

## Written

| Asset | State |
|---|---|
| Cultures, their history, ships and relations | Ready |
| Names of people, ships and places, in each culture's style | Missing |
| Descriptions of every item, ship, world and place (`catalog/`) | Ready |
| Dialogue and missions | Missing |
| Scan results in three steps for every world, starship, station, satellite, derelict and asteroid (`catalog/`) | Ready; plants, animals and ruins come with their places |
| Values for trade and combat: price, mass, strength, damage, range, for every item and ship (`catalog/balance.md`) | Ready as starting values |

## What makes it plug in

| Asset | State |
|---|---|
| The same names, clips and markers on everything of one kind | Ready |
| A catalog of every asset that a game can read: name, kind, culture, files, size, markers, clips, values, text (`catalog/`) | Ready |
| Templates and a check, so that somebody new can add a ship, item, person, place or mission | Partly: the guides and tools |
| Plants and trees for gardens on ships and stations, city quarters and nature areas (`universe-guide.md`, section 21) | Ready in `plants/`: elm, birch, aspidistra, peace lily, pothos, tulips, African violet, daisies, periwinkle, fern, moss, lettuce, chard, basil, tomato, grass, hazel, a flowering cherry, cut branches, a huge climber, stones, driftwood, bed soil, pots, vases, a water bowl and a ration tin; the Oshene tallyfan, the Amarit nightpod, the Selvane duskscroll, the Lorune margin moss, the Hallin hearth lichen and lamp bean, the Marowen moorvine and salt reed, the Ombrey house tree and its twin, the Brannoc ironthorn and oath beam, the Joined paleward and its wall of fixings, the Pellin stowburr, and the Kesh dry leaf. Missing: the sealed seeds of the Idrin. The gardens of the Open Horizon and the Open Door still have posts with balls, and go with the rebuild |
| Loose cloth and hair that an engine can move by physics: bones `Sway_…` for hair, and how loose each point of the cloth is (`universe-guide.md`, section 10) | Partly: bones for hair on `human_nare_child` only, loose cloth on `officer_koskinen`, `officer_lindqvist`, `human_elder` and `human_nare_child`. Missing on everyone else, chin-length hair included. Folds come from a cloth simulation and follow the clips |
| Lanes and holding places for ship traffic, and walking routes for people | Missing |
| Collision shapes | On 276 of 737 files; check which of the rest need one |
| Lighter versions for a distance (`universe-guide.md`, section 1) | Partly: asteroids, debris, torpedoes, satellites, beacons, derelicts and civilian ships have them. Missing on starships, stations, shuttlecraft, people, capitals, animals, plants, buildings and worlds: `python tools/lod.py --missing` lists them |
| A tool that makes lighter versions and compares them with the full model (`tools/lod.py`) | Ready. It doesn't make the smaller pictures that worlds need, nor whole cities |
| Where people can walk, sit, take cover and appear | Partly: markers exist in rooms |
| Shaders: worlds, stars, nebulae, shields, holograms, glass | Partly: worlds, stars and nebulae |
| Lamps in every room, with color, strength and size | Missing |
| Walls and floors with real thickness | Missing in many rooms |
| Proof that it works in a real game engine | Started: the `space-game` project runs release v2 in Godot; the realistic models are untested |
| A logo and an app icon for the game | Three drafts to choose from (`ui/`) |
