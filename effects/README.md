# Effects

What moves, burns and glows in the game, for any engine. Each effect is a JSON file with its numbers and a few shader functions. Nothing here needs bloom,
and nothing paints a halo: light comes from volumes, surfaces and sparks that are bright themselves, and from the point light that each effect names.

| Effect | Numbers | Shaders | Starts with |
|---|---|---|---|
| Engine exhaust | `exhaust.json`, `engines.json` | `exhaust.glsl` | marker `Main_nn`, clip `Drive_Ignite` |
| Faster-than-light jump: leaving, travelling, arriving | `jump.json` | `jump.glsl`, `exhaust.glsl` | marker `FTL_01`, clip `FTL_Charge` |
| Shield: hit, weak, giving way | `shield_hit.json` | `shield.glsl` | the shot that meets the shield |
| Transporter: out and in, for people and things | `transporter.json` | `transporter.glsl`, `puff.glsl` | marker `Pad_nn`, clip `Transporter_Energize` |
| Shot of a hand weapon: muzzle, flight, impact on metal, rock, cloth and shield | `shot.json` | `shot.glsl`, `sparks.glsl`, `mark.glsl`, `puff.glsl`, `exhaust.glsl`, `shield.glsl` | marker `Muzzle`, clip `Shoot` |
| Landing: dust, dust in a vacuum, snow, spray, heat on the ground | `landing.json` | `dust.glsl`, `mark.glsl`, `sparks.glsl` | marker `LandingPath_05` |
| Hit on a hull: torpedo, beam | `hull_hit.json` | `blast.glsl`, `beam.glsl`, `jet.glsl`, `sparks.glsl`, `mark.glsl` | the shot that meets the hull |
| Torn section: air, fire, hot edges, sparks, arcs | `breach.json` | `jet.glsl`, `ember.glsl`, `sparks.glsl`, `arc.glsl` | a section that breaks off |
| Damage marks: dent, scorch, hole, cut, bullet and more | `marks.json` | `mark.glsl` | any hit |
| Fire on a floor, along a line, up a wall, on things, in free fall | `fire.json` | `fire.glsl`, `char.glsl`, `jet.glsl`, `sparks.glsl` | the game |
| Smoke that fills a room | `smoke.json` | `smoke.glsl` | a fire in a room |
| Electrical arcs | `arc.json` | `arc.glsl`, `sparks.glsl` | a torn cable or console |
| Stun | `stun.json` | `stun.glsl` | clips `Hit`, then `Fall` |
| Steam, extinguisher, breath | `gas.json` | `jet.glsl` | a burst pipe, a marker, each breath |
| Dust in the air | `air.json` | `fall.glsl` | the room |
| Mining beam | `mining_beam.json` | `beam.glsl`, `jet.glsl`, `sparks.glsl`, `mark.glsl` | marker `Muzzle_01` of the beam head |
| Rock that cracks and breaks | `rock_break.json` | `crack.glsl`, `puff.glsl`, `sparks.glsl` | a deposit or an asteroid that gives way |
| Drill dust | `drill.json` | `crack.glsl`, `jet.glsl`, `sparks.glsl` | marker `Muzzle` of the drill, clip `Work` |
| Tractor beam | `tractor.json` | `tractor.glsl` | marker `Tractor_nn` |
| Scan and outline | `scan.json` | `scan.glsl` | the game |
| Weather: rain, snow, sandstorm, ash, fog, lightning | `weather.json` | `weather.glsl`, `haze.glsl`, `fall.glsl`, `arc.glsl` | the world: `worlds` |
| Glass: clean, worn, cracked, broken | `glass.json` | `glass.glsl`, `sparks.glsl` | materials of windows |
| Hologram | `hologram.json` | `hologram.glsl` | the game |
| Field of an open bay | `bay_field.json` | `bay_field.glsl` | node `BayField_nn`, clip `BayDoor_nn_Open` |
| A star seen from close by | `sun.json` | `sun.glsl` | closer than 30 of its radii |
| Thruster puffs | `thruster.json` | `jet.glsl`, `exhaust.glsl` | marker `RCS_nn` |

