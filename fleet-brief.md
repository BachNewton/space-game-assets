# Fleet brief: one original starship per agent

You are building one game-ready starship asset for a fan-spirited space-exploration game. The user makes
assets only (no game code) and wants them engine agnostic. Your prompt gives the culture, name, shape and
colors. Develop them well: this is a showpiece, judged on its looks.

## Creative direction
- Make original designs, each with its own name, shape and colors. That is the only limit: design toward
  something great, not away from anything.
- Aim for iconic. Someone should be able to sketch the silhouette from memory after one look.
- The feeling is late-20th-century optimistic space exploration: elegant, confident, purposeful ships that
  people are proud to serve on. Graceful proportions, sweeping lines where they suit the culture, glowing
  drives, rows of lit windows that show the scale, and a sense of the lives lived inside.
- Be bold. Exaggerate the one big idea of the ship and let everything else support it. If an earlier version
  played it safe, push it further.
- Give each culture a point of view: what it values, fears and shows off should be readable in its ship, craft,
  crew, bridge, equipment and station, as one family.

## Files
- Work only inside your own folder, given in your prompt. Create it. Touch nothing else.
- `build_ship.py`: one self-contained script that builds everything from nothing.
- `<ship_name>.blend`, `<ship_name>.glb`, and `renders/1_hero.png`, `2_top.png`, `3_side.png`, `4_rear.png`,
  `5_below.png` at 1600x900.
- Logs and test scripts go in the system temp folder, not in the ship's folder.

## Tools
- Blender 4.5: `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe`
- Run: `blender --background --factory-startup --python-exit-code 1 --python build_ship.py`
- Other agents run Blender on this machine at the same time, so run one instance at a time and keep renders
  to 64 samples or fewer. Stop only processes you started. Install and download nothing.
- `common-resolve\build_ship.py` is a working example of the technical side:
  lofted hulls, recessed seams, windows, materials, UVs, NLA clips, glTF export, lighting and starfield.
  Borrow technique from it, never its shape or palette.

## Asset spec
- Real-world meters, bow along -Y in Blender (+Z forward in glTF), origin at the ship's center.
- 30,000 to 90,000 triangles. Applied transforms where possible, no negative scales, outward normals.
- One root empty named after the ship, clearly named child parts, moving parts on their own correct pivots.
- 6 to 10 Principled BSDF materials, each with color, roughness and normal maps that make it look real under a game's lighting.
  Use only textures and settings that glTF can carry. UVs on every mesh.
- Every clip that `MUST` in `tools/clips.py` lists for this kind of asset, under exactly those names, plus one signature
  animation of its own. Plain transform keyframes only, each as its own named clip in the `.glb`.
- No two surfaces of different materials at the same depth, or closer than a 50,000th of the model's size: they flicker in a
  game. Raise a stripe, panel or window clear of the hull, or cut the hull away behind it.
- Last of all, run `python tools/finish.py <your folder>` and look at the result.
- Scale has to read: windows about 0.5 m, hatches about 2 m, decks about 3 m apart.

## Look
- Strong silhouette first: recognizable as a black shape from the front, side and top.
- Then three levels of detail: big masses, medium structures, small windows and panel seams, with calm areas
  left between them. No floating or accidentally intersecting parts.
- Presentation: dark starfield, warm key light, cool rim, light bloom, whole ship in frame filling most of
  it. Bright glows should keep their color rather than wash out to white. No text in the image.

## Working method
1. Write the script, build and render.
2. Open every render with the Read tool and critique it honestly: silhouette, floating parts, cropping,
   washed-out glow, z-fighting, scale, resemblance to an animal or a known ship.
3. Fix and repeat, for at least two rounds of improvement after the first render.
4. Import the final `.glb` into an empty Blender scene and check dimensions, triangle count, part names, UVs
   on every primitive, and clip names and lengths.

## Report back (under 200 words)
File paths, dimensions, triangle count, clip names and lengths, what you verified, and any flaw that is
still there. Say plainly if something failed or was skipped.

