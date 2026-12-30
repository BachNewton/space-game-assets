# Review: Borrowed Fortune, the Loose Tide, the Pellin

**Verdict: one of the most distinctive sets, not ready yet.** The ship, station and capital are bold and clearly one culture. Seven things need fixing. Most are local; none needs a redesign.

## MUST FIX

1. **MUST FIX: Finders' Wharf, both craft bays. The station's hull skin covers the back wall of each bay.** Both crew doors are hidden behind it, and so is the lower part of the control room, so nobody can get in or out. Outside hull windows show at ceiling height.
   - Seen: test renders inside bay 1, and straight lines cast at its back wall. `Hull_LongHaul` is hit at 7.0 m, the doors at 7.4 m and the wall at 7.6 m. Bay 2 has the same layout and the same gap to the hull.
   - Good: the hull cut away behind each bay, or the back wall moved in front of it, with both doors and the whole control room visible.
2. **MUST FIX: Loose Change, the pilot can't see out.** From inside, the windscreen is a blank grey wall 0.6 m ahead of a point at pilot's eye height. Players fly this craft.
   - Seen: test renders in the cab, and lines cast forward at three heights. Each hits the solid `Tug_CabShell`.
   - Good: a real opening behind the ribbed windscreen, clear glass, and a console below the sight line.
3. **MUST FIX: EVA suit boots.** The turquoise leg pokes through both grey boots at the ankle, standing and walking.
   - Seen: `23_eva_back.png` (small green spikes on both boots), `24_eva_spacewalk.png`, and `Walk` frames 1, 7, 14 and 20.
   - Good: no leg surface inside the boot, or a leg that ends just below the boot top.
4. **MUST FIX: airlock status lights can't be switched.** The safe and unsafe lamps are part of the single `AirlockRoom_nn` mesh. The parts `Airlock_nn_Light_Safe` and `Airlock_nn_Light_Unsafe` don't exist.
   - Seen: part list of `borrowed_fortune.glb`. The picture itself is right, with only one lamp lit.
   - Good: two separate, named lamps for each airlock (guide section 13).
5. **MUST FIX: racked suits.** They are blocky dolls with square arms and black ball helmets, beside a smooth real suit with a clear visor. They fill the left of the picture.
   - Seen: `28_airlock_inside.png`, and test renders of both airlocks.
   - Good: a reduced copy of the real suit, with its rounded limbs, clear visor and pack.
6. **MUST FIX: hull skin inside the doorway of airlock 1.** A turquoise and white sliver of hull cuts through the yellow sill, and more hull shows down the inner edge of the frame.
   - Seen: `24_eva_spacewalk.png`, and close-ups of the threshold. It doesn't block a person.
   - Good: the hull opening cut back behind the frame all round, with a clean sill.
7. **MUST FIX: the view from the bridge is veiled.** The windows are large and well placed, but the glass lays a grey-green haze over everything, so space looks like fog and the stars fade.
   - Seen: `12`, `13` and `14_bridge_view.png`, against the dark sky in every outside picture. The glass is pale and picks up the room light.
   - Good: near-black space and crisp stars through the glass, with only a faint reflection at the edges. Give `14` something worth looking at, such as Slackwater or the ringed planet.

## NICE TO HAVE

- **Ship's bay is a few centimetres tight.** Loose Change, parked with its feet down, has 1.44 m to the locker side. The target is 1.5 m. Slimmer locker handles would nearly fix it.
- **Left hand in `Aim`.** The thrower sits upright and the right hand grips it, but the left hand cups the air 13 cm from the front grip, and the stock floats ahead of the shoulder. `20b_thrower_held.png` shows a better hold.
- **Suit details.** The helmet lamps barely touch the helmet, the visor rim is visibly made of short blocks, and the boot magnets look like loose glowing cubes (`22_eva_front.png`).
- **`19_equipment.png`.** The items hover above their shadows, and the baton's tip overlaps the thrower. Lay them on the surface, apart.
- **`18_station_berth.png`.** It shows an empty berth with the gangway stowed. A ship nosing in would explain it at once.
- **`13_bridge_station.png`.** We see only the back of the pilot's head, and a patch of floor is blown out. A front three-quarter view would sell the character.
- **Collision part names.** The forward hull has 79 collision pieces, and the later ones have names ending in symbols and unprintable characters. Number them `_01`, `_02` and so on, because some engines will reject them.

## Requested checks

- **Suit elbows and backpack: pass.** Nothing touches in `Walk`. Across 14 frames the arms stay at least 6.8 cm from the pack. The smallest gap is 5.4 cm in `EVA_Walk` and 7.0 cm in `Run`.
- **1.5 m to spare in every bay: station yes, ship just short.** Measured with the feet down, to the nearest solid part other than the floor.
  - Station bays 1 and 2: 2.5 m or more to the bay's fittings and 3.1 m to the hull skin. The tail is 1.25 m from the force field, which isn't solid, and about 1.7 m from the line of the closed doors.
  - Ship's bay: 1.44 m to the lockers and 1.54 m to the closed door panels. The way out is clear with the doors open.

## Checked and good

- The crew profile matches the parts I counted: 3 seats and 2 standing places, 3 pod hatches, 2 crew airlocks and one collar.
- The ship's port meets the berth 1 gangway exactly, and the clamps reach it.
- A person-sized box passes both airlocks and the derelict's entry, with no hull or collision in the way.
- With the turrets raised, no beam, torpedo or main engine line hits the ship.
- The crew's `Walk`, `Run`, `Sit`, `Talk`, `Console` and `Fall` look sound at the frames I viewed. The seated crew fit their chairs, and the shutters close.
- The derelict's room and the breaches show real structure, and the soot fades outward properly.

Not tested: thruster balance, the shield's distance from the hull, a full approach to berth 2, and the wreck's inner faces up close. The star's color was left out as asked.

## Best five for the showcase

1. `1_hero.png`
2. `17_station_docked.png`
3. `53_capital_landmark.png`
4. `7_launch.png`
5. `4_rear.png`
