# Review: Still Reckoning, the Quiet Order, the Oshene

**Verdict: strong and coherent, not ready yet.** The ship, bridge, station and beacon are plainly one culture and believable machines. Six things need fixing, mostly on the character, the suit and the pictures.

## MUST FIX

1. **MUST FIX: Plumbline and the `Aim` clip.** The weapon is upside down when aimed, with its grip and power cell on top.
   - Seen: test. I attached the weapon's `Grip_Main` to the crew's `Hand_R` as `build_equipment.py` describes and played `Aim`, frame 45. The hand's forward axis is right, but its up axis points straight down.
   - Good: with the same attachment, sights up, grip down, arm cradles on the forearm.
2. **MUST FIX: hands on the held weapon.** The Oshene isn't holding it. The right fingers stick out flat beside the grip, and the left hand lies open, palm up, under the power cell.
   - Seen: `20_equipment_held.png`, enlarged.
   - Good: fingers closed round the grip, the left hand supporting the body of the weapon, and a hand pose the game can use while an item is held.
3. **MUST FIX: EVA suit trim.** The gold rim round the visor breaks into dashes along its top and bottom edges, the neck line is a fragment, and the belt and thigh loops look like loose gold bars. The trim is sinking into the surfaces it sits on.
   - Seen: `22_eva_front.png`, `23_eva_back.png`, and close-ups of the head in `Visor_Close`, frames 1 and 30.
   - Good: one unbroken visor rim and neck ring, and tool loops that visibly attach at both ends.
4. **MUST FIX: no way into Small Proof in its bay.** On the raised clamps the hatch sill is about 2.7 m above the bay floor, and neither the bay nor the craft has steps or a ladder. On its own landing feet the sill is still about 2.1 m up.
   - Seen: `6_craft.png`, bay test renders with `BayClamps_Close`, and measured positions.
   - Good: a boarding stair or platform in the bay, and a fold-down ladder on the craft for landings.
5. **MUST FIX: airlock status lights.** Green and red are lit together over both doors, so they never say safe or unsafe. They are also part of the single `Airlock_nn_Room` mesh, so a game can't easily switch them.
   - Seen: `28_airlock_inside.png`, interior test renders, and the part list.
   - Good: separate, named safe and unsafe lamps, with only one lit in the picture.
6. **MUST FIX: pictures that crop or hide their subject** (guide section 12).
   - `13_bridge_station`: a black wedge covers the right third, and the hands and desk run off the bottom.
   - `16_station_top`: both craft pads are cut off. `17_station_docked`: the main tower's top is cut off.
   - `18_station_berth`: the berthed ship is cut off at the lower left, and light masts stand in front of the berths.
   - `24_eva_spacewalk`: a boot is cut off, and the airlock behind is nearly black.
   - `31_damaged`: the bow tip is cut off. `34_beacon`: the antennas are cut off.
   - `19_equipment`: the items hover above the surface, with their shadows detached.
   - Good: whole subject in frame, nothing in front of it, props resting on the surface.

## NICE TO HAVE

- **Suit racks.** The two suits in airlock 1 stand so close that their hands pass through each other (`28_airlock_inside.png`; overlap test). Bring the arms in to the sides.
- **Which way is down.** Decks, bridge and airlocks have their floors toward the stern, but the bay floor faces the keel. Its crew doors would open onto corridors turned 90 degrees. Add a visible transition, or note it for the game team.
- **Sit and Seated.** `Sit` ends with the hips behind the character's origin; `Seated` has them over it. With the character on a `Seat_nn` marker, `Sit` ends inside the chair back. Match the two, or write the offset beside the seat markers.
- **Hero view.** From port the ship reads as one rounded, submarine-like hull, and the idea of tall blades round a slit is clearer in `4_rear.png`. A view nearer the bow or stern would sell it better.
- **Crew uniform.** It is very plain beside the other sets: the collar stands off the neck, and the sleeve tops end in visible flat caps at the shoulder (`10_crew_face.png`). A closed collar, a softened shoulder and one small Order mark would help.
- **Station underside.** The service deck is one large blank face from below (test render). A few frames, hatches or pipes would give it scale.

## Checked and good

- The crew profile matches the model: 4 seats and 2 lecterns, 9 lifeboat hatches for 54 places, 2 crew airlocks, well over 36 windows, and two ship berths.
- The outer airlock doors slide clear of the hull and radiators. The gangway meets the ship's port. The bay clears Small Proof.
- `Walk`, `Run`, `Sit`, `Fall`, `EVA_Walk` and `Visor_Close` look sound at the frames I viewed, and the `Seated` pose fits the bridge chair.
- The bridge matches its windows outside. The derelict's entry room and the breaches show real structure.
- No solar panels, no large bare glass, and no thrusters or guns in front of windows.

Not tested: thruster balance, the full docking paths, and collision meshes.

## Best five for the showcase

1. `14_bridge_view.png`
2. `15_station_hero.png`
3. `4_rear.png`
4. `7_launch.png`
5. `21_combat.png`
