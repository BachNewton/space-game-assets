# space-game-assets

**Building a game with these assets?** Read [building-a-game.md](building-a-game.md): what to load, in which order, and how to check it. The rest of this file is for changing the assets.

**How the game plays** stands in [game-design.md](game-design.md), decided by Kyle. It counts over every other guide.

**The engineers are reached through [issues in their repo](https://github.com/fore5fire/stellar-engine/issues).** That is the only channel, and the only place where our needs are written down.

- **Ask for an ability, never for our game.** The engine has to stay independent of our mechanics and could carry another game: it makes things possible, and we decide by content and rules what happens with them. So an issue asks for "conversations whose form we can design" and not for our four tones.
  Each says what we need, why, what stays with us, and when it is done. Our own mechanics, rules, stories and names appear only under "Example from our game", in two or three sentences, to show why we ask.
- **Say what should be possible and why, never how to build it.** These are product requirements with a clear design intent. No formats, file names, technology or structure of the code: that is up to the engineers.
- Look through the issues before adding one, and keep them true: rewrite or close what the design has overtaken, and answer questions there.
- Each carries a type and a priority (1 the small sandbox, 2 next, 3 later), as labels where we may set them, otherwise in its first lines.
- Posted with the `BachNewton` account, and opening with `_🤖 Written by Claude for Kyle_`.

**Assets for the small sandbox come first,** and those for stories later. The list is at the top of `asset-list.md`.

**The goal: this repo provides every asset that a space game needs.** Engineers build the engine and plug these in; they create nothing
of their own. `asset-list.md` lists what is ready and what is missing. Keep it up to date.

Models, art and animations for a non-commercial space game: assets only, no game code, for any engine. Read `README.md` first, then
`universe-guide.md` before making anything. It holds the style, the scale and how the cultures get along. Before writing any quest, conversation or scene, read
`story-guide.md` and `story-lenses.md`.

## After adding or changing an asset

1. **Finish the models**: `python tools/finish.py <file or folder>`. It gives each one the clips that its kind must have and parts
   surfaces that would flicker. It also checks that old wiring still works. Publishing and releasing stop if a model fails any check.
2. **Make its lighter versions**, for models that come in numbers or show from afar: `python tools/lod.py <file or folder>`. It compares
   them with the full model; look at the pictures it makes. For ships and stations, `--view` shows both as a player sees them, 2 and 20 km away. Do it after `finish.py`: any later
   change to the shape, paint or movement makes them out of date. Only markers, collision and lamps don't. It also looks for holes in them,
   and publishing and releasing stop when a version has one that can be seen.
3. **Look at it on the site's pages, on this computer**: `python tools/showcase/models.py`, `python tools/showcase/web.py --local`, then `python tools/showcase/serve.py`.
4. **Put it in the catalog**: `python tools/catalog.py --new <kind> <id>` for a new thing, then `python tools/catalog.py`. It is our inventory, and no format for the game
   (`catalog/README.md`). Names of things are written only there and on the site.
5. **Commit and push** the scripts, notes and `interface.json`. Models, pictures and films are ignored by Git.
6. **At a milestone**, release: `python tools/release.py v<next number>`. It saves the models themselves and updates the showcase site, which always
   shows the newest release and never changes in between. It is the only remote copy that holds everything needed to continue, so don't skip it for long.
   Then open the live page and look at what is new.

**Every change that an engine could notice also goes into `building-a-game.md` and `changes.md`, in the same commit**: a name, marker, clip, axis, file path, catalog
field, format or rule. `building-a-game.md` is the guide for the AI agents that build the game, and it goes out with every release. `python tools/game_guide.py` compares
it with the files and names the guides that changed since it was last read against them. Publishing and releasing stop when it is wrong.

New models and pictures in a culture's folder appear on the site by themselves. These need a hand:

- A new culture: a line in `SETS` in `tools/showcase/data.py`, its page colors in `LOOK` in `tools/showcase/pages.py`, and its star and relations in `star-map.json`.
- A new kind of folder: a line in `describe()` in `tools/showcase/models.py`, so it gets the right group and view.
- Something engineers must know: `NOTES` in `tools/showcase/data.py`.

## Rules

- **Nothing is final.** Until Kyle says otherwise, change, replace or drop anything in this repo, whenever that makes the game better:
  models, designs, guides and standards alike.
- **Wiring is free to change until a game uses these assets.** The wiring is what engineers connect to: file paths, node names, markers
  and what they mean (such as which way one points), bones, clips, face shapes, units and axes. Kyle has given full permission to change any of it, so
  make it as simple and consistent as possible now. A demo (the session "Space game project setup") loads an older release: tell it what changed. Once Kyle says that a game uses the assets,
  ask before each change that would break existing wiring. `tools/interface.py` catches lost names by comparing with `interface.json`,
  so none disappears by accident; record an intended change with its `--approved`.
- **Trade and mining are states of the world** that stories change, never amounts to gather, craft, sell or add up. **No choice in a story has a right answer,** and none is textbook good or evil. Both in `story-guide.md`.
- **The first draft of the story and of all names is Claude's.** It is a proof of concept to test. Decide, mark it `draft: true`, keep it easy to change, and don't ask Kyle story or naming questions.
- **No lore without a way to the player:** no filler, no textbook. What has none yet stays, but is flagged, and we owe it a story ("No lore without a way to the player" in `story-guide.md`).
- **Hosting must stay free.** Never use Cloudflare R2, a paid plan or anything that can bill. If a free limit is reached, stop and ask.
- Everything released or published is public. Keep personal details, local paths and secrets out of files, names and pictures.
- **No flickering surfaces.** Two surfaces of different materials never lie at the same depth: a stripe, panel, window or sign stands
  clear of what is behind it, or replaces it. In a build script, say what a part lies on and let `tools/layers.py` set the distance; never type one by
  hand. It also stops the build where the mistake is made. `tools/zfight.py` checks the finished file. Above 200,000 triangles it works on GitHub's runners (`tools/farm.py`).
- **Everything docks.** Every starship can connect to every other starship and dock at every space station: `docking-standard.md`.
- **Same kind, same clips.** Every ship has the clips of every other ship, and so on for each kind, under the same names. `MUST` in
  `tools/clips.py` is the list. A culture shows in how a clip moves, not in what it is called. Extras are welcome.
- **Run Blender only through `tools/run_blender.py`.** By default it uses as much of the computer as it can without saturating it and
  slowing everything else down. When Kyle needs the computer at the same time, throttle it: create an empty file `tools/slots/gentle`,
  and delete it when he is done. A file named `tools/slots/pause` keeps new runs from starting.
  Runs that render and bake nothing (building, converting, measuring) go with `--shape`: they have a line of their own and never wait
  for the graphics card, and go to our other computer when this one is busy. **Plain Python that computes for more than a moment goes the same way**: `--shape --python <script>`.
  Never start such a script directly, because then it stays here and nobody waits for it. Hold a turn only while something works. Long batches that nobody waits for go last: `LATER` in that file.
  It also hands work to other computers by itself: checks and long batches to GitHub's free runners, and checks, shapes and pictures to another computer of ours, when
  `tools/slots/remote` names one and it answers. Among the arguments, `--here` keeps a run here, `--there` sends it to our other computer, and `--farm` to GitHub.
  Everything on GitHub can be read by anyone; `tools/farm.py` says how to fetch results when whoever waited for them is gone.
- **Use the eGPU (an RTX 4070) when it is connected.** It is much faster, and Blender picks it by itself. Before a big batch, check
  that `Get-CimInstance Win32_VideoController` in PowerShell lists it; if not, ask Kyle to turn it on. Tell him when the renders are
  done and it can be unplugged.
- **Count the work, never time it.** The speed of this laptop varies, so seconds and milliseconds mislead. Judge cost, progress and lighter versions by what can be
  counted: triangles, draw calls, shaded pixels, texture samples and memory, models done of models planned.
- The site plays its motion for everyone, on purpose. Don't add reduced-motion checks.
