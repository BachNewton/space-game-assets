# Review: Second Memory, the Palimpsest College

**Verdict: a strong, unmistakable set that needs one more round.** The double-ribbon ship, the reading-room bridge, the spiral
capital tower and the suits are among the things worth showing. Seven things must be fixed first. Most are small; the bridge's
direction is the only big one. `check_set.py` reports nothing to fix.

Not judged, as instructed: faces and bodies, the star's color, the engine room and the medical bay.

## Must fix

1. **MUST FIX: bridge, nobody can see where the ship is going.** All seven stations face 90 degrees to port, and the only bridge
   glass is on the port side. The helm flies sideways.
   *Seen in:* `bridge_view.json` (`faces_deg_from_bow` 90 and `ahead` 0.0 at every station), the `Seat_` directions in the bridge
   file, and test views of both sides of the hull.
   *Good:* helm and Reader look over the bow through real glass, with the hull outside matching. If the room can't turn, give the
   helm a large, obvious forward view on a framed screen, and say in the crew profile why the room faces sideways.

2. **MUST FIX: ship, open bay doors leave invisible walls in the flight path.** Each door's collision box is 2.4 m thick around a
   0.45 m door. With `BayDoor_Open` finished, the boxes reach in to x = 5.05 m on both sides, leaving 10.1 m to fly through where
   the player sees about 13.1 m. The guide asks for 14 m by 7 m; the force field is 13.6 m by 6.7 m.
   *Seen in:* rays fired along the approach, and the measured door boxes after the clip.
   *Good:* collision as thin as the door, doors that swing fully clear, and a true 14 m by 7 m opening.

3. **MUST FIX: damaged ship, the soot looks like camouflage.** Flat black patches with hard, saw-toothed edges surround every
   breach. Guide section 13 names this fault. The author calls it a close-up problem, but it shows at normal distance in
   `31_damaged.png`. The frames and decks inside the holes are good.
   *Good:* soot darkest at the hole, fading smoothly outward and streaking one way, with no polygon edges visible.

4. **MUST FIX: both airlocks, red and green lights glow together.** The lights are part of each `Airlock_nn_Interior` mesh, so a
   game can't switch them.
   *Seen in:* `28_airlock_inside.png`, the node list, and test views of both rooms with doors open and closed.
   *Good:* separate `Airlock_nn_Light_Safe` and `Airlock_nn_Light_Unsafe` parts, with only one lit.

5. **MUST FIX: Airlock 02, a dark block sticks through the ceiling** above the suit rack beside the inner door. Airlock 01 doesn't
   have it. It is probably the housing of a neighboring hull fitting; the port and starboard beam emitters sit close by.
   *Seen in:* test views inside Airlock 02 and from its corridor.
   *Good:* a clean ceiling, with the fitting moved or shortened.

6. **MUST FIX: ship, the tractor emitter is sunk into the pylon.** The hull cuts through its rings and lens, leaving a ragged copper
   edge and half a lilac disc. It sits right above the hangar, where every pilot looks.
   *Seen in:* `7_launch.png`, and test close-ups from both sides.
   *Good:* a whole round emitter standing clear of the pylon on its own mount.

7. **MUST FIX: `21_combat.png` has no torpedo.** It is outside the left edge. Only its trail shows, and that reads as a beam starting
   in empty space.
   *Seen in:* the picture, and the torpedo's placement in `build_ship.py`.
   *Good:* torpedo and short trail both in frame, clearly different from the beams.

## Nice to have

8. **NICE TO HAVE: derelict, loose door and blocked engine.** The open door hangs beside the hull with a visible gap and no hinge,
   and the engine nozzle ends in a flat copper disc. *Seen in:* `33_derelict.png` and test views from the door and stern.
   *Good:* a bent hinge or arm holding the door, and a hollow nozzle. The abandoned library inside is excellent; leave it alone.
9. **NICE TO HAVE: wreck, three scraps float by the hangar piece (`Piece_02`).** Two sit just above its roof and one hangs about a
   meter off. *Seen in:* `32_wreck.png`, a search for unconnected parts, and a close-up. *Good:* delete them.
10. **NICE TO HAVE: ship, docking port with nothing behind it.** The gangway meets the port correctly, but ends at a lid with no
    opening clip, and the station end is a blank wall. *Seen in:* test views inside the extended gangway. It is acceptable if the
    game cuts to the interior. *Good:* an opening lid and a short lit vestibule, at both ends.
11. **NICE TO HAVE: capital, ships parked on the lawn.** One pier runs across the landmark's island, so its cargo ships sit on grass.
    *Seen in:* `51_capital_telescope.png` and `53_capital_landmark.png`. *Good:* remove that pier or move it to open water.
12. **NICE TO HAVE: top view, handrail shadows look like cracks.** Thin, broken black lines run along the ribbons in `2_top.png` and
    `4_rear.png`; up close they are only rail shadows. *Good:* softer or sharper shadows in those two pictures.
13. **NICE TO HAVE: hangar, control room windows are flat black panels.** *Seen in:* a test close-up of the back wall.
    *Good:* a shallow lit room with a console behind the glass.
14. **NICE TO HAVE: station pictures.** The station fills only about a third of the width of `15_station_hero.png`, and its decks look
    bare. *Good:* a closer camera and a few medium-sized structures on the top deck. The stacked-shelves idea is right.
15. **NICE TO HAVE: shield color.** In `21_combat.png` it is a heavy blue-violet, closer to another culture's sapphire than to lilac.
    *Good:* paler, more lilac, clearer in the middle.
16. **NICE TO HAVE: `11_crew_greeting.png` is square and cuts off the lower legs.** *Good:* 900x1200, head to boots, when the
    characters are redone.

## The author's own weak spots

- **Triangle budget:** doesn't matter. The damaged ship (103,742) and wreck (102,340) are about 15% over the ship's 90,000 limit.
- **Jagged soot:** matters more than the author thinks. See item 3.
- **Busy ribbon breaks:** acceptable. They show decks, frames and pipes, and read as real structure. Thin them only if it's easy.
- **No room behind the docking port:** worth doing, not blocking. See item 10.

## Checked and good

- A person-sized grid of rays passes through both airlocks with the doors open. Suits, racks, benches and corridors are convincing.
- Walk, run, sit, stand, talk and hit, sampled at four frames each: feet stay on the floor. `Visor_Close` moves the visor properly.
- The station gangway reaches the ship's port to within 10 cm.
- The model matches the crew profile on five seats, two standing places, four lifeboats, two collars and two airlocks. I did not
  recalculate the living space.

## Best five for a showcase

1. `1_hero.png`
2. `12_bridge_wide.png`
3. `53_capital_landmark.png` (after item 11)
4. `7_launch.png` (after item 6)
5. `17_station_docked.png`
