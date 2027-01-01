# What the player sees and reads

**To see it:** run `python ui/build/screens.py` once, then open `preview/index.html` in a browser. It needs no server. Arrows or a controller move, Enter or A selects, Page Up and Page Down go through
all screens. Text size, colors, ground and language under Settings change every screen.

## Through your own eyes

**The player is somebody in this world and sees it with that person's eyes.** There is no camera behind the ship or the person. What a player needs to know is in the world wherever the world can say it: it is seen, heard, felt, said by somebody, or shown on a thing that stands there.

| What a player needs to know | Where it is |
|---|---|
| Where the ship goes, how to dock, when to brake | Through the window, and on the glass at the helm |
| How a fight is going | The hull shakes and groans, lamps fail, people call out what they see. On the glass at tactical: our shields, their weak side |
| How the ship is | Engineering's glass, the sound of the engine, the face of the one who keeps it running |
| What to do next | Somebody asked for it. The player's own notes hold what was promised, in a few words |
| Where to go | Signs and wall maps, or ask |
| What is in a crate, a hold, a shop | Look inside. Ask whose it is |
| What is wrong with somebody | Look at them. The glass over the bed shows heart and blood |
| The player's own health | Breath, heartbeat, unsteady hands, a narrowing view. No number |
| Air in a spacesuit | A ring on the wrist. It shrinks with the way that was gone and what was done, and never while the player stands and looks |
| How many shots are left | A strip of light on the weapon itself |
| The stars | The chart table, with everybody standing round it |
| An order | Look at the person and say it |

- **A small HUD, for what only a HUD does well,** and the world for everything else. It is earned, one thing at a time: it belongs there only if the world would say it later, less clearly or not at all. Then it is a few words or one line, without a plate, and it is gone as soon as it
  has been understood. This is all of it:

  | On the HUD | When | Why not in the world |
  |---|---|---|
  | What A does here: "Take the helm" | While one looks at something usable from near by | Nothing else says what can be used without labeling the whole ship |
  | Subtitles | While somebody speaks | One has to be able to read along |
  | What the player can answer | When it is their turn | Their own thoughts are nowhere else |
  | A note was made: a small page and the line | For a moment, after a choice or deed that will matter later | It is meant for the player, and nobody aboard can know it |
  | A ring for where the ship really goes, and a bracket round what was chosen, with an arrow at the edge when it is out of sight | At the helm, at the weapons, in a shuttlecraft and on a spacewalk | It has to lie exactly over what one sees through the window |
  | A dot for where the shot goes | Only while a weapon is raised | Without it one doesn't know where the hand points |
  | Which way, and what was promised last | For a moment, when the player asks for it | Lost isn't the same as exploring |
  | A friend calls | Until it is answered | It comes from outside the world |

  Each can be turned off by itself. **Not on it:** health, shields, air, shots, maps, lists, numbers, marks over people's heads, or what somebody has just said.
- **Nothing rushes the player.** No clock, no countdown, no answer that vanishes: `story-guide.md`, "The world never freezes, and never hurries".
- **A note was made:** when something will matter later, a small page and the line that the character writes stand at the lower left for a moment. One hears the pen and feels it in the controller.
- **Nothing to manage.** No lists to sort, no amounts to move, no points to hand out. An order is something one says to a person: "Everything to the shields." They do the rest.
- **The view belongs to the player.** No cut to a camera elsewhere, not for a landing, a battle or a beautiful ship either. Whoever wants to see the ship from outside looks out of a shuttlecraft, a station's window or a helmet.
- **The body is there.** Looking down shows one's own body, clothes and hands, and the hands do what the player does: they close round the stick, lift the crate, take the other one's hand.
- **Menus only outside the game:** start, save, settings, controls.

## The glass in the world

`instruments/` holds the pictures for consoles, tables, walls, beds, wrists and hand scanners. `instruments.json` says for each part with an id what it stands for and how it moves.

- **One glass answers one question,** at a glance and from the seat. "Where does the ship really go, and when must I brake?" What answers no question isn't on it: no decoration, no made-up readings.
- **2D or 3D: whichever makes the situation easier to grasp.** `format` says it for each, and `because` says why.
  - **3D** when height, depth or the far side is part of the question: who is around us, where they are weak, what a world looks like, how the stars lie. The thing stands behind the glass as in a small lit room, or above the chart table, where one walks round it. It is drawn with
    the real models in their lighter versions, in the colors of the glass.
  - **2D** when something is compared, aligned or read in passing: power, air, a heartbeat, two collars that must meet.
  - **A 3D picture turns by itself** so that what matters faces the viewer, and back to the ship's own heading after that. Whoever sits there can turn it with the stick. Nobody has to turn it to find out what is wrong.
  - Each keeps its flat picture as well, for far away and for glass that nobody is looking at.
