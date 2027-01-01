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
| `rogue_planet/` | the rogue planet as models: globe, moon, and two places to land |
| `rogue_ground.glsl` | ice, salt, glow and vapor for those two places |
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

**What it costs**, as counted work at 2560 x 1440, the same on every computer: the texture reads of the anomaly's own pass in one frame, in millions, and in brackets the most that a single pixel asks for. Nearly all are reads of the noise
volume (4.6 MiB).

| | From afar | Close | Lighter, from afar | Lighter, close |
|---|---|---|---|---|
| Black hole, with the bent sky | 19 (85) | 19 (85) | 19 (13) | 18 (13) |
| Pulsar | 95 (222) | 189 (267) | 51 (132) | 101 (157) |
| Two stars | 65 (138) | 157 (138) | 47 (90) | 106 (90) |
| Rogue planet, drawn by the shader alone | 101 (114) | 245 (114) | 56 (60) | 125 (60) |
| Rogue planet, as models with the vapor pass | 84 (97) | 217 (97) | | |
| Young system | 91 (305) | 205 (446) | 62 (156) | 128 (202) |
| Still Field | 19 (149) | 130 (351) | 9 (65) | 55 (147) |

The black hole reads little and computes much: it follows each line of sight in up to 45 steps per pixel on average. Enlarging and laying over the finished pass reads 20 more per pixel, 74 million for a full screen.
`python tools/anomaly_view/shoot.py <folder> pulsar:near --count --size 2560x1440` counts it again.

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

It is a world like the others, with a globe, a moon and ground to land on, and the shader adds what a model can't show. Everything is in `rogue_planet/`; the catalog entry has the files and places under `values.surface`.

- **From space.** `rogue_planet.glb` and `rogue_moon.glb`, radius 1, axes as in the shader: the moon stands at `uMoon.xyz` and is `uMoon.w` times as large. Draw them with the solid things, `#define ROGUE_VAPOR`, and call `roguePlanet()` as
  for the others: it then draws only the vapor over the cracks. Without models, leave the define out and the shader draws the whole planet, for instance as a small disk in the distance. Both come from the same formulas and match.
- **Light.** Nothing lights it but the stars, and `uStarlight` is about 100 times too bright, so that the ground can be seen at all. Light the globe with a soft light from `uSkyWay` in that strength. Give the ship's lamps to `uLampAt`.
- `uScan` = 1 is its picture in infrared, for the scan screen. It needs the shader without `ROGUE_VAPOR`.
- Before the player has found it, draw only its dark disk: the stars that it hides are what gives it away.

**Two places to land**, 1 unit = 1 m, y up, both with `Pad_01` and `LandingPath_01` to `_05`:

| File | What is there |
|---|---|
| `rogue_planet_crack.glb` | A crack 170 m wide and 260 m deep that runs along x; its near edge is at z = 0. From the edge at x = 12 a ledge leads down along the wall, past the layers of ice, to a niche in old salt 49 m below, where a vein of crystals 5 m long crosses the wall. `Stand_01` is on the edge, `Stand_02` before the niche, `Interact_01` on the largest crystal, at the height of the chest |
| `rogue_planet_dark.glb` | An empty plain under the stars, and a ridge of ice plates that were pushed up on end. `Stand_01` shows it best, `Interact_01` is at the largest plate |