## Companion craft
- Also build a small crewed craft, 7 to 14 m long, that belongs to the same culture: same materials and shape
  language as the main ship, but its own silhouette, not a miniature of it. Give it an original
  plain name that fits the ship's name.
- Details that show it is crewed: a cockpit window, a 2 m hatch, landing feet or a docking collar, a drive.
- 6,000 to 20,000 triangles, origin at its own center, bow along -Y.
- Export it alone as `<craft_name>.glb` in the same folder, with at least one clip of its own (hatch opening
  or landing feet deploying). Build it from the same `build_ship.py` or a second script beside it.
- Give the main ship a real bay: a modelled opening with an interior, lit, with clearance around the craft,
  and a door or shutter that suits the design.
- Include the craft in the main `.glb` as its own named part, parked in the bay at true scale, with a `Launch`
  clip: door opens, craft moves out along a clear path without passing through the hull, door closes. The
  main ship's other clips must still work with the craft parked and hidden inside.
- The craft doesn't count toward the main ship's triangle budget.
- Extra renders: `6_craft.png` (the craft alone, filling the frame) and `7_launch.png` (mid-launch, with the
  bay and craft both clearly visible).
- Check the launch path at several frames for collisions, and include the craft in your final `.glb` checks
  and report.

## Believable engineering (overrides any fanciful wording in your prompt)
This is grounded science fiction, not fantasy. Every ship and companion craft must look like something a real
spacefaring people would design, build, crew and repair. Where your prompt's shape conflicts with this, this wins.
- Start from function: pressure hull, load-carrying frame, engines, power, heat rejection, fuel, crew decks,
  cargo, docking. A viewer should be able to point at each one.
- Engines look like machinery: housings, nozzles or emitter grids, mounts, service access. Thrust lines up
  with the ship's mass and structure.
- Include radiators, attitude thruster clusters, antennas and sensor housings, docking ports with collars,
  airlocks, maintenance hatches, handrails and running lights, placed where they would be useful.
- Everything is attached. Moving parts have visible hinges, rails, arms or bearings, and room to move.
- Windows line up with decks about 3 m apart. No open balconies, awnings, cloth, candles, masonry or plants
  exposed to vacuum.
- Materials read as metal, ceramic, composite and glass. Panel seams follow the structure. Paint and markings
  are restrained: mostly hull tones, with the culture's color as an accent.
- Culture shows through proportions, layout, materials and priorities, not through literal symbols or a ship
  shaped like an object.

## Humanoid species
- Also build one adult humanoid crew member of the original species named in your message: a rigged,
  animated character in the same subfolder. Finish the ship and companion craft first.
- Style guide: `common-resolve\officer-base\build_officer.py` and its `renders\officer_*.png`.
  Match that simplicity: smooth clean shapes, plain dark oval eyes, a small nose, no lips, wrinkles or
  realistic features that could look creepy, and very little adornment. Reuse its rigging, weighting and clip
  technique, but not its body, face, hair or coat: the species must be clear from its silhouette.
- Difference comes from two or three simple traits: height and build, head shape, hands, skin tone, hair.
- Clothing is practical shipboard wear in the ship's palette, one main color plus one accent, closed and
  believable for a working crew. One small original affiliation mark at most.
- Real scale in meters, feet at the origin, facing -Y. 10,000 to 30,000 triangles, 4 to 8 materials, UVs, one
  armature, at most four bone influences per vertex.
- Clips: `Idle` (loops cleanly) and `Greeting`, a gesture that suits the culture.
- Files: `build_character.py`, `<species>_crew.blend`, `<species>_crew.glb`, and renders `8_crew_front.png`,
  `9_crew_back.png`, `10_crew_face.png`, `11_crew_greeting.png`.
- Look at every render. Fix clothing that intersects the body, broken joints and anything unsettling in the
  face, for at least one improvement round. Check the `.glb` by importing it, and add it to your report.

