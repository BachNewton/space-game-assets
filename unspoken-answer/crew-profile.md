# Unspoken Answer: crew profile

**Purpose.** Intelligence. The Veiled Assembly has survived by knowing first and saying little. This ship drifts near
other people's borders, listens, and carries answers home.

**What they strive for.** To stop wars before anyone else knows that they were coming. The Assembly has done it more
often than it will ever say, with one sentence in the right ear.

**What stands in the way.** What nobody is told, nobody can thank them for, or forgive. The Assembly once knew that a
city would be attacked. A warning would have given away its source, and it said nothing. New teams are told how many
died, and are not told where. Since then some agents have warned people on their own account, which is treason. Their
neighbors, the clans above all, see only a people that listens at every wall.

## 1. Complement
- **Normal: 36.** 9 listeners and analysts, 6 flight and drive officers, 6 engineers, 5 emissions and weapons
  officers, 4 linguists, 3 hangar crew, 2 medics, 1 Holder of the watch rotation's final word.
- **Fewest that can fly her: 4.** Pilot, Drive, Silence and one Holder.
- **Emergency maximum: 48.** One place in an escape pod for each person. The Assembly won't carry anyone it can't save.

## 2. The bridge
- **Normal watch: 5.** Pilot, Drive, Ear and Silence seated, Holder standing. An engineer is always on watch in the
  engine room and a medic on call in the medical bay.
- **Crisis: 9.** Six seated, three standing.
  - On the flight deck, at the window: *Pilot* flies. *Reply* holds the weapons. *Holder* decides. *Doubt* shares the
    Holder's lectern, must argue the opposite, and can halt any order once. *Courier* carries sealed findings between booths.
  - In the closed pit below: *Drive* runs reactor and jump. *Ear* listens. *Reader* turns sound into meaning. *Silence*
    controls emissions and shields.
- **Why the pit has no view.** These four work from sound and instruments alone. The Assembly holds that a listener who can
  see the speaker hears what they expect to hear, so Ear and Reader never look. Drive and Silence watch the ship itself,
  which no window shows. Each sees only their own part, and the Holder puts the parts together.
- **The shutter.** While the ship hides, the armored shutter over the brow is down and nobody aboard sees out. It opens
  when she flies in the open, fights, works close to something or receives guests.

## 3. Who lives aboard
Crew only, no families: what you don't know can't be taken from you, and children can't be asked to keep that rule.
Teams of 36 serve voyages of five to seven months, then the whole team rotates out together. Days are quiet: three
watches, soft shoes, and shared meals in the lower citadel where talk of work is forbidden. Every night each of them
says one true thing aloud, because people who only keep secrets lose the habit.

## 4. Engine room and medical bay
Places are in metres in the ship's own axes: x to port, y toward the stern, z up.

- **Engine room**, 10.6 x 11.2 x 9.0, x -4.2 to 6.4, y 19.9 to 31.1, z -4.2 to 4.8. It lies right behind the coil chamber's
  rear bulkhead, on the drive axis, so the aft end of the core comes through the wall. Heat goes to port into the coolant
  loops, power aft to the main engines. Two on watch, six in a crisis. One lever shuts the drive off by hand: it drops four
  rods into the core that need no power to fall.
- **Medical bay**, 8.4 x 7.4 x 2.8, x -2.0 to 6.4, y -21.6 to -14.2, z 2.3 to 5.1. It lies under the bridge and forward of
  the hangar, close to where people get hurt. Two crew beds, one wide bed for visitors of other shapes, a treatment bed
  and a closed room for surgery or isolation. Two medics take turns. Nothing said in the bay is recorded, and every bed has a
  chair for a friend inside its screen.

## 5. Civilians
**None live aboard the ship.** Those who keep her supplied live at Quiet Address: 24 residents beside the quarters for 72
visiting crew. They know when a ship is due and what it eats, and nobody tells them where it has been.

- **The resident** keeps the station's night kitchen and stores. Meets each supply craft in the bay, carries the crates
  up, and counts every crew that comes in. When the count is short, may not ask, and may not tell the families. Soft
  wrapped tunic, sleeves turned back, a long work apron.
- **The townsperson** runs the tram sheds in the capital, outdoors on an icy coast in every season. Hears what a whole
  city says, is asked for it once a week, and has to decide each time what to leave out. Quilted coat with toggles,
  thick scarf, fleece-topped boots.
- **The elder** taught listening for forty years and now runs a reading room. Former agents come there with what they
  can't say at home, and none of them has ever been reported. That is a crime too. Long felt robe, wide shawl, hair in a
  low knot.

Skin runs through violet, dusk, teal and ash in every family and every trade, and the darker patch around one eye has a
different shape on everyone.

## 6. Uniform colors, rank and field dress
The right half of every jacket is black violet: what the wearer keeps to themselves. The left half shows their work.
- **Deep indigo, listening (13):** listeners, analysts and linguists.
- **Plum, running the ship (16):** flight and drive, engineers, hangar crew and the Holder.
- **Dark rust, keeping (5):** emissions and weapons.
- **Slate teal, mending (2):** medics.

One to three bars on the left cuff give rank. Skin tone, eye patch and hair mean nothing about work or rank.

**Ring walker dress** is for work on the ground. Halfword's people live between a day that burns and a night that freezes,
so it is a quilted wrap with a mantle down the back: pale lining against heat, dull cloth outside against being seen.
Sleeves and legs are bound to keep dust out. It has no emblem, no glowing seam and no rank: a ring walker who is noticed
has already said too much. The shoulder lamp sits under a hood and lights only the ground ahead.

## Design check
| Need | Answer from the profile | On the ship |
|---|---|---|
| Room | 150 m3 each for long voyages, 5,400 m3 | 29,400 m3 inside the hull; the citadel and forward decks give the crew their 5,400 m3 (18%) |
| Windows | Quarters need them, outsiders must not see them | About 130 lit or dark, all inside the joints |
| Escape | 36 people plus 15% is 42 places | 6 pods of 8, 48 places, `Escape_01` to `Escape_06` |
| Docking | Whole-team rotation at once | 2 collars, 2 crew airlocks, 1 hangar with one craft |
| Bridge | Crisis crew of 9 | 6 `Seat_` and 3 `Stand_` stations |
| View | Those who fly, fight and decide must see | Pilot, Reply, Holder and Doubt at the window; the pit is blind on purpose |
| Beds | 1 for every 50 aboard, at least 2 | 2 crew beds, 1 visitor bed, 1 treatment bed, 1 surgery bed |
| Station | Two full crews, 72 people, and 24 residents | Quarters for 96 and transfer routes for 72 at Quiet Address |
