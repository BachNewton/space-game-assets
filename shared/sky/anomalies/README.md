# Six places in space that are worth a journey

A black hole, a pulsar, two stars that share their gas, a planet without a sun, a young system, and one thing that nobody can explain. There is exactly one of each. What they are,
what they do to a ship and how a player finds out is in the catalog (`anomaly_...`); where they lie is in `anomalies` in `star-map.json`. This folder holds how they look.

`tools/anomaly_view/` shows them all in a browser (WebGL 2): serve the repo's root with `python -m http.server 8123 --bind 127.0.0.1` and open
`http://127.0.0.1:8123/tools/anomaly_view/?show=pulsar`. Add `&view=near` (or `close`, `far`, `scan`, `star`) and `&far` for the lighter version.

| File | What it is |
|---|---|
| `anomalies.json` | every number that the shaders need, and how large one unit is |
| `glow.glsl` | what the shaders share |
| `black_hole.glsl`, `pulsar.glsl`, `twin_stars.glsl`, `rogue_planet.glsl`, `young_system.glsl`, `still_field.glsl` | one shader each |
| `black_hole_paths.bin` | where each star shows up around the black hole. Made by `shared/build_anomalies.py` |
| `renders/` | a picture of each |

They also need `effects/shaders/common.glsl` and `shared/nebulae/volumes/detail.raw`, the texture of the nebulae, with mipmaps.

## Drawing one

1. Put the files together in this order: `common.glsl`, `glow.glsl`, the anomaly's own. For the Still Field, its `define` from `anomalies.json` comes first.
2. Draw the sky and all solid things in high range, with depth.
3. Draw a full-screen pass that calls the anomaly's `function` with the eye, the line of sight, the distance to the nearest solid thing, the width of a pixel at distance 1, and a number from 0 to 1 that differs from
   pixel to pixel and from frame to frame. Eye and distances are in the anomaly's own unit: divide meters by `unit_m`. `picture_share` is the size of this pass: 0.5 is half the width and height.
4. Put it over the picture: `rgb + a * picture`. Enlarge it as for the nebulae: see "Nebulae to fly into" in `../README.md`.
5. Smooth over time (TAA). Without it, the young system and the inside of the Still Field show a fine pattern of dots.
6. No bloom and no halos: everything that glows here is gas or dust that the shader draws.

`uTime` counts seconds. `#define` the `lighter` name for weak graphics cards, and for an anomaly that fills only a small part of the screen. Axes are those of the models, y up.

**What it costs**, in milliseconds on an RTX 4070 at 2560 x 1440, the fastest of about 300 frames:

| | From afar | Close | Lighter, from afar | Lighter, close |
|---|---|---|---|---|
| Black hole, with the bent sky | 1.8 | 2.3 | 1.2 | 1.3 |
| Pulsar | 2.6 | 2.8 | 1.5 | 1.6 |
| Two stars | 1.6 | 2.8 | 1.1 | 2.1 |
| Rogue planet | 1.2 | 2.4 | 0.7 | 1.2 |
| Young system | 2.0 | 2.9 | 1.4 | 1.5 |
| Still Field | 0.9 | 2.6 | 0.4 | 1.2 |

## The black hole

- **The sky behind it.** Where you draw the galaxy's band, replace the line of sight with `holeWay(eye, dir)`.
- **The stars.** Draw each star twice, at the two places where its light arrives. Look up `black_hole_paths.bin` (`star_paths` in `anomalies.json`; linear filter) for the star's angle `b` from the middle of the hole:
  column `sqrt(b / pi)`, row `log(r / 2) / log(200)`, with `r` the ship's distance in units. The four numbers are the angle at which it shows on its own side, the angle on the opposite side (0: none), and how many times brighter each of the
  two is. Limit the last two to 8.
- Ships near it are drawn as usual, in front of it. One that passes behind it would have to be bent as well; keep the fight in front, or hide it.
- Redden and slow the lamps and signals of whatever falls in: both by `sqrt(1 - 1 / r)`.

## The pulsar

Two beams, each of which passes every 5.9 seconds: far below three flashes a second, so that no player is harmed. Never let it turn faster. `uBeam.z` is turns per second; use the same number for the radiation.

## The two stars

The picture turns with the pair: turn the sky and the ships around it once in 20 minutes. `uDwarf.z` is the flare, from 0 to 1: raise it over some hours and let it fall over a week. The disk swells with it.

## The rogue planet

- Nothing lights it but the stars, and `uStarlight` is about 100 times too bright, so that the ground can be seen at all. Give the ship's lamps to `uLampAt`.
- `uScan` = 1 is its picture in infrared, for the scan screen.
- Before the player has found it, draw only its dark disk: the stars that it hides are what gives it away.

## The young system

- It is drawn about 6 million times smaller than it is, and far denser. In the gaps a ship has room: the middle one is 300 km wide. In the walls it sees a few km.
- Rocks belong into the gaps: `shared/asteroids/`, on orbits around the star that all turn from +x toward +z. `boulders` in `tools/anomaly_view/view.js` places 2,200 of them.
- `uCrash` is a collision: its place, and how far the hot dust has spread. Let it grow over some minutes, then begin another elsewhere.

## The Still Field

- **The rule** is `field` in `anomaly_still_field` in the catalog. For every thing inside, each step: `v -= v * (0.25 + length(v) / 1500) * dt`, with `v` in m/s against the Field. For fast things solve it exactly, or a step overshoots:
  `k = exp(-0.25 * dt); new = old * k / (1 + length(old) / 375 * (1 - k))`.
- Nothing in it moves with the time. Parallax shows its depth, so let the player fly.
- `uPaths` are the tunnels. Write the player's own way into it: a new place every few hundred meters, and wherever they turn. Move `FIELD_PATHS` up with it; the cost grows with the number.
- Solid things in it are rocks from `shared/asteroids/`, very many small ones and few large, in loose groups with empty stretches between them, and a cloud of fine grains: `hanging` in `tools/anomaly_view/view.js`.
- Starlight on its dust is about 3,000 times too bright, so that its shape can be seen. `uLamp` is the ship's search light.

## In the sky of other systems

| Seen from | Magnitude | |
|---|---|---|
| Two stars, from the Pellin home, 30 light years away | 7.6, in a flare 4.2 | a star that stands there one week in eight |
| Two stars, from the Ombrey home, 41 light years away | 8.3, in a flare 4.8 | the same |
| Young system, from the Marowen home, 30 light years away | 6.6 | at the limit of a human eye. A telescope shows the disk, 26 seconds of arc wide |
| Pulsar, from the home of the Joined, 67 light years away | 21.5 | only on radio |
| Black hole, rogue planet, Still Field | none | no eye and no telescope of theirs has found them |

Draw the two stars and the young system like any other star, as `../README.md` says, with `visual_light` from `light_sun` in the catalog.
