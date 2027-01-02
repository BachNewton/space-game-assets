# Standing Order: crew profile

The Directorate believes that order is a record nobody can dispute. The ship exists to stop a vessel, take it whole into
the gate, inspect it, and hold its people until the paperwork is settled. She is a courthouse, customs shed and
detention block in one hull.

**What they strive for.** An end to the years before the record. Tarrow's rivers were fought over until a third of its
people were dead, because nobody could prove whose water it was. Writing it down ended that. Nobody on Tarrow has
starved or been robbed of a ruling since, and its gates are what the Mandate's assaults break on.

**What stands in the way.** Tarrow is worked out. It lives on water, ore and labor from elsewhere, and it takes them
with permits that only it has signed. It held Mendhome for that and was driven off. Inside, more and more officials see
what the rules do to people. A refusal needs a form, and the form needs a second signature.

## 1. Complement

**660 at full book: 420 staff and up to 240 detainees.** A normal patrol holds about 110 detainees.

| Staff | Number | Work |
|---|---|---|
| Ship's section | 96 | Flight, reactor, drives, damage control |
| Inspection section | 104 | Gate, scanners, berthing arms, boarding, *Second Notice* |
| Custody section | 88 | Cells, meals, hearings, detainee welfare returns |
| Registry section | 72 | Records, translation, permits, appeals |
| Gunnery and Cordon | 36 | Lances, torpedoes, tractors, shield |
| Medical and stores | 24 | Medical bay (10: two surgeons, eight medics), galley, laundry |

Fewest that can fly her: **34**, two watches of 17, with the gate shut. Emergency limit: **900**, doubled up in cells
and corridors for ten days.

## 2. Bridge

The bridge sits on top of the gate, with nothing of her own ahead of its windows. The windowed hall above the launch bay
is the inspection hall, where officials watch a taken vessel in the dock.

Normal watch **9**; crisis watch **15**: twelve seated, three standing.

- Front row, *movement*: helm, thrusters, drives, traffic.
- Middle row, *control*: gate and shutters, tractors, scanners, Cordon.
- Back row, *record*: lances, torpedoes, custody, signals. All three rows face the windows.
- Gallery: the **Presiding Registrar** at the centre decides. The **Countersignatory** stands to one side and the
  **Recorder** to the other. No boarding, shot or detention is lawful until the second signature is given.
- Helm is `Seat_02` and thrusters `Seat_03`: windows fill 30% of the view there, and 65% of what lies straight ahead is clear.
- The railed **inspection step** at the glass, `Stand_04`, is where the Registrar goes to look at a vessel in person. The
  view fills 72% of the screen.
- The bridge has no engineer or medic of its own. The drives desk speaks for the **duty engineer** in the engine room, and
  the custody desk for the **duty medic** in the medical bay. Both are on every watch.
- On a normal watch eight sit, some covering two desks, and only the Registrar stands.

## 3. Who lives aboard

Staff and detainees only. **No families.** A century ago local garrisons lived with their households among the people
they policed, and favors followed. The Directorate's answer was distance: staff serve 180-day terms, never in their
home district, and families live in the residence blocks at Central Registry. Voyages last 40 to 60 days. Life runs in
three eight-hour shifts, with assigned seats at meals, one hour of exercise in the block corridors and one personal
drawer each. Detainees have the same cabin, the same meals and the same window as staff. Officials are proud of that.
They do not ask what the detainees think of it.

## 4. Does the design match?

