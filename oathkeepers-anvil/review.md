# Review: Oathkeeper's Anvil

**Verdict: a strong set, nearly ready. Four small MUST FIX items; no redesign needed.** The ship, bay, bridge, station and capital
are bold, coherent and clearly Hearth-Oath. The backwards hands in the movement clips are left out: already being fixed.

## MUST FIX

1. **Combat picture: no torpedo.** `21_combat.png` shows two beams and a shield only; the guide asks for a beam and a torpedo away.
   `build_ship.py` places two. Projecting their positions through that camera puts the farther one just outside the frame and the
   nearer one inside it, near the bottom, where nothing is drawn. Possible cause (not tested): `copy_fx` takes `children[0]`,
   which may be the `Exhaust` empty instead of `TorpedoMesh`.
   *Good:* one torpedo clearly visible ahead of the bow, with its tail lit.
2. **Wreck and breaches: patterns that look artificial.** In `32_wreck.png` the soot on the middle piece breaks into hard dark triangles that
   read as camouflage, and the top of the citadel is blown out to white. Close renders of all but `Breach_03` (my view of it was blocked)
   show a regular checkerboard wall behind the frames, and a checkerboard deck sits on the wreck's stern and citadel.
   *Good:* soot fading smoothly outward from each break, one plain dark tone on inner walls and decks, and the citadel roof readable.
3. **Braid sticks straight out when sitting down.** In `Sit`, the braid is 80 to 90 degrees from hanging at frame 20 and still swinging
   at frame 30; `Stand_Up` also kicks its tip to 72 degrees. Seen in my renders and measured from the bones. Idle, Walk, Run and Seated are fine.
   *Good:* it stays near the back, within about 40 degrees of hanging. The chain settings are in `movement.json` (`extra`); the motion comes from
   the shared movement tool, so fix it with the coming rerun.
4. **Airlock status lights.** `airlock_interior.glb` holds one shared `Light_Safe` and `Light_Unsafe`, and both are lit when the file
   is opened (red and green together over the inner door). The guide asks for `Airlock_nn_Light_Safe` and `Airlock_nn_Light_Unsafe`, one lit.
   *Good:* a named pair for each airlock, with the unlit one dark in the file itself.

## NICE TO HAVE

- **Airlock inner door** stops 0.24 m short: it is 1.34 m wide but slides 1.10 m, leaving about 1.09 m clear. The suit's collision (0.90 m) fits, but only
  off center. Slide it the full width.
- **Shield** in `21_combat.png` is heavy red and hides much of the hull paint. The guide wants it mostly clear, brighter at the outline.
- **`24_eva_spacewalk.png`** is the dullest picture: large blank walls, a hard round lamp spot, and a hand draped over the rail instead of
  gripping it. Turn the camera toward the drive arches and close the fingers.
- **Derelict**: from inside, the engine bodies seem to hang in the open stern with no visible mounts. Add thrust frames.

## Checked and good

- `check_set.py`: 0 files needing fixes. It lists pictures 25 to 27 as missing, but they are in `home-system/renders/`.
- First Spark flies from Approach to Rest with no contact at 11 points, door open and gear down, and its feet meet the floor.
- A person-sized box passes both outer airlocks and the derelict's entrance, with no hull or collision in the way.
- No gun, launcher, tractor, engine or thruster line hits the ship.
- Both station gangways, extended, meet the ship's real ports exactly.
- Feet stay on the floor in the walk, run and sit frames tested. `EVA_Walk` stays level and `Visor_Close` closes fully.
- Crew profile matches: six seats, two standing places, eight lifeboat hatches, four collars, two airlocks, windows on the citadel and forward decks.
  The room volume and the 21 places in each lifeboat are the author's figures; I did not measure them.

## Best five pictures

1. `17_station_docked.png`
2. `1_hero.png`
3. `7_launch.png`
4. `28_airlock_inside.png`
5. `52_capital_night.png`
