# space-game-assets

Models, art and animations for a non-commercial space game: assets only, no game code, for any engine. Read `README.md` first, then
`universe-guide.md` before making anything. It holds the style, the scale and how the cultures get along.

## After adding or changing an asset

1. **Put it on the showcase site.** Run `python tools/showcase/publish.py --check`. If it lists anything, run
   `python tools/showcase/publish.py`, then open the live page and look at what you added.
2. **Commit and push** the scripts and notes. Models, pictures and films are ignored by Git.
3. **At a milestone**, save the models themselves with `python tools/release.py v<next number>`. It is the only remote copy that
   holds everything needed to continue, so don't skip it for long.

New models and pictures in a culture's folder appear on the site by themselves. These need a hand:

- A new culture: a line in `SETS` in `tools/showcase/data.py`, and its star and relations in `star-map.json`.
- A new kind of film: its name in `tools/showcase/build.py`.
- A new kind of folder: a line in `describe()` in `tools/showcase/models.py`, so it gets the right group and view.
- Something engineers must know: `NOTES` in `tools/showcase/data.py`.

## Rules

- **Hosting must stay free.** Never use Cloudflare R2, a paid plan or anything that can bill. If a free limit is reached, stop and ask.
- Everything released or published is public. Keep personal details, local paths and secrets out of files, names and pictures.
- Run Blender only through `tools/run_blender.py`.
- The site plays its motion for everyone, on purpose. Don't add reduced-motion checks.
