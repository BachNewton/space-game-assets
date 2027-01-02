# The old form of our stories

**Nothing new is written in this form.** Stories are written as scripts that people can read, like `stories/the-fire-on-verity.md`, and conversations with intents and four tones, like
`stories/trial-conversation.md` (`game-design.md`, "Conversations"). What lies here was written before that. Each story waits here until it is rewritten, and its files are deleted in the same commit.

- `entries/<kind>/<id>.json` holds the conversations, quests, scenes, battles, things to look at and facts; `schema/` their form; `examples/` how they are written; `text/en.json` every line, built by `python tools/catalog.py`.
- `python tools/catalog.py` still checks them against the catalog, and `python tools/play.py` plays them.
- The characters themselves are in the catalog (kind `character`), with the days they spend aboard.

## Stories

Each is a file of data without code. `tools/play.py` reads them by the rules below.

| Kind | What it is |
|---|---|
| `fact` | One thing that the story remembers: yes or no, a number, or one of several words. A saved game stores its value, under its id |
| `character` | Somebody with a name: their role, where they usually are, whose model they use (with `stand_in: true` it is only borrowed; without it, it is their own), how much they trust the player at the start, 0 to 100, and how they spend their `day` |
| `dialogue` | Nodes that lead to each other, starting with `first`, or with the first of `begins` that is true. A node has a speaker and a line, and then `next` (or the first of its `branches` that is true), or `answers` for the player, or `answers_of` (the answers of an earlier node again, without those given already in this talk), or none of these: then it ends |
| `thing` | Something that the player looks at closely: `looks` says what they see (the first that fits), `uses` what they can do with it, without a word said. A list to write on, a wall to listen at, a tray to carry |
| `scene` | Acts in order, seen through the player's own eyes. It never asks the player to be quick, and never decides anything for them |
| `battle` | What is at stake between ships, what the player can order, and how it can end. **Our draft:** see "Battles" below |
| `quest` | Steps. A step is done when its `done_when` is true. Then comes the first of its `branches` that is true, or else `next`, or an ending (`ends`). `story` says how it holds the player (below) |

**Conditions** (`starts_when`, `done_when`, `needs`, `when`) ask exactly one thing: `all`, `any`, `not`, `fact` (with `is` or `at_least`), `trust` (with `at_least`), `in_room`, `at`, `used`, `watch`, `speaks_to`, `talked`, `has`, `quest` (with `is`), `did` (with `to`, and `at_least` or `at_most`), `supply` (with `in` and `is`) or `trade_with` (with `is`); in a battle also `ship` and `ordered`.
**Effects** (`does`, `on_start`, `on_done`, `at_end`) change exactly one thing each, in the order of the list: `set`, `add`, `trust`, `give`, `take`, `start`, `appear` (with `at`), `leave`, `supply` (with `in` and `to`) or `trade_with` (with `to`), `pass_hours` (with `with` and `at`) or `pass_until` (the next `day`, `evening` or `night` watch), or `damage` (with `part` and `rooms`). Both are the same everywhere, in `catalog/schema/story.json`.

**Deeds** (`did`) are what the player does in the world, without a word. The engine keeps a diary of them in the saved game: what, to which id, where, and when (in days of the game). It writes down
**every** deed from the first minute, also those that no story asks for yet, because a later story may. A deed may be asked about by some story: then the player's character makes a note of it, seen and heard.
Answers say the same with `noted`, and `note` is the line that they write (`story-guide.md`, "When something was noted").

| Deed | Counts | When to write it down |
|---|---|---|
| `attacked`, `destroyed`, `killed`, `stunned` | times | The player or a weapon of the player's ship did it |
| `spared` | times | The player could have finished someone who was beaten or fleeing, and the fight ended without it |
| `rescued` | times | They were in danger, and left it with the player's help |
| `left_behind` | times | The player knew that they needed help, and chose to leave or to do something else first |
| `visited`, `landed_on`, `searched`, `scanned` | times | `searched` means that the player has looked at what there was to find |
| `hours_with`, `hours_at` | hours of the game | Added by `pass_hours` and by nothing else. Standing around counts for nothing |
| `traded_with` | deals | `terms` says how it felt to the other side: `gift`, `generous`, `fair` or `hard` |
| `mined_at` | times | Something was dug or cut out there. Whose ground it was follows from the place |
| `brought_to` | times | A load that they needed has arrived |
| `stole_from` | times | Whether or not somebody saw |
| `sent` | times | The player ordered this person to do something dangerous or unwelcome |
| `nights_under_way` | nights | The ship, or another of the player's, flew on at full power while the player slept |

