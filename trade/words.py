"""What is written on each thing. art.py sets it in the culture's own script (ui/fonts/scripts), one sign for each letter, so whoever works out a script can read it.

of(name) gives (title, lines, text): what it is; short lines about whose it is and how to handle it; and sentences for whole pages. Letters only: numbers are printed so that a player can read them.
"""
SIGNS = {"cold": "keep frozen", "fragile": "handle with care", "live": "living cargo", "blast": "danger explosive", "rays": "danger radiation", "poison": "danger poison", "liquid": "liquid keep upright",
         "gas": "gas under pressure", "up": "this side up", "dry": "keep dry", "stack": "stack three high", "ore": "ore"}
PAGE = "Received in good order. Counted twice and signed for. If this is found without its owner, send it home."
# who ships in this culture's crates, in the culture's own voice
CRATES = {
    "human": ("resolve stores", ["supply division", "return when empty", "check the seal"]),
    "marowen": ("harbor freight", ["home by the next tide", "tie down in a swell", "ask the harbor first"]),
    "oshene": ("measured and true", ["office of measures", "counted once", "do not recount"]),
    "selvane": ("private goods", ["ask no questions", "the seal was whole", "you did not see this"]),
    "brannoc": ("clan hold", ["sworn cargo", "open it and answer for it", "carried not dragged"]),
    "pellin": ("good enough", ["second owner", "third owner", "kick here if stuck"]),
    "ombrey": ("house property", ["under the house seal", "deliver to the steward", "no other hand"]),
    "hallin": ("relief stores", ["first to the wounded", "open from either side", "leave what you can"]),
    "stelk": ("permit cargo", ["inspected and approved", "opening needs a permit", "fines apply"]),
    "amarit": ("road goods", ["mended and sound", "carry the young first", "share the load"]),
    "lorune": ("kept with care", ["written down twice", "lift slowly", "return the crate"]),
    "kesh": ("allotment stores", ["issued by the block", "count before signing", "nothing is spare"]),
    "joined": ("ours", ["with us", "nothing is owed", "come closer"]),
}
THINGS = {
    "air_scrubber": ("air scrubber", ["resolve yards", "change the filter each month", "this way out"], ""),
    "antique": ("founders branch", ["first house", "never sold"], ""),
    "bottled_fuel": ("fuel", ["no open flame", "vent before opening"], ""),
    "cipher_key": ("use once", ["burn after use", "the other half knows"], ""),
    "contract_seal": ("house surety", ["bound until paid", "witnessed by two"], "The house stands surety for the bearer. The sum is held until the work is done. If the work fails, the house pays and the bearer owes the house. "
                      "No claim is heard after the second season. Signed before two witnesses, neither of them kin to the house. This paper may not be sold."),
    "engine_part": ("engine part", ["ran when pulled", "no promises", "bearing is new"], ""),
    "fever_medicine": ("fever medicine", ["one dose each morning", "keep cool", "house physician"], ""),
    "field_coil": ("field coil", ["clan forge", "wound by hand", "do not drop"], ""),
    "forged_papers": ("travel papers", ["valid on all worlds", "ship engineer", "no criminal record"], "The bearer has leave to travel, to work and to stay. The bearer was born where it says and is who it says. Any officer may ask for this paper. No officer may keep it."),
    "grain": ("island grain", ["north shore mill", "harvest of the long summer"], ""),
    "hull_plate": ("resolute", ["port side", "frame nine aft"], ""),
    "manuscript": ("the long crossing", ["copied by a second hand", "the first copy is lost"], "We left before the ice came down the valley and took only what could be read aloud. My mother carried the names. I carried the songs. "
                   "On the ninth day the river was gone, and we walked where it had been. Nobody spoke of turning back. I write this so that whoever copies it will know we were many, and that we were not afraid all the time."),
    "medical_kit": ("field surgery kit", ["open from either side", "stop the bleeding first", "call for help"], ""),
    "music": ("songs for the dark watch", ["side one", "recorded in one night"], ""),
    "oath_iron": ("i will stand", ["given and kept", "my name is on it"], ""),
    "permit_stamp": ("blank permit", ["not valid until stamped", "office of permits"], "The holder may do what is written below and nothing else. This permit ends when it says. Losing it is an offense. Showing it late is an offense. Questions are answered at the second window."),
    "precision_lens": ("true to one part", ["office of measures", "touch only the rim"], ""),
    "ram_plate": ("strike here", ["first through the wall", "clan forge"], ""),
    "ration": ("allotment bar", ["one day for one worker", "do not trade"], ""),
    "reference_clock": ("reference clock", ["set once", "do not adjust", "office of measures"], ""),
    "ship_lamp": ("way home", ["night watch", "never switch off"], ""),
    "ship_log": ("ship log", ["do not open before rescue", "recorder running"], ""),
    "side_arms": ("arms store", ["ninth garrison", "issue by signature"], ""),
    "spirits": ("hearth", ["for guests first", "nine winters in the cask"], ""),
    "star_chart": ("current charts", ["old harbor", "three stones", "calm water", "lost anchor", "long reach", "widow point", "salt gate", "low lamp", "far landing", "the narrows", "gull rock", "second home"], ""),
    "stun_cells": ("stun cell", ["authorized use only", "return when spent", "report each use"], ""),
    "tea": ("reed tea", ["one leaf a cup", "wait until it is quiet", "second picking", "never boil the water"], "Cut in the second week, before the reeds flower. Dried in the loft, never in the sun. Pour when the water stops talking. The first cup is for the guest."),
    "tinned_food": ("supper", ["warm it or not", "feeds two"], "Beans, roots and something like meat. Pull the ring. Warm it in the tin if you have a fire. Good for ten years, and probably for twenty."),
    "torpedo_body": ("unarmed", ["house arsenal", "no warhead fitted", "for sale to friends only"], ""),
    "toy": ("fish", ["made for you"], ""),
    "hallin_player": ("rimewatch", ["the lamp is lit", "night watch"], ""),
    "hallin_letters": ("to the watch", ["to the keeper of the watch", "rimewatch"], ""),
    "translator": ("translator", ["speak slowly", "it learns your voice"], ""),
    "water_filter": ("water plant", ["drink from this side", "clean water for forty", "resolve yards"], ""),
    "brannoc_money": ("sworn weight", ["by my name"], ""),
    "human_money": ("ship account", ["paid to the bearer", "common resolve"], ""),
    "kesh_money": ("allotted share", ["one day of work", "not to be passed on"], ""),
    "lorune_money": ("a copied page", ["the song of the two rivers", "copied by hand in winter"], ""),
    "marowen_money": ("harbor tally", ["good in every port"], ""),
    "ombrey_money": ("house bond", ["the house will pay the bearer", "on the first day of the season", "signed for the house", "until called for"], "The house will pay the bearer on demand."),
    "pellin_money": ("tide share", ["one share", "half a share", "a good haul", "spend it soon"], ""),
    "stelk_money": ("permit unit", ["issued to the holder", "void if altered"], ""),
    "exchange_money": ("mark", ["good everywhere"], ""),
    "crate_cold": ("cold crate", ["do not switch off", "check the needle"], ""),
    "crate_dangerous": ("dangerous goods", ["trained hands only", "keep away from crew"], ""),
    "crate_fragile": ("fragile goods", ["set down gently", "never stack"], ""),
    "crate_live": ("living cargo", ["water each watch", "do not block the vents"], ""),
    "tank_gas": ("pressure tank", ["open slowly", "keep from heat"], ""),
    "tank_liquid": ("liquid tank", ["close both valves", "rinse before refilling"], ""),
    "counter": ("open for trade", ["fair weight"], ""),
    "price_board": ("prices today", ["ask at the counter"], ""),
    "deuterium": ("deuterium", ["boils when warm", "vent outside"], ""),
    "gold": ("fine gold", [], ""), "platinum": ("platinum", [], ""),
    "quartz": ("clear quartz", ["first grade"], ""),
    "rare_earths": ("rare earths", ["cerium", "neodymium", "yttrium", "lanthanum", "erbium", "terbium"], ""),
    "titanium": ("titanium sponge", ["keep dry and sealed"], ""),
    "hand_drill": ("rock drill", ["hold with both hands", "eyes covered"], ""),
}


def of(name):
    name = name[5:] if name.startswith("load_") else name
    if name in THINGS:
        title, lines, text = THINGS[name]
    elif name.split("_")[0] in CRATES:
        (title, lines), text = CRATES[name.split("_")[0]], ""
    else:
        return name.replace("_", " "), ["fair weight"], PAGE
    return title, lines or [title], text or PAGE
