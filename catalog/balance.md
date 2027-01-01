# The balance on one page

**All numbers are starting values.** They make a game that holds together on paper; only playing it will show what is fun. The base numbers are in
`balance.json`. Change one, run `python tools/catalog.py`, and every ship follows. Then run `python catalog/duels.py` and see what it did.

## Ships, craft and stations

1. **Mass** is the volume of the model times how dense its build is: light 0.2, standard 0.3, dense 0.4, armored 0.6 t per m³.
2. **Power** is 100 for a ship of 40,000 t, and eight times the mass has twice the power. So a big ship is stronger, but small ships
   are stronger for their size. Working ships have 45% of that.
3. **The split.** Every ship divides its power among shield, hull, beams, torpedoes, drive, tractor beam and staying unseen. This is where the cultures
   differ: what they want in a fight (`universe-guide.md`, section 3) decides the split. A point buys the same for everybody:

| One point buys | |
|---|---|
| Shield or hull | 240 points of damage taken. The shield comes back by 1% a second after 10 s without a hit. The hull doesn't |
| Beams or torpedoes | 2.5 damage a second, shared by all mounts |
| Drive | Acceleration, in every direction and for turning. Heavy ships gain less, and long ones turn slowly |
| Tractor beam | 12,000 kN of pull. It holds a ship whose engines push less, and a held ship can't jump |
| Staying unseen | 5 points halve the distance at which others notice it |

- **Speed has no limit.** A ship goes on gaining speed while it pushes, and keeps it when it stops pushing. To stop, it turns round and brakes with its main
  engines, or brakes with its thrusters, which are weaker.
- **Flight in each direction.** The thrusters together push with 35% of the main engines' force. Where the model's `RCS` markers sit and point decides how
  that is spread, from half to one and a half times the average for each direction. So every ship can move and turn every way, each in its own manner.
- **Turning** starts as fast as thrusters, mass, length and width allow; the ship counts as an evenly filled box. The greatest turn rate is a choice about
  handling, not physics: it is what a ship reaches in its first 10 degrees.
- **Torpedoes** start with the velocity of their ship plus 200 m/s, push with 300 m/s² until they burn out, and then coast.
- **Half of all fights last between half a minute and two minutes.** That is the number to change first if combat feels too fast or too slow.
- **Reach costs strength.** A beam that reaches twice as far does 30% less. Beams are at full strength up to half their range. Torpedoes reach three
  times as far, need time to arrive and run out. That reach is meant against a ship that doesn't flee.
- **Armor** stops 5% (standard), 10% (dense) or 25% (armored) of each hit on the hull.
- **Ships give up before they are destroyed.** Below 25% of its hull a ship is disabled. Most captains leave earlier (`stance`), after
  charging the jump for 6 to 60 s. The Kesh don't.
- **Hull sections** share the hull's strength. A ship with a file for its breakaway sections uses that file; the others have five standard ones.
- **The Joined's ship** has seven times the power of any other and puts it into hull and pull. It is meant for three ships together: cutting one
  fifteenth of its loop stops its jump, and it breaks off.

## People

A healthy adult has 100 health, and 100 stun puts them on the floor. Ranged weapons get a strength of about 40 a second and hand-to-hand ones
about 60, counting reach, reloading and blocking. The script refuses a weapon that is more than 20% off. So weapons differ in distance, rhythm and
whether they can kill, and not in which is best. Two of the ranged ones can't kill at all.

## Money

**One mark is a day of plain food.** A price in the catalog is the ordinary one. Where a thing is made it costs 80%, where it is wanted it
brings 130%, and where it is banned 250%, with the risk that this has. A ship costs 12 marks a day for each of its crew and 25 for each 1,000 t. Humans have no money at
home and trade in marks abroad. The Kesh and the Joined don't trade.

Between stars an ordinary ship makes 1 light-year a day, a freighter half, the fastest two and a half. Most home systems are about three weeks from the nearest other one.

## What the test fights show

- **Each ship does what its people want in a fight.** All 13 pass the test of their own job: the human ship holds fire for 30 s and still
  gets away from any of 11 ships, the Pellin ship gets away from all 11, the Selvane ship takes a third of an enemy's strength in one strike and is gone.
- **The Brannoc ship goes first.** It comes at the strongest station as fast as it can still stop, 281 m/s, and is under fire from 11 km out. It stands at the gate
  after 57 s and lasts 80 s, longer than any other ordinary ship. The test asks for 20 s at the gate.
- **No ordinary ship beats all others.** The Brannoc ship beats or drives off ten of twelve. The human ship accelerates harder, stays out of reach of its
  beams and wears it down in seven minutes, and the Joined's ship takes it in.
- **The Joined's ship beats every ship that comes alone** and loses to three together, in about a minute and a half.
- **A Kesh ship** alone beats or drives off seven. Three of them beat any of 11 and pay for it.
- **Five ships win few duels or none**, on purpose: Pellin, Marowen, Oshene, Amarit and Lorune are small, and built to leave.
- **Hand weapons:** different ones are fastest at 5, 50, 100 and 200 m.
- **Trade:** a careful family trader clears up to about 200 marks a day, so a ship like hers takes years to pay off. Smuggling pays
  four times as much. The profit is highest on short trips, so distance matters more than the choice of goods.

The fights are simple: real motion, but in a plane, with average damage, no clever piloting and no cover. They find a ship that is hopeless or unbeatable, and nothing finer.