- `rogue_ground.glsl` is the rest of the look; it needs `common.glsl` and `glow.glsl`. Call in the surface shader: `rogueIce()` for frost, ice and rock (materials `frost`, `layers`, `bed`, `ice`, and `salt_crust` and `salt_old`, the
  vein's crust and the wall around it), `rogueOldSalt()` before it for `salt_old`, `rogueSalt()` for the crystals (`salt`), and in the
  crack `rogueGlowOn()` for the red light from the floor. Call `rogueVapor()` in a full-screen pass over the crack. Without them the place still works, but the ice turns into painted walls, the crystals are white and dull, and the floor glows without lighting anything.
- **The crystals** are solid models with terraces and rounded edges, and `rogueSalt()` lets one look into them. Each quarter of their picture is one face from edge to edge, so the shader knows how large the crystal is and where the line of sight leaves it. Their vertex color is their tint, and
  also tells the shader one crystal from another: keep its 8 bits as they are. Give the shader the normal and the roughness after their pictures were applied, and the place seen from the eye as `rel`, from view space: 160 m from the origin the numbers of world space are too coarse for it.
  `rogueSaltThrough()` adds the light of a lamp that shines through, for each lamp, without that lamp's shadow. `ground.js` shows both.
- **The wall around the salt** (`salt_old`): `rogueOldSalt()` lays its picture on from three sides and blends them. Give it the normal of the model, before the normal picture, for it reads that picture itself. Without it the three sides meet in hard borders.
- Real cracks are hundreds of meters wide and could not be seen from space, so on the globe they are 10 to 40 km wide. On the ground they have their true width. Cut from one to the other, as for every landing.
- The only lights are the stars, the floor and what people bring: helmet lamps, the shuttlecraft's lamps. Give the player's lamp a shadow. Its brightness at arm's length must be turned down, as an eye would do.
- **Lighter versions**: `_LOD1` from 150 m and `_LOD2` from 1,200 m away from the pad, for the flight in. They have the same parts under the same names, without markers. Change the whole place at once, or gaps open between its parts.
  The globe and the moon have `_LOD1` and `_LOD2` with smaller pictures, for less than 30% and 8% of the screen's height.

**What the two places cost**, counted at 2560 x 1440 with a shuttlecraft, people and four or five lamps in the scene. "Shaded" is how many pixels the surfaces shade, as a share of the screen; the reads are of pictures, shadows and noise:

| View | Triangles, draw calls | The same for shadows | Shaded, overdraw | Reads per shaded pixel, noise among them | Vapor pass: reads per pixel, steps | Reads in all |
|---|---|---|---|---|---|---|
| From the edge of the crack | 786,000, 79 | 1.7 million, 185 | 0.95, 1.21 | 12.6, 7.0 | 24.4, 15.3 | 134 million |
| On the way down | 612,000, 64 | 2.1 million, 227 | 1.31, 1.52 | 25.9, 10.4 | 17.8, 9.4 | 191 million |
| Before the salt | 610,000, 66 | 2.1 million, 226 | 1.41, 1.41 | 28.2, 10.7 | 12, 5 | 191 million |
| The dark plain | 921,000, 159 | 2.2 million, 122 | 0.75, 1.40 | 8.8, 4.8 | none | 24 million |
| The crack from 180 m, `_LOD1` | 352,000, 207 | 0.6 million, 183 | 0.90, 1.30 | 6.8, 2.5 | 14.1, 19.6 | 75 million |
| The crack from 1,300 m, `_LOD2` | 177,000, 201 | 0.4 million, 174 | 0.78, 1.13 | 4.4, 1.1 | 5.1, 26.9 | 32 million |

- **The highest count** on the ground is the vapor seen from the edge, with 90 million. Of the surfaces it is the clear ice before the salt, 52 million: `rogueIce()` and the shadows of the lamps read 34 times for each pixel of it. The way down and the salt have the highest
  sums, 191 million each. Higher than all of these is the vapor over the globe from close by, with 217 million. To save, give a shadow only to the player's own lamp
  and the shuttlecraft's, and draw the vapor at half the width and height, as for the pulsar.
- **Loops.** `rogueIce()` reads noise 8 times for the fine relief within about 20 m, and twice at each of 4 depths in clear ice: 16 at most. `rogueSalt()` reads noise twice at each of up to 3 sheets of cloud and 2 veils of bubbles, at 3 depths for the milk and once for the far side: 14 at most. `rogueOldSalt()` reads 6 pictures. `rogueVapor()` takes 4 to 28 steps, more the farther
  one can see, and reads twice in each step that lies in vapor. On the globe the vapor takes 16 steps (7 with `ROGUE_FAR`) of up to 6 reads.
- **Memory** for pictures, uncompressed with their smaller copies: crack 188 MiB, dark plain 79 MiB, a quarter of that for `_LOD1`, 1 to 3 MiB for `_LOD2`; globe and moon together 483 MiB. Compressed as BC7 each takes a quarter. Do compress the globe. The noise volume is 4.6 MiB and
  shared by all.
- Not counted: smoothing of edges (MSAA shades pixels on edges more than once), the stars, and the sky, which is one read per pixel.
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