- **The world is always moving; the story's time moves by decisions.** People, ships and light go on without end. What stories count in hours and days moves only through `pass_hours`: an evening with somebody, a watch, a night's sleep, a journey. The answer that leads to it says so (`means`).
  A game measures no time within a scene, and no condition can ask for it. `days_since` counts days that passed this way.
- `to` is an id. A culture's id stands for everyone and everything of that culture. `during` limits it to one quest, and `days_since` waits until the last time is that long ago.
- `at_most: 0` asks for what the player did **not** do.
**The economy is a few states, and no amounts** (why: `story-guide.md`, "Trade and mining"). The engine keeps no stock, purse, profit or yield.

- `supply` is how well a place is off for one good or material: `none`, `short`, `enough` or `plenty`. At the start it follows from the culture of the place: `plenty` of what is `made_by` it, `short` of what is `wanted_by` it,
  `enough` of the rest. Stories change it, and a game shows it: empty shelves, a closed ward, a dark street, a full market.
- `trade_with` is how a culture trades with the player: `open`, `strained` or `closed`. It begins as the culture's own `values.trade_with` says, and `open` without one.
- `has`, `give` and `take` are about one load as a whole: this medicine, for that ward. It is aboard or it isn't.
- A deposit is `whole`, `half` mined or `empty`. Which one a place shows is the result of a story.

- What begins because of a deed says in `because` how one led to the other, and how whoever acts on it came to know. It is for building and testing, and never shown.

- A dialogue or scene with `starts_when` begins as soon as that is true and the player is in its `room`. Without it, something has to `start` it, and then the player is brought to its room. It runs once, unless `again` is true.
- `speaks_to` in `starts_when` means that it begins when the player goes up to that person, whose `day` has to place them there. If several fit, the one that can be held only once comes first. `talked` asks whether a dialogue was held before, so that nobody introduces themself twice.
- A talk that the player left in the middle can be taken up again at the same node, in the same room, for as long as its `starts_when` is still true and whoever speaks next is there. Then the last line is said again.
- `by_voice`: of those who speak, who is only heard, over the intercom or from a recording.
- A goal is written into the player's notes when its step begins, unless the step is done at that moment already. A fact with `silent` only keeps the order of things: nothing is noted when it changes.
- A new game begins in the transporter room of `human_ship` at 16:00 on day 1. No first quest is named: what starts there by itself starts.
- Rooms are ids from the floor plan of `place`, and markers are points in the model of that room.
- **`meanwhile`** in a node with answers is what goes on around the player until they decide: calls, movements, effects such as hits and sparks. Play them in changing order with uneven pauses, for as long as it takes. What is marked `once` comes only once.
  Nothing in it changes the story.
- An answer whose `needs` isn't met isn't shown. `means` tells the player roughly what they would be doing.
**What happens in which order.** After every deed, answer, use, change of room and passing of time, repeat until nothing more happens, one thing at a time:

1. What an effect `start`s, in the order in which it was asked for. A dialogue or scene brings the player to its place and room.
2. Quests, in the order of their ids: one begins when its `starts_when` is true, or moves on when the `done_when` of its step is true. Moving on means `on_done`, then the branch, `next` or ending, then `on_start` of the next step.
3. Scenes, then dialogues, in the order of their ids, whose `starts_when` is true and asks for no `speaks_to`.

- Nothing of this interrupts a running dialogue or scene: it waits for the end. Effects count at once, so the next line can already ask about them.
- **Conditions about places** mean the `place` of the quest, dialogue or scene that asks; without one, `human_ship`. `in_room`: the player is in that room. `at`: within 1 m of that marker. `used`: they have used what is there, and it stays true.
- `has` is true for what `give` gave and `take` hasn't taken. `did` without a number means at least once. `talked` is true from the first line on.
- **Time** is hours since 00:00 of day 1, and a day begins at 00:00. `pass_hours` adds `hours_with` and `hours_at` only for the `with` and `at` that it names.
- **Who is where:** the first entry of `day` whose `watch` and `when` fit; else `room`. An entry without `room` means their own cabin, where nobody can go. `appear` and `leave` win over both, until somebody is made to `appear` at their own `place`: then `day` counts again. A `when` in `day` may ask for `in_room`: somebody who comes when the player is there, such as the captain in the hangar.
- **`again`** with a `starts_when` that asks for no `speaks_to`: once for each time that the condition becomes true, not again while it stays true.
- **Someone in `by_voice`** needn't be in the room. Everybody else who speaks has to be; put them there before the first line.
- **Notes:** an answer's or use's `note` is the line that is written. A noted deed without one shows only the sign that something was noted.
- `do: "change"` in a scene does the one effect in its `does`.

