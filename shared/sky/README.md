# The sky: stars, the galaxy's band, and nebulae to fly into

Everything here is made by `shared/build_sky.py`. `tools/sky_view/` shows it all working in a browser (WebGL 2): serve the repo's root
with `python -m http.server 8123 --bind 127.0.0.1` and open `http://127.0.0.1:8123/tools/sky_view/`.

| File | What it is |
|---|---|
| `stars.bin`, `stars.json` | 48,505 invented stars, spread like those near the Sun and each with its own place in space, and what each byte means |
| `galaxy_band.exr` | the galaxy's band without stars, 8192 x 4096, high range (half float, ZIP) |
| `galaxy_band.hdr` | the same, 4096 x 2048, Radiance format, for engines without EXR |
| `galaxy_band.png` | the same, 8192 x 4096, plain sRGB, already as dark as it should look |
| `nebula.glsl` | the shader for flying through a nebula |
| `../nebulae/volumes/` | the four nebulae as 3D clouds; `volumes.json` has every number the shader needs |

**Axes.** Positions use the axes of `star-map.json`: x and y in the galactic plane, z above it, light years. For a world with Y up, like the
models, use (x, z, -y).

## Stars

Read `stars.bin` as rows of 24 bytes, little endian: five floats (x, y, z, `visual_light`, temperature in kelvin), then red, green, blue and
kind as bytes. The first 13 rows are the systems of `star-map.json`, in the order of `systems` in `stars.json`. All others follow,
brightest first. It holds every star brighter than magnitude 7.5 seen from any of those systems.

Draw them as points, added to the picture, without depth. Per star:

    v          = star - eye                        light years: the eye is the place of the system you are in
    brightness = visual_light / dot(v, v) * 1064   1 = a star of magnitude 0
    b          = brightness * exposure
    size       = 0.85 * pow(max(2.3 * b, 1), 0.35)  radius in pixels on a screen 1080 pixels high; never below 0.8 real pixels
    color      = rgb * min(2.8 * b, 1.2)           a faint star is dim, a bright one is full and grows wider
    position   = projection * view rotation * v    no camera position: only the direction counts

- Move the eye from system to system and the constellations shift by themselves. Skip the star you are at (`index` in `stars.json`): it is the sun there.
- Between stars, while traveling faster than light, the same lines give the streaming star field: near stars pass, far ones stay.
- Draw each star as a plain disk with one soft pixel at its edge, `clamp(radius + 0.5 - distance to its middle, 0, 1)`, with no halo, spikes or bloom. Bright stars stand out by size, brightness and color
  alone: radius 0.85 for faint ones, about 1.1 pixels at magnitude 0 and 1.7 at -1.5. Exposure 0.8 looks right next to the band at 0.7 (`.hdr` and `.exr`: 0.24).
- Let no color go far above 1: a brighter disk gets hard, jagged edges, because its soft pixels turn white too.
- After a change to `star-map.json`, run `python ../tools/run_blender.py --python build_sky.py stars`. The other stars keep their places, except
  those within 3.2 light years of a system, which are left out.

## The band

A full sphere (equirectangular) that wraps without a seam. The middle of the picture looks along +x of the star map, toward the galaxy's core, and the picture
reads correctly from inside. For a direction `d` in star map axes: `u = 0.5 - atan(d.y, d.x) / 2pi`, `v = 0.5 - asin(d.z) / pi` with v = 0 at the top.
Draw it first, behind the stars, turned with the camera and never moved: nothing in it is near enough to shift within settled space.
Sample it without mipmaps, or the line where u jumps from 1 to 0 shows. In the `.exr` and `.hdr`, 1 is the brightest star cloud.

## Nebulae to fly into

`emission` (a star nursery with a hollow blown into it), `reflection` (blue dust in streaks), `dark` (pillars that hide the stars) and `remnant` (the torn shell of a
dead star). Each fills a cube, 24 km wide unless you scale it, about 120 times the length of a 200 m starship.

**How large to make one.** Real nebulae are light years across: the Crab, a remnant, about 11, the Orion Nebula, a star nursery, about 24, and a light year is 9.5 million million km. They are also so thin
that a ship inside would see almost nothing of the gas around it. A game shrinks them and makes them dense, so that you can cross one in about a minute, lose a
pursuer in it and see it move past. At 24 km, crossing one takes 48 seconds at 500 m/s.

