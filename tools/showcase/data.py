"""What the showcase says about each culture. folder: (ship, species, culture, light color, length, one line, story, craft, station)"""
EXPLORERS = "Marowen"
SETS = [
 ("common-resolve", "Common Resolve", "Humans", "The united human future", "#5b9dff", "240 m", "Exploration, able to defend",
  "Humans ended want at home and went out to learn what else is possible. Three hundred and ten people serve aboard, ninety of them family. They will hold, talk and bring everyone back, in that order.", ("common_resolve", "good_errand", "open_door"), "Verity"),
 ("open-horizon", "Open Horizon", EXPLORERS, "Concord of Harbors", "#ffb347", "120 m", "Exploration and sharing",
  "An ocean people who share every chart they make, because harbors once starved while a neighbor had grain. Now raiders and the Assent read those charts too.", ("open_horizon", "day_trip", "common_harbor"), "Islen"),
 ("still-reckoning", "Still Reckoning", "Oshene", "Quiet Order", "#efe6c8", "140 m tall", "Science and proof",
  "A thing is known only when it has been measured twice, by people who did not speak to each other in between. Once they waited for the second reading, and a colony died.", ("still_reckoning", "small_proof", "long_proof"), "Stillmere"),
 ("unspoken-answer", "Unspoken Answer", "Selvane", "Veiled Assembly", "#ff6fae", "100 m", "Intelligence",
  "They live in the ring of twilight between a side that burns and a side that freezes. They have stopped wars with one sentence, and once let a city be attacked to protect a source.", ("unspoken_answer", "sealed_note", "quiet_address"), "Halfword"),
 ("oathkeepers-anvil", "Oathkeeper's Anvil", "Brannoc", "Hearth-Oath Clans", "#ff6a35", "110 m", "Combat",
  "The strongest go through the door first, so that others don't have to. An oath can't be taken back, and some of theirs bind them to old wars that the young no longer want.", ("oathkeepers_anvil", "first_spark", "common_hearth"), "Deephold"),
 ("borrowed-fortune", "Borrowed Fortune", "Pellin", "Loose Tide", "#45e0e6", "65 m", "Smuggling and free trade",
  "Five partners, one oversized drive, and no flag to call for help. They run blockades with medicine and with people, and sometimes with things that should not be sold.", ("borrowed_fortune", "loose_change", "finders_wharf"), "Slackwater"),
 ("compound-interest", "Compound Interest", "Ombrey", "Ledger Houses", "#f2c14e", "130 m", "Trade",
  "Enemies who won't speak to each other will both sign what a House guarantees. That keeps the peace in many places, at a price that some worlds can't pay.", ("compound_interest", "petty_cash", "fair_exchange"), "Vaultmere"),
 ("long-winter", "Long Winter", "Hallin", "Rimewatch", "#ff8f84", "115 m", "Rescue and border watch",
  "On their frozen moon, one town once shut its doors on another. Since then they answer every call, enemy or not. There are too few ships, and sometimes they must choose.", ("long_winter", "short_thaw", "near_shelter"), "Hallinhold"),
 ("standing-order", "Standing Order", "Stelk", "Directorate", "#d3e05a", "150 m", "Control and occupation",
  "Written rules ended the wars that had killed a third of their people. Now the rules need other people's water, ore and labor, and their gates are all that holds the Mandate back.", ("standing_order", "second_notice", "central_registry"), "Tarrow"),
 ("lamp-unbroken", "Lamp Unbroken", "Amarit", "The Kindled", "#ffa14a", "90 m", "Refuge, and carrying people home",
  "They lost their world, came back and rebuilt it by hand, with every mend on show. Now they fly in under fire to carry out others, with forty places for hundreds of people.", ("lamp_unbroken", "carried_ember", "returning_place"), "Mendhome"),
 ("second-memory", "Second Memory", "Lorune", "Palimpsest College", "#c0a2ff", "125 m", "Knowledge and diplomacy",
  "They end other people's wars by finding what was once agreed. Everyone wants their archive to say that they were right, and some would burn it if it doesn't.", ("second_memory", "margin_note", "open_stacks"), "Vellmere"),
 ("foregone-conclusion", "Foregone Conclusion", "Kesh", "The Provident Mandate", "#c8f04a", "", "Assault, on schedule",
  "Bred from one face and raised in twelves. Their founders planned everything and then stopped appearing. The sealed orders still open on time, and a few of the soldiers have begun to ask why.", ("foregone_conclusion", "settled_matter", "ample_provision"), "Tenet"),
 ("unanimous", "Unanimous", "The Joined", "The Assent", "#f4f6ff", "", "To take in whole ships, with every courtesy",
  "About 41,000 people of every species, thinking together. They'd tell you they are happy, all in the same words. They ask before they take you in, and the answer makes no difference. Every people that wants to stay free is their enemy.", ("unanimous", "every_courtesy", "the_threshold"), "Entire"),
]
OTHERS = [
 ("made-people", "Tenders and Likewise", "Robots and androids", "#5fe39a", "Two peoples who were made rather than born, and had to prove in court that they are people. Tenders repair themselves with parts from every ship they have served on. The Likewise look nearly human by choice."),
 ("civilian-ships", "Civilian ships", "Six working ships anyone may own", "#9fb4c8", "A bulk freighter, a liner, a miner, a family trader, a rescue ship and a ferry. They keep worlds alive across borders and wars that aren't theirs, and most of them are unarmed."),
 ("trade", "Trade", "Goods, crates and money of thirteen peoples", "#e0a95a", "What people carry between the stars, what they carry it in, and what they pay with. Everyone's crates stack on everyone else's, and no two peoples build them alike."),
 ("mining", "Mining", "Thirteen raw materials and the tools for them", "#c98f6b", "Where the ships, medicine and money of every people begin. Each deposit is shown whole, half mined and used up, in the ground and in an asteroid."),
 ("shared", "Space itself", "Asteroids, nebulae, debris and explosions", "#8c7bff", "What the ships fly through, mine, hide in and leave behind."),
 ("ui", "On screen", "Screens, icons, emblems and lettering", "#84c5ff", "Everything that the player reads: every screen from the main menu to a boarding fight, the icons, an emblem and a writing for each people, and lettering that can be read from a sofa. Each gauge shows its limit, so a player sees how much is left before it matters."),
 ("effects", "Effects", "Engines, weapons, damage and weather", "#ffb36b", "What light, fire, gas and air do when something happens: a ship jumps, a shield takes a hit, a console burns, a storm rolls in. Each one plays live, drawn by the same shaders and numbers that a game uses."),
]
# The rooms of tools/effect_view/stages.js that stand around the effects on the page: without and with a person. ["hallway", "hallway"] plays them in the ship's hallway.
EFFECT_ROOMS = ["bridge", "ward"]
# group: (effect, name, text, kinds, cultures, still). kinds: (kind, name, and the start of the path of a model it needs, if tools/slots/hold may hold it back).
# cultures: every people by default, a list for some, () where it makes no difference; the first one plays first. still: kind, view, seconds, and a culture if not the first.
ALL = ("human", "marowen", "oshene", "selvane", "brannoc", "pellin", "ombrey", "hallin", "stelk", "amarit", "lorune", "kesh", "joined")
EFFECTS = [
 ("In space", [
  ("exhaust", "Engine exhaust", "Each people's engines burn in their own color and shape.", [("ship", "Ship"), ("shuttle", "Shuttle")], ALL, ("ship", "side", 3)),
  ("jump", "Faster than light", "The ship folds space around itself, and the stars behind it bend.", [("leaving", "Leaving"), ("travelling", "On the way"), ("arriving", "Arriving")], ALL, ("leaving", "side", 3.4)),
  ("thruster", "Steering thrusters", "Short puffs of gas turn a ship where there is no air to push against.", [("shuttle", "Shuttle"), ("ship", "Ship")], ALL, ("shuttle", "side", .55)),
  ("bay_field", "Force field of a bay", "It keeps the air in and lets a shuttle through.", [("passing", "Passing through")], ALL, ("passing", "side", 5.2)),
  ("tractor", "Tractor beam", "It takes hold of drifting things and brings them in.", [("rock", "Rock"), ("cargo", "Cargo")], ALL, ("rock", "side", 4)),
  ("scan", "Scan", "A front of light sweeps over the target. The outline says that it is known.", [("ship", "Ship"), ("rock", "Ore", "mining/")], ALL, ("ship", "side", 3)),
  ("sun", "A star from close by", "Boiling gas, dark spots and loops of fire along magnetic lines.", [("surface", "Surface"), ("covered", "Covered by a moon")], ALL, ("surface", "rim", 8))]),
 ("Battle damage", [
  ("shield", "Shield", "It lights up where it is hit, and shatters when it fails.", [("hit", "Hit"), ("failing", "Failing")], ALL, ("hit", "side", .5)),
  ("hull_hit", "Hit on the hull", "A torpedo tears the plates open. A beam burns a line.", [("torpedo", "Torpedo"), ("beam", "Beam")], ALL, ("torpedo", "side", .8)),
  ("breach", "Hull breach", "Air, fire and loose things rush out of the torn hull.", [("burning", "Burning"), ("venting", "Losing air")], ("human", "oshene", "brannoc", "kesh", "joined"), ("burning", "side", 3)),
  ("marks", "Marks that stay", "Scorches, dents, holes and bullet marks in any surface.", [("hull", "On a hull"), ("small", "On a wall")], (), ("hull", "slant", 1.5))]),
 ("On foot", [
  ("transporter", "Transporter", "Each people has its own way of taking a person apart.", [("person_out", "Person leaves"), ("person_in", "Person arrives"), ("crate_out", "Crate leaves", "trade/"), ("crate_in", "Crate arrives", "trade/")], ALL, ("person_out", "front", 1.5)),
  ("shot", "Weapons fire", "Bolts, beams, slugs and rings, and what they do to what they hit.", [("metal", "Metal"), ("rock", "Rock"), ("cloth", "Cloth"), ("shield", "Personal shield")], ALL, ("metal", "impact", .5)),
  ("stun", "Stunned", "The charge runs over the body, and the person falls.", [("person", "Person")], ALL, ("person", "near", .85)),
  ("fire", "Fire", "It climbs what it burns, blackens it and fills the room with smoke. In free fall it is a quiet ball.", [("console", "Console"), ("wall", "Wall"), ("spill", "Spilled fuel"), ("crate", "Crate", "trade/"), ("free_fall", "Free fall")], (), ("console", "near", 2)),
  ("smoke", "Smoke", "It gathers under the ceiling and sinks until nobody can see.", [("deck", "On a deck"), ("free_fall", "Free fall")], (), ("deck", "hall", 9)),
  ("arc", "Electric arc", "A torn cable or a broken console sparks.", [("cable", "Cable"), ("console", "Console")], (), ("console", "near", .54)),
  ("gas", "Steam and gas", "A burst pipe, a fire extinguisher, breath in the cold.", [("steam", "Steam"), ("extinguisher", "Extinguisher"), ("breath", "Breath")], (), ("steam", "hall", 3)),
  ("air", "Dust in the light", "Motes drift through the beam of a lamp.", [("motes", "Motes")], (), ("motes", "hall", 3)),
  ("glass", "Glass", "From clean to worn, cracked and broken.", [("cracked", "Cracked"), ("broken", "Broken"), ("worn", "Worn"), ("clean", "Clean")], (), ("cracked", "front", 3)),
  ("hologram", "Hologram", "A table builds a ship or a person out of thin slices of light.", [("ship", "Ship"), ("person", "Person")], ALL, ("ship", "front", 6))]),
 ("On worlds", [
  ("landing", "Landing", "The engines blow up whatever lies on the ground.", [("dust", "Dust"), ("dust_vacuum", "Dust without air"), ("snow", "Snow"), ("spray", "Water")], ALL, ("dust", "side", 5)),
  ("weather", "Weather", "What the sky does on the worlds of the home systems.", [("rain", "Rain"), ("snow", "Snow"), ("sandstorm", "Sandstorm"), ("wall", "Wall of sand"), ("ash", "Ash"), ("fog", "Fog"), ("lightning", "Lightning")], ALL, ("sandstorm", "wide", 4)),
  ("drill", "Hand drill", "The bit grinds into the stone and throws out dust.", [("ground", "On a world", "mining/"), ("vacuum", "In a vacuum", "mining/")], (), ("ground", "side", 3)),
  ("mining_beam", "Mining beam", "A ship's beam cuts a rock apart.", [("asteroid", "Asteroid", "mining/")], ALL, ("asteroid", "side", 4)),
  ("rock_break", "Breaking rock", "A charge splits the rock and lets the ore out.", [("ground", "On a world", "mining/"), ("asteroid", "Asteroid", "mining/")], (), ("ground", "side", 2))]),
]


