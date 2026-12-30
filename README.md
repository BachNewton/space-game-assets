# space-game-assets

3D models, art and animations for a non-commercial space game. Thirteen cultures, each with a ship, small craft,
station, crew, equipment, home system and capital city, plus robots, androids, civilian ships, asteroids, nebulae and
explosions. Assets only, for any engine: glTF (`.glb`), in meters.

## What is where

| Folder | Holds |
|---|---|
| `common-resolve`, `open-horizon` and eleven more | one culture each |
| `made-people`, `civilian-ships`, `shared` | robots and androids, civilian ships, space itself |
| `tools` | shared builders: heads, movement, people kits, star systems, cities, films, showcase |
| `early-designs` | designs that were passed over. The human officers are still built from `crescent-ship` |

Start with `universe-guide.md` (the rules every set follows), `people-kits.md` (how to assemble a random crew) and
`shared/ground/README.md` (the shader that keeps worlds sharp from low orbit).

## What Git holds, and what it doesn't

Git holds the scripts, specs, data and notes. Models, Blender files, pictures and films are ignored: they are
gigabytes, and Git would keep every old version forever. **Keep a copy of the finished models somewhere else. Don't
count on rebuilding them all.**

What a test on 30 December 2026 showed, rebuilding 35 models with their scripts:

- 27 came out byte for byte identical. Seven had the same meshes, triangle counts and sizes but different bytes. One ship
  differed by a single triangle.
- A character script gives only part of the finished file. `tools/movement.py` must run after it, and heads, people kits
  and hand nodes have their own steps.
- `common-resolve/build_shuttle.py` exports the craft, then stops with an error while setting up its pictures.
- Not tested: worlds, cities, people kits, interiors, damage, pictures and films. No script rebuilds everything in order.

## Building

Needs Windows, Blender 4.5, Python 3.12 with NumPy and Pillow, and ffmpeg for films. Always go through the queue, which
keeps the computer usable:

    python tools/run_blender.py <script.py> [arguments]

The options for each script are at the top of that script.

Human-shaped bodies come from MakeHuman's base mesh, which isn't in Git. Unpack into `tools/makehuman/`:

| Download | Goes in |
|---|---|
| `mpfb2-latest.zip` (MPFB for Blender) | `blender/extensions/user_default/mpfb` |
| `makehuman_system_assets_cc0.zip`, `visemes02.zip`, `faceunits01.zip` | `assets` |

They come from the MakeHuman community site. A newer MPFB may change the bodies, so keep the original zips.
