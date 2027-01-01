# Foregone Conclusion: crew profile

**Purpose: assault, in packs of three to five.** The Provident Mandate was founded by people who planned for everything and
then stopped appearing. What is left is their instructions, sealed and dated, and the certainty that each one was written
with care. The Mandate doesn't think of itself as conquering anyone. It thinks of itself as arriving on schedule.

**What the others see.** Each world in its path is told a date. Some have been emptied in time, some have held a gate for a
year, and some were not warned because the instruction didn't say so. Nobody can negotiate with a plan whose authors are gone.

**What the Kesh could be.** They are brave, patient and loyal to each other, and they were never asked. A few refuse an order
now, in small ways: a door left open, a shot held for a breath. If a twelve ever decides *whether*, the war could end from
inside.

## Who is aboard
- **85: eighty-four Kesh and one administrator.** Kesh are raised in twelves, and a twelve stays together for life. Two
  twelves work the ship (drive, hull, stores), one the guns and shields, one the boats and bridge, and three are the assault.
  Each twelve has one member trained as medic and one as engineer, on top of their other work.
- **The administrator is an Idrin**, one of a slighter people who carry the founders' orders. They open a sealed instruction
  when its date comes, read it aloud, and answer questions politely. They command nothing and are never contradicted.
- **Fewest that can fly her:** 8. **Most in an emergency:** 200, standing in the assault racks and the bay.

## The bridge
- **Normal watch: 4** (helm, one commander, drive, signals). **Crisis: 8**: two seats and six standing posts. Kesh stand
  because standing is ready; only helm and lances sit, because their hands must not move when the ship does.
- `Seat_01` helm. `Seat_02` lances. `Stand_01` **the First**, who commands. `Stand_02` the Second, who speaks for the pack
  and wears the other headset. `Stand_03` drive (engineer). `Stand_04` shields and cases. `Stand_05` boats, assault and
  returns (medic). `Stand_06` the administrator, at a lectern with a slot for one sealed order.
- **The First decides how. The instruction decides what.** Nobody aboard is allowed to decide whether, and the oldest
  Kesh have started to notice.
- In battle the shutters close to a slit and the First and Second see through headsets. Out of battle they are opened,
  and the watch looks out. No order requires this.
- **Best place to stand:** the First's rail, `Stand_01`, right at the glass. Space fills the whole view.

## Who lives here
**No families, because the Mandate doesn't issue them.** A Kesh is adult in four years, serves for about fifteen, and is
seldom asked what comes after. Voyages last up to 60 days. Life is drill, repair, sleep in racks of twelve, and a game with
knotted cord that every nursery teaches and no manual mentions.

## The Kesh, and those who don't fight
- **Every Kesh has the same face, the same skin and the same build**, 1.95 m tall, because they are made to one pattern. The batch
  mark on the neck tells one batch from another. Rank is the count on the chest: one bar for a Kesh, two for the Second,
  three for the First, who also wears a lacquered yoke. Medics wear a pale band on each arm, engineers a dark band and tools.
- **The jaw tells the years.** Smooth plates edged in pale nacre lie over its hinge like the leaves of a mussel shell, and grow like
  one: two on the newly grown, three on a Kesh with years behind them, four on the long served, such as the First.
- Among themselves they go by voice, walk and cord. No two tie a cord the same way, and it hangs on the belt where a friend can see it.
- **How to tell one Kesh from another** (`people-kit`): collar and arm bands give the post, as yellow-green for assault, teal for ship,
  rust for guns, violet for boats, pale for medics and black for engineers. The mark on the neck gives the batch. Everything else is their own: a stripe of
  paint on the head, faded on the old hands, a scar with its stitches, a patch sewn on by a friend, a ribbon, and the cord on the belt.
- **Civilians: none aboard the ship.** The Mandate has no word for a Kesh who doesn't serve, so each of these has a post on paper.
- **The nursery minder** (`kesh_resident`) lives on Ample Provision, one of about sixty. They keep a terrace of shells warm, teach the
  newly grown to walk, eat and mend, and teach the cord game, which is on no schedule.
- **The maker** (`kesh_townsperson`) works in the capital, forming shell and mending what comes back. Knows from the damage
  how each of them died, and has begun to change the shells without an instruction. Chose the ochre shirt.
- **The old one** (`kesh_elder`) is well past the fifteen years. No order covers them, so none has been broken. They keep the
  lamps in the hall where the returned are counted, and tie one knot for everyone who didn't.

## Engine room and medical bay
- **Engine room:** keel frames y +12 to +33, directly under the seam, 17 m wide and 12 m high. Two working levels. The four
  coils that burn in the open seam pass down through its ceiling into one spindle.
- **Medical bay ("Returns"):** starboard, y -29 to -17, 9.4 m wide and 3.1 m high, next to the assault racks. The Mandate allots
  two beds, one treatment frame, one bed for other shapes and a clock. The Kesh added the stool, the folded blankets, the
  cords tied to the bed ends, and the rule that nobody wakes up there alone.

## Things the Mandate issues
- **Kept Edge:** a short blade with a folding forearm brace. **Last Clause:** a carbine that focuses its shot between two rails,
  as the ship's lances do. **Fair Reading:** a hand reader with a probe. Each carries marks from whoever held it before.
- **Ample Provision** is the nursery yard: young Kesh in the lacquered shells, four ship berths and two boat bays below them,
  and one small pale office on top that nobody has seen open.
- **Standing Instruction** (beacon), **Attentive** (it counts who passes), **Allotment** (it drops supplies to those on the list).
- **First Provision** is a derelict seed ship from before the borders reached here. Every nursery shell in it was opened from
  the inside.

## Does the design match?
| Check | Needed | Built |
|---|---|---|
| Room | 80 m³ each for a short, spare voyage: 6,800 m³ | Keel about 36,600 m³. After half for machinery and tanks, and 6,000 for magazines and lance recoil, 12,000 is left: 140 m³ each, or 60 with 200 aboard |
| Windows | Few, by policy | The bridge band, with shutters, and seven short rows in the mess and sleeping racks |
| Escape | 98 places (85 plus 15%) | Twelve drop pods of 9: 108. Officially they are called "returns", because a trained Kesh is not wasted |
| Docking | Two ways off, plus boats | Two collars, two crew airlocks, one *Settled Matter* carrying a twelve |
| Medical | 1 bed in 50, at least 2, and one for visitors | 2, one visitor's bed, one treatment frame, one isolation cell |
| Bridge | 8 stations | `Seat_01`, `Seat_02`, `Stand_01` to `Stand_06` |
| View, shutters open | Helm 30% of the screen and 60% ahead, one place at 50% | Helm 60% and 92%; the First's rail 100%; every other station 31% or more |
