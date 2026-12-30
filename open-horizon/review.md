# Review: Open Horizon (Concord of Harbors, Marowen)

**Verdict: a strong, distinctive set that needs one more pass.** The three-hull ship, the lighthouse station, the shared
worktable bridge and the capital are iconic and clearly one culture. The craft fits all three bays. The intact garden does
not read as a greenhouse, but the wrecked one does, and the hull radiators read as solar panels.

Left out as asked: engine room, medical bay, aft bay clamps, bridge door, faces and bodies, star color.
Models were tested as of 08:53 on 30 December. The damaged ship, the wreck, the ship's bay and the weapons were tested again on the
versions of 08:59 to 09:14, with the same results.

## MUST FIX

1. **Ship and satellites: radiators read as solar panels.** Both outer hulls carry long framed strips of flat brown rectangles
   divided by thin, widely spaced bars, on top and underneath. From any distance they are gridded panels. The satellites'
   radiators are flat, dark, rectangular paddles in a fan, which read the same way. *Seen: `1_hero`, `2_top`, `17_station_docked`,
   `35_satellites`, close views of both hulls.* Good: deep, closely packed fins with no flat panel showing between them, like
   the louvers on the ship's spine, or a dull amber glow. On the satellites, ribbed or curved fins in a lighter tone.

2. **Wreck: the garden is an exposed glasshouse.** All the armored ribs and roof are gone, but large clear sheets of glass still
   stand over two rows of upright, undamaged trees on a clean white floor. *Seen: `32_wreck`, pieces 1 and 2 alone.* Good: keep
   most of the ribs and roof, bent and torn, with small broken panes in them, and scorched, scattered or missing plants.

3. **Wreck: the bay section looks like an unfinished block.** `Piece_07` is a large, smooth, plain shape with no tear where it left
   the ship and no visible structure, beside pieces that show both. *Seen: `32_wreck`, the piece alone from two sides.* Good: a torn
   upper edge with frames, pipes and cables, plus soot and hull seams.

4. **Damaged ship: lights are cut up or left floating.** Bow windows are lit in jagged triangles and slivers. In the port deck, several
   drive rings glow in empty space where their housings were cut away. *Seen: `31_damaged`, close views of the bow and
   deck.* Good: each window wholly lit or wholly dark, and no glow part without its housing.

5. **Damaged ship: two of the four breaches are shallow bowls.** The hole behind the survey mast and the one on the forward port hull are mostly
   faceted dark brown surfaces with a few loose bars. The starboard aft breach shows a deck and is much better. *Seen: close views of
   all four.* Good: decks, frames and pipes in every hole. Torn plates should also touch the hull; some hang in space beside it.

6. **Airlocks: safe and unsafe lights are both lit.** Green and red glow together in both airlocks, half hidden by the suit
   locker. They are separate parts, but are named `Airlock_nn_LampSafe` and `Airlock_nn_LampUnsafe`. *Seen: `28_airlock_inside`, close view,
   part list.* Good: `Airlock_nn_Light_Safe` and `Airlock_nn_Light_Unsafe`, one lit and one dark, in clear view.

7. **Ship: the bridge windows are blank glowing sheets.** The eight panes on each side of the bow, up to about 2 m tall, are solid cream
   light with nothing behind them. They are among the brightest things in the hero view and don't match the clear windows inside the
   bridge. *Seen: `1_hero`, `3_side`, close view of the bow.* Good: dark glass with some depth, a dim warm interior and a few small lights.

8. **Airlock: the racked suit is crude beside the real one.** It has an opaque black visor with a jagged orange rim, mitten hands and
   box knees. *Seen: `28_airlock_inside` against `22_eva_front`.* Good: a reduced copy of the real suit, with its clear visor and ribbed joints.

## NICE TO HAVE

- **Main engines, switched off:** the drive faces become plain gray cubes in a dark grid, most visible in `18_station_berth`. A faint amber
  glow or some nozzle detail would help.
- **Ship's bay, landing legs:** with the legs already down, the front legs clip the rail stops at the bay's edge on the way in.
  Collision is clear, so nothing blocks the craft. Lower the stops, or lower the legs inside.
- **Airlock corridor:** the handrail runs straight across a closed door.
- **Craft:** the side radiator's slats have a ragged, sawtooth edge in `6_craft`, which looks like a fault.
- **Garden, inside:** a bare, pale floor with simple faceted plants. A path, planting beds and benches would suit the shared breakfasts
  in the crew profile, and would show through the panes.
- **Pictures:** the antenna is cut off at the top of `34_beacon`. In `19_equipment` the staff and survey frame hover above the table.

## Checked and good

- **Garden on the intact ship:** small panes, deep heavy frames, a solid roof and shutters that close fully. Leave it alone.
- **Craft in all three bays** (one on the ship, two on the station): clear from Hold to Approach to Rest with the legs up, and at rest with them
  down. The feet meet the floor. The station bays are also clear with the legs down.
- **Berth 1:** both gangways meet the ship's ports within 7 cm. Berth 2 mirrors it and was not tested separately.
- **Airlocks and derelict:** a person-sized box passes through both airlocks into the corridor, and into the derelict, in the visible and collision meshes.
- **Weapons and exits:** all eight deployed weapons fire forward clear of the hull. Nothing blocks the thrusters, launchers, lifeboats or tractor beam.
  The shield doesn't touch the ship.
- **Bridge:** seated and standing crew fit their places, with a clear view out.
- **Movement:** walk, sit, fall, aim, talk and all four suit clips look right at five frames each. `Visor_Close` moves only the shield.
- **Crew profile:** 6 seats, 2 standing places, 10 lifeboat hatches, 4 collars, 2 airlocks, 1 bay and the garden's length match. Room
  volume and lifeboat capacity were not recalculated.
- `check_set.py` lists nothing to fix and nothing missing.

## Best five for a showcase

1. `1_hero` (after items 1 and 7)
2. `17_station_docked`
3. `7_launch`
4. `53_capital_landmark`
5. `12_bridge_wide` (once the new characters are in)
