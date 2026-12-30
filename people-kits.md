# People kits: filling a ship without look-alikes

Every culture has one or more `people-kit/` folders:

- `<name>_kit.glb`: every part, on one skeleton, with all the clips. Show the parts one person needs and leave the rest out.
- `kit.json`: what exists, what fits with what, how often, and which colors.
- `colors/<tone>_<hair color>.png`: small pictures for the head. Swapping the picture changes skin, hair and brows together.
- `people.json`: ready-rolled example people, if you'd rather not roll your own.

`tools/people_roll.py` is the reference randomizer: plain Python, about 100 lines, easy to port. `crew()` also avoids look-alikes by rolling 12
candidates and keeping the one least like those already aboard. **Store the seed or the rolled record, not the model**, so the same person is there next time.

## Putting one person together
1. **Body**: `Body_<outfit>`. Nothing underneath it; hands are part of it.
2. **Rank**: `Rank_<outfit>_1` up to the person's rank, if the outfit has ranks.
3. **Head**: `Face_<face>`, then `Hair_<style>_<face>` and `Extra_<extra>_<face>`. Hair and extras are fitted to each face, so the names must match.
4. **Gear**: `Gear_<name>`. A hat with `hides_hair` swaps the haircut for its `hair_under`. Two things with the same `slot` never go together; `not_with`, `not_hair` and `no_hat` list pairs that don't fit.
5. **Colors**: head parts take the picture for the tone and hair color. The `Skin` material (hands) takes that tone's `skin_linear`. Cloth materials named in `dyes` take a `dye_colors` value. All are linear RGB.
6. **Build**: set the morph targets `Slim`, `Broad`, `Curvy`, `Belly` to the same values on the body, rank and gear. Slim and Broad are opposites; use one.
7. **Height**: scale the whole person, usually .93 to 1.07. Footsteps scale with it, so scale walking speed too.
8. **Voice and face**: the 27 morph targets are on the face, and hair and extras have the ones that move them. Drive all three together.

The vacuum suits come with their own heads. Don't put a kit head in a helmet without checking the fit; if you do, use hair marked `under_helmet`, or none.
Some kits have numbered or personal marks (the Stelk field jackets, for one): hand each out once within a team instead of rolling it. Merge a person's parts into one mesh when crowds get large.
Take packs off anyone who sits down: they would cut into the chair back. Long coats, aprons and skirts are stiff in the lap, so give seated people a short outfit.
The clip `Console` seats some species and stands others: play it only at a console.

## Things in their hands
Every person has `Hand_L` and `Hand_R`, empty nodes on the hand bones. Put an item under one so that the item's `Grip_Main` lands exactly on it; both use the same frame.
Two-handed items also have `Grip_Off`: bring the other hand there with your engine's hand IK. If a rebuilt character has lost the nodes, `tools/kit_sockets.py` puts them back.

## Exceptions
- **The Joined** have three kits, one per body type; mix all three in one crew.
- **The Kesh** share one face, build and height. Paint, scars, role color, headwear and patches tell them apart.
- **The Tenders** (robots) use the same fields differently: `skin_tones` is the paint, `hair` the handle, limbs are gear, and `always_one_of` lists the slots nobody may lack.
  Those with `rolls` legs move without stepping: play `Idle` and slide the model.
- **Specialists** such as a ship's First or the Oshene Readers are left out of the random groups. Place them by hand.
