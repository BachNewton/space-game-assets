# Oathkeeper's Anvil: crew profile

**Purpose: combat, as a breaching ship.** The Hearth-Oath Clans hold that whoever is strongest goes through the door first,
so that others don't have to. The Anvil opens the way into a besieged station or a crippled hull, takes the fire, and brings people out.

**What they strive for.** To be the people whose word never needs a guarantee. When a clan swears to hold a door, those
behind it stop being afraid.

**What stands in the way.** An oath can't be taken back, even a bad one. Clans are still bound to fight the Selvane by
people who died centuries ago, and many of the young would rather not. The treaty with the humans was sworn by only eleven
of the twelve founding hearths. The heaviest loss always falls on the strongest, so each generation buries its best first.

## Who is aboard
- **144 people: twelve hearths of twelve.** A hearth eats, sleeps, trains and stands watch together, and swears one oath.
  Six hearths work the ship (two for engines and armor, one each for guns, boats, stores and kitchen, medicine), five are
  breachers who board and carry out the wounded, and one runs the bridge.
- **What the clothes say:** the shirt, or the shoulders of the field coat, shows the hearth's work: oxblood for breachers, scorched blue for
  engines and armor, ember for guns, verdigris for boats, peat brown for stores and kitchen, ash white for medicine, brass yellow for the bridge.
  Brass bars above the cuff show rank, from none for the newly sworn to four for the Forehand.
- **Fewest that can fly her:** 12, one full hearth, for a run home without fighting.
- **Most in an emergency:** 480, with the rescued sleeping in the breachers' halls and the bay.

## The bridge
- **Normal watch: 5** (helm, guns, engineer, armor and shields, lookout). **Crisis: 8**, six seated and two standing. The back row sits one step up so that it sees out over the front row.
- Front row: helm, **the Forehand**, guns. Back row: armor and shields, **the engineer**, boats and breaching.
  Standing at the rails: the lookout, and the caller, who is the voice to all twelve hearths.
- **The Forehand decides**, from the middle of the front row, nearest the enemy, in the same seat as everyone else.
  Any two of the others may call "hold", and the ship waits one breath while they say why.
- **The rail at the glass** (`Stand_03`) is nobody's post. The Forehand goes there to look before giving an order that will cost
  someone. Seven tall ports wrap the front, each closed by two armored leaves that slam shut in battle.

## The rooms that keep her going
- **Engine room: "the Furnace".** Directly under the drive arches, reaching up into the hollow core between the four FTL rams.
  Hall 17 x 18 m and 6.4 m high, shaft 7.8 x 17 m rising to 20 m, floor at (0, 12.7, 3.8) in the ship. Three levels.
  Watch of 6: an engineer and a second at the desk, two on coolant, two walking the galleries. Shutting the drive off by hand takes two people, one lever each.
- **Medical bay: "the Warm Room".** In the citadel, between the inner ends of the two crew airlocks, so the wounded come straight in.
  11.2 x 9.8 m and 2.7 m high, floor at (0, -18.4, 13.5). Nobody heals alone: every bed has a seat for a hearth-mate.
  Watch of 3: **a medic**, a helper and a runner; the whole medicine hearth of twelve in a fight. The medic of the watch answers
  the bridge through the caller. Four ward beds, one for visitors of other shapes, a treatment bed and an isolation room. That is more
  than the usual 1 in 50, because a breaching ship brings other people's wounded home.

## Families
**None aboard.** The oath can only be sworn by an adult, and no one may be carried into harm unsworn. Children, elders and
partners live at Common Hearth, and the ship is never more than 40 days from it. Days run on three watches, with one
shared meal that nobody misses. Each hearth paints one armor module its own way, which is why no two match.

## Civilians
**None live aboard.** At Common Hearth 900 residents keep the station and raise the families of two crews. They may visit while the ship
is docked, and the Warm Room keeps a seat for them. Three of the neighbors:
- **The resident** runs one of the kitchens at Common Hearth: serving from first watch until the last, then feeding
  whoever comes off a ship at the wrong hour. Lays a place for everyone who went out, and is the first to know how many
  come back. Rolled sleeves, a leather apron, soft shoes.
- **The townsperson** keeps the heat mains running in Twelve Fires, walking the ridge tunnels by day. By night in
  Hammerside, speaks for those who want the truce with the Selvane made into a peace, and has been struck for it. A felt
  coat with a leather yoke for carrying, high boots, and a scarf against ash and highland wind.
- **The elder** keeps the oath records of a hold above the city, and hears new oaths spoken before they are written down.
  May ask once, "Are you sure?", and has been refusing to write oaths of revenge. A quilted house robe, a wool shawl,
  indoor shoes.

An oath is sworn to a hearth, a trade or a person, and nobody wears it: one is expected to know. Skin runs from ochre, sulfur and rust to iron gray in every
hold and every hearth, and nobody reads anything into it.

## Does the design match?
| Check | Needed | Built |
|---|---|---|
| Room | 150 m³ each for long duty: 21,600 m³ | About 96,000 m³ gross. Half is machinery, and armor, magazines and shock mounts take a further 19,000, leaving 29,000: 200 m³ each, or 60 with 480 aboard |
| Windows | Mess and berths look out | Three citadel decks and two breachers' decks, all small and thick |
| Escape | 166 places (144 plus 15%) | Eight lifeboats of 21 places: 168. Rescued people beyond that leave by collar or craft |
| Docking | Several ways off at once | Four collars, two crew airlocks, one First Spark carrying a hearth of twelve |
| Bridge | 8 stations | `Seat_01` to `Seat_06`, `Stand_01`, `Stand_02`, and the rail at the glass, `Stand_03` |
| Medical beds | 3 (1 in 50) plus one for visitors | 4 plus 1, a treatment bed and an isolation bed |
| Station | Two crews, 288 people | Common Hearth: two berths, a gangway to each, quarters for 288 crew and 900 residents |
