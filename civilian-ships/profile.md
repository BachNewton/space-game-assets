# Civilian ships

Six working ships that share the galaxy with the eleven cultures. They carry most of what keeps worlds alive, past borders,
blockades and wars that aren't theirs, and most of them are unarmed. Any culture may own any of them: only the paint changes
(`liveries.json`). None is a warship. The freighter, miner and trader carry one small point-defense mount against rocks and
pirates; the liner, the rescue ship and the ferry carry nothing. Only the liner and the rescue ship have a shield, and it is
a light one. All six dock at the shared collar, 2.4 m across, at the height of the ship's own centre line.

| Ship | Job | Length | Crew | Guests | Usual trip | Fewest hands under way |
|---|---|---|---|---|---|---|
| **Slow and Certain** | bulk freighter | 320 m | 16 | up to 4 | 3 to 10 weeks | 2 on watch |
| **The Scenic Route** | passenger liner | 262 m | 160 | 600 | 6 to 20 days | 7 on watch, 60 more looking after people |
| **Stubborn Ounce** | mining and salvage | 112 m | 18 | none | 2 to 5 months | 3: pilot, arm driver, engineer |
| **Kitchen Table** | family trader | 38 m | 4 to 8 | none, but often one | home all year | 1, with the door open to the living deck |
| **Nearest Hand** | rescue and hospital | 114 m | 40 | 60 patients | 3 weeks on station, out within 6 minutes | 4 |
| **Every Half Hour** | shuttle-ferry | 20 m | 1 or 2 | 30 | 10 to 40 minutes | 1 |

## Slow and Certain: bulk freighter
**Owner.** A haulage company that also owns eleven sisters just like her. The crew own a share of each cargo delivered on
time, so a detour round a war zone comes out of their own pay, and so does a distress call.
**Life aboard.** Sixteen people in two watches live in the forward house, each with a window. Partners may sign on together;
families keep their home ashore. The mess is behind the wheelhouse. Whole colonies wait for what hangs on her keel, and the
crew know their names and how many weeks of food they have left.
**How so few manage.** The cargo looks after itself. Fourteen units hang on the keel, and every one is locked, powered and watched
by its own clamp. Yards swap the units, not the crew: `Clamps_Release` lets go of all of them, and each `Cargo_nn` is its own part.
**Why this shape.** The keel is a long beam, with people at one end and engines at the other, so noise and heat stay 200 m
from the bunks. Three square hoops carry the faster-than-light field round the whole load, however bulky. Nothing is there
for show. She can't run and she can't hide: her safety is the convoy, if there is one.
**Safety.** Lifeboats hold everyone and a few guests with room to spare. One point-defense mount.

## The Scenic Route: passenger liner
**Owner.** A cooperative of harbor towns. She calls at small places that no fast ship bothers with. For many of them she is
the only way in, and for some people the only way out.
**Life aboard.** 600 travelers in ordinary cabins, all of one class: settlers, workers, students, people moving because they
must. About 160 crew, many of them couples; some twenty children of the crew live aboard and go to school with the
travelers' children. The purser decides what to do about passengers whose papers are false, and every port has a different
opinion on that.
**Where people look out.** The long arch over the hull is a promenade from end to end, with windows on both sides. *First
Look* is the lounge in the bow, where people see the world that they have staked everything on. *Last Look* is in the stern,
for those leaving something behind. Between arch and hull lies the open garden court, seen from both. Shutters roll down
over the windows for the jump and in bad weather (`Shutters_Close`).
**Why this shape.** Two decks of view instead of one tall block: the arch puts everyone near a window. Engines sit in fairings on
the quarters, behind and below every window, so nobody looks at exhaust.
**Safety.** Sixteen lifeboats of 56 places: 896 for 760 people. Light shield. No weapons.

## Stubborn Ounce: mining and salvage ship
**Owner.** The eighteen people who work her, in equal shares. One of the shares belongs to the ship and pays for parts. In a
bad season there is nothing left for anyone else.
**Life aboard.** Five months at worst. No small children, but several parents work beside grown sons and daughters. The cab
leans out to port because the arm driver must see both hands; the mess is right behind it, so the driver is never alone. A
tired driver is how people die in this trade, and anyone may call a stop.
**The work.** The starboard arm cuts, the port arm picks up, and both feed the mouth, where rollers crush the rock before it
goes up to the hopper. Four legs swing out and grip the rock face (`Anchors_Deploy`). In a wreck yard the same arms take
ships apart, slowly, because there may be bodies aboard, or air.
**Why this shape.** She was built round the crusher and has been added to ever since. The three engines came from three other ships.
**Safety.** Two lifeboats of 12. One small mount that breaks stray rocks.