To see them, serve the root of this repo (`python -m http.server 8123 --bind 127.0.0.1`) and open `/tools/effect_view/`. That page is also a complete example in
three.js: `tools/effect_view/engine.js` and the files beside it. `tools/effect_view/shoot.py` takes pictures of it and measures it.

The showcase site's page "Effects" plays them with the same engine, in the lighter versions. `EFFECTS` in `tools/showcase/data.py` lists what it offers.
To add one there: a line in that list, then `python tools/effect_view/shoot.py --page <effect>` for its still image. Models named in `tools/slots/hold` stay off it.

## The same for all

- **Units**: meters, seconds, linear colors. Light is high dynamic range: draw into a half-float picture and tone map at the end.
- **Shaders** are plain GLSL functions. Put `shaders/common.glsl` in front, then the effect's file, and call the function that bears its name. Each file says what
  its uniforms mean.
- **Noise**: every effect reads one small 3D texture, `shared/nebulae/volumes/detail.raw` (128 x 128 x 128, two bytes each: red and green; repeat, linear, with mipmaps).
  Engines that can't load raw data take `detail_atlas.png` beside it.
- **Colors** come from `cultures.json`: `light` is the culture's own color, `core` its hottest place, `edge` its coolest. Exhaust, shields, transporters and shots use
  them. Hot metal, sparks and burning cloth don't: they glow as hot matter does, whoever fired.
- **Time** is given to the shader and nothing is stored from frame to frame. An effect can be paused, run backwards or joined halfway, and looks the same for every player.

### Volumes

`exhaust`, `dust`, `puff`, `jet`, `blast`, `fire`, `smoke`, `haze` and `sunAir` march along the line of sight. Draw them like this:

1. Draw everything solid, and keep its depth.
2. Draw each volume's box, back faces only and without depth test, into a picture of half the width and height. The shader needs the distance to the nearest
   solid thing and `fxJitter` of the pixel. Blend with `color = light + behind * a`, and the same for alpha, which starts at 1. From far to near.
3. Lay that picture over the full one. Each pixel takes the nine nearest small pixels, and those at its own depth count most. This keeps edges sharp.

Sparks, shots, shields and the transporter's ring are drawn with the solid things, after them, adding their light.

### Cost

Milliseconds on an RTX 4070 at 2560 x 1440, when the effect fills much of the picture. Laying the small picture over the full one costs 0.2 more, once for all volumes.

| Effect | Near | Lighter version |
|---|---|---|
| Exhaust of a ship | 0.1 to 0.8 | 0.16 or less |
| Jump, with the bent sky | 1.4 | only the flash |
| Shield | 0.5 to 0.9 | falls with its size on the screen |
| Transporter | 0.1 or less | the same |
| Shot with its impact | 0.16 | 0.03 |
| Landing in dust, snow | 2.5, 3.0 | 1.4, 1.6 |
| Landing in spray, a vacuum | 1.0, 0.6 | 0.5, 0.3 |
| Torpedo or beam on a hull | 0.6, 0.45 | 0.2 |
| Torn section with four streams and four fires | 0.9 | 0.3 |
| Damage marks | 0.25 to 0.4 | falls with their size on the screen |
| Fire on a wall, on a crate, in free fall | 1.9, 0.9, 0.4 | 0.55, 0.5, 0.2 |
| Smoke in a room | 0.5 | 0.2 |
| Steam, extinguisher, breath | 0.3, 0.7, 0.1 | 0.15, 0.25, 0.05 |
| Arcs, stun, dust in the air | 0.1 or less | the same |
| Mining beam, drill dust | 0.8, 0.75 | 0.4, 0.45 |
| Breaking rock, at the thickest dust | 1.5 | 0.6 |
| Tractor beam, scan, glass, hologram, bay field | 0.2 or less | the same |
| Rain, snow, ash, fog, sandstorm | 1.2, 1.0, 1.1, 1.4, 0.7 | 1.0, 0.8, 0.8, 1.1, 0.5 |
| The wall of a sandstorm | 3.7 | 2.9 |
| A star that fills the picture, its corona | 2.5, 2.1 | 2.0, 1.8 |
| Thruster puff | 0.35 | 0.1 |

