# Close-up ground: how worlds stay sharp from low orbit

Each world is a globe model with its own pictures, good from far away down to about one planet radius. Closer than that, a small
shader lays these 13 repeating pictures over it. Without the shader the globes still work, but they blur from low orbit.
The pictures in `renders/orbit/` and the `low_orbit.mp4` films use exactly this method. The working version is `tools/world_look.py`
(Blender nodes); nothing here has been tried in a game engine.

**Each picture**: 2048 x 2048, seamless, not sRGB (load as linear data). R,G = normal x,y; B = height; A = brightness, where 0.5 changes nothing.

**Each solid world also has** `bodies/<name>_ground.jpg` (linear, same layout as the globe's color picture), which says what grows where:
R = height with the shoreline at 0.5; G = forest or dark ground; B = sand or bright ground. The globe's main material names it in its
extras, with `kind`, `radius_km` and, on worlds with seas, the `shallow` and `shore` colors.

## Recipe, per pixel

    p     = position on the ball in object space, length 1
    near  = 1 when closer than 0.5 radii, fading to 0 at 2.2 radii (skip everything below when it is 0)
    s     = ground.R * 2 - 1                       height above the shore
    up    = smoothstep(.30, .62, s)                highland

    layer(name): tile = size_km * clamp(radius_km / 3000, .35, 1)          giants instead: size and relief * min(1.2, radius_km / 58000)
        a = triplanar(name, p * radius_km / tile)
        b = triplanar(name, rotated p * radius_km / tile * .217)           a second, larger copy hides the repeats
        height = relief_km / radius_km * (a.B + 2.2 * b.B)
        tone   = 1.25 * (a.A - .5) + (b.A - .5)

    height, tone = sum of the layers below, each times its weight
    color  = globe color * max(.05, 1 + 2 * near * tone)
    normal = globe normal, bent by the slope of `height`, times near       fade it out where the surface is seen edge-on

| Layer | Tile km | Relief km | Weight |
|---|---|---|---|
| mountains | 330 | 11 | land * up; lava worlds: up * .8 |
| forest | 120 | 1.6 | land * (1 - up) * G |
| dunes | 150 | 1.6 | land * (1 - up) * B; deserts too |
| hills | 190 | 3 | what is left of the land |
| snow | 170 | 1.5 | where the globe's color is nearly white |
| sea | 70 | .22 | water; roughness about .38, land .88 |
| craters | 420 | 9 | rock worlds 1; ice worlds .25 |
| ice | 380 | 4 | ice worlds 1 |
| lava | 240 | 4 | lava worlds 1; the glow shows only in the picture's deep cracks |
| streamers | 6000 | 17 | gas and ice giants 1 |
| clouds | 640 | 2.6 | the cloud shell; at 1500 km also on giants, .55 (gas) or .3 (ice) |
| granules | 60000 | 0 | stars |
| city | 95 | 0 | multiplies the night lights, so a town becomes streets |

- **Coast**: add the hills height to `s` before cutting land from water. That turns the globe's soft shoreline into bays and islands. Tint a thin band with `shallow` and `shore`.
- **Clouds**: add the clouds height to the shell's opacity before a smoothstep, so edges fray. First let the lookup into the globe's cloud picture stray with smooth noise (230 km at a wavelength of 620 km, plus 60 km at 170 km) and thin the opacity to .28 in patches about 260 km wide, or long streaks look like ropes. Shade the ground with the same picture looked up a little toward the sun (.006 radii). Hide the shell's back faces.
- **City lights** only where the sun is below the horizon: fade on dot(normal, sun) from .06 to -.10.
- **Air**: opacity depends on the viewing angle. `air_profile()` in `world_look.py` gives the curve. Tint it toward (1, .36, .12) at the edge of day.
- **Cost**: up to 7 layers of 2 triplanar lookups. On weaker machines use the two strongest layers per pixel, or drop the second copy.
- From far away (over 2 radii from the ground), run the globe's own normal map at .25, on ground and clouds alike. At full strength the mountains
  look like wrinkles. Bring it to 1 on the ground as you come closer.
- Up close, lower the globe's own normal map on giants (to .12) and clouds (.22), or its pixels show.
- These worlds are for looking at from orbit. They have no terrain to land on.