**How a quest holds the player** (`story`; the seven kinds are explained in `story-guide.md`). It carries only what an engine does differently:

| `story` | Needs | What the engine does |
|---|---|---|
| `crossing` | `holds` with `threshold`, `way_out`, `minutes` | From its first step to its ending the player can't leave the place or begin another quest. They can always save and stop |
| `voyage` | | Each step can be left for as long as the player likes, but for single steps with `holds` |
| `detour` | | Nothing announces it. Its goal is written down once it has begun |
| `encounter` | `meets`, `if_passed` | Begins with the dialogue or scene `meets`. If the player goes on their way instead, it ends with the ending `if_passed`, and nobody mentions it |
| `bond` | `bond` | Moves only through hours spent with that person |
| `mystery` | `noticed_when` | Nothing stands in the player's notes before this is true. Nobody gives it, and nothing points at it |
| `echo` | `echo_of`, `because` | Follows from one of these deeds or facts |

- **`holds`**: the player has heard the line `threshold` (`<entry>.<node>`) before they are held, and `way_out` is something that they can always bring about. Whoever wants out early gets out by a deed, never by a menu. With `stays` the player has promised not to leave the room until then.
- **A step that holds nobody** says in `away` how things stand while the player is elsewhere, for however long. If they come back after a day or more, the person in `back` says its one or two sentences when they first meet, once for each step. Nothing changes meanwhile: the hours of a story move only through what the player does.
- **Try it:** `python tools/play.py` plays all of it in the terminal, by these rules alone. `--all` walks through it by itself and finds dead ends, lines that nobody can hear, answers that do the same, and steps that can't be left and taken up again. It is short enough to be read as an example of a reader.

## Battles

It says what a battle is about and what people say. How ships fly, aim, hit and take damage isn't in it, and no numbers are.

| Field | What it holds |
|---|---|
| `stake` | What it is about besides winning. For people who build and test |
| `ships` | Who takes part: `side` (`ours`, `theirs`, `between`), where it `begins` and what it `wants`, in words, and `gives_way`: `when` it stops wanting that, and what one sees then (`shows`) |
| `orders` | What the player can say, `text`, and `to` whom. `verb` is one of `stand_between`, `keep_distance`, `follow`, `tow`, `aim_at`, `hold_fire`, `break_off`; `of` names the ship, `part` what is aimed at. `objects` is what that person says against it, once, before they do it. `does` changes the story at once |
| `calls` | What is called out when something happens, by `who`, in several wordings: `hit`, `shield_worn`, `shield_down`, `hull_hurt`, `pulled_closer`, `pulled_free`, `fires`, `gives_way`, and `quiet` when nothing does |
| `turns` | Dialogues that begin once, as soon as their `when` is true, or at the start without one. The battle goes on around them |
| `ends` | The first that is true ends it. `how`: `agreed`, `achieved`, `left`, `nothing_done` or `lost`. There is always one for each of the last three, and the story goes on after it |

- A battle begins with the effect `start`. Orders can be given from every room in which the bridge can hear the player. The crew goes on with the last one.
- **Conditions:** `ship` with `shield` (`whole`, `worn`, `down`), with `hull` (`whole`, `hurt`, `failing`) or with `near` another ship (`inside`, `close`, `away`); and `ordered`, an order of this battle that was given. What these words mean in numbers is up to the engine.
- **Effect:** `damage` hurts a `part` of a ship, which is a section from its `files.sections_data`, and can be seen in its `rooms`, until a story or a shipyard mends it.
- The example is `the_gate`, in the quest `nine_days`.

- **Text:** every line has an id of its own in `text/en.json`, such as `<dialogue>.<node>.answer_2`, with its speaker and whether it is spoken. A translation is a copy with the same ids. Recordings get the same ids as names.
- `draft: true` means that the words aren't accepted yet. Build with them, but don't record or translate them.

## Directing people

