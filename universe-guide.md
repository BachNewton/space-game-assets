# Universe guide: one game, eleven cultures

Every set must look like it ships in the same game, and no two may be mistaken for each other. Part 1 is shared
by everyone. Part 2 is yours alone. Part 3 adds ship weapons, tractor beams and shields. Where this guide and
`fleet-brief.md` differ, this guide wins.

## 1. What everyone shares

**The aesthetic**
- The look and feel of the Star Trek universe, with its many species, cultures and technologies: a hopeful, lived-in future that people
  could believe in. Ships are places where crews live and work, and the technology looks like it has a job.
- Each species' history, values and technology shape its ships, rooms, clothes, tools and wear. One look for everyone is wrong.
- Every design is our own: no ship, emblem, uniform, species or name from Star Trek or any other series.
- **No people may bring a caricature of real people to mind,** in face, voice, trade, faith or manners. Look at every face and every custom with that question, and change it if the answer is anything but a clear no.

**Art style**
- Everything looks real under a game engine's lighting: ships, rooms, people, clothes and gear. The shapes are designed, the materials are
  true to life.
- Every material shows what it is made of through roughness that varies, surface relief (a normal map) and fine detail that holds up at
  arm's length. A wall or a floor is never one even color. Paint shows its coat, metal its grain, cloth its weave and skin its pores.
- It holds up close. From where a player can stand or sit, no curve shows its corners, edges catch the light on a small bevel, and
  screens and labels are sharp at arm's length.
- Everything makes sense. A control sits where a hand reaches it, is mounted the way it would be built, and does a job that its station
  needs. If nobody could say what a thing is for or how it is attached, redesign it or leave it out.
- Whoever makes an asset finds what falls short: look at every part from the closest place a player can reach, and fix it before
  calling the asset done.
- Rooms and gear share the tiling material sets of `tools/materials.py` (paint, metals, cloth, wood, deck, panels), so that detail costs little file size. Its first lines say how to use and add to them.
- Wear belongs to the culture, and it follows use: hands, boots, hatches, engines.

  | Wear | Cultures |
  |---|---|
  | Spotless | Unanimous, Compound Interest (polished daily) |
  | Well kept: small signs of use, always cared for | Common Resolve, Open Horizon, Still Reckoning, Second Memory, Unspoken Answer |
  | Worked hard: scuffs, rubbed edges, frost or dust | Long Winter, Standing Order, Foregone Conclusion |
  | Scrappy or gritty: patches, mends, soot, bare metal | Borrowed Fortune, Lamp Unbroken (every mend on show), Oathkeeper's Anvil (forge black and heat marks) |

- **Made for a modern, dedicated graphics card.** The players are serious gamers, and the picture comes first. Spend triangles, parts, materials and
  texture wherever a player can see the difference, and nowhere else. The triangle and file sizes in this guide are starting points, not limits:
  go over one when the result looks better for it, and say so. Only a measurement in a game is a reason to hold back.
- Three sizes of detail, about 60% calm hull, 30% medium structure, 10% small detail. No area is evenly busy.
- A designed shape with a clear idea. A pile of boxes reads as unfinished.
- Hull paint: metallic 0.2 to 0.4, roughness 0.35 to 0.55. Bare metal: metallic 0.9 or more, roughness 0.25 to 0.4.
- Colors: about 70% main hull tone, 20% second tone, 10% accent.

**Lighter versions for a distance (LOD)**
- Anything that appears in numbers, or can be seen from far away, comes with lighter versions made by us: starships, shuttlecraft, stations, civilian
  ships, torpedoes, satellites, asteroids, debris, people, animals, plants, buildings, cargo containers, mineral deposits, cities and worlds. Rooms and what stays inside them need none.
- The full model is `<name>.glb`. The lighter ones are files beside it, `<name>_LOD1.glb` and so on, with the same origin, axes and scale:

  | Version | Triangles, against the full model | Show it when the thing fills less than | For |
  |---|---|---|---|
  | `LOD1` | about a quarter | 30% of the screen's height | Everything above |
  | `LOD2` | about 3%, up to about 5,000 for a mining deposit; one or two materials (up to four on ships whose paint can be changed), small textures | 8% | Everything above |
  | `LOD3` | 60 to 150, up to 200 for a mining deposit: one simple closed shape with a small texture, or a few thick pieces for an open frame; what is flat is one flat picture | 2% | Crowds, trees, city buildings |

- The switch can't be seen at those sizes: the same outline, colors and brightness, and the same lit windows and engine glow. Detail that is lost in shape goes
  into the normal map. What gives a thing its character goes last.
- People and animals keep the same skeleton in `LOD1` and `LOD2`, so that the full model's clips play on them. Fingers and face may stop moving in `LOD2`.
- Moving parts that change the outline, such as petals, wings and berths, still move in `LOD1`. Markers and collision are only in the full model.
- Worlds get smaller pictures instead of fewer triangles.
- Compare each version with the full model side by side at the size where it takes over, before calling the asset done.
  `tools/lod.py` makes the versions and the pictures, and measures both.

**Shape and gravity**
- A starship is not an airplane, a boat or a car. Nothing pushes against it in space, so it needs no wings, fins, pointed nose or smooth
  belly. Its shape comes from what it does: its drive, tanks, cargo, living space, shields, sensors and what it must carry or protect.
- The outside has no up. Don't put the bridge in a bump on top, the landing gear underneath or the detail on one side. Look at the ship
  upside down and on its side: it should look just as right. Inside, every room has a clear floor, but decks need not all face the same way.
- Only craft that land on worlds with air are shaped for air, and only as much as that needs.
- **Gravity** is a choice that shapes the whole ship, and each culture has a reason for its own:
  - **Made**: floors pull. Decks can lie in any direction.
  - **Spin**: living space turns, in a ring, in arms, or as two halves swinging on a long tether. Floors face outward and curve, and the
    middle is weightless. Below about 100 m from the center, the spin makes people dizzy, so small rings give only light gravity.
  - **Thrust**: the engines push and decks stack like the floors of a tower, with the engine below. No push, no weight.
- A turning ship still docks with everyone: it stops first, or its ports sit on a part that doesn't turn. Spinning up, slowing down and
  reeling in a tether are clips.

**Light**
- Cabin windows are warm in every culture, base color near (1.0, 0.72, 0.42), emission strength about 2, because
  every species in this game needs light to live by.
- Drive, weapon and shield light uses your signature color from Part 2, emission strength 1.5 to 4. It must still
  read as that color in the render, not as white.

**Scale**
- People are the ruler of this universe. Hatches are 2 m tall, handrails 1 m, decks usually 3 m apart. These sizes are the same on every ship and
  station, so that anyone can read how big a thing is from its windows and hatches.

**Windows**
- A window belongs to a room. Lay out the decks and rooms first, then put windows where somebody inside wants to look out. Never scatter
  them over a hull to fill it. A large calm hull without windows is right, and most of a warship is.
- An ordinary window is about 0.5 by 0.9 m with its middle at eye height, 1.5 m above the floor of its deck. So windows run in rows along decks.
  Larger ones are for rooms that earn them: a bridge, a commons, a garden, an observation deck. The glass is then divided by frames that a
  person could carry a pane of, about 2 m at most, so that its size still reads.
- Who gets a view says something about the culture. Cabins, commons and halls have windows. Engines, tanks, magazines, stores and
  brigs have none, or a small port with a reason.
- It looks out on something: open space, a dock, a hangar, the ship's own garden. Not onto armor, a tank or a strut close in front, and not into the
  glare of a drive. Where armor must stand in front, the window goes or the armor opens.
- Windows inside and out are the same windows: same place, size and number, seen from the room and from space.
- Light follows life: lit where people are, dark in empty rooms, whole rooms at a time.
- Keep the ship length in Part 2, within 10%.

**Tone**
- This is a serious space drama in the spirit of Star Trek: exploration, duty, diplomacy and war, with questions that have no easy answer. It is hopeful
  because people do the right thing when it costs them something, not because life is pleasant.
- The future is worth believing in: curiosity, discovery, principle, real progress, and peoples with nothing in common who still find a way to work together. That
  stays at the heart, beside danger, conflict and cost. Grim is as wrong as cozy.
- Every culture wants something that another can't give up. Every place has something at stake: lives, land, knowledge, freedom, a debt. Space is dangerous, and
  mistakes kill.
- People are professionals, explorers, soldiers, officials, refugees. They are capable and under pressure, and they disagree for good reasons.
- Warmth and humor exist as they do on a real crew: seldom, earned, between people who know each other. Never the mood of a whole room, ship or culture.
- Nothing is cute, quaint or whimsical: no tea and slippers, no winks, no lovable quirks as a stand-in for character. Ship and place names sound like names that people
  would serve, fight or die under.
- It shows in what we make: light that is directed, with real darkness; rooms built for work and for emergencies; equipment that is used; faces and movement that are composed and
  alert. Homes aboard are lived in, yet still part of a ship that can lose its air.

**How they get along**
- Technology is never the enemy, and the human future is a hopeful one: no want, and a crew that trusts each other with its life. Humans still have to defend it, and not everyone in space wants it.
- That is the human story, not everyone's. Between cultures there are alliances, trade, old grudges and open war.
  `star-map.json` says who stands where, and why. Every side has its own good reasons; nobody is evil for its own sake.
- Let it show in the work: patched battle scars, guarded gates, escorts, refugees, two flags sharing a shipyard.

**Shared technology** (collars and signals follow one old standard that even enemies keep, because anyone may need rescue)
- Small docking collar: round, 2.4 m outer diameter, 1.6 m clear opening, 12 bolts, centered on each `Port_<nn>` empty.
  `docking-standard.md` has the rules for ports, ships and stations.
- Small-craft bays: at least 14 m wide and 7 m high, so visiting craft from other cultures also fit.
- Every bay has a force field across its opening that holds the air in while the doors are open, and craft fly through
  it. Model it as a separate, nearly clear part named `BayField_<nn>`, brighter at its edges, set in a visible emitter
  frame, in your signature color, with no collision mesh.
- Every bay is a furnished working room: control room with a window, crew doors, gantry or service gear, cargo,
  lighting, floor markings. Keep the flight path and landing area clear.
- Reactor power, field-coil faster-than-light drives, separate sublight engines, thruster clusters.
- Sides: with the bow along -Y in Blender, port is +X and starboard is -X.
- Running lights: red to port, green to starboard, white at the stern, about 0.3 m. The only colors all ships share.

**Characters**
- Believable living people, human or not: real anatomy, skin with pores and variation, eyes with an iris and a wet shine, hair made of
  strands, hands with knuckles and nails. Never a toy or a cartoon. Five to eight heads tall depending on species.