- **Shapes, not numbers.** A length with a mark where something changes, a ring that closes, two circles that must meet. Words only for names, at least 56 units high of 800, which is 17 mm on a console.
- **The colors belong to the people who own the ship** (`look`), the drawing stays the same, so a player can read any helm.
- **Calm by day, calm in a fight.** Amber is the one thing to look at. Nothing blinks.
- **A glass can show another picture** when it is needed: docking beside the stick near a station, the jump drive while it charges.

## The menus

An instrument that a tired officer can trust at the end of a long watch: calm, plain, every mark with a meaning. One page with one thing on it, at most seven rows. No frames, corner brackets, glow or panels that only look technical.

## Size

All numbers are for a screen of 1920 x 1080. Everything grows with the height of the screen. On a wider or narrower one the groups move with their corner or
side (`anchor` in each screen's JSON); they are never stretched. A menu stays together in the middle.

| | Size | For |
|---|---|---|
| Small | 26 | Second lines, units. **The smallest.** It is 17 px high on a 720p screen. Only a word that has no room in a long language may shrink, by 14% at most |
| Body | 30 | Values, sentences |
| Strong | 36 | Names, the numbers that decide |
| Heading | 44 | The thing that a panel is about |
| Title | 60 | Name of the screen |

- **At 3 m from a 55-inch television** the smallest text is about as large to the eye as a book's print at arm's length. Players can set 100%, 125% or 150%.
- **Keep 96 px free at the sides and 54 px at top and bottom.** Some televisions cut off the edge. Pictures and plates go to the edge, words don't.
- **Step: 8 px.** Rows in a list are at least 76 px high. Left edges line up with the margin.
- **Lettering:** Watchkeeper Sans, regular and bold. All numerals have one width, so a changing number doesn't shake. Sentence case everywhere, never all capitals. Numbers stand on the right, with their unit.

## Larger text and longer languages

- **A box is as large as its words.** Nothing has a fixed height. Words take a second line, a value that has no room beside its label goes below it, and a list that no longer fits scrolls with the focus.
- **Leave room for 35% more.** `screens.py` writes every screen in German, Finnish and a made-up language whose words are all a third longer. `shots.py --test` finds any word that leaves its box or meets another.
- **At 125% and 150% a screen says less at once.** The picture beside a list goes first, then second lines, then old reports. What is needed to act always stays.
- **Each language puts its values where it wants.** Text has `{}` for a value and is never glued together from parts. A number and its unit stay on one line.

## Color

The values are in `tokens.json`. `python ui/build/check.py` measures them.

| | Color | For |
|---|---|---|
| Ink | `#0A1017` | Ground behind text, 78 to 95% solid |
| Raised | `#1B2733` | A result inside a plate |
| Line | `#66798C` | Rules and the empty part of a gauge. **Never text** |
| Text | `#F5F2EB` | Text and numbers, and the plate of whatever has focus |
| Soft text | `#C3CED8` | Labels. The quietest that text may get |
| Ours | `#84C5FF` | Friend, agreed, gained |
| Caution | `#FFC24A` | Look soon |
| Alert | `#FF7A59` | Act now, and enemies |

- **Never color alone.** Friend is a circle, undecided a square, enemy a diamond. Good has a check, caution a triangle, alert a filled bar with words. Damaged hull is hatched. In black and white nothing is lost.
- **Blue, amber and orange-red** stay apart for all three kinds of color blindness. Green and red are never a pair.
- **Contrast** is at least 7 to 1 for text and labels on a plate, and 4.5 to 1 for a colored word, even over a white picture. Words on a plate over the view keep 4.5 to 1.
- **Text over a bright picture stands on a plate.** Over dark space a dark edge is enough.
- **Players can change the three meaning colors** to green and violet, or do without them (`color_sets` in `tokens.json`). The shapes stay.
- **Signature colors** of the cultures belong to their emblems, and never say friend or enemy.

## States

| State | Looks like |
|---|---|
| Normal | Light text on ink |
| Focus | The whole plate turns light and its text dark. There is always exactly one, and it can be seen from across a room without color |
| Pressed | The same plate one step darker, for as long as it is held |
| Chosen, not in focus | A bar of 8 px at the left, or a line of 6 px below a tab |
| Disabled | Stays readable, in soft text, with a lock and the reason. Never only paler |
| Caution | Amber, triangle, and what to do |
| Alert | One filled bar below the top of the screen. Only one at a time: the most urgent |

## Motion

- Focus moves in 90 ms, a screen changes in 180 ms, a value in 250 ms. Nothing bounces.
- **A button works at once.** Motion never makes a player wait: a second press during it counts.
- **Nothing blinks.** An alert arrives with one short movement and a sound, and then stands still.
- The glass on a console moves exactly with the ship, without smoothing.

## Controller first

The controller is the plan; keyboard and mouse get the same screens with their own pictures. Whichever was touched last decides what is shown.

- **A** does the main thing, **B** goes back, everywhere. **LB and RB** change the tab, **LT and RT** the list. **View** takes out the player's notes, **Menu** leaves the game for its menus.
- **Nobody ever steers a cursor.** A player with a controller never pushes a dot or an arrow across a picture, in no menu, on no glass and in no fight:
  - **In the world** one looks at a thing and presses A. The look needn't be exact: the nearest usable thing in front of the player is meant, and it says so with its one line.
  - **In menus** each push of the stick goes to the nearest thing that way; `directions` in each JSON lists it.
  - **On consoles** the hands work real controls: a stick, a lever, a dial, a row of keys. Each has its own button or stick while one sits there. Glass shows, and isn't pointed at.
  - **On a chart** each push jumps to the next star or world that way. **At tactical** each push goes to the next part of their ship, and the guns follow it by themselves.
- **Left and right change a value** in place. No row needs a window of its own.
- **Both thumbs stay on the sticks at the helm.** The left one turns, the right one slides the ship sideways, up and down. LB and RB roll. Holding X lets the player look around the bridge.
- **Speaking to the crew:** look at somebody, hold Y, and what one could say to them appears. Without looking at anybody, it goes to the one in charge. The world goes on meanwhile: in a talk people shift, look around and ask again in other words, in a battle the ship fights on and the crew uses its own judgment.
- **Foot line:** the buttons that do something now, main one first, at most seven.
- **Holding can be changed to pressing**, for every button that is held.

## Moments that need care

- **Teaching:** somebody aboard shows it, in the real place, one thing at a time. They go on when the player has done it, never on a timer. Whoever already knows it says so.
- **An invitation** is one sentence. Joining takes a held button, so nobody joins by accident.
- **Losing the ship:** what happened, in one sentence; then the people; then the ways on. No mockery and no red screen.
- **Taking what belongs to somebody:** its owner's mark is on it, and somebody may be looking.

## Files

| | |
|---|---|
| `fonts/WatchkeeperSans-*.ttf` | Lettering for the European languages in Latin, Greek and Cyrillic letters |
| `fonts/scripts/<culture>.ttf` | Each culture's own script. Write with ordinary Latin letters and it appears in theirs |
| `icons/<group>/<id>.svg` | On a grid of 24 with lines of 2; emblems on 48. They take the color of the text. `icons.json` says which value in the catalog has which icon |
| `icons/png/` | The same at 48 and 96 px, emblems also at 512, white on clear |
| `screens/<id>.svg` | Each screen in layers, with a named group for each element |
| `screens/<id>.json` | For each element its name, layer, anchor, offset from that anchor, size, data and sample; for what can have focus also where each direction goes; and the buttons |
| `build/words.json` | German and Finnish samples, drafts for a translator to check |
| `marks/` | Three drafts of a mark for the game and its app icon. None is chosen |
| `renders/` | Pictures for the showcase site |
| `instruments/<id>.svg`, `.png` | What the glass in a ship shows. `instruments.json` names the parts that move |
| `tokens.json` | Colors, sizes and times |

`source` in a screen's JSON is a path in `catalog/catalog.json` when it begins with an entry's id. Otherwise it names something that the game keeps, such as `save.place`.

To make everything again, in this order: `python ui/build/font.py`, `scripts.py`, `icons.py`, `marks.py`, `instruments.py`, `screens.py`, `shots.py`, `shots.py --keys`, `sheets.py`. Most take a minute or two.
After a change to a screen, run `shots.py --test` and `check.py`. After a change to a script, run `alike.py`: no sign may look like a Latin letter or its mirror image, or like another sign of its script.