What people do while they talk, listen, wait and live. The words stand in `line`; how they are played stands beside them and can be replaced without touching a word. How to direct well is in `story-guide.md`, and how an engine plays it in `building-a-game.md`,
"Making people speak and move". A whole conversation with its scene and its people is in `examples/`.

    "why": {
     "who": "example_captain",
     "line": "I've read your file. It tells me what you have done. It doesn't tell me why you asked for this ship.",
     "intent": "She needs to know whom she will be leaning on. She asks as if it were a gap in the paperwork.",
     "performance": [{"on": "It doesn't tell me", "mark": "ask", "gesture": "Idle"}],
     "waiting": [{"look": "player"}],
     "answers": [...]
    }

- **`intent`**: what the speaker wants and what they keep back. It is for whoever directs and voices the line, and never reaches the game. A line with a `performance` must have one.
- **`performance`** is a list of cues. **A cue is one thing that one person does.** `who` is left out for the speaker; a listener's reaction is a cue with their `who`.

| Cue | What it does, and how long it lasts |
|---|---|
| `face` | An expression from `catalog/performance.json`, as `strength`: `hint` (the usual), `clear` or `full`. Until their next `face`, or the end of the node |
| `gesture` | A clip for the upper body. Once; a looping one until their next gesture or the end of the line. `Idle` keeps the hands still |
| `look` | At `player`, somebody who is there, a marker of the room, or `away`, `up`, `down`. Until their next `look`, or the end of the node |
| `turn_to`, `walk_to`, `sit`, `lie`, `stand`, `use` | Where they are and what they work at. It stays so until something else moves them |
| `hold`, `hand_over` with `to`, `put_down` | A thing from the catalog in their hand, given away, or laid down |
| `pause`, `voice` | Silence (`breath`, `beat`, `long`), and the tone from here to the end of the line |

- **When:** together with the line, if nothing is said. `"when": "before"`: the line waits for it. `"when": "after"`: once the last word is spoken. Several `before` or `after` come one after another, as they stand in the list. **No cue knows how long a line is.**
- **On a word:** `on` copies the words with which it begins, and `mark` names that place. The script checks that they stand in the line exactly once, and writes the line with its marks into `marked`: `[ask]It doesn't tell me why…`, in `text/en.json`.
  A translation has its own `marked`, with the same marks where the same thoughts are, and the script compares them. Nobody speaks or shows what stands in the brackets.
- **`waiting`**, beside `answers`: what people do once each while the player thinks. Then the default goes on, except that a last `look` stays until the answer. `meanwhile` is for a battle around a decision, and comes again and again.
- **`setting`** of a dialogue: where people are when it begins. **`if_left`**: what they do if the player walks away in the middle.
- **A scene** is a list of acts. Each begins when the one before it is done, `with` another, or `after` another; `wait_s` is quiet before it. `say` is done when the voice is, `cue` when the person has arrived or finished (a look, a face and a looping gesture count as done at once).
  Only fades, effects and looping gestures may have seconds (`for_s`).

**The default.** Most lines need no cue. Without one:

- The speaker looks at whoever they talk to, lets go for a moment while thinking and comes back. They play `Talk`, or `Talk_Firm` when the voice is `firm`, with the larger movements on stressed words. Somebody who sits, carries or works keeps doing so.
- Listeners look at the speaker, play `Listen` if they have it and `Idle` if not, and now and then look at each other or at the one who was asked. Whoever is at work (`use`) listens with their eyes on it.
- Everybody blinks, breathes, shifts their weight and glances about at uneven moments.
- While the player thinks, whoever asked looks at them, then lets them be: at the room, at their work, and back. Nobody repeats the question, taps a foot or sighs.
- If the player walks away, people look after them once and go back to what they were doing. When the player returns, the one who asked looks up and the answers are open again. A line that wasn't heard to its end is said again from its beginning.
- **Each species does this in its own measure.** `performance.manner` in `catalog.json` has two numbers for each: `life` for how often they blink, glance and shift, `gesture` for how large and how frequent their gestures are, both against a human's 1. They come from the table in
  `universe-guide.md`, section 10. A species without a row moves like a human. It is a measure for a people, and a person may break it with a cue.

**A day.** `day` of a character says where they are and what they do when no story needs them. The first that fits counts.

- `watch` is `day` (from 08:00), `evening` (from 16:00) or `night` (from 00:00), and `when` is a condition, so a life can follow the state of the world: an empty ward, a promise that was broken. For each watch the last one has no `when`.
- The hour of the ship moves only through `pass_hours`, so nobody walks out on a player who lingers. `cues` are played in changing order, with long uneven pauses and without an end; `about` says what somebody sees who stays and watches, and stays out of the game.
- It is part of the character because one person has one day. Nothing in it starts a story: what does is a dialogue or scene with `starts_when`.