def effects_shown(root):
    """EFFECTS without the kinds whose models are still held back, and whether the human transporter room may show."""
    import os
    f = os.path.join(root, "tools", "slots", "hold")
    held = tuple(open(f, encoding="utf-8").read().split()) if os.path.exists(f) else ()
    free = lambda k: len(k) < 3 or not any(h.startswith(k[2]) or k[2].startswith(h) for h in held)
    groups = [(g, [(i, n, t, [k[:2] for k in ks if free(k)], c, s) for i, n, t, ks, c, s in l]) for g, l in EFFECTS]
    return [(g, [x for x in l if x[3]]) for g, l in groups], not any("common-resolve/common_resolve_transporter.glb".startswith(h) for h in held)


CIVIL = {"slow_and_certain": "Slow and Certain, bulk freighter", "the_scenic_route": "The Scenic Route, passenger liner", "stubborn_ounce": "Stubborn Ounce, mining and salvage",
         "kitchen_table": "Kitchen Table, family trader", "nearest_hand": "Nearest Hand, rescue and hospital", "every_half_hour": "Every Half Hour, shuttle-ferry"}
# first matching word in a picture's name decides its chapter
CHAPTERS = [
 ("Away team and people", ("people", "away_team", "likewise_crew", "likewise_close", "tenders_crew", "lineup")),
 ("Home world and system", ("orbit_", "home_day", "home_night", "system")),
 ("Capital city", ("capital",)),
 ("View from the bridge", ("view_combat", "view_mining", "view_diplomacy", "view_science", "view_exploration")),
 ("Damage and wreck", ("damaged", "wreck", "breach")),
 ("Derelict", ("derelict",)),
 ("Beacon and satellites", ("beacon", "satellite")),
 ("Bridge", ("bridge",)),
 ("Engine room", ("engine",)),
 ("Medical bay", ("medical",)),
 ("Briefing room", ("briefing",)),
 ("Security", ("security",)),
 ("Officer quarters", ("officer_quarters",)),
 ("Crew quarters", ("crew_quarters",)),
 ("Transporter room", ("transporter",)),
 ("Hallways", ("hallways",)),
 ("Science lab", ("science_lab",)),
 ("Commons", ("commons",)),
 ("Cargo bay", ("cargo_bay",)),
 ("Airlock", ("airlock", "boarding")),
 ("Civilians", ("civilian", "small_tender")),
 ("Spacesuit", ("eva", "suit", "on_the_hull")),
 ("Equipment", ("equipment", "held")),
 ("Movement", ("movement", "walk", "run", "sit", "console", "talk", "aim")),
 ("Station", ("station", "bay", "hall", "docked")),
 ("Small craft and hangar", ("craft", "hangar", "launch", "ferry_cabin")),
 ("Combat", ("combat", "formation")),
 ("Crew", ("crew", "tender", "alcove")),
 ("Ship", ("",)),
]
ORDER = ["Ship", "Combat", "Bridge", "View from the bridge", "Engine room", "Medical bay", "Briefing room", "Security", "Officer quarters", "Crew quarters", "Transporter room", "Hallways", "Commons", "Science lab", "Cargo bay", "Airlock", "Small craft and hangar", "Station", "Crew", "Away team and people", "Civilians", "Movement", "Equipment", "Spacesuit",
         "Home world and system", "Capital city", "Damage and wreck", "Derelict", "Beacon and satellites"]
