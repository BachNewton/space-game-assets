# Plants

Trees and plants for ships, stations, city quarters and nature areas, grown by one procedure. What they must live up to is in `universe-guide.md`, section 21; how much of nature each culture wants around it is in section 30.

| File | Shapes | What |
|---|---|---|
| `elm/elm.glb` | `elm_a`, `elm_b`, `elm_c`, `elm_young` | Field elms of 7 to 15 years from the garden beds of human stations, pruned to let people walk beneath them. 5.3, 4.8, 4.9 and 3.4 m high |
| `aspidistra/aspidistra.glb` | `aspidistra_a`, `_b`, `_small` | Long upright leaves, 0.75, 0.6 and 0.45 m high. Lives in poor light |
| `lily/lily.glb` | `lily_a`, `_b`, `_small` | Spathiphyllum: arching leaves and white flowers, 0.5, 0.35 and 0.25 m high. The first to hang when nobody waters |
| `pothos/pothos.glb` | `pothos_a`, `_b`, `_hang` | Climber with heart-shaped, marbled leaves. Two on a wire, 1.2 and 1.1 m high; one that hangs 0.55 m down over an edge |

**Why an elm:** a disease took nearly all of Earth's elms. The ones aboard come from the few that lived, and are kept on many stations so that no single blight can reach them all.

## In an engine

- Meters, Y up. Each shape is a node of its own below the root. Its **origin is where the plant leaves the soil**; its translation only keeps the shapes apart in the file, so set it to zero.
- **One file for each kind, with all its shapes.** They share their pictures, so a game loads them once, and the file is complete on its own: glTF pictures outside the file get lost when it is moved or checked.
- A tree is `<shape>` with `<shape>_Wood`, `<shape>_Leaves` (two draw calls) and the convex `Collision_<shape>_01` and `_02`. Branches have no collision. A small plant is `<shape>_<state>` with `<shape>_<state>_Leaves`: one draw call, no collision.
- **States** are `fresh`, `thirsty` and `dead`: the same plant with the same leaves. They are nodes to switch and not shape keys, because leaves also change color and fall, and every engine can switch nodes.
- **Soil.** `_small` shapes fit a pot with 0.085 m of soil around the stem; what grows beyond hangs down. The other shapes expect soil to both sides and 0.20 m to the front. Shapes other than trees look toward +Z and have their back (a wall, a window) at -Z.
- `pothos_a` climbs a wire at x 0.07, z -0.136 and grows only toward +X. `pothos_b` has its wire at x 0.03, z -0.126. The wire (radius 1.6 mm) is not in the file.
- **Leaves** use `alphaMode` MASK with a cutoff of 0.5 and are two-sided. Mipmaps of the cut-out thin leaves out with distance: keep the covered share the same in each mipmap ("preserve coverage"), or use alpha to coverage.
- **Light through leaves** is in `KHR_materials_diffuse_transmission`. Engines that don't know it find the same in the material's `extras`:

| `extras` | Meaning |
|---|---|
| `through`, `through_color` | The share of light that comes out on the other side, and the color it is multiplied with, over the leaf's own. May be above 1 |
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

### Lighter versions

Trees have `_LOD1`, `_LOD2` and `_LOD3` beside the full file, with the same shape nodes and no collision. Switch below 30, 8 and 2% of the screen's height. `_LOD3` is pictures on crossed cards: it has only `<shape>_Leaves`. Plants that stay inside a room have none.

## How one is made

    python leaf.py elm                 the leaves, in one picture       (kinds without wood: python blade.py lily)
    python bark.py elm                 the bark of stem, limbs and twigs, and moss
    python mesh.py elm                 the model with all shapes        (kinds without wood: python herb.py lily)
    python lighter.py elm              its lighter versions, each measured against the full one
    python count.py elm/elm.glb elm_a  triangles, draw calls, memory and overdraw of one shape
    python ../tools/run_blender.py shoot.py elm/elm.glb elm_a <out folder> [--views far,near,up,bark,leaf,whole,foot]
    python ../tools/run_blender.py shoot_pots.py table <out.png> lily_small_fresh=0,0      small plants on a table, or in a real room

Everything but the pictures of the last steps is plain Python (NumPy, SciPy, Pillow). The same seed gives the same plant.

- `kinds.py` holds what makes a kind: numbers only. `SHAPES` lists each plant with its seed, its age and where its light comes from. **A new kind is a new set of numbers.**
- `grow.py` grows a tree bud by bud, year by year. Light decides which branches are fed and which die; a gardener raises the crown, thins it and cuts it back. `mesh.py` gives it a skin: leaves and twigs within reach have more triangles than those above.
- `herb.py` grows clumps and vines. Each leaf bends under its own weight, and less water makes it less stiff.
- `bark.py`, `leaf.py` and `blade.py` paint; `paint.py` holds the noise they share. `look.py` shows the materials in Blender as an engine should.
