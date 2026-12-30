# Review: Unspoken Answer (Veiled Assembly, Selvane)

**Verdict: a strong, distinctive set that needs one more pass.** A sealed, crooked ship that splits open on rose light is a
bold idea, and the station, beacon, capital and hangar all belong to it. Keep the design. What needs work is mostly parts
that cut into rooms, broken surfaces, and a few pictures.

The ship, craft and bridge were exported again during this review. Findings 1 to 4 were checked again on the new files.
Left out, as asked: bridge windows, station service arms, engine room, medical bay, faces and bodies, star color.

## MUST FIX

1. **Hangar: a black box comes up through the floor.** The top of the telescope well (`SurveyBay`) rises through the back
   of the bay as a sloping slab, up to about 1.5 m high at the wall and 9 m long. It blocks the foot of the left crew door and buries the
   lockers. It has no collision, so people would walk through it. *Seen: view toward the back wall, and rays down to the floor.*
   Good: a shallower or moved telescope well, and a clear floor to both doors.

2. **Citadel airlock: the corridor ceiling is broken.** The dish well (`RelayBay`) cuts through the ceiling of `Airlock_01`'s
   corridor, and black gaps run between the ceiling and both walls. *Seen: view from the inner door.* Good: a closed ceiling
   that meets the walls, with the dish well clear of it.

3. **Airlocks: safe and unsafe lights are both lit in the files.** Green and red glow together at both ship airlocks and on the
   derelict. The new pictures show only red, but the `.glb` still has both. They are named `Airlock_nn_LightSafe` and
   `Airlock_nn_LightUnsafe`; the guide asks for `Airlock_nn_Light_Safe` and `Airlock_nn_Light_Unsafe`. *Seen: `.glb` materials and
   views inside.* Good: the guide's names, one lit and one dark.

4. **Bridge door: nothing stops a player at the end of the passage.** Behind the door is a short passage with a plain end wall.
   That wall has no collision and the floor ends there, so a player walks through it and falls. *Seen: box and ray tests, old and
   new files.* Good: collision on the end wall, drawn as a closed door.

5. **Shield: the open drive doors stick out of it.** With `FTL_Doors_Open`, all the big doors reach about 9 m outside the shield.
   The open hangar door reaches 2.5 m outside. Weapons, dish, telescope and tractor stay inside. *Seen: every moving part
   tested against `shield.glb`.* Good: a second, wider shield for the open ship, or a written rule that the shield drops first.

6. **Derelict: it doesn't look long abandoned.** Its breaches still glow with hot orange embers, a ceiling light and door lights are on,
   and the hull is an even grid of clean plates. Black wreckage also pokes up through whole plates beside the bow
   breach. *Seen: `33_derelict`, close view of the bow, `.glb` materials.* The way in and the listening room are good. Good: cold, dark
   breaches, missing or buckled plates, and frost or dust.

7. **Wreck: the drive section ends in a flat black wall.** The aft end of `Piece_05` is one large blank plate, and it is among the
   biggest surfaces seen from behind. *Seen: two views from astern.* The other pieces show the right answer. Good: decks, torn coils,
   frames and pipes.

8. **Racked suits are too crude for where they stand.** Beside the real suit they are blocky, with broken pink lines round the cuffs and
   boots, and one fills the front of the airlock picture. *Seen: `28_airlock_inside`, close views.* Good: mark each rack with an empty
   and let the game place the real suit there, which also saves triangles on the ship.

9. **Home world picture: the sun is on the wrong side.** Halfword always shows its star one face, yet `26_home_day` lights the
   frozen far side, so half the picture is blank white ice. The planet model is fine. The shared `star_system.py`
   places the sun from the capital's position, so this one is for the coordinator. *Seen: picture, and the tool's sun
   direction against the settled ring.* Good: sun over the day side, with burnt land, the twilight ring and ice all in view.

10. **Two pictures spoil their subject.** `1b_unsealed` cuts off the tops of the open drive doors, which are the ship's big moment.
    In `15_station_hero` one armor plate is burnt out to plain white. *Seen: both pictures.* Good: the whole open ship in frame, and a
    softer rim light on that plate.

## NICE TO HAVE

- **Damaged ship:** a thin black sliver pokes through whole plates beside the bow breach (`31_damaged`, close view). The holes, decks and
  soot are otherwise convincing.
- **Wreck soot:** it falls in straight, blocky streaks on the big plates (`32_wreck`).
- **Airlock walls:** the upper part of the citadel lock's outer wall is flat black and reads as a hole (`28_airlock_inside`).
- **Craft:** the hatch side is one large plain slab, so `6_craft` looks boxy next to the ship. The other side is better.
- **`19_equipment`:** the scanner stands end-on, so its shape can't be read.
- **`21_combat`:** the shield touches the top edge of the picture.

## The author's own list

- **Damaged ship over budget (125,553 triangles):** minor. It replaces the normal ship and is never shown beside it. Trim it only if
  it is easy; hidden parts behind closed doors are the place to start.
- **Craft's shallow side lock:** minor. The hatch works and nothing in the brief asks for a walkable craft. A frame round the inner
  door would stop the black border looking unfinished.
- **Simplified racked suits:** matters. See 8.
- **Capital's day picture mostly ice:** doesn't matter. Ice fills only the inland edge of `50_capital_orbit`, and the city is clear.
  The planet picture is the one with the problem. See 9.

## Checked and good

- **Flying in:** the craft reaches the ship's hangar and both station bays without touching anything, gear up or
  down in the ship and gear down at the station. The hangar clamps close on its legs.
- **Berths:** the ship reaches both berths cleanly, and each gangway meets `Port_01`.
- **Ship airlocks:** closed doors block a person. With doors open, a suited-size box passes from outside to the corridor in both.
- **Derelict entry:** open in both the visible and collision meshes.
- **Weapons, launchers, tractor and thrusters:** nothing in front of them.
- **Movement:** walk, sit, aim, console, float, spacewalk and reach look right at the frames checked. `Visor_Close` moves only the visor.
- **Crew profile:** 6 seats, 3 standing posts, 6 escape hatches, 2 collars and 2 airlocks match, and the roles add up to 36.
  Living space was not recalculated.
- `check_set.py` finds no files needing fixes.

Not tested: whether the thrusters can push and turn the ship every way, and walking inside the station.

## Best five pictures

1. `1_hero`
2. `17_station_docked`
3. `7_launch`
4. `12_bridge_wide` (the new version)
5. `53_capital_landmark`