The shape and the brightness stay the same at any size, as every density is per cube edge. For a grand one, use **1,000 km**:
- Set the size to 1,000,000 m and `#define NEBULA_LARGE` before the shader. It adds two finer layers of detail near the eye, down to wisps of about 1 km, and short steps to show them. Without it, the gas
  around the ship is a smooth blur that hardly seems to move.
- Let ships cross it at 5 to 20 km/s, or 33 minutes become a wait. At 500 m/s only the nearest wisps pass.
- Gas no longer hides a ship that is close: a few hundred km of it do what a few km do in the small one. For hide and seek, use the small size.
- `tools/sky_view/?km=1000` shows it. Inside, it takes up to twice as long to draw: see the costs below.

| File, for each nebula | Size | Texture |
|---|---|---|
| `<name>_gas.raw`, `<name>_dust.raw` | 16 MiB each | 256 x 256 x 256, one byte each. Put both into one two-channel 3D texture: red = gas, green = dust |
| `<name>_light.raw` | 8 MiB | 128 x 128 x 128, four bytes: light color, and the gap to the nearest gas, which lets the shader leap over empty space |
| `detail.raw` (shared by all) | 4 MiB | 128 x 128 x 128, two bytes, repeats without a seam; needs mipmaps |
| `<name>_atlas.png`, `<name>_light_atlas.png`, `detail_atlas.png` | 1 to 9 MiB | the same data as flat pictures, one tile per slice, for engines that cannot read raw 3D data |
| `<name>_far.png` | 5 to 8 MiB | 2048 x 2048: the nebula alone, seen from +Z, for the sky: ordinary transparency, unlit, sRGB |

No header: x runs fastest, then y, then z. Load everything as plain data, not sRGB. Uncompressed, one nebula takes 40 MiB of graphics memory, plus 5 for the shared detail.

**Drawing one**
1. Draw the sky and all solid things in high range, with depth.
2. Draw a full-screen pass at half the width and height with `nebula()` from `nebula.glsl`. It needs the line of sight and the distance to the
   nearest solid thing, both divided by the nebula's size. Solid things then sink into the gas softly.
3. Put it over the picture: `rgb + a * picture`. Blur it slightly while enlarging (3 x 3 neighbors), and trust only neighbors at a depth like the
   pixel's own, so that ships keep sharp edges. `join` in `tools/sky_view/sky.js` does this.
4. Add the nebula's own stars (`stars` in `volumes.json`) as plain disks, dimmed with `nebulaBetween()`, then tone mapping. They need no glow of
   their own: `<name>_light.raw` already holds their light on the gas around them.

**Lighting solid things inside.** Average `<name>_light.raw` at some places around the ship and use it as ambient light (`glowAt` in `sky.js`), plus a directional light from the
nearest star in the list.

**Far away**
- Farther than about one cube away, switch to the cheap version: `#define NEBULA_CHEAP` before the file. It costs a fifth or less and needs no detail texture.
- When it fills little of the screen, draw the cheap version into a small texture, show that on a card that faces the camera, and draw it again only
  when the view direction has turned by about a degree. (Not tried in the sky view.)
- As part of the sky, light years away, use `<name>_far.png`. Blend it in linear light, as engines do by default: blended in sRGB it looks too dark and thin. The nebula's own stars are not in it.

**Cost**, in milliseconds on an RTX 4070 at 2560 x 1440 with the pass at half size (other programs were using the card too):

| | From outside | At the edge | Inside | Cheap version, from outside |
|---|---|---|---|---|
| `emission` | 0.7 | 2.6 | 2.9 | 0.14 |
| `reflection` | 1.0 | 5.2 | 5.2 | 0.18 |
| `dark` | 1.4 | 2.4 | 3.1 | 0.11 |
| `remnant` | 1.7 | 4.5 | 3.6 | 0.17 |

Putting it over the picture adds 0.15. At 1,000 km with `NEBULA_LARGE`: 0.6 to 1.7 from outside, 2.4 to 5.2 at the edge, 1.8 to 7.2 inside.

- To save time, lower `NEBULA_STEPS_MAX` and raise `NEBULA_STEP_MIN`, or set `uNearDetail` to 0. With time to spare, draw the pass at 0.6 to 0.7 of the size.
- If your engine has temporal anti-aliasing, add a changing number to the jitter each frame. Without it, keep the jitter still, as it is.

The older `<name>_sky.png` and `<name>_flythrough.glb` in `shared/nebulae/` still work, but they show different clouds: don't mix the two sets for one nebula.
