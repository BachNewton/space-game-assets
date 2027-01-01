# Lamp Unbroken: crew profile

**Purpose:** refuge, and carrying people out from under fire. The Kindled lost their world, spent generations in
borrowed ships, and rebuilt with what they had. Nobody was left behind because no household was ever split up, so no
household is now.

**What they strive for.** That what was done to them is done to nobody else. Others took them in when it was dangerous
to, and they mean to repay that by going in themselves. Mendhome is green again, and its people made it so by hand.

**What stands in the way.** The Directorate left within living memory and still watches the system. On the other side
the Mandate takes worlds on its way. Every ship sent out is one less at home, and the assembly at Tableside argues over
each. Some say that a people with one world can't afford this. And a ship with forty places often has to leave a field
where hundreds are standing.

## Who lives aboard
- **Normally 12 people in three households**: nine adults and three children or elders. Every adult keeps two trades:
  three watchkeepers, two menders, a drive tender, a medic, a grower and a teacher. All nine can stand a bridge watch.
- **Fewest to fly her: 2**, one at the helm and one tending the drive, for a day or two.
- **Most in an emergency: 40** (12 residents and 28 guests) for up to two weeks. Larger evacuations go in relays to
  the Returning Place.
- **Families live aboard.** People carried out of danger arrive among others who have lived through the same, with their
  children beside them. It is also a risk that each household takes on by vote, and renews before every voyage. Voyages
  last three to eight months, with a season ashore between them.
- **Daily life:** one shared meal in the Commons, lessons in the School, work in the Growing Hall, and one repair a day
  done together. Once a week they drill for taking on wounded in the dark. Mends are finished in gold, so that whoever
  comes later can see what broke and that it held.

## Civilians
- **How many:** three of the 12 aboard hold no watch: the children and elders of the three households. Every working adult aboard
  stands a watch as well as a trade. Guests, up to 28 of them, are civilians too. At the Returning Place nearly all of the 150
  residents are civilians, and so are the people of the towns at home.
- **Resident** (`amarit_resident`): a grown member of one of the households, aboard between seasons ashore and counted
  among the guests. Cooks in the Commons, helps in the Growing Hall, and sits with people in the medical bay. Came
  aboard as one of the rescued. Work apron with one deep pocket.
- **Townsperson** (`amarit_townsperson`): lives at home on the ground, trades mended cloth and tools, and keeps the shelter under the street in order in case the Directorate returns. Long weather coat, wound wool scarf and tall boots.
- **Elder** (`amarit_elder`): teaches in the School and keeps the names of the households, including those that ended.
  Takes down the names of everyone who comes aboard, so that nobody can say later that they never existed. Long gown and
  a wool stole.
- Civilians wear no mark of affiliation and no rank. Skin tones (gold, bronze, night and pearl) run through every household; the
  brow folds and the dark band across the eyes are natural to all Amarit.

## Clothes
- **Handed down and mended:** a garment outlives its first wearer, so patches, a sleeve from another tunic and gold stitches are
  worn with pride. No two tunics aboard are quite alike.
- **Main trade**, by the color of the tunic's replaced panel: watchkeeper indigo, mender ochre, drive tender terracotta, medic sky
  blue, grower moss green, teacher plum.
- **Time aboard:** one gold band on the left cuff for each long voyage, up to three. Bands show experience and give nobody command.
- **Away from the ship:** a quilted jacket rebuilt from several older garments, with odd sleeves, bound wrists and shins, and
  sturdy boots. Pack, pouches, tool roll, shoulder lamp and scarf are shared from one locker.

## The bridge
- **Normal watch, 3:** helm, lookout, drive and systems. The drive tender or a mender takes the drive post.
- **Crisis, 7:** five seated (watchkeeper, helm, drive and systems, shield, rescue and craft) and two standing lookouts
  at the windows, who also work the beam projectors. The two others are the drive tender in the engine room and the
  medic in the medical bay.
- **Who decides:** the watchkeeper, a duty that passes to a new person every watch. Four seats share a horseshoe left
  open toward the bow, so nobody sits with their back
  to the view. Everyone speaks once, then the watchkeeper decides. Their seat has the gold-mended back; it is no higher.
- **Place:** the forward end of the Command module, a low nose over the craft bay roof, ahead of the bands. Its `Ship_Origin` empty
  lines the ship up with the bridge.
- **What they see:** the helm sits at the middle of three bow windows on a raised platform, with a lookout standing at each
  side window. Curved windows along both sides serve the horseshoe, and each of its seats has a periscope visor for looking
  past the bands. Every window has a shutter.

## Engine room
- **Place:** inside the core of the field generator, aft of the spine corridor, so its eight wall ribs are the inner legs of the
  eight coils seen outside. The `Room_Engine` empty on the ship marks the door sill.
- **Size:** 12.3 m long and 6.4 m across, in a core 14.5 m long and at least 6.8 m across.
- **Levels:** entry landing with the control station and hand shutdown; a gallery 1.0 m up around the drive; a service deck
  1.15 m down with coolant tanks, workbench and spare collars.
- **Heat and power:** copper pipes carry heat from the drive to the tanks, up the ribs and out to the radiator bands. Power
  leaves through the arms that tie the drive to the coils.
- **Who works there:** the drive tender, with a mender in a crisis.

## Medical bay
- **Place:** the Infirmary module, reached from the spine corridor. The `Room_Medical` empty marks the door sill.
- **Size:** 14.2 m long, 5.7 m wide at the waist and 3.7 m high, in a module 17.2 m long and 6.2 m across.
- **Beds: 7.** One treatment bed with the scanner, four ward beds, one wide low bed for visitors of other shapes, and one in the
  isolation room, which is also the surgery. One bed would serve 40 aboard; the ship carries seven because the people it
  brings home are often hurt or worn out.
- **Their idea of care:** nobody lies alone. Seats stand at the bedsides, quilts are pieced from cloth people brought with them,
  and window-shaped lamps give morning light to those who have been long without a sun.
- **Who works there:** the medic, with the teacher or a grower as second pair of hands.

## Design check

| Question | Need | On the ship |
|---|---|---|
| Room | 200 m3 each with families: 2,400 m3 | About 5,900 m3 of pressurized hull, 2,950 usable: 245 m3 each, or 74 with 40 aboard |
| Windows and decks | Living areas with shared space | Two decks per module; large galleries in the Commons, School, Growing Hall and Refuge B |
| Escape | 40 people plus 15%: 46 places | Four 12-place lifeboats, 48 places, `Escape_01` to `Escape_04`, on clear launch paths beside the bay |
| Docking | Ships, stations and craft | Two docking towers on opposite sides, and one craft bay with the Carried Ember |
| Crew airlocks | At least two | `Airlock_01` onto the balcony beside the workshop, `Airlock_02` onto the bay roof |
| Bridge | 7 in a crisis | `Seat_01` to `Seat_05`, `Stand_01` and `Stand_02` |
| Station | Two full crews of 12, or 80 evacuees | The Returning Place houses 150 residents and has 100 guest berths in twelve habitat modules; two ship berths and two craft bays; 24 lifeboats of 12 places, 288 against the 288 needed for all 250 plus 15% |