Shadows are not counted. A fire's light in a furnished hallway can cost far more than its flames, as it draws the whole place again for its shadows: give one light shadows, and let only what stands close cast them.
A hologram and a scan's outline draw their model once or twice more, so use a lighter version of it.

## Engine exhaust

Five ways of driving a ship. `engine.drive` in `cultures.json` says which, and the other fields go into the uniforms: `length`, `spread`, `flow`, `ragged`.

| `drive` | What it is | Who |
|---|---|---|
| `bell` | A hot stream from a round nozzle, with a bright heart that fades as it spreads | Human, Amarit, Hallin, Lorune, Pellin |
| `furnace` | A wide, slow sheet of plasma behind louvers or bars | Brannoc, Kesh, Oshene |
| `grid` | Ion engines: many fine jets that join behind the ship | Marowen, Ombrey, Stelk |
| `cooled` | A dim exhaust, spread out so that few sensors see it | Selvane |
| `field` | No exhaust. Rings of light leave the engine and close | The Joined |

`engines.json` holds the mouth of every nozzle of every starship and shuttlecraft, measured from the models: `python effects/measure_engines.py`. Exhausts sit in the space of
their marker, +Z along the stream. Where one exhaust covers many nozzles in a grid, `at` is its middle. Thrusters (`RCS_nn`) use the same function with a small mouth.

In a vacuum a stream has no smoke and no wobble. It spreads, cools and goes dark within a few mouth sizes.

## The jump

Coils fold space around the ship into a pocket. Nobody outside sees the ship race away: the stars behind it bend, the ship grows small inside its pocket, its light turns red, and
the place is empty. It arrives the other way round.

- `jumpBend` and `jumpLight` need the picture of the world without the ship. Draw the sky, bend it, then draw the ship over it. `ring` is the pocket's radius on the
  screen: radius / distance / (2 * tan(field of view / 2)). `pull` is 0 for flat space and 1 for a closed pocket. `jumpBend` returns the place to
  read the sky (`xy`) and how much of it gets through (`z`).
- The game scales the ship from 1 to 0 and moves it ahead. `tools/effect_view/engine.js` has the timing in `START.jump`.
- While travelling, `jumpStar` moves each star toward the bow and `jumpShift` colors it. `jumpGalaxy` does the same for a picture of the sky. There are no streaks: the sky gathers
  ahead of the ship, blue and dense, and the rest goes dark. `jumpWall` adds a faint glow ahead.
- `jumpFront` marks the one moment of leaving and of arriving: a thin, flat ring of light that runs outward, across the way that the ship flies. Leaving, it is orange
  like all light from what flees. Arriving, it has the culture's color, and the light that the pocket gathered leaves ahead of the ship.
- `jump.pulses` and `jump.seconds` are each culture's rhythm.

## The shield

Give each ship's `effects/shield.glb` a material that returns `shield(...)`, adds its light and draws both sides, the far side at a third. At rest it is invisible.
Keep the eight newest hits with their places in the shield's own space.

## The transporter

Every people takes matter apart in the same way: a front passes through the body, and behind it the body still stands for a moment as thin slices, which go out one by one. The
owner's culture shows in the front's color, its pace, and the way it runs: `down`, `up`, from the `middle`, from the `ends`, or in a `spiral`.

Call `transport` inside the material that the model already has, in world space and after skinning. Multiply the surface's own light by `mostly`, add what it returns, and discard
where `w` is 0. Draw both sides of each surface while it runs: the back sides close the cut, so nobody looks hollow. It works on any model: people, suits, crates.

## Shots

`flight` has five kinds, and `weapons` says which one each culture's weapon fires. The impact depends on the surface. Sparks and chips need no simulation: `sparkAt` gives the place of
spark number `id` after `t` seconds, with gravity and drag. In free fall set `uDown` to zero; in a vacuum set the drag to zero and leave out the puff.

The marks that shots leave are described below, under Damage marks.

## Landing

One volume around the landing place. `uThick.y` is how dark its own shadow is: 3 for dust, 9 for snow, whose white grains show their shape only through shadow. `rays` is 0 where there is air: the dust rolls outward, curls up at its front and hangs. On a world without air it is 1: grains fly in
straight, low rays and fall at once when the engines stop.

