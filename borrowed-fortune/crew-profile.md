# Crew profile: Borrowed Fortune

The Loose Tide has a home moon, Slackwater, and a capital, Tidefall, but no flag, and no port gives a ship its orders.
Most Pellin are born under Slackwater's green hills and leave as soon as someone will share a berth. A ship belongs to
the people who work her, in equal shares, and a crew is only as big as the profit it can split. That keeps Borrowed
Fortune streamlined: nobody aboard is a passenger in ordinary times, everyone can do two jobs, and no children ride on a
run that might be chased.

**Complement.** Five partners: a pilot, a drive-minder who is the ship's engineer, a crane hand, a broker who buys and
sells, and a runner who flies the Loose Change and is the ship's medic. Two can bring her home. In an emergency she carries fourteen, because the false panels have
hidden people as often as goods, and turning away someone who is running is the one thing a crew is never forgiven for.

**Bridge.** Two on a normal watch: the pilot seated, one partner standing at the crane window. In a crisis all five come
up: pilot, drive and shields, and guns in the three sliding seats, tractor and crane standing at the side window, and
the broker standing behind them, talking. Whoever sits in the pilot's seat decides while the ship is moving, so that
seat is furthest forward, in the middle of the glass. Everything else is settled by a vote at the galley corner.

**Watches.** The drive-minder is on call for the engine room at all hours and naps in the hammock above it on long
runs. In a crisis the drive seat on the bridge does the same job from further away. The runner keeps the medical bay;
the broker is second pair of hands there, having the best bedside manner aboard.

**Engine room.** The Follower, a field coil a quarter the size of the big drum's, stands in the port hull beside the
drum's after end. It turns on the same axis with the same sixteen cells, and the drum copies whatever it does. Feeds
come in from the drum to starboard, leave aft for the three drives, and shed their heat into the hull to port. A
coral handle by the door throws the drive out by hand.

**Medical bay.** On the lower deck between the bow airlock and the hidden bay, so anyone hurt outside or in the Loose
Change is carried through one door. Nobody is left alone in it: there is a rocker beside the bunks for a friend.

**Life aboard.** Runs last three to ten weeks. Families live at Finders' Wharf, where partners swap out between runs.
Aboard, there are five small cabins with real windows, one shared table, and a standing argument over the music.

**Civilians.** None live aboard: the ship carries five partners and, now and then, people in trouble. About four hundred
Pellin live at Finders' Wharf, families included. The one in `civilians/pellin_resident.glb` mends cargo nets in the
small bays by day and runs the wharf's supper table at night, and knows which partners owe for how many dinners. The
townsperson keeps the hanging terraces of Tidefall, in a rain vest and a wide hat against the drizzle. The elder worked
cranes for forty years, now rings the harbour bell, and has opinions on everybody's knots. Pellin skin runs from peach
and brick to plum and cocoa, in every family and every trade.

| Check | Needed | In the model |
|---|---|---|
| Room | 5 people x 150 m3 = 750 m3 | Forward hull, wheelhouse and aft hull, about 1,500 m3 gross, half usable: 750 m3 |
| Room in an emergency | 14 people, days only | About 53 m3 each, plus the 630 m3 hidden bay under its force field |
| Windows and decks | Five cabins and a mess on two decks | 8 windows on the upper deck, 4 on the lower. The four on the false panels are fakes |
| Escape | 14 + 15% = 17 places | 3 pods of 6 = 18 places, `Escape_01` to `Escape_03` |
| Docking | One collar, one craft | Bow collar `Port_01`, bay with the Loose Change |
| Crew airlocks | 2 | `Airlock_01` on the port flank, `Airlock_02` in the belly for quiet exits |
| Bridge | 5 crisis stations | `Seat_01` to `Seat_03`, `Stand_01` and `Stand_02` |
| Engine room | One great machine, two levels | 6.9 x 5.6 x 7.0 m in the port hull, y 11.3 to 16.9 of the ship's layout, between the stores room and the courier drive |
| Medical bay | At least 2 beds, 1 for visitors | 6.6 x 4.4 x 2.55 m, y -12.05 to -7.65: 2 bunks, a visitor's couch, a treatment bed and a surgery table |
| Station | Two visiting crews of 5 | 12 guest bunks at Finders' Wharf, beside homes for the partners' families |