NOTES = [
 ("Start with these", [
  "<b>AI agents:</b> read <code>building-a-game.md</code> in the project folder first. It says what to load, in which order, and how to check the import.",
  "Everything is glTF (.glb), in meters, with standard metal-and-roughness materials. Nothing depends on one engine, and nothing has been loaded in a game engine yet: these pictures come from Blender.",
  "Assets of one kind share their animation names: wire up one ship and you have wired up all of them. <code>animations.json</code> lists every clip, its length and whether it loops. Anything marked <code>extra</code> belongs to that model alone.",
  "This folder holds pictures. The models are separate, several gigabytes in all, in the project folder <code>space-game-assets</code>, one folder per culture.",
  "Docking, flying, aiming and hits belong to the game. The models supply named points: <code>Port_</code> for docking, always pointing straight out of a collar, <code>Gear_Contact</code> where landing gear meets the ground, <code>Collision_</code> and <code>Trigger_</code> shapes, weapon mounts and thrusters."]),
 ("Ships and rooms", [
  "Hide the <code>AirlockPlug_</code> parts and the bridge stand-ins on the hull when you load the matching interior.",
  "Each docking berth has moving arms. Check them against the docked ship's collision shape, because ships differ.",
  "Damaged ships and wrecks are heavier than whole ones: most are above 90,000 triangles, and the largest are above 200,000. They need simpler copies for distance.",
  "Soot is stored as vertex color, multiplied over the paint. Turn shadows off for the <code>Soot_</code> parts.",
  "The Common Resolve engine room has about 1,200 separate pieces to draw. Most are repeats of a few shapes, so draw the repeats as instances. A few parts are mirrored copies with a scale of -1.",
  "Rooms use many small lamps. Bake them, or keep only the nearest few live. Warning states swap materials; animation clips can't change a lamp.",
  "Still Reckoning's bridge looks out to starboard. Its bow view is a screen that needs a live picture from <code>Camera_Bow</code>.",
  "On Lamp Unbroken, a few rooms reach 2 to 9 cm past the hull. Load them only from inside.",
  "Of the civilian ships, only the ferry has a cockpit you can walk into."]),
 ("Worlds", [
  "Turn on GPU texture compression (such as BC7) when you import the globes. The largest has four 8192 by 4096 pictures: about 800 MB in graphics memory without it, 200 MB with it. Load full detail only for the world being orbited.",
  "A globe alone goes soft in low orbit. <code>Shared/World shader recipe.md</code> explains the small shader that adds 13 ground, cloud and city layers up close. Every low-orbit picture here uses it.",
  "These worlds are made to be seen from orbit. There is no ground to land on.",
  "Capital cities come in several levels of detail stacked in one place. Show one at a time. City lights have their own channel, for the night side.",
  "The comet and the cleft metal asteroid have collision shapes slightly off their surface."]),
 ("People", [
  "<code>Shared/People kits.md</code> explains how to fill a ship from a kit. In a test of 150 random people, most species gave 130 to 148 different heads.",
  "Every face has 27 shapes for speech and expression, enough to follow recorded voices. <code>Mouth_Talk</code> is a stand-in until there is audio.",
  "Clips loop or play once. There are no blends between them, so let the engine cross-fade.",
  "People who have the clip <code>Melee_Guard</code> hold their own people's two-handed weapons with both hands. For other weapons, and for everyone without that clip, bring the left hand to <code>Grip_Off</code> with hand IK.",
  "Long coats, aprons and skirts are stiff in the lap. Give seated people short clothes, and take off their packs.",
  "Kit heads are not fitted to the spacesuit helmets. Use the head that comes with each suit."]),
 ("Effects", [
  "The page Effects plays what lies in the folder <code>effects</code>: GLSL functions without an engine of their own, and JSON with sizes, colors and times. <code>effects/README.md</code> says what starts each one and what it costs.",
  "Nebulae are volumes to fly through, with a shader to draw them: <code>shared/sky/README.md</code> explains it, and the 48,505 stars and the galaxy's band too. Draw them without bloom.",
  "Explosions are animated meshes with up to 342 parts. They are good references, but a particle system will be cheaper when many go off at once."]),
 ("On screen", [
  "The folder <code>ui</code> holds the screens. Open <code>ui/preview/index.html</code> to walk through them with a controller or a keyboard, and change the text size, colors and language under Settings. Run <code>python ui/build/screens.py</code> once before that.",
  "<code>ui/screens/&lt;id&gt;.json</code> says for each part of a screen where it stands, which value from the catalog it shows, and where the focus goes next. <code>ui/style.md</code> has the rules.",
  "Nothing here has run in a game engine or been tried with a real controller yet. The German and Finnish words are drafts."]),
]