## Bridge interior
- Also build the ship's bridge as a walkable interior set. Do it last, after the ship, craft and character.
- Give the room a layout that comes from how this culture works together and who it puts at the center.
- It must be usable: at least three seated and two standing stations, sized to your species. Check seat height,
  reach, knee room, eye line and headroom against your own character model. Main walkways are at least 1 m wide
  and doors are tall enough for the species.
- The crew can see outside: real framed windows, periscope-style visors, shuttered ports or external camera
  screens, whichever suits the culture. Windows are actual openings with glass, so a game can show space through
  them. From at least one seated and one standing station, the view must be unobstructed.
- Believable: pressure doors, structural frames, seat restraints or grab rails, lighting, vents, consoles with
  physical controls, and simple abstract displays without readable text.
- Decide where the bridge sits in the ship, and make its windows or sensors match the exterior there.
- Model it at true scale, origin on the floor at the center, forward along -Y, walls single-sided and facing
  inward or thick enough to be seen from both sides. 30,000 to 90,000 triangles, 6 to 12 materials, UVs, named
  parts, and a simple low-poly `Collision_` mesh for floor, walls and stations.
- Add empties named `Seat_01`, `Stand_01` and so on, at each station's position and facing direction, so the
  game can place characters.
- Moving parts with clips: at least the door and one more, such as a visor, shutter or chair.
- Add a `Seated` looping clip to your character so it fits the chairs without passing through them.
- Files: `build_bridge.py`, `<ship_name>_bridge.blend`, `<ship_name>_bridge.glb`, and renders
  `12_bridge_wide.png`, `13_bridge_station.png` (a seated crew member at work), `14_bridge_view.png` (from a
  standing crew member's eye line, looking outside). Characters appear in renders, not in the bridge `.glb`.
- Same quality loop: look at every render, fix, repeat, import the `.glb` to check it, and add it to your report.

## Player-controlled docking (replaces the `Launch` clip in "Companion craft")
The game will let players fly the craft into the ship's bay, and dock craft and ships at the station, themselves.
Assets supply the parts and the data. They never bake a vehicle's flight path.
- No clip may move a whole craft, ship or station along a path. Remove any `Launch` or docking flight clip.
- Export every vehicle as its own `.glb`. Do not include the craft in the main ship's `.glb`, or ships in the
  station's. Show them together only in renders.
- Mechanisms are separate, short, one-shot clips the game can trigger and reverse, such as `BayDoor_Open`,
  `Clamps_Close`, `Gangway_Extend`, and on the craft `Gear_Deploy` and `Hatch_Open`. One mechanism per clip,
  starting at frame 1 in the closed or stowed state. Number them when there are several (`Berth_01_Clamps`).
- Add empties as docking data, all with the same axes: -Y is the docking vehicle's forward, +Z its up.
  `Dock_<nn>_Rest` (where the vehicle's origin sits when docked), `Dock_<nn>_Approach` (start of the straight
  final approach) and `Dock_<nn>_Hold` (a safe waiting point outside). Put matching `Port_<nn>` empties on every
  vehicle's own docking collar or landing gear.
- Leave flying room: at least 1.5 m around the craft in a bay, and 10 m around a starship in a berth. No
  geometry may cross the straight line from Approach to Rest.
- Add simple convex `Collision_` meshes for hulls, bay walls, floor, doors and berths, leaving the openings
  truly open, and a `Trigger_<nn>` box around each docking zone. Doors and clamps have their own collision
  meshes, parented to the moving part.
- Guide lights and painted lines help a pilot line up by eye.
- `7_launch.png` becomes a still of the craft outside the open bay.
- Verify by placing the vehicle at Hold, Approach and Rest and at several points between, and checking that
  nothing overlaps.

## Space station
- Also build a space station for the culture that can berth at least two of its own starships at once, at true
  scale, plus at least two companion craft. Do it last.
- Make it a landmark: a silhouette as strong as the ship's, and clearly the same culture.
- The "Believable engineering" section applies in full: docking structure, pressurized modules, power,
  radiators, cargo handling, crew transfer, traffic control, approach lighting.
- Each starship berth has clamps, a crew gangway that meets the ship's real docking port, and service arms, and
  follows the docking section above. Check the fit against the real ship `.glb`.
- 50,000 to 150,000 triangles, reused modules as shared meshes, 6 to 12 materials, UVs, named parts.
- One looping idle clip, plus the separate mechanism clips. No vehicles in the `.glb`.
- Files: `build_station.py`, `<station_name>.blend`, `<station_name>.glb`, and renders `15_station_hero.png`,
  `16_station_top.png`, `17_station_docked.png` (two ships berthed) and `18_station_berth.png` (a close view of
  one berth from the approach side).
- Same quality loop, and add it to your report.

## Crew equipment
- Also build three hand-held props for your species: a melee weapon, a long-range weapon and a scientific tool.
  They are fictional game props. Do them after the character and before the bridge.
- Believable: each one shows how it works, is powered, held, carried and serviced. Include grips, a guard or
  safety, a power cell or magazine, sights or a display, and seams and fasteners where they make sense. The
  long-range weapon fires an energy or projectile effect of your own invention; don't model a real firearm.
- Sized to your species' hands and checked by posing your character holding each one without fingers passing
  through it.
- 2,000 to 10,000 triangles each, 2 to 6 materials shared with the character's palette, UVs, meters, true scale.
- Origin at the main grip. Empties: `Grip_Main`, `Grip_Off` for two-handed items, `Holster`, and `Muzzle`,
  `Tip` or `Sensor` as suits the item. Forward is -Y, up is +Z. Add matching `Hand_R` and `Hand_L` attachment
  bones or empties to the character. A simple `Collision_` mesh for each.
- One short mechanism clip each, such as `Blade_Extend`, `Cell_Eject` or `Sensor_Open`. No firing effects.
- Files: `build_equipment.py`, one `.glb` per item, and renders `19_equipment.png` (all three laid out side by
  side on a plain surface) and `20_equipment_held.png` (the character holding one).
- Same quality loop, and add it to your report.

## Propulsion and maneuvering
Every starship needs three separate, visible systems. Companion craft need the last two.
- Faster-than-light drive: a large, distinctive machine that is clearly the ship's most powerful system, with
  field coils or emitters, heavy mounts, power feeds and cooling. Give it an `FTL_Charge` clip made from
  transform animation on separate glow parts.
- Sublight main engines, aft, lined up with the center of mass, with their own `Drive_Ignite` clip.
- Maneuvering thrusters: clusters near the bow and stern, on opposite sides and on top and bottom, so the ship
  can translate along and rotate around all three axes. Exhaust must not hit the hull, radiators or docking ports.
- Mark each nozzle with an empty whose -Y axis points along the exhaust: `RCS_<nn>`, `Main_<nn>`, `FTL_<nn>`.
  The game decides which to fire, so bake no thruster firing or ship movement.
- Verify in a script: from the `RCS_` and `Main_` positions and directions, with the origin at the center of
  mass, a non-negative mix of thrusts must give push both ways on each axis and turn both ways about each axis.

## Purpose and performance (overrides anything above that conflicts)
- Decide what your culture builds its starships for: combat, science, diplomacy, exploration, trade, rescue or
  something else. Choose what fits the culture, not what is easiest to model. The largest, best-placed spaces
  and systems go to that purpose, and it should be obvious from the outside. State the choice and why in your
  report.
- Whatever its purpose, the ship must survive a fight: armor, shield emitters, and defensive weapons in
  proportion to its role, with firing arcs that don't cross its own hull. Add `Muzzle_<nn>` empties.
- Main power is an onboard reactor. No solar panels or fragile fold-out arrays on ships or craft; radiators
  are flush or armored.
- Windows are small, thick and recessed. Large glazed spaces sit behind framed armored glass with shutters.
- Thrusters, weapons, hatches and windows each get their own clear space. Nothing is mounted over a window,
  and no exhaust crosses one. Check this in close-up renders.
- Avoid stacks of plain boxes. Shape the hull as one designed form with deliberate curves, tapers and edges.
