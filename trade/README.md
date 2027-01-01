# Trade

What people carry between the stars, what they carry it in, and what they pay with. Meters, glTF, Y up, front along +Z (in Blender -Y), origin on the floor below
the middle. Prices, makers and texts are in `../catalog/`: kinds `good` (its `files.load` leads to the load), `currency`, `container` and `market`.

| Folder | What it holds |
|---|---|
| `goods/` | 39 goods. Small ones are one piece; the five heaviest (`engine_part`, `field_coil`, `hull_plate`, `ram_plate`, `torpedo_body`) stand on their own sledge or timbers |
| `keepsakes/` | Things that belong to one person and matter in a story: `hallin_player` and `hallin_letters` |
| `loads/` | `load_<good>.glb`: a tray full of that good, made to fill a crate (33 goods, five of them also for the cold or the fragile crate; the five heavy ones and `water_filter` travel on their own). At most about 90,000 triangles |
| `money/` | 14 kinds of money, each a thing that its culture would make |
| `containers/` | Crates in four sizes for each of the 13 cultures, and six for cargo that needs more than a box |
| `tags/` | What hangs on a container and says whose it is, what is in it and how to treat it: one tag for each of the 13 cultures, `plain_tag`, and the `pictures/` for all of them |
| `market/` | A trader's counter and a price board |
| `renders/` | Pictures of all of it, with names |

## The crates

Everyone's crates stack on everyone else's. The outer size is exact, and nothing but a foot passes it, so crates stand side by side without a gap.

| Size | Width, depth, height | Room inside | Carried by |
|---|---|---|---|
| `s` | 0.6 x 0.4 x 0.3 | 0.57 x 0.37 x 0.22 | one person |
| `m` | 0.8 x 0.6 x 0.6 | 0.76 x 0.56 x 0.49 | two people, or a trolley |
| `l` | 1.2 x 0.8 x 0.9 | 1.14 x 0.74 x 0.80 | a trolley; passes a 1.2 m door with its narrow side first |
| `xl` | 2.4 x 1.6 x 1.8 | 2.28 x 1.48 x 1.58 | a cargo lift; through bay doors only |

- **Stacking:** every corner has an oblong slot on top and a foot below that fits into it. Equal sizes lock. Of the smaller sizes, 4 `s` cover an `l`, and 4 `l` cover an `xl`.
  Set a crate to the `Stack_01` marker of the one below.
- **Each people builds its own:** the outline, the corners and the room inside are the same everywhere. Walls, lids, the height where a lid begins, and locks are not: lapped planks and pegs
  (Marowen), iron straps and a padlock (Brannoc), lashed rope (Amarit), a bar with lead seals (Stelk), one long handle for mittens (Hallin), no lock to be seen (Selvane), and so on.
- **Filling one:** set a load to the crate's `Load_01` marker. `loads.py` says which size each load is for (`LOADS`). `crate_fragile` takes every load of size `s` and the four
  `load_<good>_fragile`; `crate_cold` takes `load_fever_medicine_cold`. Each good in it is a node `Item_nn`, so a game can take
  them out one by one. Without a load the crate is empty.
- **Special:** `crate_cold` (m, cooled), `crate_fragile` (m, hung on springs), `crate_live` (l, air, water and a day lamp), `crate_dangerous` (m, a bolted drum in a cage), `tank_liquid`
  (l, 600 liters), `tank_gas` (l, six bottles). Same grid, same corners.
- **Many at once:** every container has `_LOD1`, `_LOD2` and `_LOD3` beside it. Lids and doors still open in the first two.

## Tags

**A player reads the crate itself.** Set a tag to a container's `Tag_01` marker (front) or `Tag_02` (back). From 1.5 m each of its three fields is as large as a playing card in the hand.

| Material, left to right | Says | Pictures in `tags/pictures/` |
|---|---|---|
| `Field_Owner` | whose it is | `owner/<culture>.png`, or the mark of a ship, a house or a person |
| `Field_Contents` | what is in it | `contents/<good or material>.png`; `contents/group_<group>.png` for a kind of good |
| `Field_Handling` | how to treat it | `handling/` `cold`, `fragile`, `dry`, `upright`, `alive`, `poison`, `blast`, `radiation`. Blank if nothing special |

- Set the picture as the color of that material. Each field is a square of its own with coordinates from 0 to 1. **The pictures in the file are only examples:** replace all three by material name
  on every tag you hang, so that no tag says something by accident. Where nothing is to be said, set a plain color.
- A good's `danger` in the catalog gives its sign: `cold_chain` is `cold`, `toxic` is `poison`, `explosive` is `blast`, `radioactive` is `radiation`; `fragile` and `alive` keep their names.
- **Every danger has an outline of its own:** poison a diamond, blast an octagon, radiation a triangle. So they read without color. Care has no outline.
- **Selvane and Joined name no owner.** The Selvane keep that field folded shut, on the tag of the Joined it is part of the smooth plate. An empty first field on their tags is not a fault: whoever
  knows them knows whose crate it is. The same empty field on anyone else's tag means that somebody took the mark off.
- **A tag can lie.** It says what somebody wants it to say, and the crate can be opened. Nothing on a tag counts anything.
- A tag stands out about 5 mm from the crate's outer size. Leave it off a side that touches another crate.
- A survey stake has the same marker (`../mining/README.md`).

## Nodes and clips

- **`Open`** opens a lid, a door or a valve; every file with something to open rests closed. Every container has it. `tank_liquid` also has `Pour`, the counter's scale `Weigh`.
- **Markers:** `Stack_nn` is where the next one stands, `Load_01` where a filling goes, `Tag_nn` where a tag hangs, `Interact_nn` where a hand reaches, `Grip_Main` and `Grip_Off` where it holds (the same hand frame
  as on weapons: Blender Z towards the thumb, -Y out past the knuckles), `Flow_01` where gas or liquid comes out, `Goods_nn` where a good lies on the counter.
- **Collision** is in the `Collision_nn` nodes. An open crate's is made of walls, so things can lie in it.
- **Screens** are materials of their own, blank, with a texture layout of 0 to 1: `Screen_01` on the board and the customer's side of the counter, `Screen_02` on the trader's side, `Screen` on
  `crate_cold`.

## Lettering

Prints are real words in the scripts of `../ui/fonts/scripts/`, one sign for each letter, so a player who works out a script can read them. `words.py` holds the words: what a thing is, whose
it is and how to handle it. Things that belong to no culture use `likewise.ttf`. Numbers are printed so that anyone can read them.

## Building

`python make.py <goods|money|containers|loads|tags|market|deposits|materials|tools> [names]` builds shapes in Blender, then paints them on the
graphics card (`bake.py`: one painter for everything, outside the queue of Blender runs), and with `--look` takes pictures in a run of their own. Loads need the finished goods.
`kit.py` holds the shapes, `bake.py` the surfaces, `art.py` and `words.py` what is printed, `cultures.py` the colors. `look.py` takes pictures. 
Raw shapes stay in `TRADE_TMP`, so `--paint` can paint a model again without building it. `TRADE_HOLD="ombrey kesh"` leaves things with those scripts unpainted for now.
After a change: `python ../tools/finish.py <file>`. `signs.py` draws the pictures for the tags. `sheets.py` puts the pictures of `look.py` together for the showcase, here and in `../mining/renders/`.
