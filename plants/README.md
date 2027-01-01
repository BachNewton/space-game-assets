# Plants

Trees and plants for ships, stations, city quarters and nature areas, grown by one procedure. What they must live up to is in `universe-guide.md`, section 21.

| Model | What | Height | Triangles |
|---|---|---|---|
| `elm/elm_a.glb` | A field elm of 15 years in a garden bed of the human station Open Door, pruned to let people walk beneath it | 5.5 m | about 126,000 |

**Why an elm:** a disease took nearly all of Earth's elms. The ones aboard come from the few that lived, and are kept on many stations so that no single blight can reach them all.

## In an engine

- Meters, Y up. The origin is the foot of the stem at soil level; the foot goes 0.06 m below it, so let the soil cover that.
- **Two draw calls**: `Wood` and `Leaves`. All shapes of a kind share the same pictures (`textures/<kind>_…`), so load them once.
- `Collision_Trunk_01` and `_02` are convex. Branches have none.
- **Leaves** use `alphaMode` MASK with a cutoff of 0.5 and are two-sided. Mipmaps of the cut-out thin leaves out with distance: keep the covered share the same in each mipmap ("preserve coverage"), or use alpha to coverage.
- **Light through leaves** is in `KHR_materials_diffuse_transmission`. Engines that don't know it find the same in the material's `extras`:

| `extras` | Meaning |
|---|---|
| `through`, `through_color` | The share of light that comes out on the other side, and the color it is multiplied with, over the leaf's own |
| `back_color_factor`, `back_roughness` | The back of a leaf: multiply its color by this, and use this roughness |

### Vertex colors

| | Red | Green | Blue | Alpha |
|---|---|---|---|---|
| `COLOR_0` | Tint, multiplied with the color picture, as glTF asks | | | 1 |
| `COLOR_1`, for the wind | How far the **stem** sways: 0 at the foot, 1 at the top | How far the **branch** sways on top of that: 0 at the stem, 1 at 2.5 m along it | A time offset, the same for everything on one limb | How far the **leaf** flutters: 0 at its stem and on all wood, 1 at its tip |

More means looser: stiffness is 1 minus the value. A start for an air system indoors, in meters, with `t` in seconds and `w` from 0 (still) to 1 (a storm outdoors):

    offset  = wind * w * 0.25 * red   * sin(t * 1.1)
    offset += wind * w * 0.35 * green * sin(t * 1.9 + blue * 6.28)
    offset += normal * w * 0.03 * alpha * sin(t * 9 + blue * 6.28 + dot(position, 7))

Indoors `w` is 0.02 to 0.08. Importers that read only one set of vertex colors must be told to keep `COLOR_1`.

## How one is made

    python leaf.py elm                 the leaves, in one picture
    python bark.py elm                 the bark of stem, limbs and twigs, and healed cuts
    python grow.py elm_a [out.png]     only the growth, with numbers for each year and a sketch
    python mesh.py elm_a               the model, elm/elm_a.glb
    python count.py elm/elm_a.glb      triangles, draw calls, memory and overdraw
    python ../tools/run_blender.py shoot.py elm/elm_a.glb <out folder> [--views far,near,up,bark,leaf,whole,foot,cut]

Everything but the pictures of the last step is plain Python (NumPy, SciPy, Pillow). The same seed gives the same plant.

- `kinds.py` holds what makes a kind: numbers only. `SHAPES` lists each plant with its seed, its age and where its light comes from. **A new kind is a new set of numbers.**
- `grow.py` grows it bud by bud, year by year. Light decides which branches are fed and which die; a gardener raises the crown, thins it and cuts it back.
- `mesh.py` gives it a skin. Leaves and twigs that hang within reach have more triangles than those above.
- `bark.py` and `leaf.py` paint. `paint.py` holds the noise they share.