- Every finger has its own bones, and movement has weight: a body shifts, breathes and reacts.
- Same bone names as `build_officer.py`, so the game can share animations. Add bones only where your species needs them.

**Presentation**
- Dark blue-black starfield, warm key light from the upper left, cool rim light, AgX view transform with Medium High
  Contrast, light bloom, 1600x900. The hero view looks at the bow from above, bow to the lower left.

**Names in the files**
- Exactly the empties, `Collision_`, `Trigger_` and clip names given in the brief and in Part 3.

## 2. What makes you different

A ship's shape follows from its people: how they live, what they fear, what they are proud of, how they fight and how they make gravity. Work it
out from the crew profile and the tables here, and be able to give the reason in a sentence. A shape chosen only because it looks good is the wrong one.

Stay inside your row. Your signature light, hull tones and shape idea belong to you. If your work drifts toward
another row, change yours. The purpose column is a suggestion: choose another if it fits your culture better, and
say so in your report.

| Ship | Culture | Shape idea | Hull tones and accent | Signature light | Length | Suggested purpose |
|---|---|---|---|---|---|---|
| Common Resolve | United human future | A sphere of homes at the heart, behind six armor petals that open to greet and close to protect; fuel and drive kept far behind the families | Pearl grey, deep blue, bronze | Sapphire blue | 240 m | Exploration, able to defend |
| Open Horizon | Concord of Harbors | Three equal blunt hulls moored side by side round one shared garden, like boats rafted together at anchor; each can cast off and fly alone | Warm white, tan, marigold | Amber | 120 m | Exploration and sharing |
| Still Reckoning | Quiet Order | Tall upright blades around one slit of light | Charcoal, warm grey, pale gold | Ivory | 140 m tall | Science and proof |
| Unspoken Answer | Veiled Assembly | A closed seed of uneven plates, blank from every side, that opens along its seams onto fine, lit work inside | Black-violet, plum, dull silver | Rose-magenta | 100 m | Intelligence |
| Oathkeeper's Anvil | Hearth-Oath Clans | One great forged ram, the same from every side, with twelve hearth-blocks ringed in its shelter; the strongest part always goes first | Black iron, oxblood, brass | Ember orange-red | 110 m | Combat |
| Borrowed Fortune | Loose Tide | Parts of other ships lashed to one oversized drive, with the cargo swung out on a long cable as the counterweight | Faded turquoise, coral, mustard | Cyan | 65 m | Smuggling and free trade |
| Compound Interest | Ledger Houses | An octagonal trading hall with a show front on all eight sides, the vault at its center and the families living around the vault | Burgundy, brass, cream | Rich gold | 130 m | Trade |
| Long Winter | Rimewatch | Staggered bundle of hexagonal prisms | Frost white, slate, coral red | Coral-pink | 115 m | Rescue and border watch |
| Standing Order | Directorate | Huge regular gate on a long slab | Concrete grey, olive, hazard ochre | Sodium yellow-green | 150 m | Control and occupation |
| Lamp Unbroken | The Kindled | Two mended halves in overlapping protective bands, swinging on one tether, with the lit core where they meet | Terracotta, indigo, linen, gold seams | Candle orange with an indigo edge | 90 m | Refuge and carrying people home |
| Second Memory | Palimpsest College | Two broad ribbon hulls spiralling around a spine | Moss green, cream, aged copper | Lilac | 125 m | Knowledge and diplomacy |

The Provident Mandate's *Foregone Conclusion* is a twelve-sided closed pod, built in twelve equal segments to the founders' drawing, one for each of a
Kesh twelve. The front segments open to let the assault out.

**Beauty or function**

Design each thing as the people who built it would have. They had their own reasons, tools, money and taste, and none of them were decorating a game.
Before drawing, answer as the culture: who decided what this looks like, what did they care about, what would embarrass them, and where did
they stop spending effort? The answer shapes the silhouette, the windows, how things are joined, what is hidden or left bare, and what a door handle is like. If
two cultures would build the same chair, one of them is wrong.