| Check | Needed | Built |
|---|---|---|
| Room | 660 x 150 m3 = 99,000 m3 | About 215,000 m3 of hull, half for machinery: 107,000 m3, or 162 m3 each |
| Emergency | 900 for ten days | 119 m3 each |
| Cabins and cells | 660 berths | Rows of identical outer cabins, two berths and two windows each; inner cabins for the rest |
| Escape | 660 + 15% = 759 | 32 pods of 24 = 768 places, `Escape_01` to `Escape_32`, beside the cells |
| Docking | Boarding parties and transfers | 10 collars (`Port_`), 4 crew airlocks (`Airlock_`), one launch, four berthing arms |
| Holding | Detainees processed at the bay | Holding pen, crew doors and control room in the launch bay |
| Bridge | 12 seated, 3 standing | On top of the gate, floor centre (0, -64, 36.25), about 26 x 14 m. `Seat_01` to `Seat_12`, `Stand_01` to `Stand_03` and the step `Stand_04`, Registrar at the centre of the gallery. The `Seated` clip fits with the character placed on `Seat_nn`; `Sit`, `Stand_Up` and `Console` put the hips 0.39 m behind the character's origin, so place it 0.39 m in front of `Seat_nn` (offsets in `stelk_crew.movement.json`) |
| Engine room | Duty engineer and six on watch | In the reactor section between the field spines: 22 x 14 m, 12 m high, reactor shaft 26 m tall. Centre (0, 62), floor at z -6. Three control desks, two galleries, and a shutdown that takes two people |
| Medical bay | 660 people, about 2% ill at once: 13 beds | In the second cell block: 20 x 20 m, 3.4 m high, centre (0, 32, 0). 14 beds, a treatment bed and an isolation room |
| Station | Two full crews, 1,320 people | Central Registry: residence and transit blocks, two starship berths, gangways at the gate ports |

## 5. The medical bay and the detainees

Staff and detainees have seven beds each: the same bed, the same daylight panel, the same visitor's chair. The only
difference is a glass screen and a gate on the detainees' side, which opens on two signatures. Beside it is an ochre handle
any medic may pull without them, and every pull is reported. The Directorate reads the equal beds as proof that it is fair.
It has never asked why its fairness needs a gate.

## 6. Civilians

**No civilians live aboard the Standing Order.** They live at Central Registry and on Tarrow. All Stelk share one grey-green skin color,
a little lighter or darker from person to person, and it says nothing about them.

- **Resident**, `stelk_resident`: a dock porter at Central Registry. She lives in the residence blocks, where the
  families of serving crews live too. She moves cargo through the launch bays, and nothing leaves until its tag has been
  read twice. Now and then she reads one wrong, and a family's belongings reach them. Blue work jacket with the sleeves
  rolled, load belt, boots.
- **Townsperson**, `stelk_townsperson`: keeps a river lock in Meridine Court. He opens gates and notes water levels.
  They have fallen every year he has worked there, and his reports come back stamped as received. A straight coat of pale
  drill for the dry heat, with a hard-wearing reed-green front, and the marks of a water gauge up the left forearm.
- **Elder**, `stelk_elder`: a retired teacher in Meridine Court. She taught three generations to write a clear complaint
  and still helps neighbors with their appeals. Two of them have won. Long wool wrap, a stole, and slow, careful steps.

## 7. People for the game: `people-kit/`

`people-kit/stelk_kit.glb` holds every part on one skeleton, `kit.json` says how they combine, and `../tools/people_roll.py`
shows how to pick at random. Eight faces, two of them old, all with their own jaw plates: one plate, two stacked, two in a
row, a line of small studs, or heavy old ones.

- **Hair.** Regulations allow staff three cuts: regulation, close and knot. Civilians wear any of nine. A Stelk home on leave
  is easy to spot, because the hair is still regulation.
- **Uniform.** The front panel and the registry tab show the section: grey and ochre for ship's, reed for inspection, rust for
  custody, paper for registry, blue for gunnery, teal for medical. Steel squares on both cuffs show the grade, one to four.
- **Field issue.** Dust canvas, dark yoke, harness, knee plates and laced gaiters, one pattern for everybody. The sun hat is
  for Tarrow's long dry days, up to 32 degrees. Sections are not shown in the field; the grade squares are.
- **Numbers.** Chest and back carry a plate of six squares, filled or empty. The kit has six marks (`Gear_number_1` to `_6`).
  The random pick can give two people the same one, so a game should hand them out one each within a team.
