# Review: Lamp Unbroken (the Kindled, Amarit)

**Verdict: one of the strong sets, needing one focused pass.** The woven bands around a lit core, the seven-band capital
landmark, the family bridge and the derelict's hall are iconic and should be left alone. The faults are mostly in how the
parts fit together: shield, bay, airlock and data names.

*The ship, craft and bridge files were rebuilt while this review was under way. The shield, bay, clamp and airlock checks
were repeated on files exported between 09:04 and 09:20 on 30 December; the bridge view was checked on the 09:20 bridge.
The seated-crew, damage and station checks used the earlier files. Civilians, engine room, medical bay and the star's color were not reviewed.*

## MUST FIX

1. **Shield: the opened bands go straight through it, and it is too tight even when closed.** With `Bands_Open` finished, the
   aft bands stick out up to 6.7 m beyond `shield.glb`; they already break through a quarter of the way into the clip. With
   everything stowed the smallest gap is 0.9 m (sensor masts), 1.1 m at the dish and 1.2 m at the aft band tips. Extending
   the weapons leaves 1.1 m at the aft beam projectors. The guide asks for 3 to 7 m from the main surfaces and clearance of
   every part. *Seen: distance test, each clip.* Good: about 3 m around the closed ship with weapons out, and either a
   second, larger shield for open bands or a clearly documented rule that the shield is off while they are open.

2. **Airlock 1: the workshop's hull cuts through the room.** With the airlock interior placed on `Airlock_01`, a big
   terracotta hull plate and a dark rib hang through the ceiling and cover the wall above the outer door. `Airlock_02` is
   clean. *Seen: interior placed on the ship, looking out from the inner door.* Good: cut the workshop hull away around
   the room, or hide that section together with `AirlockStub_01`.

3. **Airlock: safe and unsafe lamps are both lit.** The panel beside the outer door shows green and red together all the
   time, because both are part of `Airlock_Controls`. The switching sign over the inner door works, but is named
   `Status_Safe` and `Status_Unsafe`. *Seen: interior views, node list, build script.* Good: separate
   `Airlock_nn_Light_Safe` and `Airlock_nn_Light_Unsafe` for each airlock, with only one lit.

4. **Carried Ember: its data points have broken names.** The file holds `RCS_01.001` to `RCS_24.001`, `Main_01.001` to
   `Main_06.001` and `Port_01.001`. A game looking for `Port_01` or `RCS_01` finds nothing. *Seen: node names in
   `carried_ember.glb`.* Good: exact names, made by exporting the craft from a scene without the ship's empties.

5. **Ship's bay: too tight at the craft's nose.** At `Dock_01_Rest` the nose is 0.54 m from the control room, which juts out
   1.4 m from the back wall. The brief asks for 1.5 m. Overhead there is 1.44 m, just short; the sides have 3.9 m. Moving the
   craft back is not enough, as its engines are only 1.1 m from the force field. *Seen: distance test, gear down.* Good:
   set the control room into the back wall, which gives about 1.75 m. Both station bays are fine: 1.7 m overhead, 3.5 m or
   more elsewhere. The approach is clear in all three.

6. **Parts that read as solar panels.** Two places:
   - Ship, bay roof: blocks of black fins in a regular grid beside a row of dark rectangular plates with gold edges. From
     docking distance they look like dark cells. *Seen: `17_station_docked`, `18_station_berth`, `31_damaged`.* Good: pale or
     glowing fins, and a walkway in hull tone with a ribbed grip.
   - Station, the four farm modules: long rows of dark slots in dark frames, about one in six lit. *Seen:
     `15_station_hero`, `17_station_docked`.* Good: light most of them in the farm green, so they read as growing rooms.

   The slatted pale radiator bands on the ship are clearly radiators. Leave them.

7. **Carried Ember: the hatch opens onto a blank light box.** `Hatch_Open` reveals a flat glowing sheet crossed by black
   bars, right behind the door. *Seen: craft alone, hatch open.* Good: a shallow entry with floor, walls and an inner door.

8. **Crew: the left hand misses the weapon in `Aim`.** The Crank Thrower sits upright in the right hand, but the left hand
   closes on nothing beside the trigger, 20 cm from the fore-grip. *Seen: thrower placed on `Hand_R`, three angles.*
   `20_equipment_held` hides it with its own pose. Good: the left hand around `Grip_Off`, as in that picture.

9. **Airlock: the racked suits look torn.** Hips and thighs have ragged blue, white and gold scraps where the simplified
   mesh breaks up, right next to a clean real suit. *Seen: `28_airlock_inside`, both suits.* Good: clean edges between
   colors, even if that takes more triangles.

10. **Pictures and damage models no longer match the ship.** The bridge has moved forward to a new nose with large side
    windows, but renders 1 to 7, 12 to 14, 17, 18, 21, 31 and 32 are older, and so are both files in `damage/`. *Seen:
    file times, new ship beside the pictures.* Good: rebuild the damaged ship and wreck, then render these again.

## NICE TO HAVE

- **Bridge view:** the new position is a great improvement. In the old one, about two thirds of what the lookouts saw through
  the glass was their own hull; now about 60% is open space. The tractor emitter still sits in the middle of the helm's view,
  just under the horizon. Moving it lower or to one side would finish the job.
- **Bay clamps:** they reach all four feet and hold them well, overlapping each pad by about 19 cm. The dark jaws cut slightly
  into the pads; raise them a few centimeters.
- **Pictures 31 and 32:** the lowest bands burn out to a white-gold line. Soften that light. In `31_damaged` the lit breach
  looks like loose orange shards from a distance, although the decks and bunks inside are good.
- **`33_derelict`:** the antenna touches the top edge of the picture. Pull the camera back a little.
- **Run:** the raised thigh lifts the front of the tunic oddly, leaving the back hem hanging below. A side slit would explain it.

## Checked and good

Walk, run, sit, console, talk and fall; seated crew fit the chairs and reach the controls when placed by the offset in
`amarit_crew.movement.json`. All four suit clips, and `Visor_Close` moves only the visor. A person fits through both
airlocks, the bridge door and the derelict's entry. The gangway meets the ship's port exactly. No beam, torpedo or tractor
line crosses the hull. The bridge has five seats and two standing places, and the four lifeboats match the crew profile.

## Best five for a showcase

1. `1_hero.png` (once rendered again)
2. `53_capital_landmark.png`
3. `21_combat.png` (once rendered again)
4. `7_launch.png` (once rendered again)
5. `34_beacon.png`