| Culture | Where they stand | How it shows |
|---|---|---|
| Ledger Houses (Compound Interest) | Beauty, to be seen | Show is how a House proves it can be trusted with your goods. The front is polished and carved; the service passages are plain |
| Palimpsest College (Second Memory) | Beauty with a meaning | The form tells a story: two strands read together. Old parts are kept and worked into new ones, never hidden |
| The Assent (Unanimous) | Beauty nobody asked for | Flawless, gentle curves that nobody aboard looks at. It is made to calm those who are being taken in |
| Veiled Assembly (Unspoken Answer) | Beauty kept private | Outside gives nothing away. Inside, and only for those let in, is fine work |
| Concord of Harbors (Open Horizon) | Balance, leaning to beauty | A welcome is a duty, so the places where guests and crew meet are lovely, and the rest is honest boatbuilding |
| United human future (Common Resolve) | Balance | Good design makes hard work humane. Everything does its job, and somebody also cared how it feels to live with |
| The Kindled (Lamp Unbroken) | Balance, by hand | Built from what there was. The beauty is in the mending: gold seams, woven covers, nothing matching |
| Rimewatch (Long Winter) | Function outside, warmth inside | The hull is made for cold and rescue. Care goes into hearths, blankets and the lit way in |
| Hearth-Oath Clans (Oathkeeper's Anvil) | Function, then honor | Built to take a hit. The only ornament is earned: painted oaths, marks of battles and of the dead |
| Quiet Order (Still Reckoning) | Function so exact that it is beautiful | Nothing is there without a reason, and nothing is decorated. Proportion and precision are the only ornament |
| Loose Tide (Borrowed Fortune) | Function, and never mind how | Whatever works, from whatever was for sale. Personal touches are each partner's own and don't agree with each other |
| The Provident Mandate (Foregone Conclusion) | Function, by instruction | Made to the founders' drawings, which nobody may improve. Oddities are copied faithfully, because there must have been a reason |
| Directorate (Standing Order) | Function, used as a message | Repeated, oversized and bare. It could be kinder at no cost, and nobody has been authorized to make it so |

## 3. Weapons, tractor beams and shields

Every culture has a starship, a shuttlecraft and a space station. What each of them must have:

| | Starship | Shuttlecraft | Space station |
|---|---|---|---|
| Shield | always | some cultures | always |
| Beam weapons | always | some cultures | some cultures |
| Torpedoes | always | some cultures | some cultures |
| Can be damaged anywhere | always | always | always |
| Can be destroyed | always | always | not needed |

**Who carries what.** What a culture arms, and what it leaves bare, says what it is ready to fight for. The design shows it: armor, emitters, tubes and
clear fields of fire where this table says so, and none where it doesn't.

| Culture | In a fight, they want to | Shuttlecraft | Station, besides its shield |
|---|---|---|---|
| Common Resolve | Hold, talk, and get everyone home | Good Errand: shield, beam | Open Door: beams |
| Open Horizon | Leave together | Day Trip: shield | Common Harbor: nothing; its allies defend it |
| Still Reckoning | Not be there; weapons disturb the measurements | Small Proof: nothing | Long Proof: nothing |
| Unspoken Answer | Strike once, unseen, and be gone | Sealed Note: torpedoes; a shield would give it away | Quiet Address: torpedoes, hidden |
| Oathkeeper's Anvil | Go through the door first and take the fire | First Spark: shield, beams, breaching torpedoes | Common Hearth: beams, torpedoes |
| Borrowed Fortune | Run, and make chasing them expensive | Loose Change: one beam behind a false panel | Finders' Wharf: beams that don't match |
| Compound Interest | Make attacking them a bad investment | Petty Cash: shield, beam | Fair Exchange: beams, torpedoes |
| Long Winter | Stand between the danger and the people | Short Thaw: a shield wide enough to shelter another craft | Near Shelter: beams |
| Standing Order | Stop a ship and take it whole | Second Notice: shield, beam | Central Registry: beams, torpedoes |
| Lamp Unbroken | Cover those who are leaving | Carried Ember: shield | Returning Place: beams |
| Second Memory | Protect the archive | Margin Note: nothing | Open Stacks: beams |
| Foregone Conclusion | Arrive on schedule, in numbers, at any cost | Settled Matter: beams, torpedoes, no shield; the plan allows for losses | Ample Provision: beams, torpedoes |
| Unanimous | Lose nobody they could take in | Every Courtesy: shield | The Threshold: nothing |

The game controls aiming, firing, movement and hits. You supply hardware on the ship, marked points, and separate
effect models. Style and invent all of it for your culture, including what each weapon is called.

**On the hull.** The names are the same on a starship, a shuttlecraft and a station. The numbers below are for starships; a shuttlecraft needs one of each that it
carries, and a station enough to cover every side.
- Main beam weapon: at least two emitters that together cover most directions. `Muzzle_<nn>` at each, with -Y as
  the firing direction. `Weapons_Deploy` brings them out or makes them ready.
- Guided torpedo launchers: at least two tubes, wide enough for your torpedo, with clear space ahead.
  `Launcher_<nn>` empties, -Y out of the tube.
- Tractor beam: at least one obvious emitter, different from the weapons, placed to pull cargo or craft toward a
  bay. `Tractor_<nn>` empties, -Y along the pull line.
- Shield emitters: at least eight nodes spread over the hull, in your signature color.
- Aggressive cultures carry more and show it. Peaceful cultures carry less and house it discreetly. None are unarmed.

**Effect models**, each its own `.glb` in your `effects/` folder, about 20,000 triangles or fewer
- `beam.glb`: 1 m long from its origin along -Y, so the game can stretch it. Bright core, softer transparent outer layer.
- `torpedo.glb`: a believable guided weapon, 2 to 6 m long, that fits your tube. Nose along -Y, `Exhaust` empty at the tail.
- `tractor_beam.glb`: 1 m long along -Y, widening away from the origin, transparent, clearly not a weapon beam.
- `shield.glb`: a thin skin of energy that follows the shape of the hull, 3 to 7 m out from its main surfaces, at
  true scale, origin matching the ship's. A shielded shuttlecraft and every station have their own, `<name>_shield.glb`. It reads as flowing light: soft wisps and currents, brighter along the
  outline, mostly clear so the ship shows through. Use two parts: `ShieldFlow` with a seamless, tileable texture the
  game can scroll, and `ShieldEdge` with a soft edge glow. Vary the character of the flow to suit your culture.
- Transparency is plain alpha on the Principled material, so it survives glTF. Energy effects may use embedded PNG
  textures, usually 2048 px, generated by your script. `common-resolve\build_ship.py`
  shows a working method.

**Render**: `21_combat.png`, the ship with its weapons out, a beam and a torpedo away, and the shield faintly visible.
Check that no beam or torpedo path crosses your own hull and that the shield clears every part of the ship.

## Order of work
Ship first, reshaped and armed until it is excellent. Then craft, character, equipment, bridge and station. Finish
each before starting the next. I compare every set side by side and send back anything that clashes or falls short.

## 4. Crew profile: answer first, then make the design true

Write `crew-profile.md` in your folder, under one page, before you go further with the ship. Answer from your
culture's values and history, not from what is already modelled:
1. The ship's complement: how many people live aboard, and in what roles. Give the normal number, the fewest that
   can fly the ship, and the most it can carry in an emergency.
2. The bridge: how many people run it on a normal watch, how many in a crisis, what each one does, and who decides.
3. Who lives aboard: families, crew only, rotating teams, passengers, prisoners, pilgrims? Why does your culture do it
   that way? How long are voyages, and what does daily life look like?

Then check the design against the answers and change whatever doesn't match. Add the results as a table to the profile:
- **Room**: estimate the pressurized volume from the real hull, taking off about half for machinery, tanks and structure.
  Allow about 80 m3 a person for a short-haul streamlined crew, 150 for long voyages and 200 or more with families.
- **Windows and decks**: living areas have them, in numbers that suit the complement. Families mean visible shared space.
- **Escape**: lifeboats or pods with room for everyone plus 15%, each with a visible hatch marked `Escape_<nn>`.
- **Docking and airlocks**: enough collars, crew airlocks and small craft for that many people.
- **Bridge**: the number of `Seat_` and `Stand_` stations equals the crisis crew. This replaces the station minimum in
  the brief, except that at least one seated and one standing place remain. Layout shows who decides.
- **Station**: crew quarters, transfer routes and docking sized for two full ships' crews.

Worked example: `common-resolve\crew-profile.md`.

## 5. EVA suits and spacewalks

Every species needs a sealed suit so players can leave the ship and explore its outside.
- Build it on your own character: same body, proportions, skeleton and bone names, so animations carry over. It must
  fit your species' head, hair, hands and build, with room to move. A rigged, separate `.glb`.
- Style: your culture's shapes, hull tones and accent, clearly the same family as the ship. Practical first.
- Working parts: helmet with a large clear visor and the face visible inside, neck and wrist seals, jointed shoulders,
  elbows, hips and knees, gloves with the right number of fingers, life-support pack, chest or wrist controls, helmet
  lamps, tether ring, tool loops, magnetic boots, and a small thruster pack.
- Nodes: `RCS_<nn>` empties on the thruster pack (-Y along the exhaust) that can push and turn the wearer every way,
  `Tether`, `Hand_R`, `Hand_L`, `Lamp_L`, `Lamp_R`, and a capsule-like `Collision_Suit`.
- Clips, all in place with no travel, because the player controls movement: `EVA_Float` (loop), `EVA_Walk` (magnetic
  boots, loop), `EVA_Reach` (grab a handhold), and `Visor_Close`, a sun shield sliding over the clear visor.
- About 120,000 triangles, as many materials as the suit really has, UVs, at most four bone influences per vertex.
- Files: `build_eva_suit.py`, `<species>_eva.glb`, and renders `22_eva_front.png`, `23_eva_back.png`,
  `24_eva_spacewalk.png` (outside your ship, at true scale, beside an airlock).
- On the ship: at least two crew airlocks a suited person fits through (1.2 m wide, 2.2 m high), marked `Airlock_<nn>`
  with -Y pointing out, each with a door clip, and handrails leading from them to places worth exploring: weapons,
  drive, sensors, bay. Mark useful holds with `Grab_<nn>`. Leave at least one route a player can walk with magnetic boots.

## 6. Sharing this computer (required)

Ten of you share one 8-core laptop, and its owner is using it too.
- Start Blender only through the queue, from any folder:
  `python tools\run_blender.py <script.py> [arguments]`
  It waits its turn, limits threads, and prints how long it waited and ran. Arguments reach your script after `--`.
  Run it in the background or with a 10-minute timeout, because it may wait. Never call `blender.exe` directly.
- One Blender run at a time each. While you wait, write the next script or study finished renders.
- Render with `BLENDER_EEVEE_NEXT`, never Cycles. Drafts: 800x450, 16 samples, only the views you changed. Full size,
  all views and 48 samples only for the final pass.
- Give your script options to build one asset or render named views, so a small change doesn't rebuild everything.
- Vectorize heavy loops with numpy. A run over two minutes needs fixing before you run it again.
- Stop only processes you started yourself.

## 7. Home systems

Every species has a home star system that players can explore. `star-map.json` (this folder) gives your star type, the
character of your home world, your position and your neighbors. Keep those; everything else is yours to invent: names,
planets, moons, rings, colors, history. Homes don't need to be planets.

1. Write `<folder>/home-system/<system>.json`. Start from `common-resolve/home-system/meridian.json`.
2. Check it in seconds, without Blender: `python ..\..\tools\star_system.py <system>.json`. It tests orbits, long-term
   stability, temperature, gravity, air and the star's lifetime. Fix every PROBLEM.
3. Build it: `python ..\..\tools\build_system.py <system>.json`. It paints on the graphics card, then goes through the queue by
   itself. It writes `system_data.json`, `bodies/*.glb`, `bodies/*_ground.jpg` and renders 25 to 27. Cities keep their places.
4. Look at the renders. The home world must match your culture and look unlike every other home.
5. Every body must hold up from low orbit: `python ..\..\tools\run_blender.py ..\..\tools\orbit_view.py . renders\orbit <Name> ...`.
   Close-up detail comes from `shared/ground`; its README has the recipe for the game's shader.

Spec fields. Star: `mass_sun`, optional `luminosity_sun`, `radius_sun`. Optional `companion` star with `separation_au`.
Bodies: `kind` (living, ocean, rock, desert, ice, lava, gas, icegiant), `mass_earth`, `au` (or `orbit_km` for moons), and
optional `ecc`, `inclination_deg`, `day_hours`, `tilt_deg`, `greenhouse_k`, `tidal_heat_k`, `tidally_locked`, `albedo`,
`radius_earth`, `rings` {inner, outer, opacity, color}, `moons`. Optional `look`: `water` (share of surface), `clouds`,
`cloud_color`, `air`, `palette` (six colors, deep water to peaks), `desert_color`, `continent_scale`, `craters`,
`temperature_swing`, and for giants `bands`, `band_count`, `storms`. Settlement: `where` (coast, rivers, highlands,
anywhere, water), `cities`, `towns`, `sprawl`, `brightness`, `comfort_c`, `comfort_range`, `roads`, `light_color`.
Colors are linear RGB. If the tool can't make what your world needs, tell the coordinator; don't edit the shared tool.
Aim for 4 to 9 planets and at least one place, besides home, that a player would want to visit.

## 8. Capital cities

One detailed capital per home world, seen from orbit (section 20 covers the part players walk through): the overall shape, coastline, districts, main roads, parks,
spaceport and night lights. Through a telescope: individual large buildings, landmarks and landed ships as simple 3D
shapes. No people, doors or street-level detail. Tool and fields: `tools/capital_city.py`, explained at the top of that file.

## 9. Airlock interiors

Each crew airlock is a real room, not an empty box: suit racks holding your suits, a bench or its equivalent, handholds,
pressure controls, status lights that read as safe or unsafe, a floor that boots can grip, and an inner door with its own
clip (`Airlock_nn_Inner_Open`) leading to at least a short, finished stretch of corridor. Two suited people fit. Your
culture decides the rest. Render it as `28_airlock_inside.png`.

## 10. Movement

Every kind of asset has a fixed list of clips that all cultures share: `MUST` in `tools/clips.py`. Use those names exactly, and let
your culture show in how they move. Anything beyond the list is an extra. **Children are a kind of their own,** `child`:
everything that adults have except fighting, weapons and being hit. Their files end in `_child.glb`.

Characters need in-place clips: `Idle, Walk, Run, Turn_L, Turn_R, Sit, Seated, Stand_Up, Console, Talk, Greeting, Aim, Hit, Fall`, and for
acting, fighting and moving without weight `Crouch, Pick_Up, Press, Climb, Lying, Guard, Strike_Light, Strike_Heavy, Block, Dodge, Stagger,
Shoot, Crouch_Aim, Crouch_Shoot, Float, Push_Off, Catch_Grip, Land, Talk_Firm, Listen, Draw, Put_Away, Melee_Guard, Melee_Light, Melee_Heavy,
Melee_Guard_2H, Melee_Light_2H, Melee_Heavy_2H, Melee_Draw, Melee_Put_Away, Carry, Carry_Walk, Scan, Treat`. `tools/movement.py` makes the first ones for a skeleton with the shared bone names,
and `tools/retarget.py` then makes all of them from a library of natural movement (both are explained at the top of their files). Feet must not slide or sink.

- People move composed, alert and economical: trained, and often under pressure. No bounce, no waving, no fidgeting. `Greeting` is a hand on the chest and a bow of the head.
- **Everybody stands in their own way.** `Idle` is one shared base: the arms hang by their weight, the hands rest, the feet are under the hips, the weight moves from one leg to the other. Over it lies the person's `manner`,
  an entry of `MANNERS` in `tools/retarget.py`: Brandt's hands look for something to do, Anton waits at a door, Lindqvist hardly stirs. For a new person, pick one or add a line, and name it under `movement` in the description.
- **Clips that only some people need** are in `EXTRAS` of the same file: `Kneel`, `Seated_Floor`, `Seated_Floor_Listen` (an ear at the wall on the left), `Seated_Knit`, and three for a table. `also` under `movement` names them.
- **Seats**: put the person on the `Seat_` marker, for `Sit`, `Seated` and `Stand_Up` alike. `<person>.movement.json` says how far in front of it `Sit` begins (`stand_in_front_m`).
- **Beds**: put the person on the `Bed_` marker, which is on top of the mattress, for `Lying`.
- **Without weight**: `Push_Off` ends in the pose of `Float`. `Catch_Grip` begins in it and ends holding on, and `Land` begins in it and ends standing. The engine moves the person.
- **Fights**: strikes, `Block` and `Dodge` begin and end in `Guard`, `Shoot` in `Aim`, `Crouch_Shoot` in `Crouch_Aim`. The `.movement.json` has the moment of each hit and shot.
- **Talking**: `Talk` is for explaining, `Talk_Firm` for bad news and orders, `Listen` for whoever isn't speaking. All three begin in the first pose of `Idle`, or close to it.
- **Grips**: one frame for every hand and everything held. On `Hand_R`, `Hand_L`, `Grip_Main` and `Grip_Off`, +Y runs along the handle toward the thumb and +Z points out past the
  knuckles (in Blender: +Z to the thumb, -Y past the knuckles). An item's front is +Z and its top +Y, so there are two ways to hold a weapon, scanner or tool:
  - a handle that stands up (pistol, scanner, slate): thumb up, knuckles to the front;
  - a handle that runs front to back (sword, staff, maul, torch): thumb to the front, toward the working end, knuckles down, or on the side that strikes if it has one.

  The left hand does the same at `Grip_Off`. A hand that carries something from below, such as a fore-end without a handle, lies palm up: thumb to the front, knuckles toward the other hand. Items that fold are right once they
  are unfolded. `tools/grips.py` measures all this.
- **Things in the hand**: put an item under `Hand_R` so that its `Grip_Main` lies exactly on it, axes included. `Hand_L` is then where `Grip_Off` is, on the weapons of the person's
  own species. Every clip is shaped for those weapons: how long the stock is, how far apart the hands are,
  one hand or two. With another people's weapon, let hand IK bring the left hand to `Grip_Off`.
- **Weapons**: `Draw` ends in `Aim`, `Melee_Draw` in the guard that fits the species' weapon, and `Put_Away` and `Melee_Put_Away` lead back. The `.movement.json` says when the hand
  takes the weapon or lets it go: show it on the back or hip until then. Weapons with `hands` 2 in the catalog use the `_2H` clips. `tip_xyz_m` is where the weapon strikes.
- **Crates**: for `Carry` and `Carry_Walk`, hang a crate of `crate_size_m` on the `chest` bone with its middle at `crate_center_xyz_m`.
- **Panels**: `Press` touches a panel 0.6 m ahead, at the height in `press_xyz_m`. Stand the person on the `Interact_` marker. Panels belong between 1.15 and 1.45 m.
- **Care**: for `Treat`, lay the patient with the wound at `hands_work_at_xyz_m`.
- Fade from one clip to the next over about 0.2 s. The poses at the joins lie within 5 cm of each other.
- **Ladders**: rungs 0.30 m apart, the first 0.30 m above the floor. Put the person on the `_Climb_Foot` marker, 0.36 m before the rungs, and move them up at `climb_mps`, or play `Climb` backward to go down.

The same clip looks different on every species. The full table is `CULTURE` in `tools/retarget.py`, and these are its main numbers, measured against a human:

| Species | Pace | Stride | Arm swing | Sway | Up and down | Liveliness | Gestures | Stoop | How it reads |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Human | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0° | composed and alert, the measure for the others |
| Marowen | 0.94 | 1.08 | 1.10 | 1.20 | 0.95 | 1.10 | 1.15 | 0° | long easy steps, open hands, the head up |
| Oshene | 0.80 | 0.92 | 0.30 | 0.45 | 0.35 | 0.30 | 0.50 | -2° | slow and exact, hardly an unneeded movement |
| Selvane | 1.04 | 0.95 | 0.40 | 0.60 | 0.45 | 0.50 | 0.45 | 1° | quick quiet steps, arms kept close |
| Brannoc | 0.90 | 1.05 | 0.85 | 1.60 | 1.10 | 0.80 | 1.20 | 4° | wide stance, weight from side to side, broad gestures |
| Pellin | 1.12 | 0.95 | 1.20 | 1.15 | 1.15 | 1.35 | 1.25 | 2° | quick and lively, never bouncing |
| Ombrey | 0.86 | 1.02 | 0.55 | 0.80 | 0.65 | 0.60 | 0.85 | -4° | upright and unhurried, chin raised |
| Hallin | 0.92 | 0.96 | 0.90 | 1.45 | 0.90 | 0.90 | 1.05 | 6° | heavy and steady, shoulders forward |
| Stelk | 1.06 | 1.00 | 0.60 | 0.35 | 0.60 | 0.25 | 0.45 | -3° | brisk and level, straight back, still when standing |
| Amarit | 0.95 | 0.97 | 0.95 | 1.10 | 0.90 | 1.05 | 1.10 | 1° | soft and attentive, open fingers |
| Lorune | 0.88 | 1.00 | 0.60 | 0.85 | 0.70 | 0.70 | 0.90 | 3° | measured, the head a little bowed |
| Kesh | 1.00 | 1.06 | 0.75 | 0.50 | 0.80 | 0.35 | 0.60 | 3° | purposeful and contained, hands half closed |
| Joined | 0.90 | 0.95 | 0.35 | 0.30 | 0.35 | 0.20 | 0.35 | -1° | even and very still, all in the same way |

### Clothes

`tools/make_person.py` cuts, hangs and sews everyone's clothes from the description file, for all ages and builds. Real cloth looks worn, not sprayed on: a shoulder seam on the
shoulder bone, room at the elbow, folds where a body bends, and no shine on wool. Never model clothes as an inflated body.

- **One pattern for everybody.** Front, back, sleeves and legs are the same grids of squares for a child, an elder and an officer; only the size follows the body. So all who wear
  the same cut and fabric share the same pictures, byte for byte. The pictures are gray, and `uniform.cloth`, `trousers` and `leather` color them in the material's base color factor.
- **What a culture can choose** in `uniform.cut`: `hem`, `collar`, `ease`, `sleeve`, `leg`, `fabric` (`wool`, `twill`, `canvas`, `knit`, `linen`), `trouser_fabric`, and `kind` for
  clothes without the uniform's button band, yoke and pocket. `tools/tailor.py` explains each. Things worn over them are in `tools/garments.py`.
- **Shoulders.** Cloth adds at most 2 cm a side to the shoulders, and a person stays at about two head heights wide there. MakeHuman's strong men are wider: narrow them with
  `shape` in the description, as the officers of `common-resolve/crew/` do.
- **Soft folds** from the armpits, above the belt and round the elbows belong to the model itself, so cloth never looks sprayed on, even on somebody who only stands there.
- **Folds of a pose.** The cloth is hung over the body standing, seated, reaching and with raised arms. Standing is the shape of the model. The other poses are ordinary blend shapes
  (`Fold_Elbow_L`, `Fold_Sit_L`, `Fold_Knee_L`, `Fold_Reach_L`, `Fold_Raise_L`, and `_R`), and every body clip animates their weights, so any engine that plays glTF shows them.
  `Fold_Half_L`, `Fold_Step_L`, `Fold_Deep_L` and `Fold_Crouch_L` (and `_R`) keep the skirt of a tunic over the thighs in a stride, a crouch and a climb; they are fitted to leg poses of the clips
  (`tools/garment_steps.json`).
  When a game bends a joint itself, it can set the weights from the joint's angle: the numbers are in the mesh's `extras.folds`.
- **Hair** is `style` in the description: cropped without it, or `short`, `parted`, `bob`, `bun`, `swept`, `curls` and `bald` (a wreath round a bare crown), with `wisps`, `stray` and `fall` for loose hairs
  (`tools/hair.py` explains them all). `beard` grows a beard of any length or a mustache, hair by hair.
  - **Every hairline fades.** No edge of a cap anywhere: single hairs, painted on the skin and standing on it, get fewer until there are none.
  - **Many narrow strips, not a few broad ones:** 5 to 8 mm wide. Hair may take up to 60,000 triangles of a person; the body under the clothes gives them.
  - **Brows are level or rise a little toward the nose.** Brows that fall toward the nose look angry, so keep them for somebody who is.
  - **Judge a face at 1 m**, straight on and from the side, before the rest is built: `python tools/run_blender.py tools/person.py <person.json> <out> head`, after `tools/skin.py`.
- **A built hand** is `built_hand` in the description: `side`, and the colors `shell`, `grip` and `metal` (`tools/built_hand.py`). It is shaped from the person's own hand, so it grips and moves
  like a grown one in every clip. Whether a people shows such a thing openly is in `body` of its catalog entry.
- **What hangs loose can move by physics in the game:** long hair, a tail or bun's loose ends, open coats, skirts, scarves, capes, sleeves that hang, earrings, tools on a belt, straps of a suit. Fitted clothes and cropped
  hair don't need it. Two things prepare it, both plain glTF:
  - **Hair and things that dangle** hang on chains of bones `Sway_<what>_<nn>`, from the root outward. Each bone's `extras` hold `stiffness`, `gravityPower`, `gravityDir`, `dragForce` and `hitRadius`, with the names and
    meanings of `VRMC_springBone` 1.0, for which engines have ready parts. `extras.sway_body` on the hips lists the capsules that such a chain rests on: `bone`, `from`, `to` and `radius`.
  - **Loose cloth**, such as a wide sweater or an open cardigan, is `loose` in the person's `cut`: how far its hem may move away from the clip, in meters. The mesh gets a second set of texture coordinates, `TEXCOORD_1`, whose
    first number says how loose a point is, from 0 (follows the body) to 1, and `extras.cloth` with `max_m` (how far 1 is) and `inward_m` (how far a point may sink toward the body). It needs no capsules.
  - **Without physics everything still looks right:** the folds and clips that are in the file play as they are. Physics is an addition for people nearby, and crowds do without.
  - **In a clip the cloth stays close to its fold shapes.** Looseness is small where a fold shape works (a few centimeters), and large only at hems and ends.
  - **Without weight** hair and cloth drift, slowly and in every direction. It is the first thing by which one sees that the gravity has failed.
- **Order.** `tools/retarget.py` rewrites the clips and drops those weights, so always run `tools/folds.py <person.glb>` after it, then `tools/clear.py <person.glb>`, which lifts the cloth off the legs wherever a clip would push them through, and then `tools/sway.py <person.glb>` (with `loose=` as in the `cut`) for whoever has something loose.

## 11. Damage, derelicts, beacons and satellites

Shared by everyone, in `shared/`: asteroids, nebulae, explosions, generic debris. Don't make your own.
Per culture, made by you:
- **Breakaway sections.** Starships, shuttlecraft and stations come apart where they are hit, so one set of sections shows every state from
  one lost plate to a wreck. Three files:
  - `<name>.glb`, the whole thing, light to draw. The engine shows it until the first section breaks.
  - `damage/<name>_sections.glb`, the same outside cut into nodes `Section_<nn>_<what>`: 15 to 40 on a starship, 5 to 10 on a shuttlecraft, 20 to
    60 on a station. Whole, it looks exactly like the first file, and swapping them can't be seen.
  - `damage/<name>_sections.json`, positions in the whole ship's axes as in its `.glb`:
    - `version`
    - `joins`, each listed once: `between` (two section names), `at`, `direction` (from the first to the second), `area_m2` (contact)
    - `sections`, by name: `mass_kg`, `strength` (relative to the others), `core` (true for the one that everything hangs on), `rooms` (walkable rooms
      inside it), `stops` (nodes, clips and markers that no longer work without it)
    - `states`: ready-made looks for a game that doesn't want to work them out, each a list of sections that are `hurt`, `gone` or `loose` (with a position and turn). Every
      asset has `damaged` and `heavily_damaged`; starships and shuttlecraft also have `destroyed`, a believable wreck with all sections hurt and apart
- Cut where the thing was built: at frames, bulkheads, hinges and collars, never in an even grid. What can be lost first lies outside.
- The bridge is always in the core, and the other walkable rooms too where the layout allows, so that nobody drifts away in a room.
- Each section is closed, with its origin at its center of mass. Its inside is a node of its own, `Section_<nn>_Inside`: decks, frames, pipes and torn
  edges, which the engine shows only when a neighbor is gone. Never a hollow shell.
- Collision is convex. A ring or a hollow shape takes several pieces: `Collision_Section_<nn>_<a, b, c>`.
- A second state, `Section_<nn>_Hurt`, hidden at first, is a mesh of its own with the same origin: scorched, dented, torn, with holes one can see through. Lights
  are separate parts, so that they can go dark. Smaller marks can go anywhere: the engine places the shared scorch, dent and hole decals.
- Engines, thrusters and markers hang under their section, with the same names as in the whole ship. A clip moves parts of one section only.
- Both files share axes, scale, materials and textures, and the surfaces match at the swap. Hurt uses the same textures too.
- How it looks when it breaks decides the number of sections, and how detailed their insides are. The build script can join neighboring sections, so that the
  count can come down if a test in a game shows that it must.
- **Rooms that players walk in** don't break apart. They get planned damage in set places: sparks, a cracked window, a fallen beam, a sealed breach.
- **Station**: it is big enough to be hurt in one place and busy in another. However it is hurt, one berth still takes ships, because that is when
  help comes, so that berth belongs to the core.
- Damage follows the build and the culture: armor spalls and glows, a bundle of homes loses one home, a mended ship tears along its mends.
- **Derelict**: `space/derelict.glb`, an older or smaller ship of yours, long abandoned, with one way in (`Entry_01`).
- **Beacon**: `space/beacon.glb`, 6 to 20 m, with an `Idle` clip and `Interact_01`.
- **Satellites**: `space/satellite_a.glb` and `satellite_b.glb`, 3 to 25 m, with different jobs.
Renders: `31_damaged, 31_damaged_heavily, 32_wreck, 33_derelict, 34_beacon, 35_satellites .png`.

## 12. What Kyle has already turned down, and picture standards

- No solar panels, and nothing that reads as solar panels: dark gridded rectangles on a hull look like them. Make heat
  radiators ribbed, finned or glowing.
- No big sheets of exposed glass. Large windows sit behind thick frames, armored ribs or shutters that can close.
- No thrusters, exhausts or guns in front of windows. No blocky, box-on-box shapes.
- Pictures for the showcase: ships and places 1600x900; characters, suits and movement 900x1200, whole body, head to boots,
  filling about 85% of the height, on a plain mid-gray studio floor. The subject is never cropped, and nothing important is
  lost in black.
- Delete your own test renders from `renders/` when your set is finished.

## 13. Check these before you report

Reviewers find these most often:
- Airlock status lights merged into the room. Make them separate parts for each airlock, `Airlock_nn_Light_Safe` and
  `Airlock_nn_Light_Unsafe`, with only one lit.
- Doorways with hull skin or collision still across them. Move a person-sized box through every entrance, derelict included.
- `Visor_Close` moves only the visor; no other suit clip touches it.
- Things that open or extend and stick out through the shield. Keep every moving part about 2 m inside it all the way.
- Dark flat plates or fins in a grid: they read as solar panels, which Kyle has turned down. The same goes for large sheets
  of bare glass, also on wrecks and stations.
- Less than 1.5 m of free space on any side of the small craft in a bay, or a door opening whose collision is smaller than it looks.
- Rooms, wells and hull skin that cut through each other. Look along every wall and ceiling from inside.
- Racked suits and other props that are crude beside the real item.
- Broken ends and breaches that are flat walls: show decks, frames, pipes and cables.
- Scorching that looks like camouflage: soot fades outward from a hole.
- Hands that don't close around the grip, and boots that cut through ankles.
- Pictures lost in black, or showing leftover parts of hidden objects.
Run `python tools/check_set.py <folder>` last. It must list no FIX or MISSING lines that you can't explain.

**Movement:** run `tools/movement.py` last, after any character export. Fix every CHECK flag it prints, or explain it in your
report. Then look closely at the hands in Aim, Console, Sit and Talk, and at the weapon in `Aim`: it must sit upright in the hand.

**Three distances, for everything that flies** (starships, shuttlecraft, stations, civilian ships, derelicts). A player sees them only with their own eyes, and so from all three. Render each, at 1920 x 1080 with a view of 85 degrees, and look at it at full size:

| | From where | It is right when |
|---|---|---|
| Far | 2 km and 20 km, through a bridge window, full model and lighter versions | One knows whose ship it is by its outline alone, and which way it points. Nothing shimmers, and windows and engines still read as light |
| Near | 30 to 150 m: from the helm while docking, from a shuttlecraft going round it, from a station's window | The size is plain from hatches and windows. Plates, seams and paint hold up, and rooms with depth are behind the windows. There are no bare areas, and no detail that is only noise |
| At the hull | 0.5 to 2 m: on a spacewalk, with a helmet lamp, in sunlight and in shade, at the airlock, a docking port, a window, a weapon, an engine and the middle of a large plain plate | Paint has a coat and wear, metal has a grain, and edges catch the light. Bolts, handrails, labels and hinges are real shapes, made for a gloved hand. No blurred texture, no corners in curves, nothing that stops in the air. One could find the way back along the handrails |

A hull is too large for one texture that is sharp at arm's length. Lay the tiling sets of `tools/materials.py` over it as a second, fine layer, and give the places that people touch shapes of their own.

## 14. Civilians

Most people in this universe don't serve on a ship. Each species has three civilians in `civilians/`, all adults. Children and the full range of ages are in section 24.
- `<species>_resident.glb`: someone who lives aboard the ship, or at the station if the crew profile allows no families
- `<species>_townsperson.glb`: someone who lives and works in the capital
- `<species>_elder.glb`

Reuse the crew character's body and skeleton, with a new head (section 18). Change build, face, hair and skin tone within the species, and dress each for
the life they lead: work, home and weather, in the culture's materials. No uniform, rank or crew emblem. They should look like
neighbors of the crew, not crew with other colors. As real as the crew, with little ornament; the same triangle limit as crew.
Run `tools/movement.py` on each. Civilians need no Aim, but leave it in. Give the elder a calmer `energy`.
Pictures: `60_civilians.png` (1600x900, all three beside a crew member, whole bodies, gray studio) and `61_civilians_home.png`
(the resident in a place they would really be, from your own models). Add a short "Civilians" part to `crew-profile.md`: who
they are, what they do all day, and how many live aboard. It must agree with the rest of the profile.

## 15. Engine room and medical bay

Every flagship has both. Each is a separate scene like the bridge: `<ship>_engine_room.glb` and `<ship>_medical_bay.glb`, about
1,000,000 triangles, true to scale, walkable, with collision, `Entry_nn`, `Interact_nn`, and a door clip. Before building, find where the
room fits in the hull, near what it serves, and write its place and size in `crew-profile.md`. It must fit inside that space.

**Engine room.** The heart of the ship, and the room players remember. One great machine dominates it and is clearly the inside of
the drive seen from outside: same light color, same shape language, lined up with the FTL cells or drive. People work around it at
two or more levels where the hull allows, with railings, a control station, a spare parts and tool area, and a way to shut the
drive off by hand. Heat, power and coolant visibly go somewhere. Clips: `Core_Idle` (loops), `Core_Charge`, `Core_Shutdown`, and
`Core_Breach_Warning`, which changes lights and moving parts without gore or explosion.

**Medical bay.** Calm, clean and kind, in the culture's own idea of care. Beds for about 1 in 50 aboard, at least two, sized for
the species, plus one for visitors of other shapes. One treatment bed with a scanner (`Scanner_Sweep` clip), a small surgery or
isolation space with a door, a medic's station, supplies, and somewhere for a friend to sit. No blood or wounds.

Add a medic and an engineer to the crew profile's bridge and watch lists if they are missing.
Pictures, 1600x900: `62_engine_room.png` (wide, with crew for scale), `63_engine_core.png` (the machine, charging),
`64_medical_bay.png` (wide), `65_medical_bed.png` (the treatment bed in use).

## 16. The view from the bridge

A player spends most of the game here, so the view must work for fighting, mining, talks, science and exploring, and be
worth stopping for. Windows are thick, framed and shuttered, never one huge bare pane.

- Whoever flies: `screen` at least 30% and `ahead` at least 60%.
- One place to stand and simply look: `screen` at least 50%.
- Every other seat: `best` at least 10%. A post that works entirely from instruments may have less if the crew profile
  says why.
- The bridge file has an empty named `Ship_Origin`, placed and turned so that parenting the ship to it lines the ship up
  with the bridge. The ship's own hull then counts, and the windows must match the ones on the outside of the hull.

Measure in seconds with `run_blender.py bridge_view.py <set folder> measure`; the script's header explains the numbers.
Then run it without `measure` for five pictures (66), and look at them: a number can pass while the view is dull, cut up
by frames or lost behind a console.

## 17. Telling species apart

Color and hair are not enough: each species must be recognizable as a gray clay head, from the front and from the side.
Every species has one **main sign**, readable across a room, and two or three quieter ones. Both stay within this row: if you
want something that belongs to another species, choose something else. Signs are anatomy or custom, never decoration for its
own sake; a face stays believable and free to move when it talks. Individuals differ in how strong each sign is.

| Species | Main sign | Quieter signs | Marking or adornment |
|---|---|---|---|
| Human | none: the plain reference face | widest range of builds, skin and hair | none |
| Marowen | a rounded ridge, about three fingers wide, from between the brows back over the crown, its foot spreading into the forehead | a broad low head, wide-set level eyes, small ears flat to the head, a little web between the fingers | skin sea green above and pearl grey below; full hair on both sides of the ridge |
| Oshene | broad low skull in two soft swells with a shallow saddle between them, carried on a very long neck | large wide-set eyes, a long middle of the face, small mouth, no hair, a slit for an ear | small gold pins along the hem of a tall collar, one per ten years |
| Selvane | long ears swept back and down, close to the head | narrow chin, brows that run on to the temple, level eyes | a darker patch of skin around one eye, a different shape on everyone |
| Brannoc | the whole skull wide, low and short; one frame of bone under the skin around the eyes and down the nose, without an edge | a straight level-sided nose, firm narrow lips, neck as wide as the head, ash-pale hair | none worn; skin speckled dark with iron |
| Pellin | two bands of fine moss-green freckles on each side of the face, over the brow to the temple and under the eye to the ear | small fine-boned head that runs back long, narrow straight nose, short upper lip, large pupils with a bright gold ring, narrow ears close to the head | none; the bands differ a little on everyone |
| Ombrey | a flat-sided head whose forehead and nose are one level plane | open level eyes with a crescent pupil, short nose that hardly rises, tiny high ears, level bands on the sides of head and neck | a fine healed notch in one brow, filled with pale stone dust, for a debt repaid |
| Hallin | dense flat fur that frames a flat face, covered only in velvet, like a hood, from forehead and cheeks to under the jaw | narrow nose with two upright slits that close, pale eyes with a clear inner lid, thin lips, ears hidden | none; the shape of the fur tells people apart |
| Stelk | bone that comes up through thinning skin along cheekbone and jaw, pale and smooth, without a border | a long hard shaved skull: cheekbones like a shelf under narrow temples, square jaw, level brow over narrow deep eyes, thin straight mouth | none; the bared bone is kept clean |
| Amarit | three soft folds fanning up from between the brows | long earlobes that run into the jaw, pointed chin | a natural dark band across the eyes, its color again in soft stripes on the forearms |
| Lorune | a ribbed fan of thin skin on each side, from behind the ear down to the nape, lying back along the neck | long narrow face, large pale eyes, short straight nose | one fine pale line along a rib of the fan for each promise to remember |
| Kesh | two large plates of horn on each side, rising out of the skin and lying back along the skull, the last one where an ear would be | forehead and low narrow nose in one level plane, level bar-shaped pupils, a hearing dish for an ear, fine scales, no hair | a batch mark on the neck |
| The Joined | whatever they were born as | same calm expression on all, eyes that move together | a pale lit seam from temple to jaw |
| Likewise | human, a little too even | fine seams, no pores or moles | soft light under the skin at the wrists |

## 18. Heads, talking and skin tones

**Realistic people.** `tools/make_person.py` makes a person from a description in one file: a natural body, skin with pores, layered hair,
a uniform that is cut, sewn and draped as cloth, and hands with three bones in every finger. The captain in `common-resolve/crew/` is
the example and sets the bar for everyone. Look at every person with `tools/look_person.py`, close up and in motion. Expect about
120,000 to 200,000 triangles. The other people below still have to be remade this way.

Every other person has a head from `tools/face_species.py`, with a mouth that moves for voice acting. The species' face is settled there;
don't sculpt your own. The tools:

- `new_head.py <in.glb> <out.glb> <species> [tone=...] [drop=Hair,Eyes] ...` takes the old head off a finished character and
  fits the new one: same height, same skeleton, skin on the hands recolored. Read its first lines for all options. Give it
  your **material names**: `skin=` for skin, `drop=` for old hair, eyes, brows and anything else the new head replaces.
- Then `movement.py`, always last. Face clips, morph targets and older clips survive it.
- `look_character.py <out.png> <a.glb> [b.glb ...]` makes a sheet with the head from four sides, neck, and whole body in five poses.
- From a script: `head_model.build(species, dressed(species, tone))` and `attach(...)`.

What the game gets: one head mesh with 27 morph targets, `viseme_sil PP FF TH DD kk CH SS nn RR aa E I O U` (the standard set lip-sync
tools use), `blink smile frown brows_up brows_down brows_worried eyes_wide squint look_left look_right look_up look_down`, and
the clips `Mouth_Talk` and `Blink`. All face colors sit in one small picture, so a game changes a person's skin and hair by
swapping it; `<name>.tones.json` lists the pictures and the matching hand color. Export with `export_apply=False` or the
morph targets are lost.

**Skin tones.** Only humans and Likewise have human skin colors. Crowds and crews must show the whole range. Use at least two tones between your crew member and your three civilians.

| Species | Skin |
|---|---|
| Human, Likewise | the full natural range, fair to deep |
| Marowen | sea green to slate above, growing lighter to pearl grey at chin and throat |
| Pellin | lichen green, grey-green, straw, lichen gold; greener when young |
| Hallin | slate, blue-grey, russet, pale grey; fur color varies too |
| Amarit | moss gold, green bronze, petrol green, pearl; the eye band is always darker than the skin |
| Brannoc | ochre yellow, sulfur sand, rust red, iron grey |
| Selvane | violet, dusk, teal, ash; the patch around one eye differs on everyone |
| Lorune | cool pearl grey on everyone, violet where the skin is thin: lids, lips, ears, throat, fan |
| Ombrey | cool aubergine on everyone, only lighter or darker, with darker bands at the sides |
| Oshene, Stelk | one color for all, only a little lighter or darker |
| Kesh | exactly the same on every one: they are made to a pattern |
| The Joined | the skin they were born with, any species |

Tones never mean rank, job or character. No species uses them that way, and no text may suggest it.

**Differences between people.** With `head=` you can change one person's width, height, jaw, nose, mouth, eyes, brows and hair: keep
sizes within about 8% and never touch the species' main sign (section 17). An elder has thinner, lighter hair and lower
brows. Hair kinds: a plain cap (`thick`, `front`, `temple`, `side`, `nape`), `lumps`, `bun`, `long`.

**Check, and look closely.** Nothing may cut through anything else: hair, ears, horns, collar, hood, hat, scarf, helmet, visor.
Run `look_character.py` on every person and suit. Neck and collar must meet without a gap from any side. In a suit the whole
head, ears, horns and hair included, stays at least 5 mm inside the visor and helmet with the mouth wide open; enlarge the
helmet, never squash the head. These older characters have about 40,000 triangles.

## 19. People kits

Each species has a kit of faces, hair, extras, outfits and gear on one skeleton, from which a game assembles crews, away teams and crowds.
`tools/people-kit-brief.md` says what to make and check; `people-kits.md` tells the engineers how to use it.

## 20. City quarters

One part of each capital can be explored on foot, about 200 by 200 m, beside a landmark. The same place serves whatever the story needs:
exploring, dialogue, diplomacy, and fights of up to 5 against 5. No vehicles to drive and no large battles.

- **The place**: a main square or waterfront with open ground to beam down to, 3 or 4 streets, alleys and stairs, and 15 to 25 buildings.
  Three or four can be entered: a gathering place, an official building with a room fit for negotiations, and a home or workshop. Include
  one thing found nowhere else in the game.
- **Fights**: at least two routes between any two places, cover that belongs there (planters, stalls, low walls), and no spot that
  sees the whole quarter. Without a fight, none of it should look like an arena.
- **Edges**: water, walls, cliffs or transit lines show where the quarter ends, never an invisible wall.
- **Detail**: the quarter is as real at arm's length as a ship's rooms. The next 300 m are simpler buildings that nobody reaches. Beyond
  them stands the skyline, simplified from the capital seen from orbit, so that both show the same city.
- **Built as a kit**: about 40 to 60 pieces (walls, doors, roofs, paving, stalls, lamps, plants) and a layout file that places them.
- **People**: civilians from the species' people kit fill it, varied in build, face, hair, clothes and work, so that it feels lived in.
  Ages and genders follow section 25.
  The layout marks where they stand, sit, work and walk. People share textures and have lighter versions for a distance, so that a crowd can run.

## 21. The wild

Each home world also has a quiet place outside the city to walk through, about 300 by 300 m. It shows what the city can't: the land, the
plants, the animals, the weather and the sky. It serves the same uses as the city quarter (section 20), with the same limits on fights.

- **The world decides**: gravity, temperature, length of day, light and air come from `home-system/system_data.json`, and everything
  follows from them. Low gravity grows tall, thin plants; high gravity grows low, thick ones. On a world that always shows its star one
  face, the light never moves. The land matches what orbit shows at that spot.
- **One reason to go**: a view, a landform or a living thing that a player remembers and that exists on no other world.
- **Land**: real height differences, rock, soil and water, with at least two routes through and one high place to look out from. Ridges,
  water, cliffs or thick growth mark the edges, and distant land continues to the horizon.
- **Plants**: 8 to 12 kinds that belong together, from ground cover to the largest, each in several shapes and ages, moving in the wind.
- **Animals**: 2 or 3 kinds, such as one that grazes, one that flies or swims, and one small one near the ground. Each has clips to stand,
  move, feed, look up and flee.
- **Weather**: the usual state and one other, such as rain, snow, fog or blowing dust, given as particles, wet or snowy materials and
  light settings that a game can switch.
- **Traces of the people**: a path, a marker, a shelter or a small ruin that says how this culture treats its land. Few or no people.
- **Built as a kit**: ground pieces, rocks and plants, and a layout file that places them, like the city quarter.

### Plants and trees, wherever they grow

These rules hold for gardens on ships and stations, city quarters and nature areas alike. A player stands beneath them.

- **Grown, not assembled.** A trunk has a root flare, tapers, leans, and divides into limbs, branches and twigs. A ball on a post is never a tree, at no distance.
- **Leaves are leaves:** real shapes with veins, a stem and a thickness that lets light through, in several ages, some damaged. They sit on twigs, so that sky shows between them.
- **Bark, moss, soil and roots** have the same fine relief as any other surface at arm's length.
- **No two alike at a glance:** each kind comes in at least four shapes and three ages.
- **The place shapes them.** Aboard a ship they grow toward the lamps and along the pull of weight, in a bed deep enough for their roots, and somebody prunes them. With little weight they grow tall and thin.
- **They belong to a people:** each grows what it brought from home, and for its own reason: food, air, medicine, mourning, a reminder of home.
- **They move:** leaves and thin branches carry their stiffness in the vertex colors, so that an engine can sway them with the wind or a fan.
- **Lighter versions** keep the outline of the crown and the gaps in it. The farthest is a flat picture from several sides.

## 22. Systems that are nobody's home

Besides the 13 home systems, the map has about five that belong to no single species. They use the same tools and files as a home system
(section 7), and their places in `star-map.json` agree with the borders there.

- **The Exchange**: neutral ground near the middle of settled space, with a shared station for trade and diplomacy. Every ship docks there,
  and it shows the hands of many cultures without belonging to one.
- **A contested border system**: the Provident Mandate and the Directorate both want it. The reason is something a player can see there,
  and both sides have left traces: outposts, wrecks, beacons.
- **Two or three unexplored systems**: strange worlds, ruins of someone unknown, or a living world without a civilization, for away missions
  and first contact. Each has at least one place to walk through, made like the wild (section 21), and one question that it leaves open.

## 23. Points of interest

Every planet and moon that someone could land on and explore has at least one place worth an away mission. Gas giants and ice giants have
no ground, so they have none. Home worlds have their city quarter and their wild (sections 20 and 21).

- **Where people can stand**: a suit copes with vacuum, cold and up to about 200 C. On a hotter world the place is somewhere cooler, such as the
  night side, a pole or a cave, and that is part of what makes it interesting.
- **Lore stays easy to change.** Kyle will refine the story of this galaxy later, so what we write is a starting place. A secret or a large idea lives only in the notes
  of its own place: no model, culture profile or other place depends on it, and it hints without settling anything.
- **One idea each**, in a sentence that no other place in the game could have: a ruin, a wreck, a mine, an outpost, a strange natural
  thing, a living thing, a signal. Mix them within a system, with about half of them natural. It fits the world's own facts and the
  people of that system.
- **Size**: about 100 by 100 m around one landmark, with open ground for landing or beaming down and at least two ways to approach.
  A few that matter most to the story may be larger.
- **Shared ground, one of a kind center**: ground, rocks and light come from one kit for each kind of surface (rock, desert, ice, lava,
  ocean, living), tinted to match the world from orbit. The landmark and what lies around it are made for that place alone.
- **Something to do**: one thing to find out and at least one `Interact_nn`, so that the place can serve science, a rescue, talks or a fight.
- **On the record**: the world's entry in `system_data.json` gets a `points_of_interest` list with the name, latitude and longitude, kind, one
  sentence and the model file.

## 24. Landing on a world

A shuttlecraft can land at every place on a world that players visit: each city quarter, wild and point of interest. Nobody flies down through the atmosphere: the game
cuts from orbit to the last stretch of the approach and plays it as a short scene. Beaming down always works too.

- **Landing spot**: level, firm and clear, 18 x 14 m, so that any culture's shuttlecraft fits, with open sky above. It suits the place: a marked pad in a city, trodden ground
  in the wild, bare rock or ice elsewhere. On foot it is a short walk to what people came for, which is in view from the hatch.
- **Markers**: `Pad_01` as in a cargo bay (`interior-standard.md`). `LandingPath_01` to `_05`, from about 300 m out to just above the pad, -Y the way the nose points: the game flies the
  craft along them, and backward to take off. Nothing stands in the way, and the path shows the place at its best.
- **The craft**: lands upright on its own legs, with `Gear_Deploy` before the last point. Its legs stand firm on ground that is up to 0.2 m uneven.
- **Shared effects**, tinted by the game: dust, snow, spray, and glow on the ground under the engines.

## 25. Who is there: ages and genders

Who walks past, and who is missing, tells players about a culture before anyone speaks. Each species needs people of different ages, and
each ship and city has its own mix.

- **Ages**: child (like a human of 8 to 10), teenager (14 to 16), young adult, adult and elder. Leave out an age only where the table says so.
- **A child is not a small adult**: a larger head for the body, softer features, and a walk, run and way of sitting of their own. The
  species' main sign (section 17) is there but not finished. Show how it grows.
- **Age shows in the whole body**: posture, pace, hands, skin and hair, not only the face.
- **Gender** follows the table. Clothes, rank and work never follow human habits by default: where a culture ties something to gender, it is a
  decision with a reason.
- **What people do together matters as much as numbers**: who carries the child, who sits with the old, who eats alone.
- Children never fight and are never targets. When a fight starts, the layout of a quarter has somewhere for them to go.

| Culture | Aboard ship | In the city | Gender |
|---|---|---|---|
| Common Resolve | every age; 90 of 310 are family | every age together, and grandparents with small children | even, in every job and rank |
| Marowen | 10 of 44 are children and elders; children sit in on surveys | children wander far from any parent, because every adult looks after them | even; nobody remarks on it |
| Oshene | adults only, mostly middle-aged and old | few children, each with several old people around them | hard for outsiders to see; they give their rings, never their gender |
| Selvane | adults only | children seen at windows and indoors, and hurried past strangers | not told to strangers, who are expected not to ask |
| Brannoc | sworn adults only | loud with children who play at oaths; the old have the best seats | even; the oath is the same for all |
| Pellin | young, few over 40, no children | the harbor has mostly children and old people; those between are away | even; berths are shared by whoever gets on |
| Ombrey | three generations, from infants to retired factors | families walk and bargain together, the oldest speaking last | even; the eldest child inherits, whichever gender |
| Hallin | 8 children and two elders among 42 | nobody lives alone; children and old people always near a fire | even; whoever is home keeps the hearth |
| Stelk | adults of working age only | ages sorted by timetable: school groups in lines, workers by shift, the old in their own courts | exactly half and half on every watch, by regulation |
| Amarit | three of 12 are children or elders | the most children of any city, because a people that was nearly lost is growing again; the few old are treasured | even; households form around whoever survived |
| Lorune | readers aged from youths to the old | the old and the young in pairs, sharing a book; those between are at work | even; a teacher and reader are paired by temper |
| Kesh | adults of 4 to 19 years, all one build | the newly grown in groups with a minder, and hardly anyone old | none: they are made, not born, and use "they" |
| The Joined | adults of every species | the same; no child is ever seen, and nobody there can say why | whatever they were born as; it no longer means anything to them |
| Tenders and Likewise | anywhere; Tenders have no age | the Likewise age their one body a little on purpose | Tenders have none; the Likewise choose |

## 26. Plenty and want

**Almost everybody could have enough. Who does is a question of power, history and values, and no longer of skill.**

**Fabricators** make food, cloth, medicine, tools and parts out of plain matter, layer by layer. Every people knows how to build them. They end want only where five things are true, and each of them can be taken away:

- **Matter:** they arrange atoms and don't create any. Without carbon, water and metals they stand idle. That is why mines and ice still matter.
- **Energy:** a day's food for a city costs as much power as the city's lights. A colony on its last fuel eats tinned food.
- **The recipe:** a pattern has to be known, and somebody may own it. Fever medicine costs four marks to make, and the Houses own the process.
- **Upkeep:** a fabricator can't make all of its own parts. Whoever delivers them has a say.
- **Some things can't be made at all:** field crystals, living things, land, a place aboard a ship, somebody's time, trust.

So scarcity in this game always has a reason that a player can find, and often somebody who would like it to stay. It is also a choice what to do about it: a shipload of free goods can feed a town, and close every workshop in it.

**How each people lives with this** is in its entry, under `economy` (`catalog/entries/culture/`): who gets what, what gives a person standing, and what they lack.

| | Peoples |
|---|---|
| Plenty, without money | Humans. The Joined, at the price of everything else |
| Gifts, honor, duty | Amarit, Brannoc, Hallin |
| Knowing and proving | Oshene, Marowen, Lorune, Selvane |
| Trade and shares | Ombrey for profit, Pellin in equal parts, Tenders and Likewise by their work |
| Rule and allotment | Stelk by permit, Kesh by order |

- **No way of living is the finished one.** Humans have ended want, and not loneliness, boredom or the wish to be needed, and they can be tactless toward people who still count. Every other way does something better than theirs, and hurts somebody.
- **Show it in things:** what is worn out and what is spare, who carries their own bags, what stands in a window, what is locked, what is offered to a guest.
- **It isn't a system to play.** Trade and mining work through states of the world and through people: `story-guide.md`, "Trade and mining".

## 27. Names and languages

**The names on a chart were given by somebody.** Most of those that all peoples share come from human and Marowen charts, because these two gave theirs away for free. So a name on the chart is often a mishearing, a translation or a joke. Vellmere,
Stillmere and Vaultmere sound alike because one human crew named all three.

- **Each people and each home world has its own name,** and names that others use: `language` in `catalog/entries/culture/`, `names` in `catalog/entries/world/`. They are a starting place, like all lore here.
- **On a people's own ships, stations and worlds its own name comes first,** in its own script: at the gate, on the chart table, on the maps. The name that everybody uses stands below it, smaller.
- **A chart belongs to whoever drew it.** The same world has another name on the chart of a neighbor, and a few are missing there.
- **Every people keeps its own script and its own voice.** `sound` says how it should be heard. Signs are never in the human alphabet alone, except on human ships.
- **A new name** comes with who gave it, when and why, sounds like the language that it comes from, and is easy to say at first sight.

## 28. Who arrives? The transporter

**It takes a person apart in one place and puts them together in another. Whether the one who arrives is the one who left, nobody can prove.** Whoever steps off remembers everything, and says that it was nothing. They would say so in either case.

So each people has found an answer, or refuses to give one. It follows from what they already believe a person is: what they remember, what they swore, what the record says, a body, a soul, a story, those who know them. The answers are in each people's
entry, under `transporter`.

| | Peoples |
|---|---|
| Use it every day, and see no question | Stelk, Tenders, the Joined, Ombrey (a clause settles it), Lorune |
| Use it every day, and leave everybody the choice | Humans, Likewise |
| Use it on orders, and have begun to wonder | Kesh |
| Seldom, and after thinking it over | Oshene, Marowen, Pellin |
| To save a life, and otherwise not | Hallin, Amarit |
| Never, and keep pads only for guests | Selvane |
| Never, and have none aboard. They find it revolting | Brannoc. The Idrin don't use it either, and don't say why |

- **Nobody is shown to be right.** No story finds the soul, and none proves that there isn't one. The machine works perfectly, and that is exactly why the question stays.
- **It is never a joke about the superstitious.** Whoever refuses has a reason as good as that of whoever steps on.
- **It has consequences.** Without pads a rescue takes longer. Among the Brannoc, how one came aboard decides how one is received.
- **How somebody travels is part of their character,** also against the custom of their own people.

## 29. What may be changed in a person? Genes and implants

**These are two questions, and most peoples answer them differently.** A built arm belongs to the one who wears it. A changed gene also belongs to children who were never asked. The answers are in each people's entry, under `body`: `genes`, `implants`,
what guests meet with, who sees it differently, and how it shows.

| | Genes | Implants |
|---|---|---|
| Everybody decides for themself | Marowen, Ombrey | Humans, Stelk, Brannoc, Hallin, Lorune, Amarit, Marowen, Ombrey, Pellin, Tenders |
| To heal, and for nothing more | Humans, Hallin, Oshene, Amarit | |
| Done by some, and argued about | Stelk, Idrin, Brannoc, Selvane, Lorune, Pellin | Oshene, Likewise |
| Not for themselves | | Kesh, Idrin, Selvane |
| Done to them, and nobody asked | Kesh, the Joined | The Joined |
| They have no such bodies | Tenders, Likewise | |

- **Every answer comes from what happened to that people,** and each costs somebody something. Nobody is shown to be right.
- **Nobody is a warning sign.** A person with an implant isn't less of a person, or sinister, or broken. Somebody who refuses one isn't backward. The Joined are feared because they ask nobody, and not because of the metal.
- **A limb is never a prize or an upgrade with numbers.** What it changes is how people deal with each other.
- **It has to be visible in the models:** `seen` says how. A people that welcomes implants has crew members who wear them.

## 30. What lives and grows aboard

**Each people decides how much nature it takes into space, from a garden at the heart of the ship to nothing at all.** A visitor should feel the answer on stepping aboard. Nature is more than plants: flowers, moss, water, wood, stone, bone, shells, soil, scent and the light of home.

| People | How much | What | Why, and what a visitor notices |
|---|---|---|---|
| Marowen | A lot | The ship is built round its garden: trees, food beds, running water, climbers on the ribs | Whoever moors there eats from it. A bed with a stranger's seeds from every harbor they have visited |
| Amarit | A lot | The Growing Hall; seedlings in mended pots in every room | Mendhome was burned, and is green again by hand. Each of them has one plant to keep alive. An empty pot is never put away |
| Human | Some | A garden in the commons, one or two plants in the rooms where people wait, cut flowers on a table that somebody sits at | Habit, and comfort. People argue about who waters them, and somebody always has one that is dying |
| Lorune | Some | Moss, ferns and old wood, in cases and along the spine | A living archive: each is the line of a plant whose world has changed since. Touching is allowed for those who ask its name first |
| Hallin | Some, and all of it useful | Growing shelves under lamps, herbs over the galley, lichen on stone by the hearth; furniture of worn wood | Green means that the winter will be survived. Nobody picks a flower. It would have been fruit |
| Pellin | By chance | What the last cargo left: one huge, neglected climber that nobody admits to watering; a bough tied to a pipe | Slackwater's hills are green, and they left them. Ask whose plant it is, and you hear who is homesick |
| Ombrey | Little, and costly | One perfect flowering tree in the trading hall, cut stone, still water | It shows that a House can afford to waste water. It is replaced before a leaf falls, and nobody says so |
| Oshene | Little | A row of one kind, each at a different age; raked sand, and a water clock | They are readings. A plant is a clock that nobody can set wrong. Its label has two signatures |
| Brannoc | Nothing green | Stone from each hearth-block's home, worn timber, iron, hides, fire behind glass | A living thing may not be made to go where it could burn. What they bring has already lasted |
| Selvane | One thing in each room | A single bare branch, or one bloom in a dark bowl, changed without a word | It says something to those who know how to read it. Guests are never told that it does |
| Stelk | Nothing, by rule | Gray rooms. In one drawer, or behind one pipe: a sprout in a ration tin | Soil has no number on the list. Who finds the tin has to decide whether they saw it |
| Kesh | Nothing | Bare rooms. The newly grown stop in front of any flower on another ship | Nobody provided for it, and nobody has asked. Most have never touched a leaf |
| The Joined | Nothing | Fixings in the wall for planters that were removed | They need no reminder of anything. Somebody aboard once did |

Likewise and Tender grow nothing of their own, and many keep a plant for somebody. Idrin quarters hold sealed seeds, with a date on each.

- **It is never decoration only.** Somebody brought it, somebody looks after it, and it can be given, stolen, asked about or found dead. It is one of the ways in which a place tells its story without a word (`story-guide.md`, "No lore without a way to the player").
- **It stands where life would put it**: by a lamp, near water, where people wait or eat, out of the way of feet and hatches. Where weight can fail, it is held: a collar round the pot, a net over the soil, a lid on the water.
- **Not where it would be in the way or a danger**: no pots on a bridge console, no soil in a treatment bay or a clean laboratory, nothing that burns beside an engine. A flower by a sickbed stands in a closed glass.
- **Plants come from the kit in `plants/`**, as parts of their own named `Plant_<kind>_<nn>`, so a game can change, move or remove them. They look fresh, thirsty or dead where a story may ask for it.
- **Nothing that lives is perfect**: a browned tip, a bent stalk, a fallen petal, water marks on the shelf.

## 31. Who is helped, and how? The injured, the old and the disabled

**Each people has its own belief about what somebody is owed who can't do what others can,** at home and aboard. It decides who may serve, and whether a ship is built for everybody or for one kind of body. The answers are in each people's entry, under `care`.

| People | Their ships and stations | To the medical bay | The belief in short |
|---|---|---|---|
| Human | For everybody | Beamed | Ask first, then fit the post to the person |
| Hallin | For everybody | Beamed | Build for the one who walks worst, and sit with the one who can't get up |
| Marowen | For everybody | Beamed if they agreed beforehand | A mind that can't reach the table is a debt. To want to be left alone is hard |
| Oshene | For everybody | Beamed if they agreed beforehand | Who perceives differently is a better second observer |
| Ombrey | For everybody, if it pays | Beamed | It is in the contract. Without one, you pay by the step |
| Tenders | For everybody | Beamed | No body is the normal one. Change the thing and not the person |
| Amarit | As needed | Beamed | Everybody was carried once. There are arms, and no lift |
| Brannoc | As needed | Carried | The seat nearest the fire, for life. It is hard to get up from it again |
| Pellin | As needed | Beamed | Nothing is arranged, and something can be rigged, for that one person |
| Selvane | As needed | Carried, by a way that stands on no map | Nobody mentions it, and so nobody offers |
| Likewise | As needed | Beamed | Never offer to repair somebody who hasn't asked |
| Lorune | Not considered | Beamed | The old are honored on the lower decks. The ship may not be altered |
| Stelk | Not considered | Beamed | What is in the file is provided for life. What isn't doesn't exist |
| Kesh | Not considered | Beamed, and sorted by the days they have left | The plan has no page for afterward. Their twelve hold them up |
| Idrin | Not considered | Carried by their own | Nobody helps, because that would be to have noticed |
| The Joined | Not considered | Beamed | If a body can't climb, another goes |

- **Every answer has a cost and a doubt** (`doubt`). Good lifts can go with little understanding, and a ship of ladders with great warmth. Nobody is shown to be right.
- **People with a disability are people with a post, a temper and plans.** They are never there to be pitied, to inspire, to be cured at the end, or to teach somebody else a lesson. What they want in a story is seldom about their body. Most disabilities can't be seen: hearing, pain, tiredness, memory, a mind that goes dark in winter. So vary them, and never repeat one sign for a whole people.
- **It shows without a word:** a ramp worn by sledges, a sling at a ladder, a rail welded for one person. `seen` says what to build.
- **Players meet it when they bring somebody hurt aboard,** look for a person who doesn't come down any more, or find out who reads aloud to whom.

## 32. Who serves with whom? Mixed crews

**Some peoples fly only with their own, and others with anybody who will.** It follows from what they believe others are for: a danger, a witness, a partner, family. The answers are in each people's entry, under `company`.

| People | Crew | Others aboard | Why |
|---|---|---|---|
| The Joined | Every people | All of them, and no difference between them | Nobody is turned away, and nobody could refuse |
| Marowen | Very mixed | About 20 of 44 | Each harbor sees another side of a question |
| Human | Very mixed | About 125 of 310 | Nobody gets there alone |
| Pellin | Very mixed | 2 of 5 | A partner is whoever does the work |
| Ombrey | Mixed | About 70 of 240 | One hires the best. Only family signs |
| Lorune | Mixed | 8 of 28 | A page about two peoples needs a reader from each |
| Amarit | Mixed | 3 of 12 | Some whom they fetched had nobody left |
| Hallin | Some | 8 of 42 | Once fetched from the cold, now on the watch themselves |
| Oshene | Few | 4 of 36 | Two who are alike make the same mistake |
| Stelk | Hardly any | About a dozen interpreters | No file that goes back to birth, no responsibility |
| Brannoc | Hardly any | 3 of 144 | Whoever swears at the fire is a Brannoc from then on |
| Kesh | Hardly any | One Idrin | Nobody else occurs in the plan |
| Selvane | None | None | Who knows who is aboard knows half of what the ship is for |

Tenders, Likewise and Idrin have no starships of their own, and serve on those of others.

- **Mixed isn't good, and alike isn't bad.** A mixed crew quarrels more, and one people's habits still rule it. A crew of one's own can be warm, and blind in the same spot. The most mixed ship of all is that of the Joined.
- **Nobody stands for their people.** Somebody far from home has a reason to be there, and often disagrees with those who stayed.
- **Crowds, beds and clothes follow the numbers.** Whoever fills a room takes the mix from `company`: `own_share`, and `others` with the most frequent first. A uniform keeps its cut and colors, and is made to fit each body.
- **A station or a city is more mixed than a ship of the same people,** because others come there to trade, study or hide. Only the Selvane keep even that out of sight.

## 33. To stop or to kill? How each people fights on foot, and what it does with the wounded

**What happens to somebody who goes down depends on who stands over them.** Some peoples fight to stop a person, others to end them, and a player can know it beforehand: from the weapons, from a conversation, from those who came back. First draft; what single people do may differ.

| People | They fight to | With an enemy who is down | If you give up | If you run |
|---|---|---|---|---|
| Human | Stop. Weapons start on stun | Treat them, after their own | Accepted, and you are fed | Let you go |
| Marowen | Stop, with lines that hold | Pull them out, and talk | Accepted | Let you go |
| Hallin | Get somebody out. They rarely begin | Carry them home with their own | Accepted | Let you go, and call after you that it is cold |
| Tenders | Keep others off while people get away | Patch up whoever lies in reach | They wouldn't know what to do with you | Let you go |
| Likewise | Stop, and hate every moment | Stay with them | Accepted | Let you go |
| Oshene | Get away. Then one shot, and it kills | Leave a marker for others to find them | Accepted, with a witness | They were gone before you |
| Lorune | Keep you out. Shots are for whoever crosses the line | Treat them, outside the archive | Accepted, and searched for pages | Let you go, without the page |
| Pellin | Get away with what they came for | Leave them, and take the boots | Accepted, for a price | Relieved |
| Stelk | Take you whole. Clamps and charges | Treated, entered, and held for trial | By the book, and for a long time | Pursue, by procedure |
| Ombrey | End it at the lowest price, mostly by stunning | Treated if somebody will pay | Accepted. It is called a settlement | Let you go, and send a bill |
| Brannoc | Break the line. Face to face, and it kills | Whoever stood their ground is spared and honored | Accepted, if you say so aloud and keep it | Hunt you: that is the one thing they despise |
| Amarit | Hold until the last stranger is out, whatever it takes | No time for them, and they remember it | Accepted, unless you are of the Directorate. Then nobody can promise it | Let you go |
| Selvane | Kill once, quietly. They don't hold a field | End whoever saw a face | Only if you know something | Nobody comes after you that you would notice |
| Kesh | Reach the objective. Losses are planned, yours and theirs | End them: no order provides for prisoners | No order provides for it. A single Kesh may hesitate | Let you go, unless you are the objective |
| The Joined | Lose nobody. Their weapons only still you | Take them in | Take you in | Follow without hurry |

The Idrin don't fight. They wait until it is over, and read out what comes next.

- **So losing means something else each time:** a cell, a bill, a bed among strangers, a voice that isn't one's own any more, or death. With the Kesh, the Selvane and sometimes the Brannoc, whoever is left behind is dead.
- **The gentle peoples aren't harmless and the deadly ones aren't monsters.** Each way has a reason in what happened to them, and somebody among them who does otherwise.
- **The player's side has a way too.** Whether their own weapons are set to stun is their decision, and others remember it.
