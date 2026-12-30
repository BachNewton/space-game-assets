# Review: shared space assets

**Verdict: a strong set, not finished yet.** The remnant and dark nebulae, the asteroid field and the wreckage are believable and good enough for all eleven cultures. Seven things need fixing first: the shield hit, the framing of the films, one sky, two rocks, and collision in two places.

"Test" means my own Blender renders and measurements of the delivered files. I didn't run `check_assets.py`. `check_set.py` lists no files needing fixes; its MISSING lines don't apply here.

## MUST FIX

1. **`shield_impact.glb`: the mesh doesn't look like a shield being hit.** It opens into a thick, lumpy tire with a hole in the middle, then a thin ring of separate overlapping plates. From the side it is a floating hoop. Seen in `explosion_shield_impact.png` (top row, frames 3-5) and in a test from the side at 30, 50 and 70% of the clip. *Good:* a thin, continuous ripple that hugs the shield, brightest at the impact and fading outward, like the sprite sheet, which is much better.
2. **`video/explosion_shield_impact.mp4` shows the combination the README forbids.** It plays the mesh and the sheet together, and from about 0.6 s the two rings visibly separate on the right. *Good:* film one of them, after fixing item 1.
3. **All four films, and `explosion_shield_impact.png`, crop the subject.** The blast runs off the top and bottom from about the middle of every film. In the picture, the last two frames are cut off at the right. This breaks guide section 12. *Good:* pull the camera back until the widest frame fits with a margin.
4. **`reflection_sky.png`: the nebula is sliced off along a clean curve.** The right side ends in a hard arc, as if seen through a round window, with a fainter one on the left. Seen by opening the sky itself, around x 2350-2650, y 550-1350. `nebula_reflection.png` is framed too tightly to show it. *Good:* gas that thins out in uneven wisps, like `emission`.
5. **`mined_out`: the pit wall is smeared.** The lower wall and right rim are covered in long blurred streaks, and shadow edges on the terraces are saw-toothed. This is the set's showpiece, and it shows from a distance. Seen in `mined_out.png` (bottom and left) and in a test of the whole rock. *Good:* project the texture separately onto steep faces, or give the pit its own UVs and tiling rock material, as the tunnel has.
6. **`metal_nugget`: the dimples look like holes torn in paper.** They are flat, plain brown patches with sharp ragged edges against shiny metal, and a few overlap like loose flaps. Seen in tests from front and back. *Good:* smooth, rounded thumbprints like a real iron meteorite, with the metal and its shine continuing into them.
7. **Collision doesn't match what the player sees.**
   - `rocky_giant` has one hull. The invisible wall stands a median 37 m off the surface, over 100 m in the deepest 5% of places, and 171 m at worst. `ice_comet` (up to 91 m) and `rocky_potato` (up to 48 m) have the same problem. A ship skimming the surface or entering a crater hits nothing visible. *Good:* several convex hulls for each of these three.
   - The `mined_out` crane crosses the approach about 20-27 m outside `Tunnel_Entry_01` and has no collision, so ships pass through it. Rays that hit the crane hit no collision node. *Good:* a few boxes for the crane, or a README line saying it is missing. The tunnel itself is clear: a 12 m wide craft fits all the way through.

## NICE TO HAVE

- **`ship_destroyed`, `system_blast`, `hit_small`:** the timing is good, especially the small blasts running along the ship before the main one. But the main fireball is a nearly perfect ball with a furry edge, and all three look alike. A lopsided burst, a few long jets and larger pieces of ship would make the 350 m one feel like a ship dying. Its fragments are plain faceted chips; the `debris/` pieces are far better.
- **`metal_cleft`:** streaked texture inside the split, visible from close up and faintly from mid-distance (test).
- **`rocky_giant`:** a cluster of small, equal, sharp-rimmed craters looks stamped on (`asteroids.png`, top right; `asteroid_field.png`). Vary the size and wear down the rims.
- **`mined_out` tunnel:** convincing from inside, with ribs, a rail and rough bored rock. Every lamp is dead, so without a ship's light it is black. One or two still flickering would add mood and guide the player.
- **`emission_flythrough`:** holds up from outside, at the edge, in the core and looking out the far side, with no card edges. Two flaws: dark speckles beside the bright core, and stars that are flat white discs without bloom. A soft glow texture on the stars would remove the need for it.
- **`dark_sky.png`:** a regular ripple, like fish scales, on the bright top of the pillar. Visible in `nebula_dark.png` at the top.
- **`contact_binary.png`:** too dark for a showcase; the shadow side disappears.

## Left alone because it works

Debris from front and back: real thickness, frames and pipes behind the plates, soot that fades outward. The back of every rock I turned around. Detail levels: at their switching distances the shape error is only a few pixels. Mining gear touches the rock, with no floating parts found.

## Five best pictures

1. `nebula_remnant.png`
2. `nebula_dark.png`
3. `mined_out_tunnel.png`
4. `debris_cluster.png`
5. `asteroid_field.png`
