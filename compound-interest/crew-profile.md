# Compound Interest: crew profile

The Ledger Houses began as keepers of other people's valuables: whoever held your goods had to live beside them. A
House therefore puts its own families above the vaults. Their presence is the guarantee, so the ship is a home, a
market and a treasury in one, and it is built to protect all three.

**What they strive for.** A galaxy in which every promise can be enforced, so that strangers can trade instead of
fight. It works: enemies who won't speak to each other will both sign a contract that a House holds.

**What stands in the way.** A contract has no mercy in it. The Houses sell medicine at a price that some worlds can't
pay. They supply the Directorate through guarded gates, and argue among themselves about what their goods are used
for. When a House fails, everyone it guaranteed fails with it, so they hide their losses from each other, and the
Auditors are feared.

## Complement

| Who | Normal |
|---|---|
| Ship's crew: watch officers, drive and vault engineers, medics, bay and pier hands, guards | 72 |
| Trading staff: factors, assayers, clerks, arbiters | 48 |
| Families of the House, from infants to retired factors | 60 |
| Guests: visiting traders, clients guarding their own deposits, passengers | 60 |
| **Total** | **240** |

- Fewest that can fly her: 9, one watch of five on the bridge and four in the drive section, for about three days.
- Most in an emergency: 480, with evacuees sleeping in the trading hall.

## Bridge

- Normal watch, 5: helm, pier traffic, drive engineer, signals, and the Watch Factor standing at the table.
- Crisis, 8: six seated and two standing. The seats are helm, pier traffic, drive engineer, signals, guns, and shields.
- The Principal stands on the raised step behind the cargo table, looks forward over it, and decides where the ship
  goes and when it leaves.
- The medic of the watch stays in the medical bay and answers to the bridge through signals. The drive engineer's partner
  stands in the engine room, so no order to the drive depends on one person.
- The lookout, a step and a rail at the port-quarter glass, belongs to nobody. Whoever comes off watch may stand there
  (`Stand_03`).
- The Auditor stands opposite, facing the Principal. No weapon may fire first without the Auditor's countersignature. Return fire needs none.

Seats in the bridge file: the clip `Seated` fits every `Seat_` marker as it is. The clip `Sit` ends a little further back, so
move the character by the seat offset recorded in `ombrey_crew.movement.json` when using it.

## Engine room and medical bay

| | Engine room | Medical bay |
|---|---|---|
| File | `compound_interest_engine_room.glb` | `compound_interest_medical_bay.glb` |
| Place in the ship | On the centreline above the launch bay and below the trading hall, inside the ring of eight coil columns | Port side of the launch-bay deck, just aft of the bay, so the injured come straight in from a shuttle |
| Origin in ship coordinates, metres | (0, 0, 2.20), not turned | (14.55, -0.10, -2.95), not turned |
| Size inside | Eight-sided, 24 m across, 11 m high, two levels | 9.1 x 14 m, 2.8 m high |
| Watch | 4: chief engineer in the pulpit, one at the column board, two hands | 2: medic and orderly. Six medical staff in all |

**Engine room.** One coil core as tall as the room feeds the eight columns outside. Its feeds and upper arms leave through
the walls at the heights where the cage's own feeds and mounts reach the hull. Coolant runs from the plinth through four
pumps to two finned exchangers, then up to the radiators on the after quarters. If all power fails, one person can close
the dampers by turning the hand brake on the gallery.

**Medical bay.** The Houses call it the House of Care. Care is the one thing aboard that is never entered in a ledger:
nobody is billed, guests included. The medics have asked the Principals for a century why that rule ends at the
airlock. Five beds for 240 people, a wide lifting bed for visitors of other shapes, a treatment bed with a scanner
arch, an isolation and operating room, and a chair beside every bed.

## Who lives aboard, and why

