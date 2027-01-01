# Shared space assets

Used by every culture. Assets only, no game code. Meters; glTF axes (Y up). Built with Blender 4.5.

## What is here

| Folder | Files | Triangles | Size each |
|---|---|---|---|
| `asteroids/` | 14 `.glb` with collision, and lighter versions of each | 8,112-57,062 | 2.0-12.5 MB |
| `asteroid_field.json` | sample layout of 295 rocks | | |
| `sky/` | the real stars, the galaxy's band, and the nebula shader | | [its own guide](sky/README.md) |
| `nebulae/volumes/` | 4 nebulae to fly through, as 3D data | | 40 MiB each, or 6-10 MiB as `_atlas.png` |
| `nebulae/` | 4 `_sky.png` (4096x2048) and 4 `_flythrough.glb` of soft cards | 4,248-7,560 | 9.2-12.4 MB per .glb |
| `explosions/` | 4 `.glb`, 4 `_sheet.png`, `explosions.json` | 1,456-44,316 | 1.8-6.0 MB per .glb |
| `debris/` | 18 `.glb` with collision | 160-9,340 | 1.1-3.2 MB |
| `renders/`, `video/` | pictures of every group, one film per explosion | | |

## Asteroids

| Rock | Length | | Metal, ice, carbon | Length |
|---|---|---|---|---|
| `rocky_boulder` | 5 m | | `metal_nugget` | 8 m |
| `rocky_slab` | 28 m | | `metal_cleft` | 139 m |
| `rocky_shard` | 90 m | | `metal_giant` | 900 m |
| `rocky_potato` | 422 m | | `ice_shard` | 15 m |
| `rocky_giant` | 2,009 m | | `ice_comet` | 1,199 m |
| `contact_binary` (two bodies touching) | 699 m | | `carbon_rubble` | 60 m |
| `mined_out` (terraces, a tunnel, gear) | 351 m | | `carbon_top` | 500 m |

- Nodes: `<name>` and `Collision_<name>_nn`. One texture set: color, normal, occlusion/roughness/metal.
- Lighter versions are files beside it: show `<name>_LOD1.glb` when the rock fills less than 30% of the screen's height, `_LOD2` below 8% and `_LOD3`, a shape of 60 to 150 triangles, below 2%. They have no collision.
- Collision is a set of convex pieces that follow the ground (7 to 250 per rock). Load them as one static or compound body, and never merge them into one hull: that would put an invisible wall over every crater and close the tunnel. They can still bridge small craters on the big rocks, so for landing or flying meters from the ground, use the full model or LOD1 as a static triangle collider instead, if your engine allows it.
- `mined_out`: the 192 m tunnel has a 15 m radius. `Tunnel_Entry_01` and `_02` mark its mouths. Every rib has a lit lamp with a point light, `Tunnel_Lamp_nn` (glTF `KHR_lights_punctual`). If your importer skips lights, put one at each of those nodes. `Mining_Gear` has 21,904 triangles; the lighter versions hold a plainer copy of it. The crane, drill rigs, cabin and ore bins have their own boxes, `Collision_mined_out_gear_nn`; lamp posts and anchors have none.
- Close to the big rocks (a few meters away), add a tiling detail normal map in the engine: one texture covers the whole body.
- `asteroid_field.json` gives position, rotation (quaternion x, y, z, w), scale, spin axis and spin speed. Use instancing.

## Nebulae: `emission`, `reflection`, `dark`, `remnant`

- To fly through one, use the volumes in `nebulae/volumes/`, drawn with `sky/nebula.glsl`. [The guide](sky/README.md) has the sizes, the drawing and the cost. They show different clouds from the two files below, which suit an engine or a device without 3D textures.
- `_sky.png` is a full sphere (equirectangular, sRGB). It wraps without a seam. Draw it unlit, behind everything.
- `_flythrough.glb` is a cloud 12 km across, made of 59-62 soft cards (`Card_nn`) and its own stars (`Star_nn`; the `dark` one has none). Scale it freely.
- **Turn every card to face the camera each frame**, or they show as flat sheets from the side. Draw them unlit, alpha blended, sorted back to front, without writing depth, and fade each one out as the camera comes within about half its width.
- Show all of it without bloom.

## Explosions

| Name | Radius | Seconds | Triangles | Sheet |
|---|---|---|---|---|
| `hit_small` | 5 m | 0.9 | 1,456 | 2048 px |
| `system_blast` | 30 m | 1.8 | 3,376 | 4096 px |
| `ship_destroyed` | 350 m | 3.6 | 6,052 | 4096 px |
| `shield_impact` | 14 m | 1.1 | 44,316 (about 2,500 visible at once) | 4096 px |

- Every `.glb` has one clip, `Explode`. Play it once; every part has shrunk to nothing by the end. The clip starts 1/30 s in.
- Every sheet is 8 by 8 frames, top left first, reading right then down, with straight alpha. `explosions.json` has frame rate, width in meters, and a suggested light.
- The sheet alone is enough far away. Up close, play the mesh and the sheet together, as in the films. For `shield_impact`, play one or the other, because they show the same light; its film shows the mesh.
- `shield_impact` is pale blue so that each culture can tint it. Its ripples lie on a shield with a curvature radius of 34 m, struck at the origin; +Z (glTF) faces the shooter. Scale the whole node for a larger shield. It steps through dimmer copies to fade, so keep its STEP keys.
- They are for vacuum: gas flies straight out and fades, with no smoke and no rising flame.

## Debris

`hull_plate_large`, `hull_plate_window`, `hull_edge`, `deck_section`, `beam_bent`, `truss_broken`, `pipe_burst`, `pipe_cluster`, `panel_buckled`, `radiator_fragment`, `cable_tangle`, `engine_bell`, `bulkhead_hatch`, `tank_ruptured`, `frame_segment`, and small `shard_plate`, `shard_strut`, `shard_pipe`. 0.4 to 11 m across at their real size.

- Collision nodes are convex. The soot is in the vertex colors, which multiply the base color. Each piece has lighter versions, `_LOD1` to `_LOD3`, for the same sizes on the screen as the asteroids.

## Rebuilding

`python ..\tools\run_blender.py build_asteroids.py` (also `build_nebulae.py`, `build_explosions.py`, `build_debris.py`). `--only a,b` picks items and `--draft` is quick. `check_assets.py` loads every file again and checks it. Then run `python ..\tools\lod.py asteroids debris` to make the lighter versions anew.
