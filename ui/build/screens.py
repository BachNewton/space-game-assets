"""python ui/build/screens.py : writes every screen as ui/screens/<id>.svg and <id>.json, and what the sample page needs.

Names, numbers and descriptions come from catalog/catalog.json. Words that belong to a story, such as orders, questions and the players' names, are samples.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from layout import *

OUT = os.path.join(HERE, "..", "screens")
E = icons.CATALOG
use = json.load(open(os.path.join(HERE, "..", "icons", "icons.json"), encoding="utf-8"))["use"]
US, THEM, DEST = E["human_ship"], E["stelk_ship"], E["hallin_station"]
uv, tv, dv = US["values"], THEM["values"], DEST["values"]
SCREENS = {}
TABS = [("Map", "star_map"), ("Quests", "quest_log"), ("Cargo", "cargo"), ("Ship", "ship_status"), ("Crew", "crew")]
PIC = dict(ship="common-resolve/renders/4_rear.png")


def screen(id, name, view, picture=None, **about):
    def wrap_(f):
        s = Screen(id, name, view, picture, **about)
        f(s)
        SCREENS[id] = s
        return f
    return wrap_


def row(s, name, x, y, w, h, icon, title, value="", sub="", go=None, focus=False, press="", size=STRONG, color=TEXT, anchor="center", also=None, op=0, stance=None):
    """A line in a list: a sign, a name, a value at the end."""
    with s.el(name, anchor, x, y, w, h, item=dict(go=go, focus=focus, press=press, also=also)):
        s.plate(x, y, w, h, op)
        ty = y + h / 2 + size * .35 - (17 if sub else 0)
        tx = x + 24
        if stance:
            s.stance(stance, x + 22, y + h / 2 - 17, 34)
            tx += 54
        elif icon:
            s.icon(icon, x + 22, y + h / 2 - 20, 40)
            tx += 60
        s.t(tx, ty, title, size, bold=True)
        if sub:
            s.t(tx, ty + 36, sub, SMALL, SOFT, cls="ts")
        if value:
            s.t(x + w - 24, y + h / 2 + 10, value, BODY, color, at="end")


def own_ship(s, shield, hull, x=MX, y=H - MY - 196, w=470, trouble=None):
    """Our ship in one corner, the same on every flight screen."""
    with s.el("own_ship", "bottom left", x, y, w, 196, "panels", dict(shield=("ship.shield.now", shield), shield_full=("human_ship.values.shield.strength", uv["shield"]["strength"]), hull=("ship.hull.now", hull),
              hull_full=("human_ship.values.hull.strength", uv["hull"]["strength"]), disabled_below=("human_ship.values.hull.disabled_below", uv["hull"]["disabled_below"])), "Our shield and hull. The mark on the hull is where the ship is disabled."):
        s.plate(x, y, w, 196, .86)
        for i, (k, v, most, mark) in enumerate((("shield", shield, uv["shield"]["strength"], None), ("hull", hull, uv["hull"]["strength"], uv["hull"]["disabled_below"]))):
            yy = y + 20 + i * 86
            c = CAUTION if v / most < .5 else TEXT
            s.icon("systems/" + k, x + 20, yy, 40, c, cls="")
            s.t(x + 76, yy + 30, k.capitalize(), BODY, SOFT)
            s.t(x + w - 22, yy + 32, num(v), STRONG, c, True, "end")
            s.gauge(x + 76, yy + 48, w - 98, v, most, mark, c)


# ==================================================================== menus outside the game
@screen("main_menu", "Main menu", "menu", "common-resolve/home-system/renders/orbit/orbit_verity.png", about="Opens on the place where the player stopped. Continue has focus, so one press goes back into the game.")
def _(s):
    with s.el("shade", "left", 0, 0, 1000, H, "ground"):
        s.put(f'<defs><linearGradient id="mm"><stop offset="0" stop-color="{INK}" stop-opacity=".94"/><stop offset=".62" stop-color="{INK}" stop-opacity=".72"/><stop offset="1" stop-color="{INK}" stop-opacity="0"/></linearGradient></defs><rect class="left" width="1180" height="{H}" fill="url(#mm)"/>')
    with s.el("game_name", "top left", MX, 84, 700, 130, about="The game has no name or logo yet"):
        s.t(MX - 4, 176, "Space Game", HERO, bold=True)
        s.t(MX, 226, "Working title", BODY, SOFT)
    y = 322
    for i, (k, n, go) in enumerate((("continue", "Continue", "first_person"), ("new_game", "New game", "crew"), ("load", "Load", "save_load"), ("co_op", "Play together", "crew"), ("settings", "Settings", "settings"), ("quit", "Quit", None))):
        row(s, k, MX, y, 620, 84, "menu/" + k, n, go=go, focus=i == 0, press=n, size=HEAD, anchor="top left")
        y += 92
    with s.el("last_save", "bottom right", 1244, 742, 580, 190, "panels", dict(place=("save.place", "Orbit of Verity"), system=("human_system.name", E["human_system"]["name"]), ship=("save.ship", US["name"]), played=("save.played", "31 h 20 min"))):
        s.plate(1244, 742, 580, 190)
        s.t(1272, 794, "Orbit of " + E["human_planet_3"]["name"], STRONG, bold=True)
        s.t(1272, 838, f"{E['human_system']['name']} system", BODY, SOFT)
        s.t(1272, 896, US["name"], BODY)
        s.t(1796, 896, "31 h 20 min", BODY, at="end")
    s.prompts([("a", "Select"), ("dpad_updown", "Move")], [("y", "Controls", "controls")])


SETTINGS = (("Reading", "accessibility"), ("Controls", "controls"), ("Sound", "sound"), ("Picture", "display"), ("Language", "language"), ("Play together", "co_op"))


@screen("settings", "Settings", "menu", "common-resolve/renders/12_bridge_wide.png", about="Every change shows at once. The sample on the right uses the settings as they are now.",
        tabs=["settings", "controls"])
def _(s):
    s.ground(.92)
    s.head("Settings")
    with s.el("groups", "center", MX, 186, 380, 590, about="LB and RB go to the next group"):
        for i, (n, k) in enumerate(SETTINGS):
            y = 186 + i * 84
            s.put(f'<g class="tab"{" data-go=" + chr(34) + "controls" + chr(34) if k == "controls" else ""}>')
            s.rect(MX, y, 380, 76, INK, 0)
            s.icon("menu/" + k, MX + 24, y + 18, 40, TEXT if i == 0 else SOFT)
            s.t(MX + 84, y + 49, n, BODY, TEXT if i == 0 else SOFT, i == 0)
            s.put("</g>")
        s.rect(MX, 186, 8, 76, TEXT)
        x = s.key("lb", MX + 24, 712, 40)
        s.key("rb", x + 10, 712, 40, "Next group")
    x, w, y = 524, 760, 186
    rows = (("text_size", "Text size", "115%", (80, 200, 5, 115, "%"), ""), ("colors", "Colors for friend and enemy", "Blue and orange", ("Blue and orange", "Green and pink", "White and yellow"), "Shapes stay the same: circle, square, diamond"), ("contrast", "Ground behind text", "90%", (60, 100, 5, 90, "%"), ""),
            ("subtitles", "Subtitles", "Speech and sounds", ("Speech and sounds", "Speech", "Off"), ""), ("hold", "Hold or press", "Press once", ("Press once", "Hold"), "For scanning, aiming, running and beams"), ("shake", "Camera shake", "30%", (0, 100, 10, 30, "%"), ""), ("vibration", "Controller vibration", "60%", (0, 100, 10, 60, "%"), ""))
    for i, (k, n, v, rng, sub) in enumerate(rows):
        h = 104 if sub else 88
        with s.el(k, "center", x, y, w, h, data=dict(value=("settings." + k, v)), item=dict(focus=i == 0, press="Change", range=dict(low=rng[0], high=rng[1], step=rng[2], value=rng[3], unit=rng[4]) if len(rng) == 5 else None, options=rng if len(rng) < 5 else None)):
            s.plate(x, y, w, h, 0)
            s.t(x + 24, y + (44 if sub else 54), n, BODY, bold=True)
            if sub:
                s.t(x + 24, y + 82, sub, SMALL, SOFT, cls="ts")
            if len(rng) == 5:
                s.gauge(x + 400, y + 38, 220, rng[3] - rng[0], rng[1] - rng[0], cls="bar")
                s.t(x + w - 24, y + 54, v, BODY, bold=True, at="end", cls="value")
            else:
                s.t(x + w - 24, y + (44 if sub else 54), v, BODY, bold=True, at="end", cls="value")
        y += h + 6
        s.line(x, y - 3, x + w, y - 3, LINE, 1)
    x = 1344
    with s.el("sample", "right", x, 186, 480, 560, about="Shows what the settings do"):
        s.plate(x, 186, 480, 560, .95)
        s.t(x + 28, 238, "How it will look", SMALL, SOFT)
        s.para(x + 28, 298, 430, THEM["scan"]["glance"], 34)
        yy = 520
        for k, n in (("friendly", E["hallin_ship"]["name"]), ("wary", E["ombrey_ship"]["name"]), ("hostile", THEM["name"])):
            s.stance(k, x + 28, yy - 28, 36)
            s.t(x + 82, yy, n, 34, bold=True)
            yy += 62
        s.tag(x + 28, 716, "Shield is below half", "caution", 30)
    s.prompts([("dpad_leftright", "Change"), ("a", "Select"), ("b", "Back", "main_menu")], [("y", "Set back to normal")])


@screen("save_load", "Save and load", "menu", "shared/renders/nebula_reflection.png", about="The game saves by itself at every dock, jump and choice. Ten of those are kept beside the player's own saves.")
def _(s):
    s.ground(.92)
    s.head("Load", "Saved on this machine and online")
    saves = (("Under tow from Standing Order", "hallin_system", "Autosave, 4 min ago", "31 h 20 min", "standing-order/renders/21_combat.png", "combat"), ("Aboard Lamplighter", "hallin_system", "Autosave, 1 h ago", "30 h 12 min", "common-resolve/renders/33_derelict_inside.png", "away_team"),
             ("Docked at Fair Exchange", "ombrey_system", "Saved by you, yesterday", "28 h 47 min", "compound-interest/renders/17_station_docked.png", "trade"), ("Orbit of Verity", "human_system", "Saved by you, 3 days ago", "22 h 05 min", "common-resolve/home-system/renders/orbit/orbit_verity.png", "orbit"))
    for i, (n, sysid, when, played, pic, go) in enumerate(saves):
        y = 176 + i * 192
        with s.el(f"save_{i + 1}", "center", MX, y, 1120, 180, data=dict(place=("save.place", n), system=(sysid + ".name", E[sysid]["name"]), when=("save.when", when), played=("save.played", played), picture=("save.picture", pic)), item=dict(go=go, focus=i == 0, press="Load", also=dict(x="Delete", y="Rename"))):
            s.plate(MX, y, 1120, 180, 0)
            s.put(f'<image href="{{root}}{pic}" x="{MX + 14}" y="{y + 14}" width="270" height="152" preserveAspectRatio="xMidYMid slice"/>')
            s.t(MX + 316, y + 62, n, STRONG, bold=True)
            s.t(MX + 316, y + 106, E[sysid]["name"] + " system", BODY, SOFT, cls="ts")
            s.t(MX + 316, y + 150, when, SMALL, SOFT, cls="ts")
            s.t(MX + 1092, y + 62, played, BODY, at="end")
        s.line(MX, y + 186, MX + 1120, y + 186, LINE, 1)
    x = 1288
    with s.el("details", "right", x, 176, 536, 560, data=dict(quest=("save.quest", "The second call"), crew=("save.crew", 310))):
        s.plate(x, 176, 536, 560, .95)
        s.t(x + 28, 232, "In this save", SMALL, SOFT)
        yy = s.para(x + 28, 286, 480, "The Directorate ship has our stern in its tractor beam.", 34, lead=1.3)
        for k, n, v in (("menu/log", "Quest", "The second call"), ("menu/crew", "Aboard", "310 of 310"), ("systems/hull", "Hull", f"{num(4210)} of {num(uv['hull']['strength'])}"), ("menu/co_op", "Played with", "3 others")):
            yy += 66
            s.icon(k, x + 28, yy - 32, 40, SOFT)
            s.t(x + 84, yy, n, BODY, SOFT)
            s.t(x + 508, yy, v, BODY, bold=True, at="end")
    s.prompts([("a", "Load"), ("x", "Delete"), ("y", "Rename"), ("b", "Back", "main_menu")], [("rb", "Save instead")])


@screen("controls", "Controls", "menu", "common-resolve/renders/12_bridge_wide.png", about="Shows one set of buttons at a time. Everything can be changed, on a controller as on a keyboard.")
def _(s):
    s.ground(.94)
    s.head("Controls")
    sets = ("On foot", "Flight", "Battle", "Menus")
    x = MX + 480
    with s.el("sets", "top", x - 60, 160, 1100, 64, about="LB and RB change the set"):
        s.key("lb", x - 70, 172, 40)
        for i, n in enumerate(sets):
            w = width(n, 32, i == 2)
            s.t(x + 20, 204, n, 32, TEXT if i == 2 else SOFT, i == 2)
            if i == 2:
                s.rect(x + 20, 218, w, 6, TEXT)
            x += w + 70
        s.key("rb", x, 172, 40)
    cx, cy = W / 2, 590
    with s.el("controller", "center", 620, 330, 680, 480, about="A controller of no make in particular"):
        s.path(f"M{cx - 190} 372C{cx - 300} 372 {cx - 330} 470 {cx - 350} 620C{cx - 362} 730 {cx - 330} 800 {cx - 276} 800C{cx - 220} 800 {cx - 190} 690 {cx - 130} 690H{cx + 130}C{cx + 190} 690 {cx + 220} 800 {cx + 276} 800C{cx + 330} 800 {cx + 362} 730 {cx + 350} 620C{cx + 330} 470 {cx + 300} 372 {cx + 190} 372z",
               RAISED, TEXT, 4)
        s.path(f"M{cx - 286} 392C{cx - 280} 352 {cx - 240} 340 {cx - 160} 352M{cx + 286} 392C{cx + 280} 352 {cx + 240} 340 {cx + 160} 352", "none", TEXT, 4)
        s.icon("controller/ls", cx - 246, 436, 96)
        s.icon("controller/rs", cx + 62, 556, 96)
        s.icon("controller/dpad", cx - 158, 556, 96)
        for b, dx, dy in (("y", 0, -44), ("a", 0, 44), ("x", -44, 0), ("b", 44, 0)):
            s.icon("controller/" + b, cx + 198 + dx - 21, 484 + dy - 21, 42)
        s.icon("controller/view", cx - 62, 462, 40)
        s.icon("controller/menu", cx + 22, 462, 40)
    left = (("lt", "Launch torpedo", "Hold to lock, let go to launch"), ("lb", "Roll left", ""), ("ls", "Turn", "Nose up, down, left, right"), ("ls_click", "Match speed with target", ""), ("dpad", "Speed and targets", "Up and down, sideways"), ("view", "Star map", ""))
    right = (("rt", "Fire beams", "Hold"), ("rb", "Roll right", ""), ("y", "Orders", "Hold for the wheel"), ("x", "Next enemy", ""), ("b", "Evade", "Full thrust to one side"), ("a", "Act on target", "Hail, tow, dock, scan"), ("rs", "Slide", "Sideways, up, down"))
    for side, rows in ((0, left), (1, right)):
        for i, (b, n, sub) in enumerate(rows):
            y = 246 + i * 100
            x = MX if side == 0 else W - MX - 480
            k = dict(lt="mouse_right", lb="key_q", ls="mouse_move", ls_click="key_f", dpad="mouse_wheel", view="key_m", rt="mouse_left", rb="key_e", y="key_tab", x="key_r", b="key_space", a="key_g", rs="key_wasd")[b]
            with s.el("button_" + b, "left" if side == 0 else "right", x, y, 480, 92, data=dict(action=("controls.battle." + b, n), key=("controls.battle.key." + b, k)), item=dict(focus=side == 0 and i == 0, press="Change this button")):
                s.plate(x, y, 480, 92, 0)
                s.key(b, x + 18, y + 22, 48, keys={b: k})
                s.t(x + 120, y + (42 if sub else 57), n, BODY, bold=True)
                if sub:
                    s.t(x + 120, y + 76, sub, SMALL, SOFT, cls="ts")
    with s.el("both_hands", "bottom", 600, 850, 720, 90):
        s.para(604, 876, 712, "Both thumbs stay on the sticks: turning, sliding, rolling and firing work at the same time.", SMALL, SOFT)
    s.prompts([("a", "Change"), ("b", "Back", "settings")], [("y", "Left-handed"), ("x", "Set back to normal")])


# ==================================================================== on foot
@screen("first_person", "On foot, aboard", "first person", "common-resolve/renders/12_bridge_wide.png", about="Aboard a safe ship nearly nothing shows. What can be used says so when the player looks at it.")
def _(s):
    with s.el("looking_at", "center", W / 2 - 4, H / 2 - 4, 8, 8, "world", about="The middle of the view"):
        s.circle(W / 2, H / 2, 5, TEXT, INK, 2)
    with s.el("use", "center", 1010, 500, 420, 120, "world", dict(name=("target.name", "Helm"), action=("target.action", "Take the helm")), "What A does with the thing in the middle of the view"):
        s.line(W / 2 + 14, H / 2, 1010, H / 2, TEXT, 3, hud=True)
        s.plate(1010, H / 2 - 52, 300, 118, .8)
        s.t(1028, H / 2 - 12, "Helm", STRONG, bold=True, hud=True)
        s.key("a", 1028, H / 2 + 6, 48, "Take the helm", keys=dict(a="key_f"), hud=True, text=BODY, go="flight")
    with s.el("quest", "top left", MX, MY, 620, 110, data=dict(quest=("quest.name", "The second call"), step=("quest.step", "Set a course for Ember Reach")), about="The quest that the player follows. Fades 8 s after it changes; hold View to see it again."):
        s.plate(MX - 16, MY - 6, 600, 102, .78)
        s.icon("quests/quest", MX, MY + 8, 44, hud=True)
        s.t(MX + 62, MY + 38, "The second call", STRONG, bold=True, hud=True)
        s.t(MX + 62, MY + 80, "Set a course for Ember Reach", BODY, hud=True)
    with s.el("player_name", "center", 704, 312, 220, 80, "world", dict(name=("player.name", "Ines"), station=("player.station", "Command")), "Another player, seen through walls up to 50 m away"):
        s.plate(824 - 52, 308, 104, 42, .78)
        s.icon("map/player", 824 - 17, 352, 34, OWN, hud=True)
        s.t(824, 340, "Ines", BODY, OWN, True, "middle", hud=True)
    with s.el("held", "bottom right", 1464, 940, 360, 70, data=dict(item=("player.held", E["human_scanner"]["name"]))):
        s.plate(1448, 934, 392, 76, .78)
        s.key("dpad_right", 1464, 946, 52, E["human_scanner"]["name"], keys=dict(dpad_right="key_1"), hud=True)
        s.icon("kinds/scanner", 1772, 944, 52, hud=True)
    with s.el("menus", "bottom left", MX, 946, 400, 52):
        s.plate(MX - 16, 934, 470, 76, .78)
        x = s.key("view", MX, 946, 52, "Map", hud=True, go="star_map")
        s.key("menu", x + 40, 946, 52, "Ship's menus", hud=True, go="ship_status")


@screen("away_team", "On foot, in a spacesuit", "first person", "common-resolve/renders/33_derelict_inside.png", about="In danger the suit speaks up: air is always there, the rest only when it matters.")
def _(s):
    suit, gun = E["human_suit"]["values"], E["human_ranged_weapon"]["values"]
    with s.el("aim", "center", W / 2 - 30, H / 2 - 30, 60, 60, "world", about="Opens with every shot and closes again. Round is stun; four lines are lethal."):
        s.circle(W / 2, H / 2, 22, "none", TEXT, 3, hud=True)
        s.circle(W / 2, H / 2, 4, TEXT)
    with s.el("find", "center", 1086, 486, 470, 134, "world", dict(name=("target.name", "Wall chart"), glance=("target.scan.glance", "Two positions marked by hand")), "Something that can be scanned"):
        s.plate(1120, 498, 464, 156, .78)
        s.circle(1106, 560, 9, TEXT, INK, 3)
        s.t(1136, 538, "Wall chart", STRONG, bold=True, hud=True)
        s.t(1136, 578, "Two positions, marked by hand", BODY, hud=True)
        s.key("x", 1136, 594, 48, "Scan, 4 s", keys=dict(x="key_v"), hud=True, text=BODY, go="scan_result")
    with s.el("teammate", "center", 1380, 690, 300, 80, "world", dict(name=("player.name", "Tomas"), distance=("player.distance", "14 m"))):
        s.icon("map/player", 1330, 704, 34, OWN, hud=True)
        s.t(1376, 732, "Tomas, 14 m", BODY, OWN, True, hud=True)
    x, y = MX, 796
    with s.el("suit", "bottom left", x, y, 470, 230, data=dict(air=("suit.air_hours", 2.4), air_full=("human_suit.values.air_hours", suit["air_hours"]), cold=("place.temperature_c", -182), coldest=("human_suit.values.coldest_c", suit["coldest_c"])),
              about="Air in hours. The mark is how long the way back takes."):
        s.plate(x, y, 470, 230, .86)
        s.icon("status/low_air", x + 20, y + 20, 40)
        s.t(x + 76, y + 50, "Air", BODY, SOFT)
        s.t(x + 448, y + 52, "2 h 24 min", STRONG, bold=True, at="end")
        s.gauge(x + 76, y + 70, 372, 2.4, suit["air_hours"], .7)
        s.t(x + 76, y + 118, "Way back to the lock: 40 min", SMALL, SOFT)
        s.tag(x + 20, y + 164, f"−182 °C. Suit limit: {str(suit['coldest_c']).replace('-', '−')} °C", "caution", 26)
        s.t(x + 20, y + 208, "No gravity. No air outside", SMALL, SOFT)
    x = W - MX - 430
    with s.el("weapon", "bottom right", x, 880, 430, 146, data=dict(name=("human_ranged_weapon.name", E["human_ranged_weapon"]["name"]), shots=("weapon.shots", 40), shots_full=("human_ranged_weapon.values.shots", gun["shots"]), setting=("weapon.setting", "Stun"))):
        s.plate(x, 880, 430, 146, .86)
        s.icon("kinds/ranged_weapon", x + 20, 890, 56)
        s.t(x + 92, 930, E["human_ranged_weapon"]["name"], BODY, bold=True)
        s.t(x + 408, 932, "40", HEAD, bold=True, at="end")
        s.gauge(x + 92, 950, 316, 40, gun["shots"])
        s.tag(x + 92, 1006, "Stun", "own", 28)
        s.key("dpad_up", x + 262, 976, 40, "Lethal", keys=dict(dpad_up="key_b"))
    with s.el("quest", "top left", MX, MY, 700, 110, data=dict(quest=("quest.name", "The second call"), step=("quest.step", "Find out who made the second call"))):
        s.plate(MX - 16, MY - 6, 600, 102, .78)
        s.icon("quests/quest", MX, MY + 8, 44, hud=True)
        s.t(MX + 62, MY + 38, "The second call", STRONG, bold=True, hud=True)
        s.t(MX + 62, MY + 80, "Find out who the second caller was", BODY, hud=True)
    with s.el("words", "bottom", 600, 896, 720, 130, data=dict(speaker=("line.speaker", "Priya"), text=("line.text", "Two distress calls in the same hour.")), about="Subtitles, with who speaks"):
        s.plate(W / 2 - 390, 908, 780, 110, .78)
        s.t(W / 2, 950, "Priya, on the ship", SMALL, OWN, True, "middle", hud=True)
        s.t(W / 2, 992, "Two calls in the same hour. She only reached one.", 32, at="middle", hud=True)


# ==================================================================== flying
def nose(s, slip=(86, -48), y=H / 2 - 30):
    """Where the ship points, and where it really goes. In space these are two things, so both always show, joined by a line."""
    x = W / 2
    with s.el("nose", "center", x - 40, y - 40, 80, 80, "world", about="Where the bow points"):
        s.path(f"M{x - 34} {y}H{x - 12}M{x + 12} {y}H{x + 34}M{x} {y + 12}V{y + 28}", "none", TEXT, 4, hud=True)
    with s.el("drift", "center", x + slip[0] - 30, y + slip[1] - 30, 60, 60, "world", dict(direction=("ship.velocity.direction", [round(slip[0] / 20, 1), round(-slip[1] / 20, 1)])), "Where the ship really goes, as a ring. The line to the nose shows how far it slides.", live="drift"):
        d = math.hypot(*slip)
        a, b = slip[0] / d, slip[1] / d
        if d > 50:
            s.line(x + a * 40, y + b * 40, x + slip[0] - a * 20, y + slip[1] - b * 20, TEXT, 3, "8 8", hud=True)
        s.circle(x + slip[0], y + slip[1], 16, "none", TEXT, 4, hud=True)
    return x, y


def speed(s, now, set_to, x=MX + 500, y=800, w=300, unit="m/s", up=True):
    a = uv["flight"]["acceleration_ms2"]
    f, b = a["forward"], a["back"]
    with s.el("speed", "bottom left", x, H - MY - 196, 330, 196, data=dict(now=("ship.speed_ms", now), wanted=("ship.speed_wanted_ms", set_to), turn_and_brake=("speed² / 2 / human_ship.values.flight.acceleration_ms2.forward", round(now ** 2 / 2 / f)),
              brake=("speed² / 2 / human_ship.values.flight.acceleration_ms2.back", round(now ** 2 / 2 / b))), about="Speed has no limit in space. What counts is the way needed to stop."):
        y = H - MY - 196
        s.plate(x, y, 330, 196, .86)
        s.t(x + 22, y + 74, num(now), 64, bold=True)
        s.t(x + 34 + width(num(now), 64, True), y + 72, "m/s", BODY, SOFT)
        s.t(x + 22, y + 124, f"Set to {num(set_to)}", BODY)
        s.t(x + 22, y + 170, f"Stops in {num(now / f, 0)} s", BODY)
        s.key("dpad_updown", x + 264, y + 94, 48, keys=dict(dpad_updown="mouse_wheel"))


def scope(s, contacts, x=W / 2, y=884, r=190, name="scope"):
    """What is around us. The flat disc is the level of our own deck; a stem shows how far above or below it something is."""
    with s.el(name, "bottom", x - r - 20, y - 110, 2 * r + 40, 220, data=dict(contacts=("ship.contacts[]", [c[0] for c in contacts])), about="Everything that the sensors see, from above and behind. Stems show above and below. The shape says friend, undecided or enemy."):
        k = .42
        s.put(f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{r * k}" fill="{INK}" fill-opacity=".78" stroke="{TEXT}" stroke-width="3"/>')
        s.put(f'<ellipse cx="{x}" cy="{y}" rx="{r / 2}" ry="{r * k / 2}" fill="none" stroke="{LINE}" stroke-width="2"/>')
        s.path(f"M{x - r} {y}H{x + r}M{x} {y - r * k}V{y + r * k}", "none", LINE, 2)
        s.path(f"M{x} {y - 15}l11 24l-11 -6l-11 6z", TEXT)
        for n, a, b, c, kind, chosen in contacts:
            px, py = x + a * r, y - b * r * k
            s.line(px, py, px, py - c * 90, STANCE[kind][1], 3)
            s.stance(kind, px - 13, py - c * 90 - 13, 26)
            if chosen:
                s.path(f"M{px - 21} {py - c * 90 - 11}v-10h10M{px + 21} {py - c * 90 - 11}v-10h-10M{px - 21} {py - c * 90 + 11}v10h10M{px + 21} {py - c * 90 + 11}v10h-10", "none", TEXT, 3)


@screen("flight", "Flight", "third person", "common-resolve/renders/4_rear.png", about="Third person. Six ways to move: sticks turn and slide, LB and RB roll, the triggers push and brake.")
def _(s):
    nose(s)
    d = 6200
    with s.el("destination", "center", 1236, 238, 420, 120, "world", dict(name=("hallin_station.name", DEST["name"]), distance=("target.distance_m", d), closing=("target.closing_ms", 176)), "Sits on the thing itself; at the edge of the view it becomes an arrow"):
        s.stance("friendly", 1240, 262, 44, True)
        s.t(1302, 276, DEST["name"], STRONG, bold=True, hud=True)
        s.t(1302, 318, f"{d / 1000:.1f} km, 35 s", BODY, hud=True)
    with s.el("range_line", "top", 480, MY + 6, 960, 130, data=dict(distance=("target.distance_m", d), turn_and_brake=("turn_and_brake_m", 1365), brake=("brake_m", 5200)), about="Distance to the destination, with the two places where the ship must begin to brake"):
        s.plate(440, MY - 4, 1040, 154, .86)
        v = 176
        a = uv["flight"]["acceleration_ms2"]
        s.range_line(500, MY + 74, 880, 8000, ((v * v / 2 / a["forward"], "Turn and brake", False, TEXT, None), (v * v / 2 / a["back"], "Brake with thrusters", False, CAUTION, None)), d, step=1000)
        s.t(1398, MY + 84, "8 km", SMALL, SOFT)
        s.t(500 + 880 * d / 8000, MY + 34, DEST["name"] + ", 6.2 km", SMALL, bold=True, at="middle")
    own_ship(s, uv["shield"]["strength"], 5400)
    speed(s, 176, 180)
    scope(s, (("hallin_station", .24, .62, .5, "friendly", True), ("rescue_ship", -.55, .25, -.3, "friendly", False), ("trader", .62, -.35, .25, "wary", False), ("unknown", -.7, -.3, .6, "wary", False)), x=1170)
    x = W - MX - 430
    with s.el("target", "bottom right", x, H - MY - 196, 430, 196, data=dict(name=("hallin_station.name", DEST["name"]), services=("hallin_station.values.services", dv["services"]), stance=("hallin.relations", "friendly"))):
        y = H - MY - 196
        s.plate(x, y, 430, 196, .86)
        s.icon("emblems/hallin", x + 22, y + 20, 52, E["hallin"]["values"]["signature_color"], cls="")
        s.t(x + 92, y + 44, DEST["name"], BODY, bold=True)
        s.t(x + 92, y + 80, "Hospital and refuge", SMALL, SOFT)
        s.key("a", x + 20, y + 112, 46, "Ask to dock", keys=dict(a="key_g"), go="docking")
        s.key("x", x + 262, y + 112, 46, "Scan", keys=dict(x="key_v"), go="scan_result")
    with s.el("quest", "top left", MX, MY, 300, 120, data=dict(step=("quest.step", "Bring the medicine to Near Shelter"))):
        s.icon("quests/quest", MX, MY + 8, 40, hud=True)
        for i, l in enumerate(wrap("Bring the medicine to Near Shelter", BODY, 260)):
            s.t(MX + 54, MY + 38 + i * 38, l, BODY, hud=True)
    with s.el("orders", "top right", 1540, MY + 8, 284, 50):
        s.key("y", 1566, MY + 8, 46, "Orders: hold", keys=dict(y="key_tab"), hud=True, go="orders_wheel")


def sections(s, x, y, v, hurt, k=1.0, chosen=None):
    """A hull in five parts, as on every ship: bow at the top. Full parts are light, damaged ones hatched, lost ones empty."""
    shape = dict(bow=f"M{x - 34 * k} {y - 48 * k}L{x} {y - 92 * k}L{x + 34 * k} {y - 48 * k}z", stern=f"M{x - 34 * k} {y + 48 * k}H{x + 34 * k}L{x + 24 * k} {y + 88 * k}H{x - 24 * k}z",
                 port=f"M{x - 40 * k} {y - 44 * k}V{y + 44 * k}L{x - 70 * k} {y + 30 * k}V{y - 14 * k}z", starboard=f"M{x + 40 * k} {y - 44 * k}V{y + 44 * k}L{x + 70 * k} {y + 30 * k}V{y - 14 * k}z", core=f"M{x - 34 * k} {y - 42 * k}H{x + 34 * k}V{y + 42 * k}H{x - 34 * k}z")
    for n, d in shape.items():
        q = hurt.get(n, 1)
        c = TEXT if q > .5 else CAUTION if q > .2 else ALERT
        s.path(d, c if q > .5 else INK, c, 3)
        if .2 < q <= .5:
            s.path(d, "url(#hatch)")
        if n == chosen:
            s.path(d, "none", OWN, 6)


HATCH = f'<defs><pattern id="hatch" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="10" fill="{CAUTION}"/></pattern></defs>'


@screen("combat", "Ship combat", "third person", "standing-order/renders/21_combat.png", about="What decides a fight is distance, so the line at the top has every reach on it: ours above, theirs below.")
def _(s):
    d = 1840
    nose(s, (-64, 30))
    with s.el("range_line", "top", 440, MY - 4, 960, 186, data=dict(distance=("target.distance_m", d), our_beams=("human_ship.values.beam.range_m", uv["beam"]["range_m"]), their_beams=("stelk_ship.values.beam.range_m", tv["beam"]["range_m"]), their_tractor=("stelk_ship.values.tractor.range_m", tv["tractor"]["range_m"]), our_full=("half of human_ship.values.beam.range_m", uv["beam"]["range_m"] / 2)),
              about="Distance to the target. Above the line what we can do, below it what they can do."):
        s.plate(440, MY - 4, 960, 186, .88)
        s.range_line(480, MY + 92, 690, 4000, ((uv["beam"]["range_m"] / 2, "Our beams at full", True, TEXT, None), (uv["beam"]["range_m"], "Our reach", True, TEXT, None), (tv["tractor"]["range_m"], "Their tractor", False, ALERT, "status/hostile"), (tv["beam"]["range_m"], "Their beams", False, ALERT, "status/hostile")), None, step=500)
        x = 480 + 690 * d / 4000
        s.rect(x - 7, MY + 66, 14, 52, TEXT)
        s.t(1380, MY + 76, f"{num(d)} m", HEAD, bold=True, at="end")
        s.t(1380, MY + 116, "closing 38 m/s", SMALL, at="end")
    with s.el("alarm", "top", 440, MY + 198, 960, 64, data=dict(text=("ship.alarm", "Their tractor beam reaches us in 9 s"))):
        words = "Their tractor beam reaches us in 9 s"
        w = width(words, STRONG, True) + 120
        s.rect(440, MY + 198, 960, 64, ALERT)
        s.icon("systems/tractor", 920 - w / 2 + 24, MY + 210, 40, INK, cls="")
        s.t(920 + 28, MY + 243, words, STRONG, INK, True, "middle")
    own_ship(s, 2880, 4210)
    with s.el("target", "top right", W - MX - 400, MY - 4, 400, 560, data=dict(name=("stelk_ship.name", THEM["name"]), shield=("target.shield.now", 3980), shield_full=("stelk_ship.values.shield.strength", tv["shield"]["strength"]), hull=("target.hull.now", 7920), hull_full=("stelk_ship.values.hull.strength", tv["hull"]["strength"]),
              disabled_below=("stelk_ship.values.hull.disabled_below", tv["hull"]["disabled_below"]), aim_at=("ship.aim_at", "stern"))):
        x, y = W - MX - 400, MY - 4
        s.plate(x, y, 400, 590, .88)
        s.stance("hostile", x + 22, y + 24, 40)
        s.t(x + 78, y + 56, THEM["name"], STRONG, bold=True)
        s.icon("emblems/stelk", x + 26, y + 84, 32, E["stelk"]["values"]["signature_color"], cls="")
        s.t(x + 78, y + 112, "Directorate", BODY, SOFT)
        for i, (k, v, most, mark) in enumerate((("shield", 3980, tv["shield"]["strength"], None), ("hull", 7920, tv["hull"]["strength"], tv["hull"]["disabled_below"]))):
            yy = y + 150 + i * 72
            s.icon("systems/" + k, x + 22, yy, 36)
            s.t(x + 78, yy + 28, k.capitalize(), SMALL, SOFT)
            s.t(x + 378, yy + 30, num(v), BODY, bold=True, at="end")
            s.gauge(x + 78, yy + 42, 300, v, most, mark)
        sections(s, x + 118, y + 420, tv, dict(stern=.42), 1.05, "stern")
        s.t(x + 214, y + 372, "Aim at", SMALL, SOFT)
        s.t(x + 214, y + 410, "Stern", STRONG, bold=True)
        s.t(x + 214, y + 448, "drive, 42%", SMALL)
        s.key("dpad_leftright", x + 214, y + 466, 48, keys=dict(dpad_leftright="key_t"))
        s.line(x + 22, y + 532, x + 378, y + 532, LINE, 2)
        s.key("a", x + 22, y + 540, 42, "Hail: they may listen", keys=dict(a="key_g"), go="hailing", text=SMALL)
    speed(s, 38, 0)
    scope(s, (("stelk_ship", .05, .45, .2, "hostile", True), ("stelk_shuttle", -.5, .55, .5, "hostile", False), ("stelk_shuttle", .55, .2, -.3, "hostile", False), ("rescue_ship", -.3, -.6, .1, "friendly", False)), x=1150)
    x = W - MX - 470
    with s.el("weapons", "bottom right", x, H - MY - 196, 470, 196, data=dict(beams=("human_ship.values.beam.name", uv["beam"]["name"]), torpedoes=("ship.torpedo.left", 41), torpedoes_full=("human_ship.values.torpedo.carried", uv["torpedo"]["carried"]), reload=("ship.torpedo.reload_s", 7), reload_full=("human_ship.values.torpedo.interval_s", uv["torpedo"]["interval_s"]))):
        y = H - MY - 196
        s.plate(x, y, 470, 196, .88)
        for i, (b, k, n, v, sub, now, c) in enumerate((("rt", "beam", "Beams", "Ready", "", 1, TEXT), ("lt", "torpedo", "Torpedoes", "41 left", "7 s", 5 / 12, CAUTION))):
            yy = y + 20 + i * 88
            s.key(b, x + 18, yy, 42, keys=dict(rt="mouse_left", lt="mouse_right"))
            s.icon("systems/" + k, x + 88, yy, 40)
            s.t(x + 142, yy + 31, n, BODY, bold=True)
            s.t(x + 448, yy + 31, v, BODY, TEXT, True, "end")
            s.gauge(x + 142, yy + 48, 306 if not sub else 240, now, 1, fill=TEXT if now == 1 else SOFT)
            if sub:
                s.t(x + 448, yy + 64, sub, SMALL, at="end")
    with s.el("crew_calls", "left", MX, 300, 420, 250, data=dict(calls=("crew.calls[]", ["Joon: stern shield is thin"])), about="What the other players and the crew report. Newest at the top, gone after 6 s."):
        for i, (who, what, kind) in enumerate((("Joon, sciences", "Her stern shield is thin. Aim there.", "own"), ("Tomas, engineering", "Starboard hit. Two wounded, no breach.", "caution"), ("Priya, signals", "She still answers hails.", "own"))):
            yy = 372 + i * 96
            s.plate(MX - 12, yy - 38, 68 + max(width(who, SMALL, True), width(what, SMALL)), 88, .78)
            s.icon({"own": "status/speaking", "caution": "menu/warning"}[kind], MX, yy - 26, 34, OWN if kind == "own" else CAUTION, hud=True)
            s.t(MX + 48, yy, who, SMALL, OWN if kind == "own" else CAUTION, True, hud=True)
            s.t(MX + 48, yy + 36, what, SMALL, hud=True)
    with s.el("quick", "left", MX, 640, 300, 160):
        s.key("y", MX, 652, 46, "Orders", keys=dict(y="key_tab"), hud=True, go="orders_wheel")
        s.key("x", MX, 710, 46, "Next enemy", keys=dict(x="key_r"), hud=True)
        s.key("b", MX, 768, 46, "Evade", keys=dict(b="key_space"), hud=True)


@screen("orders_wheel", "Orders wheel", "any", "standing-order/renders/21_combat.png", about="Hold Y, point with the right stick, let go. The fight goes on at a quarter of its speed while the wheel is open. The mouse points the same way, and 1 to 8 give an order at once.",
        directions={f"order_{i}": dict(left=f"order_{(i - 2) % 8 + 1}", right=f"order_{i % 8 + 1}", up="order_1", down="order_5") for i in range(1, 9)})
def _(s):
    s.ground(.66)
    x, y, r0, r1 = W / 2, 520, 150, 372
    o = [("actions/evade", "Evasive course", "b"), ("actions/power", "Power to shields", ""), ("actions/repair", "Repair the drive", ""), ("actions/jump", "Charge the jump", ""), ("actions/hail", "Hail them", ""), ("actions/beam_over", "Bring the team back", ""), ("systems/torpedo", "Hold the torpedoes", ""), ("actions/follow", "Keep this distance", "")]
    chosen = 3
    for i, (k, n, _) in enumerate(o):
        a = -90 + i * 45
        p = lambda r, g: f"{x + r * math.cos(math.radians(g)):.1f} {y + r * math.sin(math.radians(g)):.1f}"
        mx, my = x + 262 * math.cos(math.radians(a)), y + 262 * math.sin(math.radians(a))
        with s.el(f"order_{i + 1}", "center", mx - 100, my - 70, 200, 140, data=dict(name=("orders[].name", n)), item=dict(focus=i == chosen, press="Let go to give this order", go="jump" if i == 3 else "hailing" if i == 4 else None)):
            g = 1.2
            s.put(f'<path class="plate" d="M{p(r0, a - 22.5 + g * 2)}A{r0} {r0} 0 0 1 {p(r0, a + 22.5 - g * 2)}L{p(r1, a + 22.5 - g)}A{r1} {r1} 0 0 0 {p(r1, a - 22.5 + g)}z" fill="{INK}" fill-opacity=".92"/>')
            s.icon(k, mx - 26, my - 58, 52)
            for j, l in enumerate(wrap(n, 28, 170, True)):
                s.t(mx, my + 30 + j * 32, l, 28, bold=True, at="middle")
    with s.el("chosen", "center", x - 130, y - 90, 260, 180, data=dict(name=("order.name", "Charge the jump"), cost=("human_ship.values.jump_charge_s", uv["jump_charge_s"]))):
        s.circle(x, y, 142, INK)
        s.t(x, y - 34, f"{uv['jump_charge_s']} s", TITLE, bold=True, at="middle")
        s.t(x, y + 10, "to charge", SMALL, SOFT, at="middle")
        s.t(x, y + 56, "Shields get less", SMALL, CAUTION, True, "middle")
    with s.el("tells", "center", x + 420, y - 110, 444, 220, about="What the order means, before it is given"):
        s.para(x + 430, y - 60, 430, "A held ship can't jump. Stay more than 1,500 m away from her until the drive is charged.", BODY, hud=True)
    with s.el("how", "center", MX, y - 110, 380, 220):
        s.key("rs_move", MX, y - 90, 52, "Point", keys=dict(rs_move="mouse_move"), hud=True, text=BODY)
        s.key("y", MX, y - 20, 52, "Let go to order", keys=dict(y="key_tab"), hud=True, text=BODY, go="combat")
        s.key("b", MX, y + 50, 52, "Nothing", hud=True, text=BODY, go="combat")


@screen("docking", "Docking", "third person", "long-winter/renders/18_station_berth.png", about="Two collars have to meet face to face. Everything else on the screen steps back.")
def _(s):
    x, y = W / 2, 500
    off = (34, -22)
    with s.el("collar", "center", x - 190, y - 190, 380, 380, "world", dict(port=("station.port", "Port_01"), size=("port.size", "Small, 2.4 m")), "Their collar, with its 12 bolts, as the camera in our own port sees it"):
        s.circle(x, y, 176, INK, None)
        s.put(s.now.pop().replace("/>", ' fill-opacity=".55"/>'))
        s.circle(x, y, 176, "none", TEXT, 5)
        s.circle(x, y, 118, "none", TEXT, 3)
        for i in range(12):
            a = math.radians(15 + 30 * i)
            s.circle(x + 147 * math.cos(a), y + 147 * math.sin(a), 8, TEXT)
        s.path(f"M{x - 205} {y}h50M{x + 155} {y}h50M{x} {y - 205}v50M{x} {y + 155}v50", "none", TEXT, 4)
    with s.el("our_collar", "center", x + off[0] - 120, y + off[1] - 120, 240, 240, "world", dict(sideways=("dock.offset_m[0]", .34), up=("dock.offset_m[1]", .22), turned=("dock.turned_deg", 4)), "Our own collar. Lay it over theirs.", live="collar"):
        s.circle(x + off[0], y + off[1], 118, "none", OWN, 6, hud=True)
        s.path(f"M{x + off[0] - 24} {y + off[1]}h48M{x + off[0]} {y + off[1] - 24}v48", "none", OWN, 5, hud=True)
        a = math.radians(-90 + 4)
        s.path(f"M{x + off[0] + 118 * math.cos(a)} {y + off[1] + 118 * math.sin(a)}l10 -26h-22z", OWN)
    with s.el("offsets", "left", MX, 340, 400, 330, data=dict(sideways=("dock.offset_m[0]", .34), up=("dock.offset_m[1]", .22), angle=("dock.angle_deg", 1.2), turned=("dock.turned_deg", 4), allowed=("dock.allowed", dict(m=.1, deg=2)))):
        s.plate(MX, 330, 420, 330, .88)
        for i, (n, v, ok, hint) in enumerate((("Sideways", "0.34 m", False, "Slide left"), ("Up, down", "0.22 m", False, "Slide down"), ("Angle", "1.2°", True, "Good"), ("Turned by", "4.0°", False, "Roll left"))):
            yy = 378 + i * 76
            s.icon("menu/check", MX + 22, yy - 26, 32, OWN, cls=f"good{i}" + ("" if ok else " off"))
            s.icon("menu/warning", MX + 22, yy - 26, 32, CAUTION, cls=f"bad{i}" + (" off" if ok else ""))
            s.t(MX + 68, yy, n, BODY, SOFT)
            s.t(MX + 398, yy, v, BODY, bold=True, at="end", cls=f"value{i}")
            s.t(MX + 68, yy + 32, hint, SMALL, OWN if ok else CAUTION, True, cls=f"hint{i}")
    xx = W - MX - 420
    with s.el("closing", "right", xx, 330, 420, 330, data=dict(distance=("dock.distance_m", 18.4), speed=("dock.closing_ms", .6), limit=("dock.limit_ms", 1))):
        s.plate(xx, 330, 420, 330, .88)
        s.t(xx + 24, 378, "Distance", BODY, SOFT)
        s.t(xx + 396, 384, "18.4 m", HEAD, bold=True, at="end")
        s.t(xx + 24, 454, "Closing", BODY, SOFT)
        s.t(xx + 396, 460, "0.6 m/s", HEAD, bold=True, at="end")
        s.gauge(xx + 24, 490, 372, .6, 2, 1)
        s.t(xx + 24 + 186, 538, "limit 1.0", SMALL, at="middle")
        s.t(xx + 24, 620, "Contact in 31 s", BODY, bold=True)
    steps = (("Permission", "done"), ("Line up", "now"), ("Port out", ""), ("Contact", ""), ("Air is equal", ""))
    with s.el("steps", "top", 440, MY - 4, 1040, 96, data=dict(step=("dock.step", 2), steps=("dock.steps[]", [n for n, _ in steps]))):
        s.plate(MX, MY - 4, W - 2 * MX, 84, .88)
        for i, (n, k) in enumerate(steps):
            px = MX + 40 + i * 340
            if k == "done":
                s.icon("menu/check", px, MY + 20, 34, OWN, cls="")
            else:
                s.t(px + 12, MY + 49, str(i + 1), STRONG, TEXT if k else SOFT, True, "middle")
            s.t(px + 48, MY + 49, n, STRONG if k == "now" else BODY, TEXT if k else SOFT, k == "now")
            if k == "now":
                s.rect(px, MY + 72, width(n, STRONG, True) + 48, 8, TEXT)
    with s.el("station", "bottom left", MX, 776, 700, 150, data=dict(name=("hallin_station.name", DEST["name"]), words=("hallin.hail.friendly", E["hallin"].get("hail", E["hallin"]["values"].get("hail"))["friendly"]))):
        s.plate(MX - 16, 798, 800, 116, .82)
        s.icon("emblems/hallin", MX, 820, 64, E["hallin"]["values"]["signature_color"], hud=True)
        s.t(MX + 88, 842, DEST["name"] + ", harbor watch", SMALL, OWN, True, hud=True)
        s.t(MX + 88, 884, (E["hallin"].get("hail") or E["hallin"]["values"]["hail"])["friendly"], 32, hud=True)
    s.prompts([("ls_move", "Turn"), ("rs_move", "Slide"), ("lb", "Roll left"), ("rb", "Roll right")], [("a", "Let the helm do it", "trade"), ("b", "Break off", "flight")], keys=dict(a="key_g"))


@screen("orbit", "Orbit", "third person", "long-winter/home-system/renders/orbit/orbit_hallinhold.png", about="Over a world: what it is, what it does to people, and where a shuttlecraft can go down.")
def _(s):
    w_ = E["hallin_planet_3_moon_2"]
    wv = w_["values"]
    with s.el("world", "top left", MX, MY - 4, 620, 420, data=dict(name=("hallin_planet_3_moon_2.name", w_["name"]), short=("hallin_planet_3_moon_2.short", w_["short"]), gravity=("values.gravity_g", wv["gravity_g"]), temperature=("values.temperature_c", wv["temperature_c"]), air=("values.air", wv["air"]), day=("values.day_hours", wv["day_hours"]))):
        s.plate(MX, MY - 4, 620, 420, .9)
        s.icon("map/world_ice", MX + 28, MY + 28, 60)
        s.t(MX + 108, MY + 58, w_["name"], HEAD, bold=True)
        s.t(MX + 108, MY + 98, f"Ice moon of {E['hallin_planet_3']['name']}", BODY, SOFT)
        for i, (k, n, v, ok) in enumerate((("systems/life_support", "Air", "You can breathe it", True), ("systems/heat", "Outside", f"−{abs(wv['temperature_c'])} °C. Dress for it", False), ("systems/gravity", "Gravity", f"{wv['gravity_g']:.2f} g", True), ("menu/time", "Day and night", f"{num(wv['day_hours'])} h", True))):
            yy = MY + 166 + i * 60
            s.icon(k, MX + 28, yy - 31, 40, SOFT)
            s.t(MX + 88, yy, n, BODY, SOFT)
            s.t(MX + 592, yy, v, BODY, TEXT if ok else CAUTION, True, "end")
    with s.el("height", "top right", 1180, MY - 4, 644, 166, data=dict(height=("orbit.height_km", 420), air_top=("world.air_top_km", 160), shuttle=("orbit.shuttle_best_km", 300), period=("orbit.period_min", 128))):
        s.plate(1180, MY - 4, 644, 186, .9)
        s.t(1208, MY + 42, "Height", BODY, SOFT)
        s.t(1796, MY + 46, "420 km", HEAD, bold=True, at="end")
        s.range_line(1208, MY + 104, 520, 1000, ((160, "Air begins", False, CAUTION, None),), 420, step=200)
        s.t(1796, MY + 113, "1,000", SMALL, SOFT, at="end")
        s.t(1796, MY + 162, "Once round: 128 min", SMALL, at="end")
    x, y = 1180, 300
    with s.el("places_title", "right", x, y - 50, 644, 50):
        s.plate(x, y - 50, 644, 58)
        s.t(x + 24, y - 8, "Where to go down", STRONG, bold=True)
    cap = E["hallin_capital"]
    places = (("first_hearth", "kinds/capital", cap["name"], "Capital. 95,000 people. Landing field open", "", True), ("long_lamp", "map/monument", cap["values"]["landmarks"][0]["name"], "Where tonight's calls are read out", "", False),
              ("unlit_town", "map/ruin", "An unlit town", "No answer. Nobody there will tell you why", "", False), ("drive_field", "map/outpost", "Warm crack, north", "Thin ice. Hold 2 m above it", "", False))
    for i, (k, ic, n, sub, v, f) in enumerate(places):
        row(s, k, x, y + 14 + i * 104, 644, 98, ic, n, v, sub, focus=f, press="Send the shuttlecraft", anchor="right", op=.9, go="dialogue" if f else None)
    with s.el("shuttle", "bottom right", x, 744, 644, 140, data=dict(name=("human_shuttle.name", E["human_shuttle"]["name"]), seats=("human_shuttle.values.crew.most", E["human_shuttle"]["values"]["crew"]["most"]), down=("landing.minutes", 11))):
        s.plate(x, 744, 644, 130, .9)
        s.icon("kinds/shuttlecraft", x + 24, 764, 56)
        s.t(x + 104, 794, E["human_shuttle"]["name"], BODY, bold=True)
        s.t(x + 104, 836, f"Room for {E['human_shuttle']['values']['crew']['most']}. Fueled. 11 min down", SMALL, SOFT)
    with s.el("note", "bottom left", MX, 790, 820, 120, data=dict(text=("hallin_planet_3_moon_2.scan.scan", w_["scan"]["scan"]))):
        s.plate(MX - 16, 790, 940, 142, .82)
        s.t(MX, 830, "Joon, sciences", SMALL, OWN, True, hud=True)
        s.para(MX, 872, 900, w_["scan"]["scan"], BODY, hud=True)
    s.prompts([("a", "Go down"), ("x", "Scan the place"), ("dpad_updown", "Choose")], [("y", "Raise or lower the orbit"), ("b", "Leave orbit", "flight")])


@screen("jump", "Travel between stars", "third person", "common-resolve/renders/66_view_science.png", about="Where to, how long, what it costs, and what still stands in the way. Then one button.")
def _(s):
    a, b = E["human_system"]["values"]["position_ly"], E["hallin_system"]["values"]["position_ly"]
    d = math.dist(a, b)
    days = d / uv["speed_ly_day"]
    with s.el("route", "bottom", MX, 560, W - 2 * MX, 130, data=dict(start=("human_system.name", E["human_system"]["name"]), end=("hallin_system.name", E["hallin_system"]["name"]), distance=("distance_ly", round(d, 1)), days=("distance / human_ship.values.speed_ly_day", round(days)))):
        s.plate(MX, 540, W - 2 * MX, 150, .9)
        s.icon("map/you", MX + 30, 594, 48)
        s.t(MX + 100, 612, E["human_system"]["name"], STRONG, bold=True)
        s.t(MX + 100, 654, "You are here", SMALL, SOFT)
        x0, x1 = MX + 330, W - MX - 400
        s.line(x0, 618, x1, 618, TEXT, 4)
        for i in range(int(days) + 1):
            px = x0 + (x1 - x0) * i / days
            s.line(px, 618 - (16 if i % 7 == 0 else 7), px, 618 + (16 if i % 7 == 0 else 7), TEXT, 3)
        s.t((x0 + x1) / 2, 582, f"{num(d)} light-years, {round(days)} days", BODY, bold=True, at="middle")
        for k in (1, 2, 3):
            s.t(x0 + (x1 - x0) * 7 * k / days, 666, f"Week {k}", SMALL, SOFT, at="middle")
        s.icon("map/destination", x1 + 36, 594, 48)
        s.t(x1 + 104, 612, E["hallin_system"]["name"], STRONG, bold=True)
        s.t(x1 + 104, 654, "Ion storms", SMALL, CAUTION, True)
    x = MX
    with s.el("ready", "bottom left", x, 716, 1060, 220, data=dict(checks=("jump.checks[]", ["aboard", "cargo", "course", "held"]))):
        s.plate(x, 714, 1060, 222, .9)
        for i, (n, v, ok) in enumerate((("Aboard", "310 of 310", 1), ("Cargo", "Secured", 1), ("Fuel", f"173 of {uv['range_ly']} ly left after", 1), ("Course", "2.1° off. Turn left", 0))):
            px, py = x + 28 + (i % 2) * 520, 770 + (i // 2) * 86
            s.icon("menu/check" if ok else "menu/warning", px, py - 30, 36, OWN if ok else CAUTION, cls="")
            s.t(px + 52, py - 8, n, SMALL, SOFT)
            s.t(px + 52, py + 30, v, BODY, TEXT if ok else CAUTION, True)
    x = MX + 1084
    with s.el("charge", "bottom right", x, 714, W - MX - x, 222, data=dict(now=("jump.charged_s", 14), full=("human_ship.values.jump_charge_s", uv["jump_charge_s"]))):
        s.plate(x, 714, W - MX - x, 222, .9)
        s.icon("systems/jump_drive", x + 28, 742, 56)
        s.t(x + 104, 768, "Jump drive", BODY, SOFT)
        s.t(x + 104, 814, f"6 s", TITLE - 12, bold=True)
        s.t(x + 190, 812, "until ready", BODY)
        s.gauge(x + 28, 848, W - MX - x - 56, 14, uv["jump_charge_s"], h=20)
        s.t(x + 28, 912, "Shields hold at 60% while it charges", SMALL)
    nose(s, (-70, -6), 330)
    with s.el("course", "center", W / 2 - 460, 280, 280, 90, "world", about="Turn until the nose is on this ring"):
        s.plate(W / 2 - 300 - width(E["hallin_system"]["name"], BODY, True), 292, width(E["hallin_system"]["name"], BODY, True) + 32, 54, .82)
        s.circle(W / 2 - 230, 318, 34, "none", OWN, 5, hud=True)
        s.t(W / 2 - 284, 330, E["hallin_system"]["name"], BODY, OWN, True, "end", hud=True)
    s.prompts([("ls_move", "Turn to the course"), ("a", "Jump when ready", "docking")], [("view", "Star map", "star_map"), ("b", "Cancel", "flight")], keys=dict(a="key_j", view="key_m"))


# ==================================================================== finding out
@screen("scan_result", "Scan result", "any", "long-winter/renders/33_derelict.png", about="Three steps, each one earned: what anybody sees, what a scan finds, what study understands.")
def _(s):
    e = E["hallin_derelict"]
    with s.el("found", "left", 250, 250, 560, 420, "world", dict(size=("hallin_derelict.size_m.length", e["size_m"]["length"])), "Lines point to parts of the thing itself, at its markers"):
        for (x0, y0), (x1, y1), words, sub in (((1150, 520), (880, 300), "Lost section", "Torn open from outside"), ((560, 520), (330, 800), "Rescue lock", "Still on standby"), ((690, 420), (560, 262), "Lamp housing", "Burned eleven years")):
            s.line(x0, y0, x1, y1, TEXT, 3, hud=True)
            s.circle(x0, y0, 9, TEXT, INK, 3)
            down = 90 if y1 > y0 else 0
            s.plate(x1 - 14, y1 - 84 + down, 28 + max(width(words, BODY, True), width(sub, SMALL)), 84, .82)
            s.t(x1, y1 - 50 + down, words, BODY, bold=True)
            s.t(x1, y1 - 16 + down, sub, SMALL)
    x, w = 1260, 564
    with s.el("name", "right", x, MY - 4, w, 130, data=dict(name=("hallin_derelict.name", e["name"]), years=("values.abandoned_years", e["values"]["abandoned_years"]))):
        s.rect(x - 28, 0, W - x + 28, H, INK, .92, "right-stretch")
        s.icon("kinds/derelict", x, MY + 8, 64)
        s.t(x + 84, MY + 38, e["name"], HEAD, bold=True)
        s.t(x + 84, MY + 78, f"Hallin rescue ship, empty for {e['values']['abandoned_years']} years", SMALL, SOFT)
    y = 170
    for i, (k, n, text) in enumerate((("glance", "Seen", e["scan"]["glance"]), ("scan", "Scanned", e["scan"]["scan"]), ("study", "Studied", e["scan"]["study"]))):
        ls = wrap(text, BODY, w - 24)
        h = 44 + len(ls) * 38 + 16
        with s.el("step_" + k, "right", x, y, w, h, data=dict(text=(f"hallin_derelict.scan.{k}", text))):
            s.icon("menu/check", x, y + 8, 30, OWN, cls="")
            s.t(x + 44, y + 34, n, BODY, OWN, True)
            for j, l in enumerate(ls):
                s.t(x, y + 76 + j * 38, l, BODY)
        y += h + 10
    with s.el("salvage", "right", x, y, w, 170, data=dict(salvage=("hallin_derelict.values.salvage", e["values"]["salvage"]))):
        s.line(x, y, x + w, y, LINE, 2)
        s.t(x, y + 36, "Could be brought home", SMALL, SOFT)
        for j, g in enumerate(e["values"]["salvage"]):
            s.icon(use["good_group"][E[g]["values"]["group"]], x, y + 52 + j * 43, 36)
            s.t(x + 50, y + 80 + j * 43, E[g]["name"], BODY)
    s.prompts([("a", "Go aboard", "away_team"), ("y", "Add to the quest log", "quest_log")], [("x", "Scan again"), ("b", "Close", "flight")], keys=dict(x="key_v"))


@screen("mining", "Mining", "third person", "civilian-ships/renders/14_miner_at_work.png", about="A beam too strong for the rock throws it away as dust. The mark on the gauge is where it breaks clean.")
def _(s):
    rock = E["asteroid_metal_2"]
    x = MX
    with s.el("rock", "top left", x, MY - 4, 520, 430, data=dict(name=("asteroid_metal_2.name", rock["name"]), materials=("values.materials", rock["values"]["materials"]))):
        s.plate(x, MY - 4, 540, 430, .9)
        s.icon("kinds/asteroid", x + 24, MY + 16, 52)
        s.t(x + 94, MY + 42, rock["name"], STRONG, bold=True)
        s.t(x + 94, MY + 80, f"Metal, {num(max(rock['size_m'].values()))} m. How rich it is in", SMALL, SOFT)
        for i, (k, v) in enumerate(rock["values"]["materials"].items()):
            yy = MY + 140 + i * 92
            s.icon("materials/" + k, x + 24, yy - 30, 48)
            s.t(x + 94, yy, E[k]["name"], BODY, bold=True)
            s.t(x + 516, yy, f"{num(E[k]['values']['price'], 2 if E[k]['values']['price'] < 10 else 0)} marks/kg", SMALL, SOFT, at="end")
            s.gauge(x + 94, yy + 20, 422, v, 1)
    xx = W - MX - 500
    with s.el("hold", "top right", xx, MY - 4, 500, 200, data=dict(hold_t=("ship.cargo_t", 1260), hold_full=("human_ship.values.cargo_t", uv["cargo_t"]), worth=("haul.marks", round(84000 * E["material_iron"]["values"]["price"])))):
        s.plate(xx, MY - 4, 500, 214, .9)
        s.icon("systems/cargo_hold", xx + 22, MY + 16, 44)
        s.t(xx + 84, MY + 48, "Hold", BODY, SOFT)
        s.t(xx + 478, MY + 50, f"{num(1260)} of {num(uv['cargo_t'])} t", BODY, bold=True, at="end")
        s.gauge(xx + 84, MY + 68, 394, 1260, uv["cargo_t"])
        s.t(xx + 84, MY + 126, "This rock so far", BODY, SOFT)
        s.t(xx + 478, MY + 126, "84 t", BODY, bold=True, at="end")
        s.t(xx + 84, MY + 174, "Worth", BODY, SOFT)
        s.t(xx + 478, MY + 174, f"{num(84000 * E['material_iron']['values']['price'])} marks", BODY, bold=True, at="end")
    with s.el("beam_power", "bottom", 560, 770, 800, 176, data=dict(power=("beam.power", .58), clean=("material.hardness", .66), heat=("beam.heat", .4)), about="Power of the mining beam. Between the two marks the rock breaks clean.", live="power"):
        x, y, w = 560, 752, 800
        s.plate(x - 30, y, w + 60, 190, .9)
        s.t(x, y + 46, "Beam power", BODY, SOFT)
        s.t(x + w, y + 48, "58%", STRONG, bold=True, at="end")
        s.rect(x, y + 72, w, 28, LINE, .55)
        s.rect(x + w * .55, y + 62, w * .2, 48, OWN, .35)
        s.rect(x, y + 72, w * .58, 28, TEXT)
        for q in (.55, .75):
            s.line(x + w * q, y + 62, x + w * q, y + 110, OWN, 5)
        s.t(x + w * .65, y + 146, "Breaks clean", SMALL, OWN, True, "middle")
        s.t(x, y + 146, "Warms it only", SMALL, SOFT)
        s.t(x + w, y + 146, "Dust", SMALL, CAUTION, True, "end")
    s.prompts([("rt", "Beam: pull further for more"), ("lt", "Draw pieces in"), ("rs_move", "Aim")], [("x", "Find the next vein"), ("b", "Stop", "flight")], keys=dict(rt="mouse_left", lt="mouse_right", rs_move="mouse_move", x="key_v"))


# ==================================================================== talking
def choices(s, rows, x, y, w, h=92, anchor="center"):
    for i, (k, text, cost, kind, go) in enumerate(rows):
        with s.el(f"answer_{i + 1}", anchor, x, y + i * (h + 6), w, h, data=dict(text=("dialogue.answers[].text", text), means=("dialogue.answers[].means", cost)), item=dict(focus=i == 0, press="Say this", go=go)):
            s.plate(x, y + i * (h + 6), w, h, .92)
            yy = y + i * (h + 6)
            s.icon("dialogue/" + k, x + 22, yy + h / 2 - 22, 44)
            s.t(x + 88, yy + (41 if cost else h / 2 + 11), text, 32, bold=True)
            if cost:
                c = dict(caution=CAUTION, own=OWN).get(kind, SOFT)
                sign = dict(caution="menu/warning", own="menu/check").get(kind)
                if sign:
                    s.icon(sign, x + 88, yy + 54, 28, c, cls="ts")
                s.t(x + (126 if sign else 88), yy + 77, cost, SMALL, c, cls="ts")


@screen("hailing", "Hailing", "third person", "standing-order/renders/1_hero.png", about="A call between ships. Their writing runs under their words until the translator has it. Weapons and shields can still be reached.")
def _(s):
    hail = (E["stelk"].get("hail") or E["stelk"]["values"]["hail"])
    with s.el("shade", "bottom", 0, 560, W, 520, "ground"):
        s.put(f'<defs><linearGradient id="hl" x2="0" y2="1"><stop offset="0" stop-color="{INK}" stop-opacity="0"/><stop offset=".16" stop-color="{INK}" stop-opacity=".86"/><stop offset=".5" stop-color="{INK}" stop-opacity=".95"/></linearGradient></defs><rect class="stretch" y="330" width="{W}" height="750" fill="url(#hl)"/>')
    x, y = MX, MY - 4
    with s.el("caller", "top left", x, y, 560, 330, data=dict(ship=("stelk_ship.name", THEM["name"]), culture=("stelk.name", E["stelk"]["name"]), stance=("human.relations.stelk", "rival"), why=("star-map.json", "humans shelter the Directorate's runaways, and it calls that theft"), distance=("target.distance_m", 2600))):
        s.plate(x, y, 560, 300, .9)
        s.icon("emblems/stelk", x + 28, y + 30, 92, E["stelk"]["values"]["signature_color"], cls="")
        s.t(x + 148, y + 64, THEM["name"], STRONG, bold=True)
        s.t(x + 148, y + 106, "Directorate", BODY, SOFT)
        s.stance("wary", x + 28, y + 150, 34)
        s.t(x + 78, y + 178, "Rival. A cold peace", BODY, bold=True)
        s.icon("systems/shield", x + 28, y + 196, 34)
        s.t(x + 78, y + 224, "Their shields are up", BODY)
        s.icon("menu/distance", x + 28, y + 242, 34)
        s.t(x + 78, y + 270, "2,600 m. Their tractor reaches 1,500", SMALL)
    with s.el("words", "center", 300, 430, 1320, 190, data=dict(speaker=("line.speaker", "Presiding Registrar"), text=("stelk.hail.wary", hail["wary"]), script=("line.text, in ui/fonts/scripts/stelk.ttf", ""))):
        s.t(W / 2, 470, "Presiding Registrar", BODY, SOFT, True, "middle", hud=True)
        for i, l in enumerate(wrap(hail["wary"], 42, 1240, True)):
            s.t(W / 2, 526 + i * 54, l, 42, bold=True, at="middle", hud=True)
        last = "prepare your documents"
        s.t(W / 2, 636, last, 30, E["stelk"]["values"]["signature_color"], at="middle", font="Script Stelk")
    choices(s, (("ask", "“Which documents, and for whom?”", "Buys time. The jump drive is charging: 11 s", "own", "dialogue"), ("refuse", "“We carry medicine to a hospital. We won't stop.”", "True. They will call it a violation", "caution", "combat"),
                ("offer", "“Send one inspector, unarmed. We'll hold here.”", "They may find the two people in our guest cabins", "caution", "dialogue")), 360, 664, 1200)
    with s.el("crew_word", "right", 1284, MY - 4, 540, 150, data=dict(speaker=("crew.advice.who", "Ines"), text=("crew.advice.text", "Ten tractor emitters. Keep outside 1,500 m."))):
        s.plate(1284, MY - 4, 540, 168, .9)
        s.t(1312, MY + 42, "Ines, tactical", SMALL, OWN, True)
        s.para(1312, MY + 86, 490, "Ten tractor emitters. Whatever you say, say it from more than 1,500 m.", BODY)
    s.prompts([("a", "Say it"), ("y", "Ask the crew"), ("x", "Mute them")], [("b", "End the call", "flight")])


@screen("dialogue", "Dialogue", "first person", "common-resolve/renders/10_crew_face.png", about="Face to face. The face stays free: words stand below it and never cover it.")
def _(s):
    with s.el("shade", "bottom", 0, 560, W, 520, "ground"):
        s.put(f'<defs><linearGradient id="dl" x2="0" y2="1"><stop offset="0" stop-color="{INK}" stop-opacity="0"/><stop offset=".42" stop-color="{INK}" stop-opacity=".9"/></linearGradient></defs><rect class="stretch" y="380" width="{W}" height="700" fill="url(#dl)"/>')
    with s.el("words", "center", 300, 500, 1320, 130, data=dict(speaker=("line.speaker", "The captain"), text=("line.text", "sample"))):
        s.t(W / 2, 520, "The captain", BODY, SOFT, True, "middle", hud=True)
        for i, l in enumerate(wrap("Two people in our guest cabins say that the Directorate will put them in a cell for a page they refused to sign. What do I tell the Registrar?", 36, 1260, True)):
            s.t(W / 2, 572 + i * 48, l, 36, bold=True, at="middle", hud=True)
    choices(s, (("say", "“The truth. They asked for shelter and we gave it.”", "The crew will remember it. So will the Directorate", "", "hailing"), ("consult", "“Let them decide. Ask the two of them first.”", "Takes 4 minutes", "", "hailing"),
                ("science", "“Their own record needs two signatures. Ask for the second.”", "You know this because you studied Central Registry", "own", "hailing")), 360, 666, 1200)
    with s.el("trust", "top right", 1404, MY - 4, 420, 110, data=dict(person=("person.name", "The captain"), trust=("person.trust", 72))):
        s.plate(1404, MY - 4, 420, 112, .9)
        s.t(1430, MY + 42, "Trusts you", BODY, SOFT)
        s.t(1798, MY + 42, "72", STRONG, bold=True, at="end")
        s.gauge(1430, MY + 66, 368, 72, 100, 60)
    s.prompts([("a", "Say it"), ("x", "Hear it again"), ("y", "What was said")], [("b", "Leave", "first_person")])


# ==================================================================== goods
@screen("trade", "Trade", "menu", "compound-interest/renders/22_bay.png", about="What it costs here and elsewhere, who wants it, who forbids it, and whether it fits. Left and right set the amount.")
def _(s):
    s.ground(.9)
    s.head(E["ombrey_station"]["name"], "Your account: 148,200 marks")
    goods = ["good_fever_medicine", "good_contract_seal", "good_field_coil", "good_antique", "good_medical_kit", "good_engine_part", "good_torpedo_body", "good_reference_clock"]
    stock = [2400, 30, 4, 11, 320, 65, 24, 9]
    x, w = MX, 900
    with s.el("list_head", "center", x, 158, w, 50, about="LT and RT change between buying and selling"):
        s.key("lt", x, 158, 40)
        s.t(x + 74, 190, "Buy", 32, bold=True)
        s.rect(x + 74, 204, width("Buy", 32, True), 6, TEXT)
        s.t(x + 170, 190, "Sell", 32, SOFT)
        s.key("rt", x + 250, 158, 40)
        s.t(x + w - 24, 190, "marks", SMALL, SOFT, at="end")
        s.t(x + 650, 190, "in stock", SMALL, SOFT, at="end")
    price = lambda g: E[g]["values"]["price"] * (.8 if "ombrey" in E[g]["values"]["made_by"] else 1.3 if "ombrey" in E[g]["values"]["wanted_by"] else 1)
    for i, g in enumerate(goods):
        e, y = E[g], 222 + i * 84
        v = e["values"]
        with s.el(g, "center", x, y, w, 78, data=dict(name=(g + ".name", e["name"]), price=(g + ".values.price × place", round(price(g), 1)), stock=("shop.stock", stock[i])), item=dict(focus=i == 0, press="Buy the amount", also=dict(left="one fewer", right="one more"))):
            s.plate(x, y, w, 78, 0)
            s.icon(use["good_group"][v["group"]], x + 20, y + 18, 42)
            tx = s.t(x + 82, y + 50, e["name"], 32, bold=True)
            if v["danger"] != "none":
                s.icon(use["danger"][v["danger"]], tx + 18, y + 23, 32, cls="t")
            s.t(x + 650, y + 50, num(stock[i]), BODY, SOFT, at="end", cls="ts")
            s.t(x + w - 24, y + 50, num(price(g)), 32, bold=True, at="end")
        if i:
            s.line(x, y - 3, x + w, y - 3, LINE, 1)
    e = E[goods[0]]
    v = e["values"]
    x, w = 1050, 774
    with s.el("details", "right", x, 158, w, 480, data=dict(name=(goods[0] + ".name", e["name"]), long=(goods[0] + ".long", e["long"]), wanted_by=("values.wanted_by", v["wanted_by"]), banned_by=("values.banned_by", v["banned_by"]), why=("values.why_banned", v.get("why_banned")))):
        s.plate(x, 158, w, 500, .96)
        s.t(x + 30, 214, e["name"], HEAD, bold=True)
        s.para(x + 30, 262, w - 60, e["long"], BODY, rows=4)
        s.line(x + 30, 396, x + w - 30, 396, LINE, 2)
        s.icon("status/wanted", x + 30, 414, 36, OWN, cls="")
        s.t(x + 80, 444, "Wanted by", BODY, SOFT)
        for j, c in enumerate(v["wanted_by"]):
            s.icon("emblems/" + c, x + 262 + j * 68, 406, 52, E[c]["values"]["signature_color"], cls="")
        s.t(x + w - 30, 444, f"{num(v['price'] * 1.3)} marks", BODY, bold=True, at="end")
        s.icon("status/banned", x + 30, 490, 36, CAUTION, cls="")
        s.t(x + 80, 520, "Banned by", BODY, CAUTION, True)
        for j, c in enumerate(v["banned_by"]):
            s.icon("emblems/" + c, x + 262 + j * 68, 482, 52, E[c]["values"]["signature_color"], cls="")
        s.t(x + w - 30, 520, f"{num(v['price'] * 2.5)} marks, if not caught", BODY, bold=True, at="end")
        s.para(x + 80, 566, w - 110, v.get("why_banned", ""), SMALL, SOFT, rows=2)
    n = 800
    with s.el("bill", "right", x, 682, w, 254, data=dict(amount=("order.amount", n), cost=("order.cost", n * price(goods[0])), room=("order.volume_m3", n * v["volume_m3"]), cold=("ship.cold_room_m3", 40))):
        s.plate(x, 682, w, 246, .96)
        s.key("dpad_left", x + 30, 706, 56, keys=dict(dpad_left="key_left"))
        s.t(x + 166, 754, num(n), 52, bold=True, at="middle")
        s.key("dpad_right", x + 246, 706, 56, keys=dict(dpad_right="key_right"))
        s.t(x + 320, 748, v["unit"] + "s", BODY, SOFT)
        s.t(x + w - 30, 752, f"{num(n * price(goods[0]))} marks", HEAD, bold=True, at="end")
        s.t(x + 30, 830, "Cold room", BODY, SOFT)
        s.gauge(x + 210, 812, 330, 12 + n * v["volume_m3"], 40)
        s.t(x + w - 30, 830, "27 m³ still free", BODY, at="end")
        s.tag(x + 30, 892, "The Houses guarantee this lot", "own", BODY)
    s.prompts([("a", "Buy"), ("dpad_leftright", "Amount"), ("x", "Ten at a time"), ("y", "Ask about it", "dialogue")], [("b", "Leave", "first_person")])


@screen("cargo", "Cargo and inventory", "menu", "common-resolve/renders/7_hangar_inside.png", about="One list for the hold, one for what a person carries. Each place shows how full it is.")
def _(s):
    s.ground(.9)
    s.head("Cargo", tabs=TABS, here="Cargo")
    have = (("good_fever_medicine", 800, "Cold room"), ("good_medical_kit", 60, "Hold 2"), ("material_iron", 84000, "Hold 1"), ("material_platinum", 310, "Strongroom"), ("good_heat_pack", 2000, "Hold 2"), ("good_star_chart", 14, "Bridge"), ("good_tinned_food", 9300, "Hold 2"), ("good_hull_plate", 22, "Hold 1"))
    x, w = MX, 1010
    with s.el("places", "center", x, 158, w, 50, data=dict(place=("cargo.place", "Ship"))):
        s.key("lt", x, 160, 40)
        s.t(x + 74, 192, "Ship's hold", 32, bold=True)
        s.rect(x + 74, 206, width("Ship's hold", 32, True), 6, TEXT)
        s.t(x + 284, 192, "With you", 32, SOFT)
        s.t(x + 446, 192, "Shuttlecraft", 32, SOFT)
        s.key("rt", x + 654, 160, 40)
    for i, (g, n, where) in enumerate(have):
        e, y = E[g], 224 + i * 84
        v = e["values"]
        ic = "materials/" + g if g in icons.MATERIAL else use["good_group"][v["group"]]
        with s.el(g, "center", x, y, w, 78, data=dict(name=(g + ".name", e["name"]), amount=("cargo[].amount", n), place=("cargo[].place", where)), item=dict(focus=i == 0, press="Move or use", also=dict(x="Throw out", y="Sort"))):
            s.plate(x, y, w, 78, 0)
            s.icon(ic, x + 20, y + 18, 42)
            s.t(x + 82, y + 50, e["name"], 32, bold=True)
            s.t(x + 560, y + 50, where, BODY, SOFT, cls="ts")
            unit = {"kilogram": "kg"}.get(v["unit"], "")
            s.t(x + w - 24, y + 50, f"{num(n / 1000)} t" if unit and n >= 10000 else f"{num(n)} {unit}".strip(), 32, bold=True, at="end")
        if i:
            s.line(x, y - 3, x + w, y - 3, LINE, 1)
    x, w = 1156, 668
    e = E["good_fever_medicine"]
    with s.el("details", "right", x, 158, w, 420, data=dict(name=("good_fever_medicine.name", e["name"]), look=("good_fever_medicine.look", e.get("look")))):
        s.plate(x, 158, w, 420, .96)
        s.t(x + 30, 216, e["name"], HEAD, bold=True)
        y = s.para(x + 30, 262, w - 60, e["short"] + " " + e["long"], BODY, rows=5)
        s.tag(x + 30, 490, "Keep cold. Spoils in 6 h outside", "caution", BODY)
        s.icon("quests/quest", x + 30, 520, 32)
        s.t(x + 74, 546, "For the wards at Near Shelter", BODY)
    with s.el("room", "right", x, 602, w, 334, data=dict(mass=("ship.cargo_t", 1344), most=("human_ship.values.cargo_t", uv["cargo_t"]))):
        s.plate(x, 602, w, 326, .96)
        for i, (n, a, b, unit, c) in enumerate((("Mass", 1344, uv["cargo_t"], "t", TEXT), ("Cold room", 12.8, 40, "m³", TEXT), ("Strongroom", .9, 1, "m³", CAUTION))):
            yy = 654 + i * 88
            s.t(x + 30, yy, n, BODY, SOFT)
            s.t(x + w - 30, yy, f"{num(a, 1 if a % 1 else 0)} of {num(b)} {unit}", BODY, c, True, "end")
            s.gauge(x + 30, yy + 20, w - 60, a, b, fill=c)
        s.t(x + 30, 912, "A full hold turns and brakes slower", SMALL, SOFT)
    s.prompts([("a", "Move or use"), ("x", "Throw out"), ("y", "Sort")], [("b", "Close", "first_person")])


# ==================================================================== map, quests, ship, crew
@screen("star_map", "Star map", "menu", None, about="Real positions in light-years. Turn and tilt it with the right stick; stems show height above or below the plane. The left stick snaps to the nearest star.")
def _(s):
    with s.el("space", "center", 0, 0, W, H, "ground"):
        s.rect(0, 0, W, H, "#05090E", 1, "stretch")
        s.put(f'<image href="{{root}}shared/sky/galaxy_band.png" x="0" y="0" width="{W}" height="{H}" opacity=".16" preserveAspectRatio="xMidYMid slice"/>')
    s.head("Star map", tabs=TABS, here="Map")
    turn, tilt, k, ox, oy = math.radians(-20), .72, 11.0, 668, 560

    def at(p, flat=False):
        x, y, z = p
        u, v = x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)
        return ox + u * k, oy - v * k * tilt - (0 if flat else z * k * .8)
    sys_ = {e["culture"]: e for e in E.values() if e["kind"] == "system"}
    home = E["human"]["values"]["relations"]
    name_side = dict(oshene="end", hallin="end", joined="end")
    away = []
    with s.el("grid", "center", 120, 180, 1060, 740, "world", dict(range_ly=("human_ship.values.range_ly", uv["range_ly"]))):
        for r in (20, 40, 60):
            pts = [at((r * math.cos(a / 60 * math.tau), r * math.sin(a / 60 * math.tau), 0)) for a in range(61)]
            pts = [(a, b) for a, b in pts if 96 < a < 1235 and 150 < b < 950]
            d = ""
            for i, (a, b) in enumerate(pts):
                d += ("M" if i == 0 or math.dist(pts[i - 1], (a, b)) > 90 else "L") + f"{a:.0f} {b:.0f}"
            s.path(d, "none", LINE, 1.5, op=.6)
            px, py = at((r * math.cos(-1.9), r * math.sin(-1.9), 0))
            if 130 < px < 1200 and 190 < py < 940:
                s.t(px, py - 6, f"{r} ly", SMALL, SOFT, at="middle")
    a, b = at(sys_["human"]["values"]["position_ly"]), at(sys_["hallin"]["values"]["position_ly"])
    with s.el("course", "center", min(a[0], b[0]), min(a[1], b[1]), 200, 200, "world", dict(course=("course[]", ["human_system", "hallin_system"]))):
        s.line(*a, *b, TEXT, 5)
    for c, e in sys_.items():
        p = e["values"]["position_ly"]
        x, y = at(p)
        fx, fy = at(p, True)
        st = "friendly" if c == "human" else dict(ally="friendly", trade="friendly", rival="wary", conflict="hostile").get(home.get(c, {}).get("stance"))
        st = st or ("friendly" if E[c]["values"]["opening_reputation"] >= 40 else "wary")
        if not (150 < x < 1240 and 190 < y < 930):
            x, y = min(1150, max(150, x)), min(890, max(240, y))
            fx, fy = x, y
            away.append(c)
        nm = e["name"] + (f", {math.dist(p, sys_['human']['values']['position_ly']):.0f} ly" if c in away else "")
        with s.el("star_" + c, "center", x - 30, y - 30, 60, 60, "world", dict(name=(e["id"] + ".name", nm), position=(e["id"] + ".values.position_ly", p), stance=("human.relations", st)), item=dict(focus=c == "hallin", press="Set a course", go="jump" if c == "hallin" else None)):
            s.line(fx, fy, x, y, LINE, 2)
            right = name_side.get(c) == "end"
            tw = width(nm, 28, c in ("human", "hallin")) + 96
            s.plate(x - tw if right else x - 26, y - 28, tw + 26, 56, 0)
            s.icon("emblems/" + c, x - 17, y - 17, 34, E[c]["values"]["signature_color"], cls="t")
            s.t(x + (-58 if right else 40), y + 9, nm, 28, TEXT, c in ("human", "hallin"), at="end" if right else "start")
            s.stance(st, x - 50 if right else x + 48 + width(nm, 28, c in ("human", "hallin")), y - 12, 24)
    e = sys_["hallin"]
    x, w = 1270, 554
    d = math.dist(sys_["human"]["values"]["position_ly"], e["values"]["position_ly"])
    with s.el("details", "right", x, 166, w, 770, data=dict(name=("hallin_system.name", e["name"]), long=("hallin_system.long", e["long"]), star=("hallin_system.values.star.class", e["values"]["star"]["class"]), worlds=("hallin_system.values.worlds", len(e["values"]["worlds"])))):
        s.plate(x, 166, w, 770, .94)
        s.icon("emblems/hallin", x + 28, 194, 72, E["hallin"]["values"]["signature_color"], cls="")
        s.t(x + 122, 226, e["name"], HEAD, bold=True)
        s.t(x + 122, 266, E["hallin"]["name"], BODY, SOFT)
        y = s.para(x + 28, 332, w - 56, e["long"], BODY, rows=6)
        s.line(x + 28, y - 10, x + w - 28, y - 10, LINE, 2)
        for i, (n, v) in enumerate((("Distance", f"{num(d)} light-years"), ("On the way", f"{round(d / uv['speed_ly_day'])} days"), ("Star", "Small, orange"), ("Worlds", str(len(e["values"]["worlds"]))), ("Station", E["hallin_station"]["name"]))):
            s.t(x + 28, y + 40 + i * 50, n, BODY, SOFT)
            s.t(x + w - 28, y + 40 + i * 50, v, BODY, bold=True, at="end")
        s.tag(x + 28, 906, "Ion storms on every lane", "caution", BODY)
    s.prompts([("a", "Set a course"), ("x", "Worlds", "orbit"), ("y", "What to show")], [("rs_move", "Turn the map"), ("lt", "Farther"), ("rt", "Closer"), ("b", "Close", "first_person")], keys=dict(rs_move="mouse_move"))


@screen("quest_log", "Quest log", "menu", "long-winter/renders/33_derelict.png", about="What was asked, by whom, what is at stake, and what is left to do.")
def _(s):
    s.ground(.9)
    s.head("Quests", tabs=TABS, here="Quests")
    quests = (("second_call", "The second call", "Ember Reach. Followed", "quests/quest", "2 of 4"), ("medicine", "Cold chain", "Near Shelter. 19 days left", "quests/time_limit", "1 of 2"), ("two_guests", "Two guests", "Aboard", "quests/quest", "0 of 3"), ("treaty", "The treaty line", "Lantern. Go back and report", "quests/quest_ready", "Ready"),
              ("glass", "Measured twice", "Long Count", "quests/quest", "1 of 5"), ("wages", "Nine wages", "Done", "quests/quest_done", ""))
    for i, (k, n, sub, ic, v) in enumerate(quests):
        row(s, k, MX, 166 + i * 108, 680, 100, ic, n, v, sub, focus=i == 0, press="Follow")
        if i:
            s.line(MX, 166 + i * 108 - 4, MX + 680, 166 + i * 108 - 4, LINE, 1)
    x, w = 830, 994
    d = E["hallin_derelict"]
    with s.el("details", "right", x, 166, w, 770, data=dict(name=("quest.name", "The second call"), asked_by=("hallin_derelict.scan.study", d["scan"]["study"]), steps=("quest.steps[]", 4))):
        s.plate(x, 166, w, 762, .96)
        s.t(x + 36, 232, "The second call", HEAD, bold=True)
        y = s.para(x + 36, 284, w - 72, d["long"] + " " + d["scan"]["study"], BODY)
        s.line(x + 36, y - 6, x + w - 36, y - 6, LINE, 2)
        steps = ((1, "Go aboard Lamplighter", ""), (1, "Read the watch-keeper's note", ""), (0, "Find out who the second caller was", "The wall chart aboard has two positions on it"), (0, "Tell them that somebody was coming", "If anyone is left to tell"))
        y += 46
        for done, n, sub in steps:
            s.icon("quests/objective_done" if done else "quests/objective", x + 36, y - 28, 36, OWN if done else TEXT, cls="")
            s.t(x + 92, y, n, 32, SOFT if done else TEXT, not done)
            if sub:
                s.t(x + 92, y + 38, sub, SMALL, SOFT)
                y += 36
            y += 58
        for i, (ic, n, v) in enumerate((("kinds/person", "Asked by", "The watch-keeper of Lamplighter, 97 years ago"), ("map/waypoint", "Where", "Ember Reach, 4 days off the lane"))):
            s.icon(ic, x + 36, 836 + i * 46 - 27, 34, SOFT)
            s.t(x + 84, 836 + i * 46, n, SMALL, SOFT)
            s.t(x + 214, 836 + i * 46, v, SMALL, bold=True)
    s.prompts([("a", "Follow"), ("x", "Show on the map", "star_map")], [("y", "Only open ones"), ("b", "Close", "first_person")])


@screen("ship_status", "Ship status", "menu", None, about="The whole ship on one page: where it is hurt, who works there, and where the power goes. Left and right move power.")
def _(s):
    with s.el("space", "center", 0, 0, W, H, "ground"):
        s.rect(0, 0, W, H, INK, 1, "stretch")
    s.head("Common Resolve", tabs=TABS, here="Ship")
    sec = uv["hull"]["sections"]
    now = dict(bow=sec["bow"], port=sec["port"], starboard=410, stern=860, core=sec["core"])
    x, y, k = 560, 350, 1.0
    with s.el("hull", "center", MX, 170, 940, 400, data=dict(sections=("ship.hull.sections", {a: round(b) for a, b in now.items()}), full=("human_ship.values.hull.sections", sec), total=("ship.hull.now", round(sum(now.values())))), about="The hull, bow to the left. Dotted is damaged."):
        s.put(HATCH)
        shapes = dict(bow="M96 370L250 290V450z", core="M262 286H560V454H262z", stern="M572 300H780L810 330V410L780 440H572z", port="M262 462H560V512L520 526H300L262 500z", starboard="M262 278H560V228L520 214H300L262 240z")
        for n, d in shapes.items():
            q = now[n] / sec[n]
            c = TEXT if q > .8 else CAUTION
            s.path(d, RAISED if q > .8 else "url(#hatch)", c, 4)
        for n, px, py in (("bow", 192, 380), ("core", 411, 380), ("stern", 690, 380), ("port", 411, 505), ("starboard", 411, 258)):
            q = now[n] / sec[n]
            if q <= .8:
                lw = width(f"{n.capitalize()} {round(q * 100)}%", SMALL, True) + 24
                s.rect(px - lw / 2, py - 33, lw, 44, INK)
            s.t(px, py, f"{n.capitalize()} {round(q * 100)}%" if n not in ("bow",) else "Bow", SMALL, TEXT if q > .8 else CAUTION, True, "middle")
        s.t(850, 262, "Hull", BODY, SOFT)
        s.t(850, 312, num(sum(now.values())), HEAD, bold=True)
        s.t(850, 350, f"of {num(uv['hull']['strength'])}", SMALL, SOFT)
        s.t(850, 412, "Disabled below", SMALL, SOFT)
        s.t(850, 450, num(uv["hull"]["disabled_below"]), STRONG, bold=True)
    teams = (("drive", "Engines", "Running hot. Full thrust for 40 s more", "caution", "Team 1, 6 min"), ("sensors", "Sensors", "Starboard side blind", "caution", "Team 2, 14 min"), ("transporter", "Transporter", "Ready", "own", ""), ("lifeboat", "Lifeboats", f"28 of 28, {uv['escape_places']} places", "own", ""))
    for i, (ic, n, sub, kind, v) in enumerate(teams):
        row(s, "system_" + ic, MX, 566 + i * 92, 940, 86, "systems/" + ic, n, v, sub, press="Send a repair team", color=CAUTION if v else TEXT)
        s.line(MX, 563 + i * 92, MX + 940, 563 + i * 92, LINE, 1)
    x, w = 1096, 728
    with s.el("power_title", "right", x, 166, w, 60, data=dict(total=("human_ship.values.power", uv["power"]))):
        s.t(x + 24, 212, "Where the power goes", STRONG, bold=True)
        s.t(x + w - 24, 212, "100", STRONG, bold=True, at="end")
    split = uv["split"]
    names = dict(shield=("systems/shield", "Shields"), beams=("systems/beam", "Beams"), torpedoes=("systems/torpedo", "Torpedoes"), drive=("systems/drive", "Engines"), reach=("systems/sensors", "Sensors, tractor"), hull=("systems/hull", "Repair"))
    for i, (kk, (ic, n)) in enumerate(names.items()):
        y = 236 + i * 88
        with s.el("power_" + kk, "right", x, y, w, 82, data=dict(share=(f"ship.power.{kk}", split[kk]), built_for=(f"human_ship.values.split.{kk}", split[kk])), item=dict(focus=i == 0, press="", range=dict(low=0, high=60, step=2, value=split[kk], unit=""))):
            s.plate(x, y, w, 82, 0)
            s.icon(ic, x + 22, y + 21, 40)
            s.t(x + 82, y + 52, n, BODY, bold=True)
            s.gauge(x + 340, y + 34, 280, split[kk], 60, split[kk], cls="bar")
            s.t(x + w - 24, y + 53, str(split[kk]), STRONG, bold=True, at="end", cls="value")
        s.line(x, y + 85, x + w, y + 85, LINE, 1)
    with s.el("result", "right", x, 776, w, 150, data=dict(recharge=("human_ship.values.shield.recharge_per_s", uv["shield"]["recharge_per_s"])), about="What the split does, in numbers that a captain can use"):
        s.plate(x, 776, w, 152, 1)
        s.rect(x, 776, w, 152, RAISED)
        for i, (n, v) in enumerate((("Shields come back", f"{num(uv['shield']['recharge_per_s'])} a second"), ("Beams do", f"{num(uv['beam']['per_s_all'])} a second"))):
            s.t(x + 24, 832 + i * 52, n, BODY, SOFT)
            s.t(x + w - 24, 832 + i * 52, v, BODY, bold=True, at="end")
    s.prompts([("dpad_leftright", "Move power"), ("a", "Send a team"), ("x", "As she was built")], [("y", "Decks and rooms"), ("b", "Close", "first_person")])


@screen("crew", "Crew and playing together", "menu", "common-resolve/renders/12_bridge_wide.png", about="Who sits where. Any player can take any free station at any time; the crew holds what nobody takes.")
def _(s):
    s.ground(.9)
    s.head("Crew", tabs=TABS, here="Crew")
    st = (("command", "menu/crew", "Command", "Ines", "player", "Speaking"), ("helm", "systems/helm", "Helm", "You", "you", ""), ("tactical", "systems/beam", "Tactical", "Tomas", "player", ""), ("sciences", "actions/study", "Sciences", "Joon", "player", "Away, 14 km"),
          ("engineering", "systems/reactor", "Engineering", "Crew, on watch", "crew", ""), ("signals", "systems/comms", "Communications", "Crew, on watch", "crew", ""), ("operations", "systems/cargo_hold", "Operations", "Free", "free", ""))
    x, w = MX, 1010
    for i, (k, ic, n, who, kind, note) in enumerate(st):
        y = 166 + i * 108
        with s.el("station_" + k, "center", x, y, w, 100, data=dict(station=("station.name", n), who=("station.player or crew", who), state=("player.state", note)), item=dict(focus=kind == "free", press="Sit here" if kind in ("free", "crew") else "Ask to change places", go="first_person" if kind == "free" else None)):
            s.plate(x, y, w, 100, 0)
            s.icon(ic, x + 22, y + 26, 48)
            s.t(x + 96, y + 62, n, 32, bold=True)
            s.icon({"player": "map/player", "you": "map/you", "crew": "status/on_watch", "free": "menu/plus"}[kind], x + 430, y + 32, 36, cls="t")
            s.t(x + 484, y + 62, who, 32, bold=kind != "crew")
            if note:
                s.icon("status/speaking" if note == "Speaking" else "kinds/shuttlecraft", x + w - 62, y + 32, 36)
                s.t(x + w - 78, y + 61, note, BODY, at="end")
        if i:
            s.line(x, y - 4, x + w, y - 4, LINE, 1)
    x, w = 1156, 668
    with s.el("aboard", "right", x, 166, w, 360, data=dict(aboard=("ship.people", 310), most=("human_ship.values.crew.most", uv["crew"]["most"]), fewest=("human_ship.values.crew.fewest", uv["crew"]["fewest"]))):
        s.plate(x, 166, w, 360, .96)
        s.t(x + 30, 218, "People aboard", BODY, SOFT)
        s.t(x + w - 30, 224, "310", HEAD, bold=True, at="end")
        s.gauge(x + 30, 246, w - 60, 310, uv["crew"]["most"], uv["crew"]["fewest"])
        s.t(x + 30, 302, f"Needs {uv['crew']['fewest']}. Has room for {uv['crew']['most']}", SMALL, SOFT)
        for i, (ic, n, v, c) in enumerate((("status/on_watch", "On watch", "70", TEXT), ("status/wounded", "In the medical bay", "4", CAUTION), ("kinds/person", "Guests", "2", TEXT))):
            s.icon(ic, x + 30, 338 + i * 60, 38, c, cls="")
            s.t(x + 86, 367 + i * 60, n, BODY)
            s.t(x + w - 30, 367 + i * 60, v, BODY, c, True, "end")
    with s.el("party", "right", x, 550, w, 376, data=dict(players=("party.players", 4), most=("party.most", 7), open_to=("party.open_to", "Friends"))):
        s.plate(x, 550, w, 376, .96)
        s.t(x + 30, 604, "Playing together", BODY, SOFT)
        s.t(x + w - 30, 606, "4 of 7", STRONG, bold=True, at="end")
        for i, (n, v, c) in enumerate((("Who may join", "Friends", TEXT), ("Enemies", "As strong as for 4", TEXT), ("If someone leaves", "The crew takes over", TEXT), ("Joon", "Weak connection, 190 ms", CAUTION))):
            s.t(x + 30, 668 + i * 62, n, BODY, SOFT)
            s.t(x + w - 30, 668 + i * 62, v, BODY, c, True, "end")
        s.icon("menu/warning", x + 30 + width("Joon", BODY) + 14, 668 + 3 * 62 - 27, 30, CAUTION, cls="")
    s.prompts([("a", "Sit here"), ("x", "Invite"), ("y", "Talk to everyone")], [("b", "Close", "first_person")], keys=dict(y="key_t"))


# ==================================================================== files
STYLE = f"""text{{font-family:'Watchkeeper Sans',sans-serif}} text[font-family]{{font-family:'Script Stelk'}}
.item.focus>.plate{{fill:{TEXT};fill-opacity:1}} .item.focus text.t,.item.focus text.ts{{fill:{INK}}} .item.focus svg{{color:{INK}}}
.item.focus .track{{fill:{INK};fill-opacity:.25}} .item.focus .fill{{fill:{INK}}} .item.focus .ts:not(text){{stroke:{INK}}}
.keys,.off{{display:none}}"""
FONTS = "".join(f"@font-face{{font-family:'Watchkeeper Sans';font-weight:{w};src:url({{fonts}}WatchkeeperSans-{f}.ttf)}}" for w, f in ((400, "Regular"), (700, "Bold"))) + "@font-face{font-family:'Script Stelk';src:url({fonts}scripts/stelk.ttf)}"


def main():
    os.makedirs(OUT, exist_ok=True)
    data = []
    for s in SCREENS.values():
        body, info = s.finish()
        info["picture"] = s.picture
        if "url(#hatch)" in body and "<pattern" not in body:
            body = HATCH + body
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><title>{s.name}</title><style>{FONTS.replace("{fonts}", "../fonts/")}{STYLE}</style>\n'
               + body.replace("{root}", "../../").replace('<g id="', '\n<g id="') + "\n</svg>\n")
        open(os.path.join(OUT, s.id + ".svg"), "w", encoding="utf-8", newline="\n").write(svg)
        json.dump(info, open(os.path.join(OUT, s.id + ".json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
        data.append(dict(id=s.id, name=s.name, picture=s.picture, body=body.replace("{root}", "../../"), info=dict(first_focus=info["first_focus"], tabs=info.get("tabs"), elements=[{k: e[k] for k in ("name", "anchor", "directions", "go", "range") if k in e} for e in info["elements"] if e.get("focusable")],
                         buttons=[{k: b[k] for k in ("button", "key", "go") if k in b} for b in info["buttons"]])))
    os.makedirs(os.path.join(HERE, "..", "preview"), exist_ok=True)
    open(os.path.join(HERE, "..", "preview", "screens.js"), "w", encoding="utf-8", newline="\n").write(
        "// Built by ui/build/screens.py\nconst STYLE = " + json.dumps(FONTS.replace("{fonts}", "../fonts/") + STYLE) + ";\nconst SCREENS = " + json.dumps(data, ensure_ascii=False) + ";\n")
    print("SCREENS", len(SCREENS), "elements", sum(len(s.elements) for s in SCREENS.values()))


if __name__ == "__main__":
    main()
