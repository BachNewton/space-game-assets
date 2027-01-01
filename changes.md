# Changes since release v2

For engineers who already load these assets. The notes of release v3 come from this list.

- **Rooms of the Common Resolve** (`common_resolve_bridge`, `_engine_room`, `_medical_bay`): new look. Every lamp carries its settings for three states in its extras:
  normal, `alert` and `power_loss` (`interior-standard.md`). Gone: in the bridge `Planters`, `Collision_Planter_P`, `Collision_Planter_S`; in the medical bay `Collision_Tub_P`,
  `Collision_Tub_S`, `Tub_Pebbles_01`, `Tub_Pebbles_02` and `Plant_15` to `Plant_20`.
- **The three officers** have 48 body movements. `Hand_L` and `Hand_R` sit inside the closed fist. `Talk` begins and ends in the pose of `Idle`.
- **Weapons, scanners and tools**: `Grip_Main` and `Grip_Off` follow one rule (`universe-guide.md`, section 10). Put an item under `Hand_R` so that its `Grip_Main` lies exactly on it.
  15 items changed. The Brannoc crew's hand markers still point the old way.
- **Catalog**: format version 2. `values.model_faults` names known faults of a model, such as a blocked marker.
- **Sky**: real stars and nebulae to fly into (`shared/sky/README.md`), without bloom.
- **Effects** (`effects/README.md`) and **screens, icons and fonts** (`ui/style.md`) are new. None has been tried in a game engine.
- **Gone**: `unanimous_LOD1.glb` and `unanimous_LOD2.glb`.
- **Renamed worlds**: now Touchstone, Anneal, Vigil, Quota, Contingency, Abstention, Acquiescence and Firstfire.

## Coming next, not in the repo yet

- **Common Resolve**: a new hull with petals of armor that open and close, a shield to match, and sections that break away. Node names and places change.
- **Its rooms** move to new places in the ship: `Ship_Origin` changes in the bridge, medical bay and engine room, and their `Corridor` stand-ins go, because real hallways, lifts and a transporter room take their place.
- **File names**: eleven ships and places get new names, among them `good_errand` (First Duty), `day_trip` (Landfall) and `slow_and_certain` (Long Haul).
