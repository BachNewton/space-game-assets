# Review: Long Winter (Rimewatch, Hallin)

**Verdict: a strong, distinctive set that needs one more pass.** The staggered bundle of prisms, the shield-wall station,
the bridge layout and the capital are iconic and should be left alone. Four faults would show up in play (bridge doorway,
doors without collision, airlock lights, seated hands). The other MUST FIX items are visible in the models or pictures.

## MUST FIX

1. **Bridge: the door opens onto a wall.** `Door_Open` works, but a flat glowing panel fills the doorway about 0.3 m
   behind the doors. The collision there is open and the floor collision ends at the bulkhead, so a player walks through
   the panel and falls. *Seen: person-sized box pushed through the open door; view through the doorway.* Good: a short,
   finished passage with floor, walls and collision, like the one behind the airlock.

2. **Closed doors stop nobody.** The bridge doors and all four airlock doors (two outer, two inner) have no `Collision_`
   mesh. A person-sized box passes through each closed door without touching any collision. The bay doors do this
   correctly. *Seen: box test with doors shut; node lists.* Good: a collision box parented to each moving door.

3. **Airlock: safe and unsafe lights are both lit.** The green and red lamps glow together over both doors in both
   airlocks. They are separate parts, but are named `Lamp_Safe`, `Lamp_Unsafe` (and `_S`), not `Airlock_nn_Light_Safe` and
   `Airlock_nn_Light_Unsafe` as guide section 13 asks. *Seen: `28_airlock_inside`, view from the corridor, `.glb`
   materials.* Good: the guide's names, one lit and one dark.

4. **Crew: seated hands sink into the console.** With the shipped `Seated` clip at `Seat_01`, both hands go through the
   desk edge and up to 5 cm into the desktop, in every frame checked. `12_bridge_wide` and `13_bridge_station` hide this
   because they use a separate pose from `build_bridge.py`, not the clip. *Seen: overlap test at four frames, close view.*
   Good: put that picture's raised-hand pose into the `Seated` clip.

5. **Ship: large sheets of blank glowing glass.** The inner modules carry long rows of lit panes, each roughly 3 by 2 m,
   behind thin ribs with no shutters. They are the brightest thing in the hero view, confuse the scale beside the 0.9 m
   windows, and are empty light boxes up close. This is on Kyle's list of dislikes. *Seen: `1_hero`, `5_below`,
   `24_eva_spacewalk`.* Good: keep the warm glow between modules, but break it into deck-height windows behind heavy ribs
   or shutters, with some depth inside.

6. **Damaged ship and wreck: burning edges look like orange confetti, and windows are cut in half.** Glowing scraps are
   flat, sharp orange triangles scattered round each breach. Several bow windows are split corner to corner, half lit and
   half dark. *Seen: `31_damaged`, `32_wreck`, close views of the breaches and bow.* The decks and frames inside the
   breaches are good. Good: a thin glowing rim on torn metal, and each window wholly lit or wholly dark.

7. **Spacesuit: the wrists are open.** On both arms the red glove ring sits away from the dark sleeve ring, leaving a
   gap that shows the hollow inside of the sleeve. *Seen: `22_eva_front`, both wrists.* Good: the two rings meet, or a
   ribbed cuff joins them.

8. **Two pictures crop their subject.** `5_below` cuts off the bows of the extended modules at the left and top, and
   `7_launch` cuts off the nose of the craft. *Seen: both pictures.* Good: frame `5_below` after the modules have moved
   forward, and show the whole craft in `7_launch`.

9. **Derelict: it doesn't look abandoned from outside.** The hull is an even grid of clean, intact tiles with a large
   blank black end cap facing the camera, so it reads as a new and unfinished ship. *Seen: `33_derelict`, front and rear
   views.* The way in and the long interior are good. Good: missing and buckled plates, one open wound showing frames,
   frost or dust, and structure on the end cap.

## NICE TO HAVE

- **Station: nobody can go inside.** The three hangar doors are solid panels with no clip, and the gangway ends at a solid
  wall. From inside, the gangway tube is also see-through because its walls face outward only. Visible and collision
  meshes agree, so nothing breaks, but one working hangar door would add a lot.
- **Crew coat, seated:** a dark, pinched hollow at the hip in `13_bridge_station`.
- **Crew boots:** a scrap of trouser pokes through the back of the left boot, in `9_crew_back`.
- **Crew hair:** a hard, square step above the forehead and a ragged edge round the face, in `10_crew_face`.
- **Shield and bay field:** they read as deep blood red, not the culture's coral-pink, and the shield touches the right
  edge of `21_combat`.
- **Spade:** the left hand is beside the shaft rather than closed round it, in `20_equipment_held`.

## Checked and good

- **Small craft into both hangars:** all four docking places, in the ship and in Near Shelter, are clear from Hold to
  Approach to Rest with the doors open, gear up and gear down. The feet land on the floor.
- **Airlock doors:** all four clips play, and each moves only its own door. With them open, a suited-size box passes from
  outside to the corridor in both airlocks.
- **Derelict entry:** open in both the visible and collision meshes.
- **Berth:** the ship's bow and dorsal ports meet the station's exactly.
- **Weapons, launchers, thrusters, tractors and lifeboat exits:** nothing in front of them, with the outer modules
  stowed or extended. The modules slide without touching the rest of the ship.
- **Movement:** walk, sit, fall, spacewalk and float look right at the frames checked. `Visor_Close` moves only the shield.
- **Crew profile:** 6 seats, 3 standing posts, 6 collars, 2 crew airlocks, 8 escape hatches and 4 lifeboat modules match.
  The room and lifeboat capacity figures were not recalculated.
- `check_set.py` finds no files needing fixes. It lists pictures 25 to 27 as missing only because they are in
  `home-system/renders`.

Left out as known shared-tool issues: backward hands in the movement clips, and the white star.

## Best five pictures

1. `1_hero`
2. `12_bridge_wide`
3. `17_station_docked`
4. `4_rear`
5. `52_capital_night`
