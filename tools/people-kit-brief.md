# People kit: what every species' author makes

Goal: a game must be able to fill a ship, or an away mission, with people of your species who don't look like copies.
One file per species holds all the parts on one skeleton; the game picks parts at random. `people_roll.py` is the reference randomizer.

Working example: `common-resolve/people-kit/spec.json`. The full spec format is in the docstring of `people_kit.py`. Read both first.

## Make
1. `people-kit/spec.json` in your set, then build: `PYTHONUTF8=1 python <tools>/run_blender.py <tools>/people_kit.py <spec.json>` (about 90 s). It writes `<name>_kit.glb`, `kit.json`, `people.json` and `colors/`.
2. **Faces: at least 6, two of them old.** Vary head width, height, jaw, nose, mouth, eyes and brows clearly enough to tell apart from across a room, and keep everything that makes the species itself. Mix builds and both feminine and masculine looks.
3. **Hair: at least 6 styles** (or your species' equivalent: crests, fur, beads, frills, head wraps), with natural colors for the species, limited per skin tone where that matters. All its skin tones.
4. **Extras: 2 to 4** (markings, beards, jewelry, scars, spectacles), each with a chance and a slot.
5. **Outfits:** the crew uniform with role colors and ranks as your crew profile describes them, the three civilian outfits with 3 to 5 cloth colors each, and **one new field outfit** for away missions. Its shape must differ from the uniform (jacket, vest, wrap, boots...), and suit the home world and the culture's way of working.
6. **Gear: 3 to 5 pieces**, such as a pack, belt pouches, shoulder lamp, headset, hat or tool roll. Attach each to one bone. Hats need `hides_hair` and `hair_under`.
7. Groups: `crew`, `away_team` (field outfit plus gear) and `civilians`.

## Check
- No PROBLEM lines. A hand up to 2 cm off the kit skeleton is acceptable; say so.
- `people_view.py <people-kit> <out.png> group=... check`: fix TOUCHES lines, or keep the pair apart with `not_hair` (outfits) or `no_hat` (hair).
- Look at the pictures yourself, close up as well. Look for beards that read as a frown, hair floating or cutting in, bare scalp under hats, gaps at the neck, and gear sinking into bodies (try Broad and Belly builds). Also render `clip=Sit`, `clip=Run` and `clip=Talk`.
- `Mouth_Talk` must not be silent: `python <tools>/mouth_check.py <kit.glb>` must show a strength above 0.5 on every face.
- At most 40,000 triangles for a person with gear.

## Pictures, in your set's renders folder (light=1.6; use about 1.0 if pale skin washes out)
`67_people_crew.png` (24), `67_people_close.png` (12, close), `67_people_civilians.png` (14), `68_away_team.png` (6)

## Rules
Original designs only. Every Blender run goes through `run_blender.py`. No recursive deletes. Don't change the shared tools: if one is wrong, report exactly what and why. Leave the `66` pictures and `home-system` alone. Your report: what you made, what you checked, what is weak.
