# Docking proposal: one outer collar on seven stations (not built yet)

**Result.** With the models as they are now, 29 of the 169 ship and station pairs fail. One fixed boom with a small outer collar on each
of seven stations makes all 169 pass in simulation. No ship changes. No berth, gangway or existing marker moves.

## Why 29 and not 22

Two errors in the earlier test hid failures or invented successes:

- It still counted two clamp points on the *Still Reckoning* as docking ports. They are `Clamp_Point_01` and `_02` now. That ship has one
  collar, so she fails at Ample Provision, and five more ships fail at Long Proof, whose berths had been tested with the clamps.
- It left out every part with "shield" in its name, which removed Near Shelter's 263 m shield wall and the *Lamp Unbroken*'s hull bands. With
  them, she fails at Open Stacks.

## Failing pairs and causes

"Short by" is how much farther out than the berth's own ship the visitor's collar would have to lie before nothing touches, beyond what the
berth gives now. Distances were tried in steps (0, 3, 6, 10, 20, 40, 80 m), so each number is the first step that worked. Up to 6 m is
fine, because every ship's port reaches out 6 m. The causes are read from plan and side views of each station with its home ships.

| Station | Ship: short by | Cause |
|---|---|---|
| Ample Provision | Lamp Unbroken 20, Still Reckoning 20, Oathkeeper's Anvil 40, Standing Order 40, Unanimous 40 m | The cradles above and below the gangway stand 50 m apart and reach 70 m out; taller or wider ships hit them |
| Near Shelter | Unanimous 40 m | The ship is 1.4 km long; the berth lies close beside the hub, behind the shield wall |
| Common Hearth | Compound Interest 80, Unanimous 80 m | The drydock's tongs close round the berth; neither hull fits inside |
| Open Stacks | Lamp Unbroken 10, Oathkeeper's Anvil 20, Standing Order 20, Common Resolve, Compound Interest and Unanimous 80 m | Berths are slots between decks 60 m apart, sized for a 29 m tall ship |
| Central Registry | Unanimous: none up to 80 m | Berths are openings in the gate |
| Long Proof | Borrowed Fortune, Common Resolve, Compound Interest, Foregone Conclusion, Lamp Unbroken, Open Horizon, Standing Order, Unanimous 80 m | The berths are 50 m slots between towers, and the gangway meets the ship from the side. A ship whose collar sits on her bow, or that is wide, turns her length into the next tower |
| Quiet Address | Borrowed Fortune, Common Resolve, Compound Interest, Open Horizon, Standing Order, Unanimous 80 m | The berths are roofed shells shaped to the Unspoken Answer |

Longer gangways can't fix these: the obstacle is the berth itself. The docking standard already gives the answer: a ship too large for the
berth stays outside it and connects by an outer collar.

## What to build

On each station, a straight pressurized boom 3 m across, with a standard small collar (2.4 m, 12 bolts) on its end. Positions are metres in
the station's own Blender axes (the axes of its `build_station.py`; +Z up). The marker sits at the collar's outer face with its **-Y along
"points out" and +Z up**.

| Station (folder) | New marker | Boom starts at | Marker at | Points out | Boom |
|---|---|---|---|---|---|
| Ample Provision (foregone-conclusion) | `Port_05` | (0, 30, 20), the pylon between the upper cradles and the dome | (0, 60, 20) | (0, 1, 0) | 30 m |
| Near Shelter (long-winter) | `Port_03` | (0, 91, 0), the aft end of the hub, in the wall's lee | (0, 136, 0) | (0, 1, 0) | 45 m |
| Common Hearth (oathkeepers-anvil) | `Port_05` | (0, 74.6, 10), the foundry block's rear face | (0, 86, 10) | (0, 1, 0) | 11.4 m |
| Open Stacks (second-memory) | `Port_03` | (0, -92, 0), the middle of the tower's outer face | (0, -100, 0) | (0, -1, 0) | 8 m |
| Central Registry (standing-order) | `Port_03` | (278, 0, 0), the end of the last administrative block | (286, 0, 0) | (1, 0, 0) | 8 m |
| Long Proof (still-reckoning) | `Port_03` | (0, 42, 110), the record tower, above the berths | (0, 62, 110) | (0, 1, 0) | 20 m |
| Quiet Address (unspoken-answer) | `Port_03` | (-14, 52, -20), the core's aft face, low and away from craft bay 2 | (-14, 72, -20) | (0, 1, 0) | 20 m |

Notes for whoever builds them:

- **Near Shelter**: a thin mast stands on the boom's line, from y 91 to 115. Move it beside the boom.
- **Long Proof**: the boom starts in the crown bands on the tower. Give it a flat collar plate there.
- **Quiet Address**: don't center it on the aft face; that is where craft bay 2's launches pass.
- Lead a lift or passage from each boom to the reception that its gangways already use.
- The booms are fixed. If one should pull in, it needs a `Port_nn_Extend` clip, and the marker moves with it.
- Record the new names with `tools/interface.py`, and check them with `tools/ports.py`.

## How it was tested

The pair test was rebuilt on the current models with both errors corrected. Two collars are put face to face; the ship is turned in 24 steps
around their axis, and the hulls are compared in cells of 0.75 m. A pair passes when some angle leaves them clear at a gap of at most 6 m.

- **Before**: 169 pairs at the berths, 29 fail.
- **After**: all 13 ships were tried at all 7 new collars (91 tries), with the booms in place and both berths full. All 91 connect, at a
  gap of 0 m, and so 29 of 29 failing pairs are fixed.
- **Room to spare**, outside 5 m of the collars, for the pairs that failed: 6 m or more, except *Foregone Conclusion* at Long Proof with 3 m. At Ample
  Provision and Long Proof the other ships were measured with slightly shorter booms (22 and 12 m).
- **Traffic**: the home ships' hulls stay at least 30 m from every boom on their way in and out, and the middles of small craft at least 28 m.
- **Ships with each other**: all 91 pairs still connect, at 6 m or less.

Not tested: a visitor's flight to the outer collar, a home ship leaving while a large visitor lies there, two visitors at once, and moving
parts of the stations other than at their modeled position.
