# What the game must be able to do

For the engineers and the AI agents who build the game, from Kyle, who designs it, and Claude, who makes the content. What the game is like to play stands in `game-design.md`. This list says what has to work for that,
in which order, and who does what. How something is built is up to the engineers. So is every name and format below: they are suggestions, to show what is meant.

## Who does what

| Part | Who |
|---|---|
| What the player can do, and how it should feel | Kyle |
| Models, rooms, worlds, people, texts, voices, stories and their scripts | The content side |
| How it works: movement, physics, flight, fights, people who act by themselves, saving, playing together, the tools to run scripts | The engineers |
| **The list of what a script can ask of the game** | Both. The content side says what it needs, the engineers say how it is called |

**Things are data, and what happens is a script.** A ship, a person or a world is described in a file. A conversation, a quest or a scene is a small script, in Lua or whatever fits the engine best. So a new story needs no new code in the game.

## So that nobody waits

1. **Content loads from a folder, without a programmer and without building the game anew.** A change is there after a restart at the latest.
2. **The game can run without a screen.** It loads the content, plays a script to its end, and writes every error as text: which file, which line, what was expected. Then the content side's agents can find and repair their own mistakes. This matters most of all.
3. **A missing ability doesn't stop a story.** If a script asks for something that isn't built yet, the game notes it and goes on.
4. **Each new need comes with an example:** one sentence, and a tiny script that shows it. It is done when that script does what the sentence says.
5. **What exists keeps working.** When something has to change, both sides know before it does, and the old examples are run again.

## First: a small sandbox

One star system, the Common Resolve, one station, one shuttlecraft, one place to land. It is ready when two people can do all of this together:

| What | It works when |
|---|---|
| Walk | Each player walks and runs through the whole ship in first person, rides the lifts, and uses doors, seats and panels |
| Look | The windows show what is really outside, and a viewfinder shows a camera on the hull |
| Fly | The ship flies to a planet and docks at the station by itself. A player can take the helm and give it back at any moment |
| Shuttle | It leaves, lands and comes back by itself, and can be flown by hand all the way |
| Scan | The ship's sensors and the science tool in the hand find something, and the player can look up later what they learned |
| Away mission | The player chooses companions from a list. These follow, keep out of the way, and look after themselves |
| Fight on foot | See below. One fight, against three or four others, in a room that was not built for fighting |
| Talk | See below. One conversation with a person aboard |
| Together | A friend joins with a ship of their own, comes aboard, and takes part in everything above. Only the host saves |
| Save | At any moment, and as many saves as one likes. Loading brings back where everybody was and what they knew |

**The fight and the conversation come early because they are new ideas.** If one of them is no fun, we want to know it before more is built on it.

### The fight on foot

- It goes in rounds. While a player decides, everybody keeps ducking, calling and firing in a loop that changes nothing. Once every player has decided, everybody acts at once for a few seconds.
- A player chooses only for themself, where to go and what to do, and can call out one thing to the others, such as "Cover the door". The others decide for themselves, and may do something else.
- There is no grid. Cover is whatever furniture is high enough, found from the collision shapes of the room.
- The science tool shows the positions that are known: all of them where a ship's sensors help, otherwise what the tools of the team can work out from where they stand.
- People are wounded first. A wounded person can be treated, carried, or beamed out. What the other side does with them depends on its people.

### The conversation

- The player picks an intent from two to four, and one of four tones that are always the same. The exact line shows before it is said, and can still be changed.
- The script says which intents there are and when: because of what the player knows, has done, or carries.
- Lines are spoken, have subtitles and can be skipped. Faces, looks and gestures come with the line.
- Nothing is timed. People go on living while the player thinks.

## Then: what a story needs

- **Memory.** The game keeps facts, what the player knows, what they did to whom and when, and who trusts them how much. Every script can ask for it.
- **Many stories at once.** Each can be left and taken up again days later.
- **Time that moves by decisions.** An evening, a night or a journey passes when the player chooses it. Nothing in a story counts seconds.
- **People with a day of their own.** They are where their watch puts them, until a story needs them elsewhere. Somebody can be missing for days and come back changed.
- **The dead stay dead.** Every script can ask whether somebody is alive, able to walk, or aboard.
- **A captain and a crew who can object.** Somebody may refuse an order, and the script says what they do instead.
- **A journey between stars** during which life aboard goes on, and which can be skipped.
- **Battles between ships** in real time. The crew fights by itself, the player sets targets, tactics and where the power goes. The other side can give up, flee or talk.
- **Damage one can walk through.** A hit section shows in its rooms, until somebody repairs it.
- **A world that answers.** Shops run empty, a people closes its harbor, somebody greets the player differently.

## Later

The other twelve ships and their systems, characters made by the player of any species, more weapons and ways to fight, more worlds to land on.

## What a script asks of the game

A first list, from the stories that are already written. It will grow by examples, as described above.

- **Is it so?** A fact has this value. The player knows this, carries this, has done this to that person, this long ago. Somebody trusts them enough, is alive, is in this room. It is this watch. A ship's shield or hull is whole, worn or failing.
- **Do it.** Set a fact. Let the player learn something. Give or take a thing. Let somebody appear, walk, sit, leave, join the team, be wounded. Begin a scene, a conversation, a quest, a fight. Let hours or a night pass. Damage a part of a ship. Change how a people deals with the player.
- **Tell me when.** The player enters a room, uses something, scans something, speaks to somebody, lands, attacks, spares, rescues, or leaves somebody behind. A fight ends, and how. Somebody dies.
- **Play it.** A line with its voice, face, look and gesture. People who do something together. A call over the intercom.

## What we need to know from you

1. Which engine do you use, and which script language fits it?
2. Can it run without a screen and report errors as text, as in "So that nobody waits"?
3. Which point of the small sandbox worries you most? We can make that part of the content first, or simpler.
4. In which form would you like to get the data of ships, rooms and people? `catalog/` holds it today, and we convert it to what suits you.
