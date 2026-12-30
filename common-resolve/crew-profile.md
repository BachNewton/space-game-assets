# Crew profile: *Common Resolve*

**Purpose:** long-range exploration, with first contact and rescue as standing duties. It can fight, and trains to.

| Question | Answer |
|---|---|
| Ship's complement | **310**: 220 crew and 90 family members |
| Bridge crew | **7** at full readiness, **3** for quiet cruising (command, helm, operations) |
| Families aboard? | **Yes.** Expeditions last years, and this culture won't ask people to choose between the work and their children |
| Shifts | Three of about 70, plus 10 on call |
| Guests in an emergency | About 150 for a few weeks, sleeping in the commons and hangars |

## Who does what

Science 62, engineering 54, flight and hangar 28, operations 26, medical 16, security and gunnery 16, teaching and
family services 10, command 8.

Bridge stations: command, helm, operations, sciences, tactical, engineering, communications. Any trained adult can
stand in as lookout, so there is room for visitors to stand behind the rail.

A medic joins the bridge at full readiness and stands behind the rail.

## How the ship answers this

Measured from the finished model by `build_ship.py`:

- **Room to live.** The hull is about 185,000 m³. Treating half as pressurized gives about 300 m³ a person including
  work areas, closer to a small town than a submarine.
- **The commons.** One shared space amidships, under the 20 armored skylights: school, dining, garden, theater.
- **Everyone can leave.** 26 lifeboats with 14 places each make 364 places: everyone aboard plus 17%.
- **Going outside.** Four crew airlocks, with handrails to the bridge, hangar and drive.
- **In a fight.** Families shelter in the commons core, the point farthest from both the hull and the drive.
- **At a station.** Docking takes two ports, so families and cargo never share a gangway.

## Engine room and medical bay

- **Engine room.** On the centerline in the lower half of the hull, just ahead of the FTL cells: 18.8 m wide, 25 m long and
  12.6 m high, on two levels. Its floor center is at ship position (0, -33.5, -5.6). At least two engineers are always on
  watch, one at the upper control station and one on the floor.
- **Medical bay.** Port side, middle deck, between the bridge and the commons: 16 m by 13 m and 3.2 m high. Its floor center
  is at ship position (21, -47, 0). Seven beds, one of them in a closed care room, plus a treatment bed and a bed for
  visitors of other shapes. One medic is always on watch and a second is on call.

## Civilians

The 90 family members are the ship's civilians: partners, parents and children of the crew. They hold no rank and stand no
watch, and they wear their own clothes. Three people stand for the wider human public in `civilians/`:

- **The resident** lives aboard. She came with her partner and looks after the plants: the garden in the commons most of the
  day, and the planters on the bridge when it is quiet. Other residents cook, teach a class, study, paint or raise children.
- **The townsperson** lives in Commonhold, the capital, and works the harbor ferries. He ties up boats, loads cargo and
  helps passengers across the gangway in any weather.
- **The elder** taught in a ship's school for years and has retired to Commonhold. She reads to children, walks by the water
  and answers letters from former pupils who now serve far away.
