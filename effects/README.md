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

To see them, serve the root of this repo (`python -m http.server 8123 --bind 127.0.0.1`) and open `/tools/effect_view/`. That page is also a complete example in
three.js: `tools/effect_view/effects.js`. `tools/effect_view/shoot.py` takes pictures of it and measures it.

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

`exhaust`, `dust` and `puff` march along the line of sight. Draw them like this:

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
the place is empty. It arrives the other way round, and the light that the pocket gathered on its way leaves ahead of it.

- `jumpBend` and `jumpLight` need the picture of the world without the ship. Draw the sky, bend it, then draw the ship over it. `ring` is the pocket's radius on the
  screen: radius / distance / (2 * tan(field of view / 2)). `pull` is 0 for flat space and 1 for a closed pocket. `jumpBend` returns the place to
  read the sky (`xy`) and how much of it gets through (`z`).
- The game scales the ship from 1 to 0 and moves it ahead. `tools/effect_view/effects.js` has the timing in `START.jump`.
- While travelling, `jumpStar` moves each star toward the bow and `jumpShift` colors it. `jumpGalaxy` does the same for a picture of the sky. There are no streaks: the sky gathers
  ahead of the ship, blue and dense, and the rest goes dark.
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

`mark` gives color, cover, glow and depth for a decal. Keep it a few millimeters clear of the surface, or project it.

## Landing

One volume around the landing place. `rays` is 0 where there is air: the dust rolls outward, curls up at its front and hangs. On a world without air it is 1: grains fly in
straight, low rays and fall at once when the engines stop.

A shuttlecraft comes down on the thrusters that point down: the `RCS_nn` whose +Z has y below -0.6. Each gets a small `bell` stream (`jets`) and a hot spot on the ground.

