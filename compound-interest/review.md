# Review: Compound Interest (Ledger Houses, Ombrey)

**Verdict: a strong, unmistakable set that needs one more pass.** The ship, station, bridge and capital share one clear
idea and should keep their design. The faults that would break play are at the airlocks and the station's shuttle bays;
the rest are things anyone would notice in the pictures.

## MUST FIX

1. **Roof airlock (`Airlock_05`): the room doesn't fit there.** With `airlock_room.glb` placed on the marker, the brass
   roof runs through it from about 0.8 m inside the door, bridge windows cut across the chamber, a stored suit is sunk in
   the hull, and the corridor runs into the bridge. The room's outer box also shows on the roof. *Seen: room placed on
   the marker, views from inside and out; a person-sized box hits `CoreHull` from 0.8 m to the end.* Good: a shorter
   room or a shaft made for this spot, or this lock moved to where a full room fits.

2. **Airlocks 1 to 4: an invisible wall behind the outer door.** They look open, but `Collision_LowerHub_Below` still
   fills the space from about 1.9 m inside the door, so a player can't get in. The roof lock has the same fault
   (`Collision_Roof_2`, `Collision_ControlRoom`). *Seen: rays and a person-sized box through all five doorways, with doors
   open and blanks hidden.* Good: hull collision split around each lock room.

3. **Station shuttle bays: the way in scrapes the floor.** `Dock_03` and `Dock_04` run from Approach to Rest at parking height.
   With its gear down, the Petty Cash crosses the sill 1 cm above it and then stays 4 to 8 cm above the floor for
   about 10 m, and its front feet cut through the landing-pad rims. *Seen: craft swept along the path.* The brief asks for 1.5 m of
   room. Good: come in at least 1.5 m above the sill, then settle onto the pads.

4. **Shield: the lowered vaults poke through it.** Halfway through `VaultUnlock` the bottom vault tier and its docking
   port are outside, the port by about 5.5 m. *Seen: every moving part tested against `shield.glb`.* Everything else that
   extends stays inside. Good: a deeper shield under the vaults, or a clear written rule that vaults must be stowed first.

5. **Hall shutters don't close fully.** A lit strip of glass about 0.6 m high stays open under the brow on all three
   sides. *Seen: `21_combat`, and a close view at the last frame of `HallShutters_Close`.* Good: the top leaf still overlaps
   the brow when it is down.

6. **Damaged ship: breaches look like scaffolding stuck on the outside.** Decks and posts stand clear of the hull,
   most obviously where it slopes in above the front corner post. The soot around them falls in hard triangles, so the brow and
   bands look crumpled. *Seen: `31_damaged` and close views.* Good: structure cut back to the hull line, and smooth soot
   that fades outward from the hole.

7. **Wreck: some broken ends are flat lids.** The front of the drive section is a plain brass wall, and the pier roots are flat dark
   plates with a few sticks. *Seen: views of `Piece_04`, `Piece_06` and `Piece_07`; partly in `32_wreck`.* The two halves of the hall already
   show the right answer. Good: the same decks, frames and pipes on these ends.

8. **Station tower: a white "7".** The cream panels on the tower's flare are partly sunk into the hull, and the one facing the
   camera reads as a number. *Seen: `15_station_hero`; skewed panels in close view.* Good: whole panels that lie on the surface.

9. **Surety Cane: the fork isn't attached.** There is a 1 cm gap between the shaft's collar and the two tines, stowed or
   open. *Seen: `19_equipment`, and measured in the file.* Good: a visible hinge block joining them.

10. **Hands don't close around what they hold.** The fingers lie straight across the grips of the rifle and the Assay Glass, and the
    left hand rests on top of the rifle's fore grip. The rifle's stock also sits at the elbow, not the shoulder. *Seen:
    `20_equipment_held`.* Good: fingers curled around each grip, and the stock against the shoulder.

## NICE TO HAVE

- **Spacesuit:** the white thigh bands have two torn-looking notches at the back (`23_eva_back`, `28_airlock_inside`), and the
  chest hoses end in the upper arms (`22_eva_front`).
- **Airlock status lights:** they are separate parts, but green and red are both lit in the file, and their names
  (`Status_Inner_Safe`) differ from the guide's `Airlock_nn_Light_Safe`.
- **Ship's bay sill:** the shuttle has about 0.5 m under its feet as it enters. A slightly higher approach would help.
- **Seat positions:** `Seated` fits the bridge chairs, but `Sit` at the same marker puts the body through the chair back.
  The offset is recorded in `ombrey_crew.movement.json`; say so beside the bridge file too.
- **Bridge pictures:** city lights glow on the daylit side of the planet in `13_bridge_station`.
- **`22_airlock.png`:** a dark, older view of an empty lock that `24` and `28` do better. Remove it.

## What was asked about specially

- **Glass at the front: not exposed.** The hall glass sits about half a meter behind a deep steel grid and heavy armor
  bands, with openings around 1 m wide. Seen straight on, about a quarter of the hall front is glass. Only the shutter gap (item 5) needs work.
- **Shield:** at rest the closest part is the mast tip, 1.6 m inside. Deployed guns are at least 1.9 m inside. The mooring piers, barges,
  open doors and running drives also clear it. Only the lowered vaults don't.
- **Shuttle room, ship's bay:** at least 3.7 m each side, 1.8 m above, 1.9 m to the far wall when parked. The path between the
  drive columns is clear.
- **Shuttle room, both station bays:** at least 3.8 m each side, about 3 m above, 2.6 m to the far wall. Only the floor
  is a problem (item 3).

## Checked and good

- The model matches the crew profile: six seats and two standing places, twelve escape pods, six docking collars, six barges, five airlocks.
- Straight paths out of the escape pods, torpedo tubes, guns, engines and thrusters are clear of the hull.
- Station gangways meet the ship's upper ports exactly. The derelict's entrance is open, with a furnished hall inside.
- `Visor_Close` moves only the visor, and no other suit clip closes it. Stored suits match the real one.

Not tested: thruster balance, the home system bodies beyond their pictures, and the count of cabin windows.

## Best five for a showcase

1. `1_hero`
2. `17_station_docked`
3. `28_airlock_inside`
4. `14_bridge_view`
5. `53_capital_landmark`
