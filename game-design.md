# How the game is played

What the player can do and how it should feel, as decided by Kyle, the game's designer. Where another guide in this repo says something else, this file counts.
What is still open stands at the end.

## Two modes

- **Sandbox.** There is no story. The player is the captain of a ship of their own, with full authority over it, and goes wherever they like: explore, scan, land, go on away missions, fight.
  - **Players make their own character,** of any species, and fly any of the starships.
  - It is a mode in its own right, for players who like that.
  - It is also the place to try things out while the game is being built. It tests the engine and the assets without needing the story.
- **Story.** The player is the first officer of the Common Resolve. Everything that the sandbox can do is there, with people, stories and consequences on top.
  - **The character is given:** one certain person, of one species and culture, on one certain ship. That gives the story more control. What matters to them, and which choices they make, is up to the player.
- **Playing with a friend joins the two.** The friend plays a sandbox in the host's world, and can at any time leave their own ship, board the host's, and take part in the story.

**First comes a small sandbox:** one star system, the Common Resolve, a station, a shuttlecraft, one away mission, one fight on foot, one conversation, and a friend who can join. [What it takes](https://github.com/fore5fire/stellar-engine/issues/11) stands with the engineers.

## What the player does

- **First person.** They walk and run through ships, stations and away missions.
- **They talk to people.**
- **They use things:** tools, panels and screens, among them screens that tell them how the ship's systems are doing.
- **They pick things up.** Items go into an inventory or onto a data pad. The inventory holds items that matter to a story.
- **They look through a viewfinder**, which can show a camera on the outside of the ship.
- **They look out of the windows.** Space, worlds from orbit, other celestial bodies and rare events in space are there to be enjoyed, and time is spent on it.
- **They advise the captain:** where to go, what to decide, which missions to take on, and when.
  The captain is easygoing, trusts them and does what they say. Now and then a story has the captain disagree and goes in a direction that the player can guide but not control, or has no say in at all.
- **They explore:** with the starship and its scanners, and on away missions with a scanning tool in the hand.

## Flying

- **The starship and the shuttlecraft fly themselves.** Their computers can do all the piloting, as a mechanic of the game and in its world.
- **Both can be flown by hand as well.** With a shuttlecraft there are more occasions on which that matters and the player will want to take over. With the starship it is always possible, and rarely needed.

## Travel between stars

- **Life aboard goes on.** A journey takes days in the story. Meanwhile the player walks about, talks to people, eats, reads, looks out of the windows and sleeps, and the wounded recover.
- **The player can skip to the arrival at any time.** Nobody waits for real time to pass. The ship stops on the way only if something happens.

## Exploring and scanning

- **What the player gains is knowledge,** and never upgrades. What they learn opens another way in a later conversation or story, prepares them for whom and what they will meet, matters to somebody aboard or to a whole people, or is simply beautiful to see.
- **So a scan always tells something that can be used or that somebody cares about.** It never counts toward a number.

## Away missions

- **The player chooses who comes along,** as in Mass Effect. There are two kinds of people to choose from:
  - **Crew members with a story.** They are more skilled, a mission together builds the relationship, and if they die they are gone from every story.
  - **Crew members without a story.** They can die without any consequence for a story. They are less skilled and capable, and a mission with them builds no relationship.
- **Some missions need certain people.** Then these have to come along, and the player chooses the rest.
- **To prepare is to understand what one is going into:** by scanning, by diplomacy, and by talking to other cultures. Sometimes the player is underprepared and has to work it out on the spot.
- **Little to manage.** Which gear can be chosen, if any, is decided later. It won't be much.

## Conversations

- **The player picks an intent and a tone,** and the character finds the words.
- **The line is shown before it is said.** Nobody has to read every option, and whoever has picked one reads exactly what will be said, and can still change it.
- **The intents depend on the moment.** Some are there only because of what the player knows or has done before.
  Proposed (Claude): there are two to four, and each names everything that one commits to, such as an order or a promise. Saying nothing and walking away are always possible. An intent that isn't open to the player isn't shown, not even grayed out.
- **The tones are always the same four:** friendly, direct, formal and dry. A tone changes how something lands, and never what is meant.
  Proposed (Claude): it stays as it was last set, and peoples take to the tones differently.
- **The player's character speaks aloud,** with the same text-to-speech as everybody else. Every line has subtitles, and the player can skip ahead whenever they have read enough.

## Relationships

- **They grow through deeds, missions and time together.** Proposed (Claude): the player never sees a number for it.
- **No romance for now.** It is hard to write, and a first officer can hardly have a relationship with somebody they command. Later it may become possible, most likely with a civilian aboard.

## Playing with a friend

- **It is part of the game from the first version.**
- **The friend is a guest in the host's world:** a close friend of the first officer, who visits the ship and is swept up in the events of the story (`story-guide.md`, "A friend comes: the visiting captain").
- **They are the captain of their own ship,** as in the sandbox, with the last word on everything it does. It is mostly a vessel: no story happens on it. They may leave it behind, come aboard, and take part in talks, combat on foot and between ships, exploring and away missions.
- **Only the host saves progress.** The guest keeps none.
- **In conversations** the guest can take part wherever it makes sense. Where the story needs a talk to be private, they watch in silence.
- **In combat** they are a partner, and the game waits until both players have decided.
- Proposed (Claude): a journey is skipped once both agree.

## Combat

Combat isn't the priority of the game.

- **On foot:** hand to hand with fists and martial arts, with a melee weapon, and at a distance with a phaser-like weapon. Tactical, in the manner of XCOM, except that the player controls only themself.
  - **Nothing moves forward until the player has decided, and it never looks frozen:** everybody keeps moving, ducking, calling and firing in a loop that changes nothing. Then everybody acts at once for a few seconds, the player, the crew and the other side.
  - **The places come first, and never a grid.** Ships, stations and worlds are built as real places to walk through. A fight uses the furniture that is there: a table, a console, a doorway.
    Proposed (Claude): spots with cover are found by a tool from the shapes that are there, and movement is free, without tiles.
  - **Seen through the player's own eyes,** as everything else. Being behind cover must not leave the player blind: what helps them decide comes before what would be realistic.
  - **The science tool shows where everybody is,** on its own screen in the player's hand. It scans for life. Aboard, the ship's sensors feed it, so as a rule the position of every enemy is known exactly.
    On an away mission there are no such sensors. There the tools of the whole team work together by themselves and work out positions from several places at once. So the more of them there are, and the further apart they stand, the better the picture.
    Proposed (Claude): while nothing moves forward, the player may lean out and look around without risk.
  - **Whoever dies is dead, the player as well as the crew.** So fights are very rare, and each is a great risk. When one goes badly, running is the better choice.
    But not every fight has a way out: sometimes the only way is through.
  - **The player can save whenever they like, and go back to any save.** If the player's character dies, they load an earlier one. That makes preparing before a fight important.
  - **The wounded have to get to the medical bay.** To retreat and recover is better than to die.
  - **What happens to the wounded depends on whom one fights.** Some peoples use weapons set to stun and fight to stop a person. Others fight to kill, and some of them show no mercy to those who are down. It follows from their culture (`universe-guide.md` section 33).
- **Ship against ship,** in real time: the crew handles threats by itself. The player guides how, by orders and suggestions: what comes first, which targets, where resources go, and which tactics are used.
- **Nobody else is ever controlled by the player,** on foot or aboard. They guide the others and set priorities. The others have a mind of their own: they judge the situation, act by themselves, and sometimes do what the player doesn't agree with.

## Not the same game as Star Trek: Resurgence

That game (Dramatic Labs, 2023) also puts the player in the post of first officer, newly aboard. It is a story of about ten hours with two playable characters, answers against the clock, a screen that shows what everybody thinks of the player, and short action parts that critics often found clunky.

- **What keeps us apart:** an open world that waits, first person, one character, no clock, no tally of relations, a captain who trusts the player, a friend who can join as a guest, and peoples of our own.
- **What we leave to it:** a quarrel of two peoples over mines that somebody unseen stirs up, with a famous mediator aboard; a reckless captain whom the player has to take sides for or against; a first officer replaced after an accident; crew members who are turned into enemies shortly before the end.
- **What we learn from it:** critics praised the decisions and the spirit, and disliked key-press sequences and small games in between. So we have few mechanics, each used throughout the game.

## Still open

- Whether gear is chosen before an away mission. Deferred.
- How stories go on when somebody who matters to them is dead. Every story has to be able to ask whether a person is still alive.
- Who the character of the story is. Claude writes a first draft.
- Which other guides have to change to match this file.
