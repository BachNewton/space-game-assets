"""What the showcase says about each culture. folder: (ship, species, culture, light color, length, one line, story, craft, station, extra film titles)"""
EXPLORERS = "Marowen"
SETS = [
 ("common-resolve", "Common Resolve", "Humans", "The united human future", "#5b9dff", "240 m", "Exploration, able to defend",
  "Three hundred and ten people, ninety of them family. Expeditions last years, and nobody is asked to choose between the work and their children.", ("common_resolve", "good_errand", "open_door"), "Verity"),
 ("open-horizon", "Open Horizon", EXPLORERS, "Concord of Harbors", "#ffb347", "120 m", "Exploration and sharing",
  "Three swept hulls joined by a glowing deck. An ocean people of island chains, who treat every new shore as a harbor for someone else too.", ("open_horizon", "day_trip", "common_harbor"), "Islen"),
 ("still-reckoning", "Still Reckoning", "Oshene", "Quiet Order", "#efe6c8", "140 m tall", "Science and proof",
  "A thing is known only when it has been measured patiently, twice, by people who did not speak to each other in between.", ("still_reckoning", "small_proof", "long_proof"), "Stillmere"),
 ("unspoken-answer", "Unspoken Answer", "Selvane", "Veiled Assembly", "#ff6fae", "100 m", "Intelligence",
  "Sealed, sharp and lopsided until it opens. They live in the ring of permanent twilight on a world with one hot side and one frozen one.", ("unspoken_answer", "sealed_note", "quiet_address"), "Halfword"),
 ("oathkeepers-anvil", "Oathkeeper's Anvil", "Brannoc", "Hearth-Oath Clans", "#ff6a35", "110 m", "Combat",
  "A low, heavy ship from a heavy world. A promise is painted on the skin, and the field harness is there to carry people out.", ("oathkeepers_anvil", "first_spark", "common_hearth"), "Deephold"),
 ("borrowed-fortune", "Borrowed Fortune", "Pellin", "Loose Tide", "#45e0e6", "65 m", "Smuggling and free trade",
  "One oversized drive, a lopsided keel and nobody in uniform. Home is a green moon with its sisters filling the sky.", ("borrowed_fortune", "loose_change", "finders_wharf"), "Slackwater"),
 ("compound-interest", "Compound Interest", "Ombrey", "Ledger Houses", "#f2c14e", "130 m", "Trade",
  "A grand trading hall that happens to fly. The cities along its home canals are the brightest thing in the night sky.", ("compound_interest", "petty_cash", "fair_exchange"), "Vaultmere"),
 ("long-winter", "Long Winter", "Hallin", "Rimewatch", "#ff8f84", "115 m", "Rescue and border watch",
  "Frost-white prisms and coral lamps. They live above the warm cracks of a frozen moon, and they come when they are called.", ("long_winter", "short_thaw", "near_shelter"), "Hallinhold"),
 ("standing-order", "Standing Order", "Stelk", "Directorate", "#d3e05a", "150 m", "Control and occupation",
  "A huge, regular gate on a long slab. Same jacket, same boots, a different number.", ("standing_order", "second_notice", "central_registry"), "Tarrow"),
 ("lamp-unbroken", "Lamp Unbroken", "Amarit", "The Kindled", "#ffa14a", "90 m", "Refuge, and carrying people home",
  "Protective bands around a lit core. Everything is mended where you can see it, and gold cuffs count long voyages, not command.", ("lamp_unbroken", "carried_ember", "returning_place"), "Mendhome"),
 ("second-memory", "Second Memory", "Lorune", "Palimpsest College", "#c0a2ff", "125 m", "Knowledge and diplomacy",
  "Two ribbon hulls spiral around one spine. Coats are handed down, and the patches come from earlier owners.", ("second_memory", "margin_note", "open_stacks"), "Vellmere"),
 ("foregone-conclusion", "Foregone Conclusion", "Kesh", "The Provident Mandate", "#c8f04a", "", "Assault, on schedule",
  "Bred from one face and raised in twelves. Their founders planned everything and then stopped appearing. The sealed orders still open on time.", ("foregone_conclusion", "settled_matter", "ample_provision"), "Tenet"),
 ("unanimous", "Unanimous", "The Joined", "The Assent", "#f4f6ff", "", "To take in whole ships, with every courtesy",
  "About 41,000 people of every species, thinking together. They aren't in pain. They'd tell you they are happy, all in the same words.", ("unanimous", "every_courtesy", "the_threshold"), "Entire"),
]
OTHERS = [
 ("made-people", "Tenders and Likewise", "Robots and androids", "#5fe39a", "Two peoples who were made rather than born. Tenders repair themselves with parts from every ship they have served on, so no two match. The Likewise look nearly human by choice."),
 ("civilian-ships", "Civilian ships", "Six working ships anyone may own", "#9fb4c8", "A bulk freighter, a liner, a miner, a family trader, a rescue ship and a ferry. Only the paint changes from culture to culture."),
 ("shared", "Space itself", "Asteroids, nebulae, debris and explosions", "#8c7bff", "What the ships fly through, mine, hide in and leave behind."),
]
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
ORDER = ["Ship", "Combat", "Bridge", "View from the bridge", "Engine room", "Medical bay", "Airlock", "Small craft and hangar", "Station", "Crew", "Away team and people", "Civilians", "Movement", "Equipment", "Spacesuit",
         "Home world and system", "Capital city", "Damage and wreck", "Derelict", "Beacon and satellites"]
NOTES = [
 ("Start with these", [
  "Everything is glTF (.glb), in meters, with standard metal-and-roughness materials. Nothing depends on one engine, and nothing has been loaded in a game engine yet: these pictures come from Blender.",
  "Assets of one kind share their animation names: wire up one ship and you have wired up all of them. <code>animations.json</code> lists every clip, its length and whether it loops. Anything marked <code>extra</code> belongs to that model alone.",
  "This folder holds pictures and films. The models are separate, several gigabytes in all, in the project folder <code>space-game-assets</code>, one folder per culture.",
  "Docking, flying, aiming and hits belong to the game. The models supply named points: <code>Port_</code> for docking, always pointing straight out of a collar, <code>Gear_Contact</code> where landing gear meets the ground, <code>Collision_</code> and <code>Trigger_</code> shapes, weapon mounts and thrusters."]),
 ("Ships and rooms", [
  "Hide the <code>AirlockPlug_</code> parts and the bridge stand-ins on the hull when you load the matching interior.",
  "Each docking berth has moving arms. Check them against the docked ship's collision shape, because ships differ.",
  "Damaged ships and wrecks are heavier than whole ones: most are above 90,000 triangles, and the largest are above 200,000. They need simpler copies for distance.",
  "Soot is stored as vertex color, multiplied over the paint. Turn shadows off for the <code>Soot_</code> parts.",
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
  "Use hand IK for two-handed items: in the Aim clip the left hand stops 12 to 29 cm short on several species.",
  "Long coats, aprons and skirts are stiff in the lap. Give seated people short clothes, and take off their packs.",
  "Kit heads are not fitted to the spacesuit helmets. Use the head that comes with each suit."]),
 ("Effects", [
  "Nebulae are layered cards that turn to face the camera.",
  "Explosions are animated meshes with up to 342 parts. They are good references, but a particle system will be cheaper when many go off at once."]),
]