A shuttlecraft comes down on the thrusters that point down: the `RCS_nn` whose +Z has y below -0.6. Each gets a small `bell` stream (`jets`) and a hot spot on the ground.

## Hits on a hull and torn sections

In a vacuum an explosion doesn't roll or rise. `blast` is a flash, then a shell of hot gas that only grows, thins and cools, with threads of molten metal in it. Turn its box so that
+Z points away from the hull. The marks it leaves are a dent, scorch and a hole, in this order.

`beam` is drawn on a flat strip that faces the viewer and is as wide as the beam itself. Where it touches the hull, `jet` carries metal vapor away from it, sparks fly, and a mark of the kind
`trail` grows along its path. The mining beam works in the same way, slower and with much more dust.

A torn section needs no model of its own. Put these along the torn edge, at rooms, pipes and cables:

- `jet` with `reach` 0, for air that nothing slows. A room's air lasts about nine seconds. Where it burns, use the numbers of `fire` in `breach.json`.
- `ember` in the material of the torn frames, not of the decks: thin metal is what stays hot. It takes up to four places with their reach.
- `sparks` that fly again and again (`sparkAgain`), and an `arc` between two torn ends.

The viewer shows this on the Common Resolve with one section torn off (`torn()` in `tools/effect_view/damage.js`), with the places found along its bare faces.

## Damage marks

`mark(kind, at, size, age, seed, core)` returns color, cover, glow, height and depth for a place in the plane of the surface, in meters from the middle. `markTrail` does the same for the cut of
a beam. Two ways to use them:

- **In the surface's own material**, which is best. `markNormal` turns three heights into a normal, so that dents bend the light. Keep the eight newest marks of each ship in its material.
- **As a decal** a few millimeters clear of the surface, or projected onto it. Use this for everything older, and bake it where the engine can.

A dent is pressed sheet metal: a smooth hollow with a few sharp creases, paint that cracked along them, and the grid of frames that holds the plate showing through.

Where `deep` is above 0 there is a hole: show `markInside`, which draws frames and pipes in the dark behind the plates. No part of the model has to be cut. A mark is its kind, place, size, age and
seed, so a saved game keeps all damage in a few bytes each.

## Gas that streams

`jet` is one function for everything that leaves an opening: air into space, steam, powder, breath. The box is as long as `jetLong()` and as wide as `jetWide()` there. Air slows a stream until
it stands at `reach`, and then it drifts with `lift`. `uJetTime.y` lets a stream end cleanly: the gas that is out flies on, and no more follows.

## Fire and smoke

A fire has a fuel, and the fuel gives it its shape. `uFuel` is the box of what burns: flat for spilled fuel, long and thin for a cable or the foot of a wall, upright for a wall, or the size of a crate
or console, which the flames wrap. Its last number is the share that has caught, so the fire spreads. Tongues of different height stand along it and come and go. `fuels` in `fire.json` has one set of numbers for each.

`char_` goes into the material of what burns and of what stands beside it: soot above, cracked black scales where it burned, embers in the cracks. The fire's light casts shadows, and it is two
lights that flicker on their own, so that shadows move on the walls.

`fire` counts in units of `uWind.w` meters, +Y up. `uFire.z` goes from 1 on a deck to 0 in free fall. Without gravity nothing rises: the flame is a dim blue ball that lives only on moving air.
Multiply the point light by `firePower()`, or by any slow flicker that suits: larger fires flicker more slowly, by 1 / square root of the radius.

`smoke` fills the box of a room, so give each room its own. It is lit by up to four lamps, which matters more than its density: give it the fire, the emergency lights and the players' hand lamps.

## Arcs, stun and dust in the air

- An `arc` strikes some times a second. `arc.json` says under `now` how to count the strikes. The game sends the number and the brightness of the present one, and sets the point light to the same.
- `stun` goes into the person's own materials, in the space of the body at rest or in the world. Current creeps outward from the hit in thin lines. It leaves no mark.
- `fall` places small things in a box that travels with the viewer and repeats, so a few thousand fill a world.
