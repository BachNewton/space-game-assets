# Mining

Where raw materials lie, what breaks off, what is shipped, and the tools for it. Meters, glTF, Y up, front along +Z (in Blender -Y). Where each material is found
is in `../catalog/` (kind `material`; its `files` lead to the deposits and the pieces).

| Folder | What it holds |
|---|---|
| `deposits/` | `<material>_<ground or asteroid>_<whole, half or empty>.glb`, about 3 m wide and up to 1.5 m high. Sulfur is only found in the ground |
| `materials/` | `<material>.glb`: cleaned and packed as cargo. `<material>_pieces.glb`: five loose pieces, from 0.3 m down to a fist |
| `tools/` | A hand drill, a survey stake, a mining drone, and two heads for a ship: `mining_beam` and `ore_collector` |
| `renders/` | Pictures of all of it, with names |

## Deposits

- The origin is at ground level. The rock goes on 0.45 m below it, open at the bottom, so sink it into ground that isn't flat.
- The three states of a deposit are the same rock in the same place. A story decides which of them a place shows: nobody mines for amounts (`../story-guide.md`, "Trade and mining").
- `Ore_nn` markers sit on the richest spots and point out of the rock (Blender -Y, glTF +Z): aim the drill there and let the pieces start there. An empty one has none.
- Gold, platinum and copper also show as thin native metal on the veins (node `Native`), so that a player sees from a few steps away what the rock holds.
- Each way of digging leaves its own marks: drilled and broken benches, sawn steps in ice, cut blocks in iron, shovel bites in loose matter, and a hand-cleared pocket for crystals.
- **Crystals** are solid, not see-through: what shows inside them (a cloudy root, a clean tip, healed cracks) is painted on. So they need no blending or sorting.
- **Pictures:** color 4096, normal and roughness 2048, all JPEG. A deposit is 5 to 8 MB.
- **Lighter versions:** `_LOD1`, `_LOD2` and `_LOD3` beside each deposit, `_LOD1` and `_LOD2` beside the loose pieces. They have no markers and no collision.

- **Nature puts up no signs.** A deposit that is dangerous (uranium, sulfur) or easily taken for another (deuterium and water ice, iron and platinum in an asteroid, carbon, titanium and rare earths
  in the ground) has no mark on it and gets none. Somebody aboard says what it is, or the hand scanner does. What people have found is another matter: they drive in a `survey_stake` and hang a
  tag on it, with their mark, the material and its danger.

## Tools

- **`hand_drill`**: two hands, large enough for suit gloves, origin at the main grip. Markers as on a ranged weapon: `Grip_Main`, `Grip_Off`, `Muzzle` (the tip of the bit), `Sight`, `Holster`.
  Clips: `Work` (loop), `Reload` (the cell), `Trigger_Pull`.
- **`mining_beam`, `ore_collector`**: put them in the place of a tractor head or a gun. Set their transform to the ship's `Tractor_nn` or `Muzzle_nn` marker and hide what was there. They are 4.8 m wide
  at the hull, as the Common Resolve's tractor heads are. Beam: `Muzzle_01`, clips `Work` (loop) and `Deploy`. Collector: `Intake_01`, clips `Work` (loop) and `Open`; it rests folded.
- **`mining_drone`**: 1.9 m long. `Muzzle_01` at the bit, `Thruster_nn` point the way the flame goes (01 is the main engine). Clips: `Work` (loop) and `Open` for the claws.
- **`survey_stake`**: origin at ground level, its point 0.38 m below. Clip: `Work` (loop, the lamp turns). `Tag_01` is where the
  tag of whoever claims the place hangs (`../trade/README.md`, "Tags").

Pieces are nodes of their own, `Piece_nn`, each with its own collision and a `Pick_nn` marker.

## Building

`python ../trade/make.py <deposits|materials|tools> [names]`. `geology.py` holds the rock: both the shapes and the surfaces come from it, so a vein that stands out is also a vein in the picture.
