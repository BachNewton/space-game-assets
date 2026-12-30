# Review: Standing Order (Directorate, Stelk)

**Verdict: a strong, unmistakable set that needs one more pass.** The gate ship, bridge, station and capital are among
its best parts and should be left alone. Two faults break play (derelict entry, spacesuit visor); the other MUST FIX
items are things Kyle would notice in the pictures.

## MUST FIX

1. **Derelict: the way in is walled up.** The hull skin runs straight across the `Entry_01` doorway, about 0.5 m behind
   the frame. Rays through the opening at 15 points all hit `PriorNotice_Hull`, while the collision there is open, so a
   player would walk through a solid-looking wall. *Seen: ray test, and a close view from outside; also visible in
   `33_derelict`.* Good: a real hole through the hull with a cut edge, and a view into the wreck from outside.

2. **Spacesuit: the sun shield is shut in every movement clip.** In `stelk_eva.glb` the `visor` bone rests closed, and
   `EVA_Float`, `EVA_Walk` and `EVA_Reach` all key it closed, so the face is never visible in play. `Visor_Close` also keys
   the whole body (66 channels), so using it stops the walk or float. The pictures hide this because they pose the
   shield open. *Seen: clip data in the `.glb`, and `EVA_Walk` rendered from the export.* Good: rest pose and movement
   clips have the shield up, or don't key it; `Visor_Close` moves only the shield.

3. **Hull sides read as solar panels.** At three-quarter angles the deep cabin cells hide their windows, leaving large
   dark gridded rectangles, which is on Kyle's list of known dislikes. *Seen: `1_hero`, `5_below`, `31_damaged`.*
   `3_side` shows how good the same wall looks when the windows can be seen. Good: shallower cells or windows nearer the
   outer face, and paler cell backs, so the hero view shows rows of lit cabins.

4. **Airlock: the racked suits are toy-like.** They are a few faceted boxes, with a gap between helmet and chest, block
   hands and block feet, next to the detailed real suit. *Seen: `28_airlock_inside` and a close view of the rack.* The
   room itself is good. Good: a reduced version of the real suit, with the same helmet, ribbed joints, gloves and boots.

5. **Wreck: the broken ends of the slab are flat lids.** The faces between the two halves of the hull are almost blank
   dark walls with a few loose plates, so the ship looks sawn and capped. The guide asks for decks, frames and pipes.
   *Seen: `32_wreck` (large brown wall, center right) and views into the gap.* The side breaches already show the right
   answer. Good: the same open decks, cabins and pipes across both broken ends.

6. **Damage: scorching looks like pixel camouflage.** Burn marks are whole square faces switched to black, with stepped
   edges. *Seen: `31_damaged`, around the gate corner and tower; also the wreck's gate pieces.* Good: soft-edged soot
   from a small texture or vertex colors, darkest at the breach and fading outward.

7. **Spacesuit: boots and trouser legs cut through each other.** Ragged olive and grey patches show at both ankles.
   *Seen: `22_eva_front`, `23_eva_back`.* Good: a clean cuff over the leg, or the hidden part of the leg removed.

8. **Carbine isn't being held.** The fingers of the right hand point straight past the grip, and the left hand is open
   beside the fore grip. *Seen: `20_equipment_held`.* Good: fingers wrapped around both grips, index finger at the trigger.

9. **Station hero picture: two glowing panels float in the empty gates.** They are the bay force fields of the two hidden
   ships: `meshes()` in `build_station.py` skips names starting with `BayField`, so they are never hidden. The station
   model is fine. *Seen: `15_station_hero`, inside both gates.* Good: hide them with their ships and render again.

10. **Spacewalk picture is lost in black.** Well over half the frame is pure black, so the hull and most of the airlock
    surround disappear. *Seen: `24_eva_spacewalk`.* Good: fill light from the gate side, with the hull shape readable.

## NICE TO HAVE

- **Crew hair:** the flat top reflects so strongly in `11_crew_greeting` that the head looks bald or cut open. Rougher
  hair fixes it. There is also a small dark notch in the hairline over the right temple in `10_crew_face`.
- **Crew, seated:** the coat leaves an odd hollow at the hip in `13_bridge_station`.
- **Holding pen in the launch bay:** bars on all sides and no gate. Add a framed gate with a lock.
- **Seat positions:** `Seated` fits when placed on `Seat_<nn>`, but `Console` and `Sit` put the hips 0.39 m behind the
  character's origin, so at the same point the body goes through the chair back. The offset is recorded in
  `stelk_crew.movement.json`; say so beside the bridge file too.
- **Triangle count:** the ship has 100,804, over the brief's 90,000.

## Checked and good

- All four airlocks are clear to walk through in both the visible and collision meshes, and the inner doors open onto
  finished corridors. The straight flight path into the ship's bay is clear.
- No weapon, torpedo tube or thruster points into the ship's own hull.
- Bridge matches the profile: 12 seats, 3 standing places, Registrar at the center. Doors, steps and window shutters work.
- 32 escape hatches, 10 docking collars and 4 airlocks match the profile.
- Walk, run, aim and fall look right at the frames checked. `Seated` sits properly in the chair.

## Best five pictures

1. `17_station_docked`
2. `7_launch`
3. `12_bridge_wide`
4. `21_combat`
5. `53_capital_landmark`

`1_hero` belongs at the top once item 3 is fixed.