Families come along because a contract is only as good as the people who stay with it. Children learn weighing,
languages and arbitration on the hall's galleries. They marry between Houses, and those marriages are contracts too,
which not all of them would have signed. A circuit of eight to twelve ports takes about fourteen months, with a week
or more at each. Days run by the market bell: vault count, trading, a shared evening meal in the House gallery at the
stern. Guests change at every port.

## Uniform, departments and ranks

The crew wear the burgundy House jacket. A band at the collar and cuffs gives the department, and brass strokes on the left
of the chest give the rank, counted the way the Houses count: one stroke at a time.

| Department | Band | Who |
|---|---|---|
| Watch | Cream | Helm, signals, watch officers |
| Drive | Copper | Drive and vault engineers |
| Care | Teal | Medics and orderlies |
| Piers | Slate blue | Bay and pier hands, shuttle pilots |
| Guard | Charcoal | Vault and boarding guards |

| Strokes | Rank |
|---|---|
| None | Hand |
| 1 | Senior hand |
| 2 | Officer |
| 3 | Head of department |

Away from the ship they change into field dress: a belted canvas jacket, a short burgundy cape against sun and grit with the
same band and strokes, leather gauntlets and strapped boots. A trade party inspects goods where they lie, so its gear is a
locking strongbox pack, weigh pouches, an assayer's roll, a shoulder lamp and a wide hat.

`people-kit/` holds all of this as separate parts, with the faces, hair and civilian clothes. `ombrey_crew.glb` wears the plain
jacket without band or strokes.

## Civilians

Of the 240 aboard, 168 are not ship's crew: 48 trading staff, 60 family members and 60 guests. They wear what suits their
work; only the ship's crew wear the burgundy jacket with the brass closure.

| File in `civilians/` | Who | What they do all day |
|---|---|---|
| `ombrey_resident.glb` | A family member who keeps the kitchen of the House gallery | Feeds the galleries and the watch, and hears what the guests say at table. The Principal asks for her opinion before signing. Linen with rolled sleeves, a long apron, an ochre sash |
| `ombrey_townsperson.glb` | A weigher on the Bonded Quays of Highbalance | Checks cargo against the public scales from first boat to last, in the wind off the harbor. Has refused bribes from two Houses and lost a post for it once. Quilted vest over a pale shirt, wide trousers, an ochre sash |
| `ombrey_elder.glb` | A retired factor who came home to Copperline | Was sent wherever a contract had broken, to find what both sides could still keep, for thirty years. Now argues in public that a guarantee nobody can afford protects nobody, and teaches the neighborhood's children to read a contract before they sign it. Long wool coat, soft scarf, felt shoes |

All Ombrey share one skin color, a little lighter or darker from person to person, and it means nothing more than that. When a debt is
repaid, a fine notch is cut in one brow and filled with pale stone dust; most adults have one.

## Does the design match?

| Check | Needed | Built |
|---|---|---|
| Room | 48,000 m3 for 240 at 200 m3 each | About 64,000 m3: half of the 130,000 m3 hull, less the launch bay. Vaults not counted |
| Shared space | Visible, for families and guests | Three-storey trading hall with two galleries (16,700 m3); House gallery with three large panes at the stern |
| Windows | One per cabin, about 120 | About 350 cabin windows on 14 decks |
| Escape | 276 places | Twelve 24-seat pods on one deck, 288 places, `Escape_01` to `Escape_12` |
| Docking | Several visitors at once | Six collars, six moored barges, two free barge berths, one small-craft bay |
| Airlocks | At least 2 | Five suited-crew locks: four low on the diagonals, and `Airlock_05` at the stern above the House gallery |
| Bridge | 8 stations and a place to look out | Six `Seat_` and two `Stand_` stations, and the lookout `Stand_03` |
| Medical beds | 1 in 50, so 5 | Five, one for visitors of other shapes, one treatment bed, one operating table |
| Station | Two full crews, 480 people | Transit quarters for 480 on Fair Exchange |