## Kitchen Table: family trader
**Owner.** The family in her. Two or three generations, 4 to 8 people, and often a passenger who can't afford the liner or
doesn't want to be listed on one.
**Life aboard.** The upper deck is where they live: the large window amidships is over the table where schoolwork, accounts
and decisions are done. The lower deck is the shop. At each stop the flank folds down into a ramp and a counter
(`ShopFront_Open`), and the stock is there on its shelves. One bad stop, one inspection or one failed seal can cost them the
ship, and the ship is all they have.
**Trips.** A round of about nine stops, three to six days apart. At some of them no other ship calls, so she carries the
medicine, the mail and the news, and what she saw on the way. She lands on her own legs where there is no dock.
**Why this shape.** A short, high hull with one great ring round its waist, because one large second-hand ring was cheaper
than two good small ones. Every plate that has been replaced shows, and each of them is a year they nearly lost her.
**Engine room** (`kitchen_table_engine_room.glb`). 6.8 m long, up to 6.2 m wide, 5.7 m high: the full height of the hull abaft the
living deck, on two levels. Its floor centre is at `EngineRoom_01` in the ship, (0, 6.0, -3.2), facing the bow. The machine is the forward end
of the drive that is seen from outside; its four thick feeds run out through the hull to the ring, on the same diagonals as the struts.
The upper door leads to the living deck, the lower one to the shop. The bench, the armchair and the plants are here because
it is the warmest room aboard, and because somebody sits with the drive at all hours. The heights of the children are marked beside the lower door.
**Safety.** Two pods of 5. One small mount.

## Nearest Hand: rescue and hospital ship
**Owner.** A rescue service paid for by every port on her route, whatever its flag. She goes to anyone who calls.
Governments have asked her to make exceptions, and some have stopped paying.
**Life aboard.** Forty: ten to sail her, eighteen medics, twelve rescuers. Three weeks on, three weeks at home. No families
aboard, but relatives of patients may ride along, and there is a chair for them beside every bed. After a battle there are
more wounded than beds, from both sides, and the medics choose the order by need and nothing else.
**Why this shape.** Two slim hulls with clear space between, so that a drifting boat or a person in a suit can be brought into shelter
from either end: arms close round a boat (`Cradle_Close`), gangways reach it (`Gangways_Extend`), and a grab line runs the whole way.
The hospital lies across the top, away from engines and docks. The striped tower carries a light that turns all the time. It can be seen
long before the hull can, and that is the point.
**Ward** (`nearest_hand_ward.glb`). 14.6 m wide, 13.4 m long, 2.95 m high, in the front of the hospital deck behind the four red-framed
windows. Its floor centre is at `Ward_01` in the ship, (0, -16, 9.2), facing the bow. Eight beds, a wide warm nest for visitors of other
shapes, a treatment bed with a scanning arch, an isolation room with its own door that is also the small operating room, the medics'
desk in sight of every bed, and window seats. It is one of four wards; the others have no model.
**Safety.** Four lifeboats of 30: 120 for 100. Light shield, large enough for a small ship alongside. No weapons.

## Every Half Hour: local shuttle-ferry
**Owner.** The town or station she serves. The fare is small and children ride free. She is the first ship to be seized for
a war and the last to stop running in one.
**Life aboard.** Nobody lives aboard. One pilot, and a second hand at busy times. Thirty seats, all of them facing the middle, with a
clear corner for a pram or a wheelchair, luggage shelves, grips for those who stand, and the route shown as a line of lights.
**Why this shape.** Both ends are the front. She never turns round at the end of the line: the pilot walks to the other cab, and the four
drums push the other way (`Drive_Reverse`). There are street doors for the ground and round hatches for stations.
**Where people look out.** Six windows on each side, and a clear view ahead through the cab door.
**Safety.** Two pods in the roof hold everyone. No weapons and no shield.

## The two that were hurt
- `slow_and_certain_damaged.glb`. An engine fire that broke out through the port side, three units lost and one torn open, a coil hoop with
  a corner gone, one of the two lifeboats launched. The forward house still has light. She can be towed home.
- `kitchen_table_derelict.glb`. Found after many years. The shop front hangs open, and `Entry_01` is the way in. One lamp
  still blinks. One pod is gone, so somebody got away. The table is still laid, so they had no warning.
