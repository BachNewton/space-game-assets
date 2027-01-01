# The game's screens: how they look and behave

One look for everything that belongs to the game itself. What a culture shows on its own consoles and signs has that culture's look, not this one.

**To see it:** run `python ui/build/screens.py` once, then open `preview/index.html` in a browser. It needs no server. Arrows or a controller move, Enter or A selects, Page Up and Page Down go through
all screens. Text size, colors, ground and language under Settings change every screen.

## What it should feel like

An instrument that a tired officer can trust at the end of a long watch. It is calm because every mark means something, and serious because it says plainly what
can go wrong.

- **Show the limit beside the value.** This is the idea that holds the look together. A gauge is a ruled length with a mark at the point where something changes:
  the hull at which the ship is disabled, the air needed for the way back, the distance at which their tractor beam reaches us. A player sees how much is left before
  it matters, not only how much there is.
- **Nothing without information.** No frames, corner brackets, glow, scan lines, fake numbers or panels that only look technical.
- **Say it in words.** "Their tractor beam reaches us in 9 s", not "WARNING". A message names what is happening and how long there is.
- **Show what an order costs before it is given.** So does every answer in a conversation whose result the character could foresee.
- **Less on foot, more in battle.** On a safe ship almost nothing shows. An instrument appears when it starts to matter and leaves when it stops.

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
- **Contrast** is at least 7 to 1 for text and labels on a plate, and 4.5 to 1 for a colored word, even over a white picture. Lighter plates in the first person view keep 4.5 to 1 for text.
- **Text over a bright picture stands on a plate.** Over dark space a dark edge is enough.
- **Over a busy picture, quiet the picture.** When docking, all but the collars is darkened to a fifth. One sentence says what to do next, and the numbers stand beside it.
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
- Marks that belong to the world, such as the drift ring, move exactly with it, without smoothing.

## Controller first

The controller is the plan; keyboard and mouse get the same screens with their own pictures. Whichever was touched last decides what is shown.

- **A** does the main thing, **B** goes back, everywhere. **LB and RB** change the tab, **LT and RT** the list. **View** opens the map, **Menu** the ship's menus.
- **No free pointer.** Every direction goes to the nearest thing that way; `directions` in each JSON lists it. On the star map the stick snaps from star to star.
- **Left and right change a value** in place. No row needs a window of its own.
- **Both thumbs stay on the sticks in flight.** The left one turns, the right one slides the ship sideways, up and down. LB and RB roll, the cross sets speed and target. In battle the triggers are beams and torpedoes.
- **Orders on a wheel:** hold Y, point, let go. The fight slows to a quarter meanwhile. In co-op it can't slow down, so the wheel leaves the middle of the view free there and the helm holds the course.
- **Foot line:** the buttons that do something now, main one first, at most seven. In flight the prompts stand beside what they act on instead.
- **Holding can be changed to pressing**, for every button that is held.

## Moments that need care

- **Teaching:** one thing at a time, in the real place, at the side of the view, with a bar of 8 px in our color at its left. It names the goal and shows how far along it is. It goes on when the player has done it, never on a timer, and can be skipped.
- **An invitation** says who, where, and what becomes of one's own ship. Joining takes a held button, so nobody joins by accident.
- **Wounds:** what is wrong, what it does if left alone, and how long each step takes, before it is taken.
- **Losing:** what happened, in one sentence; then the people, then what is kept and what is lost, then the ways on. No mockery and no red screen.
- **Taking what belongs to somebody** says so first.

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
| `tokens.json` | Colors, sizes and times |

`source` in a screen's JSON is a path in `catalog/catalog.json` when it begins with an entry's id. Otherwise it names something that the game keeps, such as `ship.shield.now`.

To make everything again, in this order: `python ui/build/font.py`, `scripts.py`, `icons.py`, `marks.py`, `screens.py`, `shots.py`, `shots.py --keys`, `sheets.py`. Most take a minute or two.
After a change to a screen, run `shots.py --test` and `check.py`. After a change to a script, run `alike.py`: no sign may look like a Latin letter or its mirror image, or like another sign of its script.
