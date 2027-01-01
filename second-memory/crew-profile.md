# Crew profile: Second Memory, the Palimpsest College

The College holds that knowledge kept only in a record is already half lost. It lives when an older mind reads it with a
younger one and the two write the next layer together. So the ship is a small moving school, and families come along.

**What they strive for.** That no people loses its own past, and that no war is fought over a false version of it. Three
long wars ended in the College's rooms, because both sides believed the same page.

**What stands in the way.** Everyone wants that page to say that they were right. Archives have been burned to change a
border, and Readers have been killed on the way to talks. The College itself is not clean: it has kept quiet about what
it found, to keep a peace, and its own margins say so. Younger Readers want those pages opened.

## 1. Complement
- **Normal: 28.** Nine bridge and flight crew in three watches, four engineers, four archivists, two envoys, two
  physician-stewards, and seven who live aboard without serving: the binder, the cook, and five young readers aged
  eight and up, each apprenticed to someone aboard.
- **Fewest to fly her: 4.** Helm, drive, sky and a Reader, for a few days at most.
- **Most in an emergency: 110,** about ten days of air and food, sleeping in the galleries.

## 2. The bridge
- **Normal watch: 3.** Helm, Sky, and the Reader of the Watch.
- **Crisis: 7.** Five seated: Helm (flies), Drive (reactor and field covers), Sky (sensors), Wards (shields, beams,
  torpedoes, tractor) and Voices (hails and translation). Two standing on the mezzanine: the Reader of the Watch and the
  Keeper of the Margin. An engineer keeps the core and a physician-steward keeps the ward, each at their own station.
- **Each watch also has** one engineer in the engine room and one physician-steward on call in the medical bay.
- **Who decides:** the Reader, alone and aloud. The Keeper finds what was done last time and writes every objection
  beside the order, where the next generation will read it. Nobody can strike an objection out.

## 3. Life aboard
Voyages last twelve to eighteen months, from archive to archive, trading copies and settling disputes by finding what
was once agreed. The losing side does not always let the ship leave. Mornings are for work, afternoons for paired
reading, and everyone eats together in the commons behind the long window on the port side, just aft of the bridge. A
family keeps its cabin for the voyage and leaves one written line on its wall. The ship is armed because an archive
nobody can defend is a loan.

## 4. Civilians
Seven of the 28 aboard don't serve, and nobody salutes them or orders them about. Three Lorune show how most of the
species lives. All three are adults.
- **Oru, the resident, is the ship's binder.** Mends cases and spines at the record shelves, many of them saved from
  fires, and can tell a forged page by its thread. Teaches the young readers to sew, and carries thread and bone folders
  in one wide apron pocket.
- **Teska, the townsperson, poles a letter boat in Firstline.** Out on the canals before light in a quilted vest and
  scarf, carrying sealed papers for delegations that don't trust a radio. Has been offered money for them, and has been
  followed.
- **Ansa, the elder, is a retired reader who lives in Firstline.** Once wrote an objection that might have stopped a
  war, and nobody read it. Now teaches pupils to start with the margins. Each stripe on the stole stands for one line
  written by a pupil, so no two are the same length.

## 5. Colors, ranks and the field coat
- **The coat's color is the work:** moss for flight and bridge, rust for engines, dusk violet for archivists and envoys,
  water blue for the physician-stewards.
- **Rank is one to four copper lines on the right breast:** Copyist, Annotator, Keeper, Reader. The Reader of the Watch
  and the Keeper of the Margin hold the top two. The two copper pages on the left breast are the College's own mark.
- **Lines of script at the temple** are added in life, one for each thing a person has promised to remember. Some wear
  them on both sides, some on one, and the old have the most. They say nothing about rank or work.
- **The field coat is handed down.** It wraps across the body and ties at the left hip, and each new owner patches it with
  cloth from the last one's coat. The yoke and sash are oiled against canal weather and carry the color of the work, and
  the shins are wrapped for wet steps. With it go a pack or a sealed scroll case, a shoulder lamp and belt pouches.

## Design check

| Check | Answer | In the model |
|---|---|---|
| Room | 28 people at 200 m3 each need 5,600 m3 | Living hull about 12,000 m3 after the hangar; half is machinery and structure, leaving about 6,000 m3, or 214 m3 each |
| Windows and decks | Families, so visible shared space | Commons window on the port edge behind the bridge, cabins on two decks beside the hangar, lit galleries along both edges of both hulls |
| Escape | 28 plus 15% is 33 places | Four nine-seat drum boats, 36 places, `Escape_01` to `Escape_04` |
| Docking and airlocks | Two groups boarding at once | Two collars, two crew airlocks with room for two suited people, racked suits and an inner pressure door, one six-seat cutter in the bay |
| Bridge | Crisis crew of 7 | Window faces the bow. Five `Seat_`, three `Stand_`: the Reader and the Keeper stand above the desks, and `Stand_03` is at the glass |
| Engine room | One engineer a watch, four in a crisis | `second_memory_engine_room.glb`, 11.4 m across and 12.2 m long, inside the reactor hull. Its origin sits at (0, 43.5, -3.5) in the ship, so its core lies on the ship's axis under the drive covers |
| Medical bay | Two physician-stewards for 28 people | `second_memory_medical_bay.glb`, 9.4 x 6.2 x 2.95 m, in the upper hull aft of the bridge. Two beds, one wide bed for visitors of other shapes, one treatment bed, and a quiet room for surgery or isolation. Its origin sits at (-1.1, -48.6, 7.1) in the ship |
| Station | Two ships' crews, 56 people | Open Stacks sleeps 64 guests, with a gangway at each berth |
