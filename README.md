# space-game-assets

3D models, art and animations for a non-commercial space game. Thirteen cultures, each with a ship, small craft,
station, crew, equipment, home system and capital city, plus robots, androids, civilian ships, asteroids, nebulae and
explosions. For any engine: glTF (`.glb`), in meters.

**The goal:** every asset that the game needs is here. Engineers build the engine and plug these in, and make nothing of their own.
`asset-list.md` says what is ready and what is still to be made.

## Using these assets

Ask first: using any of this in a game or other project needs permission. `LICENSE.md` says how to ask and what is covered.

**Building the game?** `building-a-game.md` is the way in, for AI agents and people alike: what to load, in which order, and how to check it.

## What is where

| Folder | Holds |
|---|---|
| `common-resolve`, `open-horizon` and eleven more | one culture each |
| `made-people`, `civilian-ships`, `shared` | robots and androids, civilian ships, space itself |
| `floor-plans` | what is where inside each ship, as a file the game reads: see `interior-standard.md` |
| `tools` | shared builders: heads, movement, people kits, star systems, cities, films, showcase |

Start with `universe-guide.md` (the rules every set follows), `people-kits.md` (how to assemble a random crew) and
`shared/ground/README.md` (the shader that keeps worlds sharp from low orbit).

## What Git holds, and what it doesn't

Git holds the scripts, specs, data and notes. Models, Blender files, pictures and films are ignored: they are
gigabytes, and Git would keep every old version forever. Don't count on rebuilding them all: the finished models and
textures are saved as zips on this repo's **Releases** page, one per folder.

To restore them, unzip every file of the newest release into the root of this repo, for example:

    gh release download --dir downloads
    # then, in PowerShell:
    Get-ChildItem downloads/*.zip | ForEach-Object { python -m zipfile -e $_.FullName . }

`third-party-makehuman.zip` in the release holds the original MakeHuman downloads. Pictures, films and Blender files are
in neither place.

A release is a snapshot. After changing models, publish a new one: `python tools/release.py <version>`.

What a test on 30 December 2026 showed, rebuilding 35 models with their scripts:

- 27 came out byte for byte identical. Seven had the same meshes, triangle counts and sizes but different bytes. One ship
  differed by a single triangle.
- A character script gives only part of the finished file. `tools/movement.py` must run after it, and heads, people kits
  and hand nodes have their own steps. Every rebuilt model needs `tools/finish.py` last.
- `common-resolve/build_shuttle.py` exports the craft, then stops with an error while setting up its pictures.
- Not tested: worlds, cities, people kits, interiors, damage, pictures and films. No script rebuilds everything in order.

## Animation names

Assets of one kind share one set of clips: every ship has `Weapons_Deploy`, every person has `Greeting`, every station has
`Berth_01_Clamps_Close`. A game wires up each kind once. `animations.json` lists what each kind always has, and for every model its clips,
their length and whether they loop. Clips marked `extra` belong to that model alone.

## Showcase website

https://bachnewton.github.io/space-game-assets/ shows pictures and every model live in 3D.

The site shows the newest release: `tools/release.py` updates it. To see what has changed since then:

    python tools/showcase/publish.py --check

To look at the pages on this computer, run `models.py`, `web.py --local` and `serve.py` in `tools/showcase`.

GitHub Pages holds the pages and pictures. Models are on a Cloudflare Worker that only holds files, which costs nothing
on the free plan (20,000 files of 25 MiB; larger models are cut into pieces). None of it enters Git.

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

They come from the MakeHuman community site. A newer MPFB may change the bodies, so use the original zips from the release.
