"""python ui/build/screens.py : writes every screen as ui/screens/<id>.svg and <id>.json, and what the sample page needs in ui/preview/made/.

Names, numbers and descriptions come from catalog/catalog.json. Words that belong to a story, such as orders, questions and the players' names, are samples.
A screen is a function that is given the text size (s.k) and the language, so the same script makes it for every size and language. words.json holds the translations.
"""
import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from layout import *

OUT, MADE = os.path.join(HERE, "..", "screens"), os.path.join(HERE, "..", "preview", "made")
E = icons.CATALOG
use = json.load(open(os.path.join(HERE, "..", "icons", "icons.json"), encoding="utf-8"))["use"]
US, THEM, DEST = E["human_ship"], E["stelk_ship"], E["hallin_station"]
uv, tv, dv = US["values"], THEM["values"], DEST["values"]
SCREENS = {}
TABS = [("Map", "star_map"), ("Quests", "quest_log"), ("Cargo", "cargo"), ("Ship", "ship_status"), ("Crew", "crew")]
HAIL = lambda c: E[c].get("hail") or E[c]["values"]["hail"]
COLOR = lambda c: E[c]["values"]["signature_color"]
CR = "common-resolve/renders/"


def screen(id, name, view, picture=None, **about):
    def keep(f):
        SCREENS[id] = (f, name, view, picture, about)
        return f
    return keep


# ==================================================================== menus outside the game
@screen("main_menu", "Main menu", "menu", "common-resolve/home-system/renders/orbit/orbit_verity.png", about="Opens on the place where the player stopped. Continue has focus, so one press goes back into the game.")
def _(s):
    with s.el("shade", "left", 0, 0, 1000, H, "ground"):
        s.put(f'<defs><linearGradient id="mm"><stop offset="0" stop-color="{INK}" stop-opacity=".94"/><stop offset=".62" stop-color="{INK}" stop-opacity=".72"/><stop offset="1" stop-color="{INK}" stop-opacity="0"/></linearGradient></defs><rect class="left" width="1180" height="{H}" fill="url(#mm)"/>')
    s.foot([("a", "Select"), ("dpad_updown", "Move")], [("y", "Controls", "controls"), ("x", "Credits", "credits")])
    with s.panel("game_name", "top left", MX, 72, 1000, op=0, pad=0, about="The game has no name yet") as p:
        p.para("Space Game", HERO / s.k, bold=True, lead=1.05).para("Working title", BODY, SOFT)
    rows = [dict(id=k, icon="menu/" + k, title=n, go=go, focus=i == 0, press=n) for i, (k, n, go) in enumerate((("continue", "Continue", "loading"), ("new_game", "New game", "loading"), ("load", "Load", "save_load"), ("co_op", "Play together", "lobby"), ("settings", "Settings", "settings"), ("quit", "Quit", None)))]
    s.list("menu", rows, MX, p.end + 50, 620 * s.g, s.bottom - p.end - 50, "top left", least=84, size=HEAD, rule=False, gap=8)
    with s.panel("last_save", "bottom right", W - MX - 560 * s.g, s.bottom, 560 * s.g, grow="up", data=dict(place=("save.place", "Orbit of Verity"), system=("human_system.name", E["human_system"]["name"]), ship=("save.ship", US["name"]), played=("save.played", "31 h 20 min"))) as p:
        p.title(s._("Orbit of {}", E["human_planet_3"]["name"]), s._("{} system", E["human_system"]["name"]), size=STRONG).pair(US["name"], "31 h 20 min", lcolor=TEXT, bold=False)


GROUPS = (("Reading", "accessibility", "settings"), ("Controls", "controls", "controls"), ("Sound", "sound", "settings_sound"), ("Picture", "display", "settings_picture"), ("Language", "language", "settings_language"), ("Play together", "co_op", "settings_together"))


def settings(s, here, rows, sample):
    s.ground(.92)
    s.foot([("dpad_leftright", "Change"), ("a", "Select"), ("b", "Back", "main_menu")], [("y", "Set back to normal")])
    s.head("Settings")
    s.about["tabs"] = [go for _, _, go in GROUPS]
    gw = max(340 * s.g, max(width(s._(n), s.z(BODY), True) for n, *_ in GROUPS) + 56 * s.g + 34)
    y, room = s.top, s.bottom - s.top
    step = min(84, (room - 60 * s.g) / 6)
    with s.el("groups", "center", MX, y, gw, 6 * step, about="LB and RB go to the next group"):
        for i, (n, k, go) in enumerate(GROUPS):
            yy, on = y + i * step, go == here
            s.put(f'<g class="tab" data-go="{go}">')
            s.rect(MX, yy, gw, step - 8, INK, 0)
            s.icon("menu/" + k, MX + 22, yy + step / 2 - 4 - 19 * s.g, 38 * s.g, TEXT if on else SOFT)
            s.t(MX + 22 + 56 * s.g, yy + step / 2 - 4 + s.z(BODY) * .35, n, s.z(BODY), TEXT if on else SOFT, on, fit=gw - 30 - 56 * s.g)
            s.put("</g>")
            if on:
                s.rect(MX, yy, 8, step - 8, TEXT)
        x = s.key("lb", MX + 22, y + 6 * step + 6, 40 * s.g)
        s.key("rb", x + 10, y + 6 * step + 6, 40 * s.g, "Next group", text=SMALL)
    x = MX + gw + 44
    w = W - MX - x if not sample or s.big else 800
    for i, r in enumerate(rows):
        r.setdefault("press", "Change")
        r["focus"] = i == 0
        r["data"] = dict(value=("settings." + r["id"], r["value"]))
    s.list("rows", rows, x, y, w, room, least=84, size=BODY, rule=True)
    if sample and not s.big:
        x += w + 40
        with s.panel("sample", "center", x, y, W - MX - x, most=room, op=.95, about="Shows what the settings do") as p:
            sample(p)


rng = lambda low, high, step, value, unit="%": dict(low=low, high=high, step=step, value=value, unit=unit)


def _sample(p):
    s = p.s
    p.para("How it will look", SMALL, SOFT).para(THEM["scan"]["glance"], 34).gap(10)
    for k, n in (("friendly", E["hallin_ship"]["name"]), ("wary", E["ombrey_ship"]["name"]), ("hostile", THEM["name"])):
        s.stance(k, p.x, p.y, 36 * s.g)
        s.t(p.x + 54 * s.g, p.y + s.z(34) * .86, n, s.z(34), bold=True, fit=p.w - 54 * s.g)
        p.y += 58 * s.g
    p.tag("Shield is below half", "caution", 30)


@screen("settings", "Settings: reading", "menu", CR + "12_bridge_wide.png", about="Every change shows at once. On the sample page, text size, colors, ground and language really change all screens.")
def _(s):
    size = {1: "100%", 1.25: "125%", 1.5: "150%"}[s.k]
    settings(s, "settings", [
        dict(id="text_size", title="Text size", value=size, options=["100%", "125%", "150%"], does="text", sub="Lists scroll when they no longer fit"),
        dict(id="colors", title="Colors for friend and enemy", value="Blue and orange", options=["Blue and orange", "Green and violet", "Only shapes"], does="colors", sub="Shapes stay the same: circle, square, diamond"),
        dict(id="contrast", title="Ground behind text", value="90%", range=rng(60, 100, 5, 90), does="ground"),
        dict(id="subtitles", title="Subtitles", value="Speech and sounds", options=["Speech and sounds", "Speech", "Off"]),
        dict(id="hold", title="Hold or press", value="Press once", options=["Press once", "Hold"], sub="For scanning, aiming, running and beams"),
        dict(id="shake", title="Camera shake", value="30%", range=rng(0, 100, 10, 30)),
        dict(id="vibration", title="Controller vibration", value="60%", range=rng(0, 100, 10, 60))], _sample)


@screen("settings_sound", "Settings: sound", "menu", CR + "12_bridge_wide.png", about="Speech has its own volume, and can be lifted above everything else.")
def _(s):
    def sample(p):
        p.para("What you hear now", SMALL, SOFT).gap(6)
        for n, v in (("Speech", 80), ("Music", 40), ("Ship and machines", 60), ("Battle", 70)):
            p.pair(n, f"{v}%", lcolor=TEXT, gauge=(v, 100))
    settings(s, "settings_sound", [
        dict(id="volume_all", title="Everything", value="85%", range=rng(0, 100, 5, 85)),
        dict(id="volume_speech", title="Speech", value="80%", range=rng(0, 100, 5, 80)),
        dict(id="volume_music", title="Music", value="40%", range=rng(0, 100, 5, 40)),
        dict(id="volume_ship", title="Ship and machines", value="60%", range=rng(0, 100, 5, 60)),
        dict(id="speech_first", title="Speech first", value="On", options=["On", "Off"], sub="Everything else gets quieter while somebody speaks"),
        dict(id="speakers", title="Speakers", value="Television", options=["Television", "Headphones", "Surround", "Mono"]),
        dict(id="sound_signs", title="Show sounds as signs", value="Off", options=["Off", "On"], sub="Where a shot or a voice comes from, at the edge of the view")], sample)


@screen("settings_picture", "Settings: picture", "menu", "shared/renders/nebula_reflection.png", about="What it costs in frames stands beside what it changes.")
def _(s):
    def sample(p):
        s.put(f'<image href="{{root}}shared/renders/nebula_reflection.png" x="{p.x}" y="{p.y}" width="{p.w}" height="{p.w * .5625:.0f}" preserveAspectRatio="xMidYMid slice"/>')
        p.gap(p.w * .5625 + 20).pair("Now", s._("{} frames a second", 62)).para("The darkest star must just be visible.", SMALL, SOFT)
    settings(s, "settings_picture", [
        dict(id="quality", title="What comes first", value="Smooth motion", options=["Smooth motion", "Sharp picture"]),
        dict(id="screen_mode", title="Screen", value="Whole screen", options=["Whole screen", "Window"]),
        dict(id="brightness", title="Brightness", value="50%", range=rng(0, 100, 5, 50)),
        dict(id="safe_edge", title="Edge of the television", value="0%", range=rng(0, 10, 1, 0), sub="Pulls everything inward when words are cut off"),
        dict(id="view_width", title="Width of the view", value="85°", range=rng(60, 110, 5, 85, "°"), sub="On foot and in the cockpit"),
        dict(id="motion_blur", title="Motion blur", value="Off", options=["Off", "On"]),
        dict(id="frame_limit", title="Frames a second", value="60", options=["60", "30", "120", "No limit"])], sample)


@screen("settings_language", "Settings: language", "menu", "common-resolve/home-system/renders/orbit/orbit_verity.png", about="Each language is written in itself, so that it can be found from any other one.")
def _(s):
    def sample(p):
        p.para("The letters that are ready", SMALL, SOFT).gap(6)
        for t in ("Ship, Schiff, alus, loď, gemi", "Σκάφος, σταθμός, αστέρι", "Корабль, станція, звезда"):
            p.para(Done(t), 32)
        p.gap(10).para("Their own writing runs below the words of each people until the translator has learned it.", SMALL, SOFT)
    names = {"en": "English", "de": "Deutsch", "fi": "Suomi"}
    settings(s, "settings_language", [
        dict(id="language", title="Language", value=names.get(s.lang, "English"), options=list(names.values()), does="language"),
        dict(id="speech_language", title="Speech", value="English", options=["English"]),
        dict(id="units", title="Units", value="Meters and °C", options=["Meters and °C", "Feet and °F"]),
        dict(id="clock", title="Clock", value="24 hours", options=["24 hours", "12 hours"]),
        dict(id="their_writing", title="Show the writing of other peoples", value="On", options=["On", "Off"])], sample)


@screen("settings_together", "Settings: play together", "menu", CR + "12_bridge_wide.png", about="Who may join, and what happens to a station when its player leaves.")
def _(s):
    def sample(p):
        p.para("Seen by others as", SMALL, SOFT).title("Ines", "Helm, Common Resolve", "map/player", OWN, size=STRONG).rule()
        p.para("Only friends can find your ship.", BODY)
    settings(s, "settings_together", [
        dict(id="who_joins", title="Who may join", value="Friends", options=["Friends", "Invited only", "Anyone", "Nobody"]),
        dict(id="leave", title="If someone leaves", value="The crew takes over", options=["The crew takes over", "The station stays empty"]),
        dict(id="strength", title="Enemies", value="As strong as for all of you", options=["As strong as for all of you", "As strong as for one"]),
        dict(id="friendly_fire", title="Shots hurt friends", value="Off", options=["Off", "On"]),
        dict(id="voice", title="Talking", value="Hold a button", options=["Hold a button", "Always on", "Off"]),
        dict(id="split", title="Two on one screen", value="Side by side", options=["Side by side", "One above the other"]),
        dict(id="voice_text", title="Write down what others say", value="Off", options=["Off", "On"])], sample)


@screen("save_load", "Save and load", "menu", "shared/renders/nebula_reflection.png", about="The game saves by itself at every dock, jump and choice. Ten of those are kept beside the player's own saves.")
def _(s):
    s.ground(.92)
    s.foot([("a", "Load"), ("x", "Delete"), ("y", "Rename"), ("b", "Back", "main_menu")], [("rb", "Save instead")])
    s.head("Load", "Saved on this machine and online")
    saves = (("Under tow from Standing Order", "hallin_system", "Autosave, 4 min ago", "31 h 20 min", "standing-order/renders/21_combat.png", "combat"), ("Aboard Lamplighter", "hallin_system", "Autosave, 1 h ago", "30 h 12 min", CR + "33_derelict_inside.png", "away_team"),
             ("Docked at Fair Exchange", "ombrey_system", "Saved by you, yesterday", "28 h 47 min", "compound-interest/renders/17_station_docked.png", "trade"), ("Orbit of Verity", "human_system", "Saved by you, 3 days ago", "22 h 05 min", "common-resolve/home-system/renders/orbit/orbit_verity.png", "orbit"))
    w = 1120 if not s.big else W - 2 * MX
    rows = [dict(id=f"save_{i + 1}", title=n, sub=s._("{} system", E[y]["name"]) + ". " + s._(when), value=played, vbold=False, picture=pic, go=go, focus=i == 0, press="Load", also=dict(x="Delete", y="Rename"),
                 data=dict(place=("save.place", n), system=(y + ".name", E[y]["name"]), when=("save.when", when), played=("save.played", played), picture=("save.picture", pic))) for i, (n, y, when, played, pic, go) in enumerate(saves)]
    for r in rows:
        r["sub"] = Done(r["sub"])
    s.list("saves", rows, MX, s.top, w, s.bottom - s.top, least=184, size=STRONG)
    if not s.big:
        with s.panel("details", "center", MX + w + 60, s.top, W - 2 * MX - w - 60, most=s.bottom - s.top, op=.95, data=dict(quest=("save.quest", "The second call"), crew=("save.crew", 310))) as p:
            p.para("In this save", SMALL, SOFT).para("The Directorate ship has our stern in its tractor beam.", 34).gap(16)
            for k, n, v in (("menu/log", "Quest", "The second call"), ("menu/crew", "Aboard", s._("{} of {}", 310, 310)), ("systems/hull", "Hull", s._("{} of {}", num(4210), num(uv["hull"]["strength"]))), ("menu/co_op", "Played with", s._("{} others", 3))):
                p.pair(n, v, k)


# what each button does, and the key that does the same
SETS = {
    "On foot": ("controls_foot", (("lt", "Aim", "Hold", "mouse_right"), ("lb", "Carry or drop", "", "key_q"), ("ls", "Walk", "", "key_wasd"), ("ls_click", "Run", "", "key_shift"), ("dpad", "What you hold", "Four places", "key_1"), ("view", "Star map", "", "key_m")),
                (("rt", "Fire, or use what you hold", "", "mouse_left"), ("rb", "Order to your team", "Hold for the wheel", "key_tab"), ("y", "Change weapon", "", "key_r"), ("x", "Scan", "Hold", "key_v"), ("b", "Take cover", "", "key_c"), ("a", "Use, talk, climb", "", "key_f"), ("rs", "Look", "", "mouse_move"))),
    "Flight": ("controls_flight", (("lt", "Brake", "Hold", "key_x"), ("lb", "Roll left", "", "key_q"), ("ls", "Turn", "Nose up, down, left, right", "mouse_move"), ("ls_click", "Match speed with target", "", "key_f"), ("dpad", "Speed and targets", "Up and down, sideways", "mouse_wheel"), ("view", "Star map", "", "key_m")),
               (("rt", "Full thrust", "Hold", "key_shift"), ("rb", "Roll right", "", "key_e"), ("y", "Orders", "Hold for the wheel", "key_tab"), ("x", "Scan", "", "key_v"), ("b", "Stop the ship", "", "key_space"), ("a", "Act on target", "Hail, tow, dock", "key_g"), ("rs", "Slide", "Sideways, up, down", "key_wasd"))),
    "Battle": ("controls", (("lt", "Launch torpedo", "Hold to lock, let go to launch", "mouse_right"), ("lb", "Roll left", "", "key_q"), ("ls", "Turn", "Nose up, down, left, right", "mouse_move"), ("ls_click", "Match speed with target", "", "key_f"), ("dpad", "Speed and targets", "Up and down, sideways", "mouse_wheel"), ("view", "Star map", "", "key_m")),
               (("rt", "Fire beams", "Hold", "mouse_left"), ("rb", "Roll right", "", "key_e"), ("y", "Orders", "Hold for the wheel", "key_tab"), ("x", "Next enemy", "", "key_r"), ("b", "Evade", "Full thrust to one side", "key_space"), ("a", "Act on target", "Hail, tow, dock", "key_g"), ("rs", "Slide", "Sideways, up, down", "key_wasd"))),
    "Menus": ("controls_menus", (("lt", "List before", "", "key_z"), ("lb", "Tab before", "", "key_q"), ("ls", "Move", "", "mouse_move"), ("dpad", "Move, change a value", "", "key_updown"), ("view", "Star map", "", "key_m")),
              (("rt", "Next list", "", "key_c"), ("rb", "Next tab", "", "key_e"), ("y", "More", "Named at the foot", "key_y"), ("x", "More", "Named at the foot", "key_x"), ("b", "Back", "", "key_esc"), ("a", "Select", "", "key_enter"), ("rs", "Read on", "", "mouse_wheel")))}


def controller(s, x, y, k):
    """A controller of no make in particular. x, y: its middle."""
    q = lambda d: re.sub(r"(-?[\d.]+) (-?[\d.]+)", lambda m: f"{x + float(m[1]) * k:.1f} {y + float(m[2]) * k:.1f}", d)
    s.path(q("M-190 -204C-300 -204 -330 -106 -350 44C-362 154 -330 224 -276 224C-220 224 -190 114 -130 114L130 114C190 114 220 224 276 224C330 224 362 154 350 44C330 -106 300 -204 190 -204z"), RAISED, TEXT, 4)
    s.path(q("M-286 -184C-280 -224 -240 -236 -160 -224M286 -184C280 -224 240 -236 160 -224"), "none", TEXT, 4)
    for key, dx, dy, n in (("ls", -198, -92, 96), ("rs", 110, 28, 96), ("dpad", -110, 28, 96), ("y", 198, -136, 42), ("a", 198, -48, 42), ("x", 154, -92, 42), ("b", 242, -92, 42), ("view", -42, -94, 40), ("menu", 42, -94, 40)):
        s.icon("controller/" + key, x + dx * k - n * k / 2, y + dy * k - n * k / 2, n * k)


def keyboard(s, x, y, w, used):
    """The keys and the mouse that this set uses are light; all others are only outlines. x: left, y: top."""
    u = w / 15
    rows = ((("esc", 1), ("1", 1), ("2", 1), ("3", 1), ("4", 1), ("5", 1), ("6", 1), ("7", 1), ("8", 1), ("9", 1), ("0", 1), ("", 1), ("", 1), ("back", 2)),
            (("tab", 1.5), *((c, 1) for c in "qwertyuiop"), ("", 1), ("", 1), ("", 1.5)), (("", 1.8), *((c, 1) for c in "asdfghjkl"), ("", 1), ("", 1), ("enter", 2.2)),
            (("shift", 2.3), *((c, 1) for c in "zxcvbnm"), ("", 1), ("", 1), ("", 1), ("shift", 2.7)), (("ctrl", 1.5), ("", 1.2), ("alt", 1.3), ("space", 7), ("", 1.3), ("", 1.2), ("ctrl", 1.5)))
    names = {k: n for k, n in (("esc", "Esc"), ("tab", "Tab"), ("enter", "Enter"), ("shift", "Shift"), ("space", "Space"), ("back", ""), ("ctrl", ""), ("alt", ""))}
    for j, row in enumerate(rows):
        xx = x
        for k, n in row:
            on = k in used
            s.rect(xx + 2, y + j * u + 2, n * u - 4, u - 4, TEXT if on else INK, 1, stroke=TEXT if on else LINE, sw=2)
            if on:
                t = names.get(k, k.upper())
                size = min(u * .56, (n * u - 10) / max(.1, width(t, 1, True)))
                s.put(f'<text x="{xx + n * u / 2:.1f}" y="{y + j * u + u / 2 + size * .36:.1f}" font-size="{size:.1f}" font-weight="700" text-anchor="middle" fill="{INK}" class="drawn">{t}</text>')
            xx += n * u
    a = {k: k in used for k in ("up", "down", "left", "right")}
    for k, dx, dy in (("up", 1, 0), ("left", 0, 1), ("down", 1, 1), ("right", 2, 1)):
        ax, ay = x + (11.2 + dx * 1.27) * u - u * 1.0, y + (5.5 + dy) * u
        s.rect(ax + 2, ay + 2, u - 4, u - 4, TEXT if a[k] else INK, 1, stroke=TEXT if a[k] else LINE, sw=2)
        if a[k]:
            s.icon(f"menu/{k}", ax + u * .2, ay + u * .2, u * .6, INK, cls="")
    mx, my, mw, mh = x + 3.2 * u, y + 5.5 * u, 2.7 * u, 4 * u
    parts = dict(left=f"M{mx + mw / 2 - 4} {my}V{my + mh * .42}H{mx}V{my + mw / 2}A{mw / 2} {mw / 2} 0 0 1 {mx + mw / 2 - 4} {my}z", right=f"M{mx + mw / 2 + 4} {my}V{my + mh * .42}H{mx + mw}V{my + mw / 2}A{mw / 2} {mw / 2} 0 0 0 {mx + mw / 2 + 4} {my}z")
    for k, d in parts.items():
        on = "mouse_" + k in used
        s.path(d, TEXT if on else INK, TEXT if on else LINE, 3)
    on = "mouse_move" in used
    s.path(f"M{mx} {my + mh * .47}H{mx + mw}V{my + mh - mw / 2}A{mw / 2} {mw / 2} 0 0 1 {mx} {my + mh - mw / 2}z", TEXT if on else INK, TEXT if on else LINE, 3)
    if on:
        for d in ("M0 -22L8 -12H-8z", "M0 22L8 12H-8z", "M-22 0L-12 -8V8z", "M22 0L12 -8V8z"):
            s.put(f'<path transform="translate({mx + mw / 2:.0f} {my + mh * .68:.0f}) scale({u / 44:.2f})" d="{d}" fill="{INK}"/>')
    on = "mouse_wheel" in used
    s.rect(mx + mw / 2 - u * .22, my + u * .45, u * .44, u * .95, TEXT if on else INK, 1, stroke=INK if on else LINE, sw=5)


def controls(here):
    def make(s):
        s.ground(.94)
        s.foot([("a", "Change"), ("b", "Back", "settings")], [("y", "Left-handed"), ("x", "Set back to normal")])
        s.head("Controls")
        _, left, right = SETS[here]
        y = s.chips(list(SETS), list(SETS).index(here), MX, s.top, W - 2 * MX, "lb", "rb", go=[v[0] for v in SETS.values()])
        s.about["tabs"] = [v[0] for v in SETS.values()]
        col = 480 if not s.big else (W - 2 * MX - 60) / 2
        room = s.bottom - y
        for side, rows, x in ((0, left, MX), (1, right, W - MX - col)):
            made, n = [], 48 * s.g
            for i, (b, name, sub, k) in enumerate(rows):
                made.append(dict(id="button_" + b, title=name, sub=sub, focus=side == 0 and i == 0, press="Change this button", data=dict(action=(f"controls.{here.lower()}.{b}", name), key=(f"controls.{here.lower()}.key.{b}", k)), button=(b, k)))
            button_list(s, f"buttons_{side}", made, x, y, col, room)
        if s.big:
            return
        cx = W / 2
        with s.el("drawing", "center", cx - 350, y + 90, 700, 480, about="A controller of no make in particular, or the keyboard and mouse. The keys of this set are light."):
            s.put('<g class="pad">')
            controller(s, cx, y + 300, .98)
            s.put('</g><g class="keys">')
            used = {k.replace("key_", "") for *_, k in (*left, *right)}
            used |= {c for g, cs in (("wasd", "wasd"), ("updown", ("up", "down", "left", "right"))) if g in used for c in cs}
            used |= {"2", "3", "4"} if "1" in used else set()
            keyboard(s, cx - 335, y + 76, 670, used)
            s.put("</g>")
        for kind, t in (("pad", "Both thumbs stay on the sticks: turning, sliding, rolling and firing work at the same time."), ("keys", "Every key can be changed, and one action can have two.")):
            s.put(f'<g class="{kind}">')
            for i, l in enumerate(wrap(s._(t), SMALL, 660)):
                s.t(cx, y + 600 + i * 36, Done(l), SMALL, SOFT, at="middle")
            s.put("</g>")
    return make


def button_list(s, name, rows, x, y, w, room):
    """Rows that begin with a button: the controller's or the keyboard's, whichever was touched last."""
    n = 46 * s.g
    wide = 78 * s.g
    for only in (w, w - 30):
        i0, outer, yy = len(s.elements), s.now, 0
        s.now = []
        s.inside += 1
        for r in rows:
            lines = wrap(s._(r["title"]), s.z(BODY), only - wide - 40, True)
            subs = wrap(s._(r["sub"]), s.z(SMALL), only - wide - 40) if r["sub"] else []
            inner = len(lines) * s.z(BODY) * 1.16 + len(subs) * s.z(SMALL) * 1.3
            h = max(88, inner + 26)
            with s.el(r["id"], "center", x, yy, only, h, data=r["data"], item=dict(focus=r["focus"], press=r["press"])):
                s.plate(x, yy, only, h, 0)
                b, k = r["button"]
                for kind, key in (("pad", "controller/" + b), ("keys", "keyboard/" + k)):
                    iw = min(n, n * 64 * s.g / (n * ICON[key]["w"] / 24)) if ICON[key]["w"] > 34 else n
                    s.icon(key, x + 14 + (wide - 14 - iw * ICON[key]["w"] / 24) / 2, yy + h / 2 - iw / 2, iw, cls="t " + kind)
                t = yy + (h - inner) / 2 + s.z(BODY) * .84
                for l in lines:
                    s.t(x + wide + 20, t, Done(l), s.z(BODY), bold=True)
                    t += s.z(BODY) * 1.16
                for l in subs:
                    s.t(x + wide + 20, t - 2, Done(l), s.z(SMALL), SOFT, cls="ts")
                    t += s.z(SMALL) * 1.3
            yy += h + 2
        s.inside -= 1
        full, body, s.now = yy - 2, "".join(s.now), outer
        if full <= room:
            break
        if only == w:
            del s.elements[i0:]
    s.shift(i0, y)
    s.put(f'<g id="{name}" data-anchor="center"><g transform="translate(0 {y:.4g})">')
    s.scroller(x, 0, only, room, full, body) if full > room else s.put(body)
    s.put("</g></g>")


for _n, (_id, *_r) in SETS.items():
    screen(_id, "Controls: " + _n.lower(), "menu", CR + "12_bridge_wide.png", about="One set of buttons at a time. Everything can be changed, on a controller as on a keyboard.")(controls(_n))


# ==================================================================== on foot
def quest(s, name, step, w=620):
    with s.panel("quest", "top left", MX, MY - 6, min(w * s.g, 900), op=.78, pad=18, data=dict(quest=("quest.name", name), step=("quest.step", step)), about="The quest that the player follows. Fades 8 s after it changes; hold View to see it again.") as p:
        p.title(name, step, "quests/quest", size=STRONG, isize=44, scolor=TEXT)
    return p.end


def label(s, name, x, y, title, sub="", keys=(), w=420, anchor="center", data=None, about="", stance=None, grow="down"):
    """Words on a thing in the world. As wide as they are."""
    need = max([width(s._(title), s.z(STRONG), True) + (60 * s.g if stance else 0), min(w, width(s._(sub), s.z(BODY)))] + [s.key_width(b, 46 * s.g, t, m.get("keys"), BODY) for b, t, m in keys])
    with s.panel(name, anchor, x, y, max(need + 40, 120), op=.8, pad=18, layer="world", data=data, about=about, grow=grow) as p:
        p.title(title, None, stance=stance, size=STRONG, isize=38)
        if sub:
            p.y -= 8
            p.para(sub)
        for k in keys:
            p.keys([k], 46, BODY)
    return p


def player(s, name, x, y, text):
    w = width(text, s.z(BODY), True)
    with s.el(name, "center", x - w / 2 - 14, y - 40 * s.k, w + 28, 90 * s.k, "world", dict(name=("player.name", text)), "Another player, seen through walls up to 50 m away"):
        s.plate(x - w / 2 - 14, y - 34 * s.k, w + 28, 44 * s.k, .78)
        s.icon("map/player", x - 17 * s.g, y + 14 * s.k, 34 * s.g, OWN, hud=True)
        s.t(x, y, Done(text), s.z(BODY), OWN, True, "middle")


def subtitle(s, who, text, y=None, w=780, x=None):
    w = min(1200, w * s.g)
    with s.panel("words", "bottom" if y is None else "top right", W / 2 - w / 2 if x is None else x, H - MY + 8 if y is None else y, w, grow="up" if y is None else "down", op=.8, pad=18, data=dict(speaker=("line.speaker", who), text=("line.text", text)), about="Subtitles, with who speaks") as p:
        p.para(who, SMALL, OWN, True, at="middle").para(text, 32, at="middle")
    return p


@screen("first_person", "On foot, aboard", "first person", CR + "12_bridge_wide.png", about="Aboard a safe ship nearly nothing shows. What can be used says so when the player looks at it.")
def _(s):
    with s.el("looking_at", "center", W / 2 - 4, H / 2 - 4, 8, 8, "world", about="The middle of the view"):
        s.circle(W / 2, H / 2, 5, TEXT, INK, 2)
        s.line(W / 2 + 14, H / 2, 1010, H / 2, TEXT, 3, hud=True)
    label(s, "use", 1010, H / 2, "Helm", keys=[("a", "Take the helm", dict(keys=dict(a="key_f"), go="flight"))], data=dict(name=("target.name", "Helm"), action=("target.action", "Take the helm")), about="What A does with the thing in the middle of the view", grow="both")
    quest(s, "The second call", "Set a course for Ember Reach")
    player(s, "player_name", 824, 340, "Ines")
    n = 52 * s.g
    w = s.key_width("view", n, "Map") + s.key_width("menu", n, "Ship's menus") + 76
    with s.panel("menus", "bottom left", MX - 16, H - MY, w, grow="up", op=.78, pad=14) as p:
        p.keys([("view", "Map", dict(go="star_map")), ("menu", "Ship's menus", dict(go="ship_status"))], 52)
    w = s.key_width("dpad_right", n, E["human_scanner"]["name"]) + 110 * s.g
    with s.panel("held", "bottom right", W - MX + 16 - w, H - MY, w, grow="up", op=.78, pad=14, data=dict(item=("player.held", E["human_scanner"]["name"]))) as p:
        s.icon("kinds/scanner", W - MX - n + 4, p.y, n)
        p.keys([("dpad_right", E["human_scanner"]["name"], dict(keys=dict(dpad_right="key_1")))], 52)


def weapon(s, shots, setting="Stun", kind="own"):
    gun = E["human_ranged_weapon"]
    w = 440 * s.g
    with s.panel("weapon", "bottom right", W - MX - w, H - MY, w, grow="up", op=.86, pad=20, data=dict(name=("human_ranged_weapon.name", gun["name"]), shots=("weapon.shots", shots), shots_full=("human_ranged_weapon.values.shots", gun["values"]["shots"]), setting=("weapon.setting", setting))) as p:
        p.pair(gun["name"], str(shots), "kinds/ranged_weapon", lcolor=TEXT, vsize=HEAD, gauge=(shots, gun["values"]["shots"]))
        p.tag(setting, kind, 28)
        if s.big or s.lang != "en":
            p.keys([("dpad_up", "Lethal", dict(keys=dict(dpad_up="key_b")))], 40)
        else:
            s.key("dpad_up", p.x + 210, p.y - 42, 40, "Lethal", keys=dict(dpad_up="key_b"))
    return p


@screen("away_team", "On foot, in a spacesuit", "first person", CR + "33_derelict_inside.png", about="In danger the suit speaks up: air is always there, the rest only when it matters.")
def _(s):
    suit = E["human_suit"]["values"]
    with s.el("aim", "center", W / 2 - 30, H / 2 - 30, 60, 60, "world", about="Opens with every shot and closes again. Round is stun; four lines are lethal."):
        s.circle(W / 2, H / 2, 22, "none", TEXT, 3, hud=True)
        s.circle(W / 2, H / 2, 4, TEXT)
    with s.el("find_mark", "center", 1097, 551, 18, 18, "world"):
        s.circle(1106, 560, 9, TEXT, INK, 3)
    label(s, "find", 1130, 560, "Wall chart", "Two positions, marked by hand", [("x", s._("Scan, {} s", 4), dict(keys=dict(x="key_v"), go="scan_result"))], data=dict(name=("target.name", "Wall chart"), glance=("target.scan.glance", "Two positions marked by hand")), about="Something that can be scanned", grow="both", w=560)
    player(s, "teammate", 1450, 370 if s.big else 440, "Tomas, 14 m")
    w = 480 * s.g
    with s.panel("suit", "bottom left", MX, H - MY, w, grow="up", op=.86, pad=20, data=dict(air=("suit.air_hours", 2.4), air_full=("human_suit.values.air_hours", suit["air_hours"]), cold=("place.temperature_c", -182), coldest=("human_suit.values.coldest_c", suit["coldest_c"])),
                 about="Air in hours. The mark is how long the way back takes.") as p:
        p.pair("Air", "2 h 24 min", "status/low_air", vsize=STRONG, gauge=(2.4, suit["air_hours"], .7), sub="Way back to the lock: 40 min", icolor=TEXT)
        p.tag(s._("−182 °C. Suit limit: −{} °C", abs(suit["coldest_c"])))
        if not s.big:
            p.para("No gravity. No air outside", SMALL, SOFT)
    g = weapon(s, 40)
    top = quest(s, "The second call", "Find out who the second caller was")
    x0, x1 = MX + w + 20, g.box[0] - 20
    if s.big:
        subtitle(s, "Priya, on the ship", "Two calls in the same hour. She only reached one.", MY - 6, 840 / s.g, W - MX - 840)
    else:
        subtitle(s, "Priya, on the ship", "Two calls in the same hour. She only reached one.", w=x1 - x0, x=x0)


@screen("foot_fight", "A fight on foot", "first person", "standing-order/renders/12_bridge_wide.png", about="Stun is the rule, so an enemy has two lengths: health, and how near they are to falling asleep. Cover and where shots come from matter more than ammunition.")
def _(s):
    foe = E["stelk_crew"]
    with s.el("aim", "center", W / 2 - 40, H / 2 - 40, 80, 80, "world", about="Opens with every shot and closes again. Round is stun; four lines are lethal. A friend in the line turns it into a cross."):
        s.circle(W / 2, H / 2, 30, "none", TEXT, 4, hud=True)
        s.circle(W / 2, H / 2, 4, TEXT)
    with s.el("hit_from", "center", W / 2 - 190, H / 2 - 190, 380, 380, "world", dict(angle=("hit.direction_deg", 62)), "Where the last shot came from. Fades in 1.5 s"):
        r0, r1 = 150, 176
        p = lambda r, a: f"{W / 2 + r * math.sin(math.radians(a)):.1f} {H / 2 - r * math.cos(math.radians(a)):.1f}"
        s.path(f"M{p(r0, 46)}A{r0} {r0} 0 0 1 {p(r0, 78)}L{p(r1, 76)}L{p(r1 + 16, 62)}L{p(r1, 48)}z", ALERT, INK, 3)
    w = 400 * s.g
    with s.panel("enemy", "center", 1130, 400 if not s.big else 470, w, op=.84, pad=18, layer="world", data=dict(name=("stelk_crew.values.role", foe["values"]["role"]), health=("target.health", 100), stun=("target.stun", 70), falls_at=("balance: people", 100), weapon=("stelk_ranged_weapon.name", E["stelk_ranged_weapon"]["name"])),
                 about="Shown for whoever is aimed at. At full stun they sleep.", grow="both") as p:
        p.title(foe["values"]["role"], None, stance="hostile", size=BODY, isize=34)
        p.pair("Health", "100", size=SMALL, gauge=(100, 100)).pair("Stun", s._("{} of {}", 70, 100), size=SMALL, gauge=(70, 100), color=OWN)
        p.para(s._("{}, {} m", E["stelk_ranged_weapon"]["name"], 22), SMALL)
    top = quest(s, "Two guests", "Get both of them out. Nobody has to die")
    w = 480 * s.g
    with s.panel("self", "bottom left", MX, H - MY, w, grow="up", op=.86, pad=20, data=dict(health=("player.health", 64), stun=("player.stun", 30), down_at=("balance: people", 100)), about="The player's own two lengths, the same as the enemy's") as p:
        p.pair("Health", "64", "systems/medical", vsize=STRONG, gauge=(64, 100, 25), icolor=TEXT).pair("Stun", "30", "status/stunned", gauge=(30, 100), icolor=TEXT)
        p.tag("In cover on the left", "own")
    g = weapon(s, 23)
    with s.panel("team", "top right", W - MX - 440 * s.g, MY - 6, 440 * s.g, op=.84, pad=20, data=dict(team=("team[]", ["Tomas", "Ines"])), about="The team, by how much help they need") as p:
        p.pair("Tomas", "Down, 40 s", "status/wounded", ALERT, lcolor=TEXT, gauge=(40, 90)).pair("Ines", "88", "map/player", lcolor=TEXT, gauge=(88, 100), icolor=OWN)
    if s.big:
        with s.panel("actions", "left", MX, top + 30, 560, op=.78, pad=16) as p:
            p.keys([("a", "Help Tomas", dict(keys=dict(a="key_f"), go="treat_wounded"))]).keys([("b", "Change cover", dict(keys=dict(b="key_c")))])
    else:
        w = g.box[0] - MX - 480 - 40
        with s.panel("actions", "bottom", MX + 480 + 20, H - MY, w, grow="up", op=.78, pad=16) as p:
            p.keys([("a", "Help Tomas", dict(keys=dict(a="key_f"), go="treat_wounded")), ("b", "Change cover", dict(keys=dict(b="key_c"))), ("x", "Call them to give up", dict(keys=dict(x="key_v")))])


@screen("treat_wounded", "Treating the wounded", "first person", CR + "65_medical_bed.png", about="What is wrong, what it does if left alone, and which order saves them. Each step takes time, and the time is shown before it is spent.")
def _(s):
    s.foot([("a", "Hold: do this step"), ("x", "Scan again"), ("y", "Ask the doctor", "dialogue")], [("b", "Stop", "first_person")], keys=dict(a="key_f", x="key_v"))
    w = 600 * s.g if not s.big else 800
    with s.panel("patient", "top left", MX, MY - 4, w, most=s.bottom - MY, data=dict(name=("patient.name", "Tomas Aalto"), health=("patient.health", 31), dies_at=("patient.dies_at", 0), falls_by=("patient.health_per_min", -4), blood=("patient.blood", .62))) as p:
        p.title("Tomas", "Starboard gun deck. Awake", "status/wounded", CAUTION, isize=64)
        p.pair("Health", s._("{} of {}", 31, 100), vsize=STRONG, color=CAUTION, gauge=(31, 100, 10)).tag("Loses 4 a minute until the bleeding stops").rule()
        for n, v, k in (("Left arm", "Burned to the bone", "alert"), ("Chest", "Two ribs broken", "caution"), ("Blood lost", "1.4 liters", "caution")):
            p.pair(n, v, {"alert": "menu/alert", "caution": "menu/warning"}[k], ALERT if k == "alert" else CAUTION, lcolor=TEXT)
        if not s.big:
            p.rule().para("He can hear you. He asks about the other two.", BODY)
    x = MX + w + 24
    x, w = (W - MX - 700, 700) if not s.big else (x, W - MX - x)
    kit = E["good_medical_kit"]["name"]
    rows = [dict(id="step_1", icon="menu/check", icolor=OWN, title="Stop the bleeding", sub="Clamp from the field kit", value="Done", press="Done"), dict(id="step_2", icon="actions/heal", title="Close the arm", sub="Skin sheet. Stops the loss", value=s._("{} s", 12), focus=True, press="Hold to do this"),
            dict(id="step_3", icon="status/wounded", title="Set the ribs", sub="Needs the bed's arch", value=s._("{} s", 30), press="Hold to do this"), dict(id="step_4", icon="status/asleep", title="Put him to sleep", sub="He can't warn you any more", value=s._("{} s", 5), press="Hold to do this")]
    with s.panel("progress", "bottom right", x, s.bottom, w, grow="up", data=dict(done=("treatment.done_s", 5), full=("treatment.step_s", 12)), live="progress") as p:
        p.pair("Closing the arm", s._("{} s left", 7), size=STRONG, lcolor=TEXT, gauge=(5, 12), h=22).pair(kit, s._("{} left", 3), "goods/medicine", size=SMALL if s.big else BODY)
    top = p.box[1]
    s.list("steps", rows, x, top - 20, w, top - 20 - MY, "right", op=.9, least=96, rule=False, grow="up")


@screen("container", "Opening a crate", "first person", CR + "7_hangar_inside.png", about="What is in it, whose it is, and what it weighs, side by side with what the player carries. Taking something that belongs to somebody says so first.")
def _(s):
    s.ground(.72)
    s.foot([("a", "Take"), ("x", "Take all"), ("y", "Look closer")], [("dpad_leftright", "Other side"), ("b", "Close", "first_person")])
    s.head("Hallin crate, large", "Sealed by Long Winter. Opened")
    gap = 40
    w = (W - 2 * MX - gap) / 2
    sides = (("crate", "In the crate", [("good_medical_kit", 6, 36), ("good_heat_pack", 40, 20), ("good_fever_medicine", 120, 48), ("good_ships_lamp", 1, 2)], "Volume", .41, .68), ("self", "With you", [("human_scanner", 1, .5), ("good_heat_pack", 4, 2), ("human_melee_weapon", 1, .9)], "Weight", 9.4, 25))
    foot_h = None
    for i, (side, name, things, n, a, b) in enumerate(sides):
        x = MX + i * (w + gap)
        unit = "m³" if i == 0 else "kg"
        with s.panel("room_" + side, "center", x, s.bottom, w, h=foot_h, grow="up", data=dict(used=(f"{side}.used", a), most=(f"{side}.most", b))) as p:
            p.pair(n, s._("{} of {}", num(a, 2 if i == 0 else 1), f"{b} {unit}"), gauge=(a, b))
            if i == 0:
                p.tag("Long Winter will ask who took it")
        foot, foot_h = p.box[1], p.box[3]
        with s.panel("name_" + side, "center", x, s.top, w, op=0, pad=0) as p:
            p.row(name, "menu/cargo" if i == 0 else "map/you", size=STRONG, bold=True)
        rows = []
        for j, (g, many, mass) in enumerate(things):
            e = E.get(g) or next(v for v in E.values() if v["kind"] == "good" and "lamp" in v["name"].lower())
            ic = use["good_group"][e["values"]["group"]] if e["kind"] == "good" else "kinds/" + e["kind"]
            rows.append(dict(id=f"{side}_{j + 1}", icon=ic, title=e["name"], mid=f"{num(mass, 1 if mass % 1 else 0)} kg", mid_right=True, value=str(many), focus=i == 0 and j == 0, press="Take" if i == 0 else "Put in", data=dict(name=(e["id"] + ".name", e["name"]), amount=(f"{side}[].amount", many))))
        s.list("list_" + side, rows, x, p.end + 14, w, foot - p.end - 34, "center", op=.9, least=82, rule=False, mid=.80)


@screen("defeated", "Losing the ship", "third person", CR + "32_wreck.png", about="Says what happened, who lived, and what can be done now. Nobody is mocked and nothing is lost that the player can't see here.")
def _(s):
    s.fade(430 if not s.big else 0, 700, .9)
    s.foot([("a", "Select"), ("dpad_updown", "Move"), ("y", "See the last minute again")], [("b", "Main menu", "main_menu")])
    big = s.big
    with s.panel("what", "top left", MX, MY + 6, W - 2 * MX, op=0, pad=0, data=dict(ship=("human_ship.name", US["name"]), cause=("defeat.cause", "sample"))) as p:
        p.para(s._("{} is lost", US["name"]), TITLE / (s.k if big else 1) * 1.15, bold=True, lead=1.15)
        p.para("The stern broke away under the Lances of Standing Order. You held for 4 min 10 s, and the lifeboats had time.", 34)
    w, up = 860, dict(grow="up") if not big else {}
    y = s.bottom if not big else p.end + 20
    with s.panel("people", "center", W - MX - w + 20, y, w - 20, most=s.bottom - p.end - 20, data=dict(saved=("defeat.saved", 301), lost=("defeat.lost", 9), aboard=("ship.people", 310)), about="The people first", **up) as q:
        q.pair("Saved", s._("{} of {}", 301, 310), "systems/lifeboat", OWN, vsize=HEAD, gauge=(301, 310), lcolor=TEXT).pair("Dead", "9", "status/wounded", ALERT, vsize=HEAD, lcolor=TEXT)
        q.para("Their names are read at every port that you call at next.", SMALL, SOFT).rule()
        q.pair("Kept", "Quests, charts, money").pair("Lost", "The ship and her cargo", color=CAUTION)
    rows = [dict(id="again", icon="menu/load", title="Before the fight", sub=s._("{} min ago, {} m away", 6, num(9000)), focus=True, go="loading", press="Load"), dict(id="lifeboat", icon="systems/lifeboat", title="Go on from the lifeboats", sub="Long Winter is 2 h away. A new ship costs time", go="first_person", press="Go on"),
            dict(id="easier", icon="menu/settings", title="Change how hard it is", go="settings", press="Open")]
    s.list("choices", rows, MX, y, W - 2 * MX - w - 20, s.bottom - p.end - 20, "center", op=.9, least=104, rule=False, **up)


@screen("loading", "Loading", "menu", "common-resolve/home-system/renders/orbit/orbit_verity.png", about="Shows where the player is going and one thing worth knowing there. How far it is stands still or moves, but never lies.")
def _(s):
    place = E["human_planet_3"]
    s.fade(300, 760, .94)
    with s.panel("progress", "bottom", MX, H - MY, W - 2 * MX, grow="up", op=0, pad=0, data=dict(done=("loading.share", .64)), live="loading") as p:
        p.pair("Getting ready", "64%", gauge=(64, 100), lcolor=TEXT, h=10)
    w = W - 2 * MX
    with s.panel("place", "bottom left", MX, p.box[1] - 20, w, grow="up", op=0, pad=0, data=dict(name=("human_planet_3.name", place["name"]), short=("human_planet_3.short", place["short"]), hint=("hint.text", "sample"))) as p:
        p.title(place["name"], s._("{} system", E["human_system"]["name"]), size=TITLE, scolor=TEXT).para(place["short"], 34).gap(16)
        p.row("A ship that is held by a tractor beam can't jump. Turn your stern away first: the main engines push harder than the thrusters.", "menu/info", SOFT)


@screen("credits", "Credits", "menu", "shared/renders/nebula_reflection.png", about="Runs by itself, stops when a stick is moved, and goes both ways. The names are empty until the game has a team.", first=None)
def _(s):
    s.ground(.8)
    s.about.pop("first", None)
    s.foot([("a", "Stop, go on")], [("b", "Back", "main_menu")])
    w = 1100
    parts = (("Space Game", ["Working title"]), ("Design and direction", ["Name to come"]), ("Engine and systems", ["Name to come", "Name to come"]), ("Ships, people and worlds", ["Name to come"]), ("Story and words", ["Name to come"]), ("Music and sound", ["Name to come"]), ("Voices", ["Name to come", "Name to come", "Name to come"]),
             ("Lettering", ["Watchkeeper Sans, drawn for this game"]), ("Thank you", ["To everyone who answered a call"]))
    with s.panel("names", "center", W / 2 - w / 2, MY + 20, w, most=s.bottom - MY - 20, op=0, pad=0, data=dict(parts=("credits[]", [p for p, _ in parts])), live="credits") as p:
        for i, (n, names) in enumerate(parts):
            p.para(n, TITLE if i == 0 else BODY, TEXT if i == 0 else SOFT, i == 0, at="middle")
            for t in names:
                p.para(t, 36 if i else BODY, TEXT, i > 0, at="middle")
            p.gap(34)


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


def own_ship(s, shield, hull):
    w = 470 * s.g
    S, Hu = uv["shield"]["strength"], uv["hull"]
    with s.panel("own_ship", "bottom left", MX, H - MY, w, h=196, grow="up", op=.86, pad=20, data=dict(shield=("ship.shield.now", shield), shield_full=("human_ship.values.shield.strength", S), hull=("ship.hull.now", hull), hull_full=("human_ship.values.hull.strength", Hu["strength"]),
                 disabled_below=("human_ship.values.hull.disabled_below", Hu["disabled_below"])), about="Our shield and hull. The mark on the hull is where the ship is disabled.") as p:
        for k, v, most, mark in (("shield", shield, S, None), ("hull", hull, Hu["strength"], Hu["disabled_below"])):
            c = CAUTION if v / most < .5 else TEXT
            p.pair(k.capitalize(), num(v), "systems/" + k, c, vsize=STRONG, gauge=(v, most, mark), icolor=c)
    return p


def speed(s, now, set_to, above):
    """Speed has no limit in space. What counts is the way needed to stop."""
    a = uv["flight"]["acceleration_ms2"]
    f, b = a["forward"], a["back"]
    x, y = (MX, above.box[1] - 20) if s.big else (MX + 500, H - MY)
    w = 330 if not s.big else above.box[2]
    with s.panel("speed", "bottom left", x, y, w, h=196 if not s.big else 0, grow="up", op=.86, pad=20, data=dict(now=("ship.speed_ms", now), wanted=("ship.speed_wanted_ms", set_to), turn_and_brake=("speed² / 2 / human_ship.values.flight.acceleration_ms2.forward", round(now ** 2 / 2 / f)),
                 brake=("speed² / 2 / human_ship.values.flight.acceleration_ms2.back", round(now ** 2 / 2 / b))), about="Speed has no limit in space. What counts is the way needed to stop.") as p:
        z = s.z(60)
        e = s.t(p.x, p.y + z * .8, num(now), z, bold=True)
        s.t(e + 12, p.y + z * .8, "m/s", s.z(BODY), SOFT)
        s.key("dpad_updown", p.x + p.w - 48 * s.g, p.y + 2, 46 * s.g, keys=dict(dpad_updown="mouse_wheel"))
        p.gap(z * 1.0).para(s._("Set to {}", num(set_to)))
        p.para(s._("Stops in {} s", num(now / f)))
    return p


def scope(s, contacts, x0, x1):
    """What is around us. The flat disc is the level of our own deck; a stem shows how far above or below it something is."""
    x, r = (x0 + x1) / 2, min(190, (x1 - x0) / 2 - 20)
    y = H - MY - 142 * r / 190
    with s.el("scope", "bottom", x - r - 20, y - 110, 2 * r + 40, 220, data=dict(contacts=("ship.contacts[]", [c[0] for c in contacts])), about="Everything that the sensors see, from above and behind. Stems show above and below. The shape says friend, undecided or enemy."):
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


def distance(s, x, w, most, marks, here=None, step=1000, readout=None, data=None, name=None):
    """The plate with the line of distance on it, as high as its words need."""
    size = s.z(SMALL)
    rw = max(width(t, s.z(z), True) for t, z in readout) + 30 if readout else width(f"{most / 1000:.0f} km", size) + 20
    gw = w - 60 - rw - 20
    pad = 22
    up = 50 if here is None else 30 + size * 1.35
    with s.el("range_line", "top", x, MY - 4, w, 0, data=data, about="One line of distance. Above it what we can do, below it what they can do, or where the ship must begin to brake.") as box:
        outer, s.now = s.now, []
        reach = s.range_line(x + 34, 0, gw, most, marks, here, step)
        if here is not None and name:
            tw = width(s._(name), size, True)
            s.t(min(max(x + 34 + gw * here / most, x + 30 + tw / 2), x + w - 30 - tw / 2), -32, name, size, bold=True, at="middle")
            reach[0] = max(reach[0], 32 + size)
        if readout:
            z0 = s.z(readout[0][1])
            s.t(x + w - 24, z0 * .2, readout[0][0], z0, bold=True, at="end")
            s.t(x + w - 24, z0 * .2 + s.z(readout[1][1]) * 1.3, readout[1][0], s.z(readout[1][1]), at="end")
            reach[1] = max(reach[1], z0 * .2 + s.z(readout[1][1]) * 1.5)
            reach[0] = max(reach[0], z0 * .7)
        else:
            s.t(x + 34 + gw + 16, size * .35, f"{most / 1000:.0f} km", size, SOFT)
        body, s.now = "".join(s.now), outer
        h = reach[0] + reach[1] + 2 * pad
        s.plate(x, MY - 4, w, h, .88)
        s.put(f'<g transform="translate(0 {MY - 4 + pad + reach[0]:.4g})">{body}</g>')
        box[:] = [x, MY - 4, w, h]
    return MY - 4 + h


def flight_screen(s, guide=False):
    nose(s)
    d, v = 6200, 176
    a = uv["flight"]["acceleration_ms2"]
    marks = ((v * v / 2 / a["forward"], "Turn and brake", False, TEXT, None), (v * v / 2 / a["back"], "Brake with thrusters", False, CAUTION, None))
    x, w = (500, 960) if not s.big else (MX + 560, W - 2 * MX - 560)
    low = distance(s, x, w, 8000, marks, d, name=s._("{}, {} km", DEST["name"], "6.2"), data=dict(distance=("target.distance_m", d), turn_and_brake=("turn_and_brake_m", 1365), brake=("brake_m", 5200)))
    label(s, "destination", 1240, max(196, low + 16), DEST["name"], s._("{} km, {} s", "6.2", 35), stance="friendly", data=dict(name=("hallin_station.name", DEST["name"]), distance=("target.distance_m", d), closing=("target.closing_ms", v)), about="Sits on the thing itself; at the edge of the view it becomes an arrow")
    o = own_ship(s, uv["shield"]["strength"], 5400)
    speed(s, v, 180, o)
    w = 430 * s.g
    with s.panel("target", "bottom right", W - MX - w, H - MY, w, h=196, grow="up", op=.86, pad=20, data=dict(name=("hallin_station.name", DEST["name"]), services=("hallin_station.values.services", dv["services"]), stance=("hallin.relations", "friendly"))) as p:
        p.title(DEST["name"], "Hospital and refuge", "emblems/hallin", COLOR("hallin"), size=BODY, isize=52)
        p.keys([("a", "Ask to dock", dict(keys=dict(a="key_g"), go="docking")), ("x", "Scan", dict(keys=dict(x="key_v"), go="scan_result"))])
    x0 = MX + 840 if not s.big else MX + o.box[2] + 10
    scope(s, (("hallin_station", .24, .62, .5, "friendly", True), ("rescue_ship", -.55, .25, -.3, "friendly", False), ("trader", .62, -.35, .25, "wary", False), ("unknown", -.7, -.3, .6, "wary", False)), x0, p.box[0] - 10)
    with s.panel("quest", "top left", MX, MY - 4, 380 if not s.big else 540, op=0 if not s.big else .78, pad=0 if not s.big else 14, data=dict(step=("quest.step", "Bring the medicine to Near Shelter"))) as p:
        p.row("Bring the medicine to Near Shelter", "quests/quest")
    n = s.key_width("y", 46 * s.g, "Orders: hold", dict(y="key_tab"))
    if not s.big:
        with s.el("orders", "top right", W - MX - n, MY + 4, n, 50):
            s.key("y", W - MX - n, MY + 4, 46, "Orders: hold", keys=dict(y="key_tab"), hud=True, go="orders_wheel")
    else:
        with s.el("orders", "top left", MX, p.end + 14, n, 60):
            s.key("y", MX, p.end + 14, 46 * s.g, "Orders: hold", keys=dict(y="key_tab"), hud=True, go="orders_wheel")


@screen("flight", "Flight", "third person", CR + "4_rear.png", about="Third person. Six ways to move: sticks turn and slide, LB and RB roll, the triggers push and brake.")
def _(s):
    flight_screen(s)


@screen("tutorial", "Learning to fly", "third person", CR + "4_rear.png", about="How the game teaches: one thing at a time, in the real place, and it goes on when the player has done it, not when they have read it.")
def _(s):
    nose(s)
    with s.el("wanted", "center", W / 2 + 60, H / 2 - 118, 120, 120, "world", about="Where the drift ring should go", live="wanted"):
        s.circle(W / 2, H / 2 - 30, 44, "none", OWN, 4, "10 8", hud=True)
    o = own_ship(s, uv["shield"]["strength"], 5610)
    speed(s, 176, 180, o)
    w = 640 * s.g
    with s.panel("lesson", "right", W - MX - w, MY - 4, w, op=.92, pad=30, edge=OWN, data=dict(text=("lesson.text", "sample"), done=("lesson.done", 1), steps=("lesson.steps", 3)), about="The lesson stands at the side and never stops the game. The bar at its left sets it apart from everything else.") as p:
        p.pair("Flying", s._("{} of {}", 2, 3), size=SMALL)
        p.para("The nose and the way you go are two things", STRONG, bold=True)
        p.para("The ring shows where the ship really goes. Slide until it is on the nose.")
        p.gap(6).keys([("rs_move", "Slide", {}), ("ls_move", "Turn", {})], 56, BODY)
        p.gap(4).pair("Hold it there", s._("{} of {} s", 1, 3), lcolor=TEXT, gauge=(1, 3))
    with s.panel("skip", "right", W - MX - w, p.end + 12, w, op=.8, pad=16) as q:
        q.keys([("b", "Skip this lesson", dict(go="flight")), ("view", "All lessons", {})], 40, SMALL)
    if not s.big:
        scope(s, (("hallin_station", .24, .62, .5, "friendly", True),), MX + 840, 1394)


def sections(s, x, y, hurt, k=1.0, chosen=None):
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
    tw = 400 if not s.big else 560
    x, w = (440, 960) if not s.big else (MX, W - 2 * MX - tw - 24)
    y = distance(s, x, w, 4000, ((uv["beam"]["range_m"] / 2, "Our beams at full", True, TEXT, None), (uv["beam"]["range_m"], "Our reach", True, TEXT, None), (tv["tractor"]["range_m"], "Their tractor", False, ALERT, "status/hostile"), (tv["beam"]["range_m"], "Their beams", False, ALERT, "status/hostile")),
                 here=d, step=500, readout=((f"{num(d)} m", HEAD), (s._("closing {} m/s", 38), SMALL)),
                 data=dict(distance=("target.distance_m", d), our_beams=("human_ship.values.beam.range_m", uv["beam"]["range_m"]), their_beams=("stelk_ship.values.beam.range_m", tv["beam"]["range_m"]), their_tractor=("stelk_ship.values.tractor.range_m", tv["tractor"]["range_m"])))
    with s.el("alarm", "top", x, y + 8, w, 64, data=dict(text=("ship.alarm", "Their tractor beam reaches us in 9 s"))) as box:
        ls = wrap(s._("Their tractor beam reaches us in {} s", 9), s.z(STRONG), w - 150 * s.g, True)
        h = len(ls) * s.z(STRONG) * 1.16 + 22
        full = width(ls[0], s.z(STRONG), True) + 58 * s.g
        s.rect(x, y + 8, w, h, ALERT)
        s.icon("systems/tractor", x + w / 2 - full / 2, y + 8 + h / 2 - 20 * s.g, 40 * s.g, INK, cls="")
        for i, l in enumerate(ls):
            s.t(x + w / 2 - full / 2 + 58 * s.g, y + 8 + 11 + s.z(STRONG) * (.94 + 1.16 * i), Done(l), s.z(STRONG), INK, True, cls="onalert")
        box[3] = h
    y += h + 8
    o = own_ship(s, 2880, 4210)
    with s.panel("target", "top right", W - MX - tw, MY - 4, tw, op=.88, pad=22, data=dict(name=("stelk_ship.name", THEM["name"]), shield=("target.shield.now", 3980), shield_full=("stelk_ship.values.shield.strength", tv["shield"]["strength"]), hull=("target.hull.now", 7920), hull_full=("stelk_ship.values.hull.strength", tv["hull"]["strength"]),
                 disabled_below=("stelk_ship.values.hull.disabled_below", tv["hull"]["disabled_below"]), aim_at=("ship.aim_at", "stern"))) as p:
        p.title(THEM["name"], "Directorate" if not s.big else None, stance="hostile", size=STRONG, isize=40)
        p.pair("Shield", num(3980), "systems/shield", size=SMALL, vsize=BODY, gauge=(3980, tv["shield"]["strength"]), icolor=TEXT)
        p.pair("Hull", num(7920), "systems/hull", size=SMALL, vsize=BODY, gauge=(7920, tv["hull"]["strength"], tv["hull"]["disabled_below"]), icolor=TEXT)
        if s.big:
            p.pair("Aim at", s._("Stern, {}%", 42), size=BODY)
        else:
            s.put(HATCH)
            sections(s, p.x + 84, p.y + 92, dict(stern=.42), 1.0, "stern")
            xx, yy = p.x + 176, p.y + 30
            s.t(xx, yy, "Aim at", SMALL, SOFT, fit=180)
            s.t(xx, yy + 40, "Stern", STRONG, bold=True, fit=180)
            s.t(xx, yy + 76, s._("drive, {}%", 42), SMALL, fit=180)
            s.key("dpad_leftright", xx, yy + 92, 46, keys=dict(dpad_leftright="key_t"))
            p.gap(196)
        p.rule().keys([("a", "Hail: they may listen", dict(keys=dict(a="key_g"), go="hailing"))], 42, SMALL)
    v = speed(s, 38, 0, o)
    w = 470 * s.g if not s.big else tw
    with s.panel("weapons", "bottom right", W - MX - w, H - MY, w, h=196, grow="up", op=.88, pad=20, data=dict(beams=("human_ship.values.beam.name", uv["beam"]["name"]), torpedoes=("ship.torpedo.left", 41), torpedoes_full=("human_ship.values.torpedo.carried", uv["torpedo"]["carried"]), reload=("ship.torpedo.reload_s", 7), reload_full=("human_ship.values.torpedo.interval_s", uv["torpedo"]["interval_s"]))) as q:
        kw = 72 * s.g
        for b, n, val, now, k in (("rt", "Beams", "Ready", 1, "mouse_left"), ("lt", "Torpedoes", s._("{}, {} s", 41, 7), 5 / 12, "mouse_right")):
            s.key(b, q.x, q.y, 42 * s.g, keys={b: k})
            q.x, q.w = q.x + kw, q.w - kw
            q.pair(n, val, lcolor=TEXT, gauge=(now, 1))
            q.x, q.w = q.x - kw, q.w + kw
            q.gap(8)
    x0 = MX + 840 if not s.big else MX + o.box[2] + 10
    scope(s, (("stelk_ship", .05, .45, .2, "hostile", True), ("stelk_shuttle", -.5, .55, .5, "hostile", False), ("stelk_shuttle", .55, .2, -.3, "hostile", False), ("rescue_ship", -.3, -.6, .1, "friendly", False)), x0, W - MX - w - 10)
    calls = (("Joon, sciences", "Her stern shield is thin. Aim there.", "own"), ("Tomas, engineering", "Starboard hit. Two wounded, no breach.", "caution"), ("Priya, signals", "She still answers hails.", "own"))
    keys = [("y", "Orders", dict(keys=dict(y="key_tab"), go="orders_wheel", hud=True)), ("x", "Next enemy", dict(keys=dict(x="key_r"), hud=True)), ("b", "Evade", dict(keys=dict(b="key_space"), hud=True))]
    yy, low = y + 14, (v.box[1] - 8 if s.big else o.box[1] - 176)
    for i, (who, what, kind) in enumerate(calls[1:2] if s.big else calls):
        was = s.mark()
        cw = 400 if not s.big else 640
        need = max(width(s._(who), s.z(SMALL), True) + 50 * s.g, min(cw, width(s._(what), s.z(SMALL)) + 50 * s.g)) + 30
        with s.panel(f"call_{i + 1}", "left", MX - 12, yy, min(cw, need), op=.78, pad=12, data=dict(who=("crew.calls[].who", who), what=("crew.calls[].text", what)), about="What the other players and the crew report. Newest at the top, gone after 6 s.") as c:
            s.icon({"own": "status/speaking", "caution": "menu/warning"}[kind], c.x, c.y, 34 * s.g, OWN if kind == "own" else CAUTION)
            c.x, c.w = c.x + 46 * s.g, c.w - 46 * s.g
            c.para(who, SMALL, OWN if kind == "own" else CAUTION, True, 1.2)
            c.y -= 8
            c.para(what, SMALL, lead=1.2)
        if c.end > low:                                               # no room: the oldest are left out
            s.undo(was)
            break
        yy = c.end + 8
    if s.big:
        for side, n in (("right", 3), ("left", 3), ("right", 2), ("right", 1)):       # where there is room
            was = s.mark()
            with s.panel("quick", side, W - MX - tw if side == "right" else MX, p.end + 12 if side == "right" else yy, tw, op=.78, pad=14) as c:
                c.keys([(b, w_, {k: v_ for k, v_ in m.items() if k != "hud"}) for b, w_, m in keys[:n]], 40, SMALL)
            if c.end < (q.box[1] if side == "right" else v.box[1]) - 6:
                break
            s.undo(was)
    else:
        with s.el("quick", "left", MX, yy + 10, 300, 160):
            for i, (b, n, m) in enumerate(keys):
                s.key(b, MX, yy + 14 + i * 56, 46, n, **m)


@screen("orders_wheel", "Orders wheel", "any", "standing-order/renders/21_combat.png", about="Hold Y, point with the right stick, let go. The fight goes on at a quarter of its speed while the wheel is open. The mouse points the same way, and 1 to 8 give an order at once.",
        directions={f"order_{i}": dict(left=f"order_{(i - 2) % 8 + 1}", right=f"order_{i % 8 + 1}", up="order_1", down="order_5") for i in range(1, 9)})
def _(s):
    s.ground(.7)
    f = 1 if not s.big else 1.22
    x, y, r0, r1 = (W / 2 if not s.big else 1240), 540, 150 * f, 390 * f
    o = [("actions/evade", "Evasive course"), ("actions/power", "Power to shields"), ("actions/repair", "Repair the drive"), ("actions/jump", "Charge the jump"), ("actions/hail", "Hail them"), ("actions/beam_over", "Bring the team back"), ("systems/torpedo", "Hold the torpedoes"), ("actions/follow", "Keep this distance")]
    chosen = 3
    for i, (k, n) in enumerate(o):
        a = -90 + i * 45
        p = lambda r, g: f"{x + r * math.cos(math.radians(g)):.1f} {y + r * math.sin(math.radians(g)):.1f}"
        rm = (r0 + r1) / 2 + 6
        mx, my = x + rm * math.cos(math.radians(a)), y + rm * math.sin(math.radians(a))
        with s.el(f"order_{i + 1}", "center", mx - 100, my - 70, 200, 140, data=dict(name=("orders[].name", n)), item=dict(focus=i == chosen, press="Let go to give this order", go="jump" if i == 3 else "hailing" if i == 4 else None)):
            g = 1.2
            s.put(f'<path class="plate" d="M{p(r0, a - 22.5 + g * 2)}A{r0} {r0} 0 0 1 {p(r0, a + 22.5 - g * 2)}L{p(r1, a + 22.5 - g)}A{r1} {r1} 0 0 0 {p(r1, a - 22.5 + g)}z" fill="{INK}" fill-opacity=".92"/>')
            z = s.z(28) if s.k < 1.5 else 38
            ls = wrap(s._(n), z, 186 * f, True)
            fit = 196 * f
            z2 = min([z] + [z * fit / max(1, width(l, z, True)) for l in ls])
            if z2 < z * .8:
                s.note("wheel word too long:", n)
            ic = 46 * f
            top = my - (ic + len(ls) * z2 * 1.1) / 2
            s.icon(k, mx - ic / 2, top, ic)
            for j, l in enumerate(ls):
                s.t(mx, top + ic + z2 * (1 + 1.1 * j), Done(l), z2, bold=True, at="middle")
    with s.el("chosen", "center", x - 130, y - 90, 260, 180, data=dict(name=("order.name", "Charge the jump"), cost=("human_ship.values.jump_charge_s", uv["jump_charge_s"]))):
        s.circle(x, y, r0 - 8, INK, op=.92)
        s.t(x, y + s.z(TITLE) * .1, s._("{} s", uv["jump_charge_s"]), s.z(TITLE), bold=True, at="middle")
        s.t(x, y + s.z(TITLE) * .1 + s.z(SMALL) * 1.3, "to charge", s.z(SMALL), SOFT, at="middle", fit=r0 * 1.7)
    w = 420 if not s.big else 560
    side = (W - MX - w, MX)
    with s.panel("tells", "center" if not s.big else "left", side[0] if not s.big else MX, y if not s.big else 560, w, grow="both" if not s.big else "down", op=.82, about="What the order means, before it is given") as p:
        p.para("Charge the jump", STRONG, bold=True).para("A held ship can't jump. Stay more than 1,500 m away from her until the drive is charged.").tag("Shields hold at 60% meanwhile")
    with s.panel("how", "center" if not s.big else "left", MX, y if not s.big else 530, 380 if not s.big else w, grow="both" if not s.big else "up", op=.82) as p:
        for b, n, m in (("rs_move", "Point", dict(keys=dict(rs_move="mouse_move"))), ("y", "Let go to order", dict(keys=dict(y="key_tab"), go="combat")), ("b", "Nothing", dict(go="combat"))):
            p.keys([(b, n, m)], 50, BODY)


@screen("docking", "Docking", "third person", "long-winter/renders/18_station_berth.png", about="Two collars have to meet face to face. The picture steps back except where the collars are; one sentence says what to do next, and the numbers stand beside it.")
def _(s):
    f = 1.24 if not s.big else 1.1
    x, y = W / 2, 436 if not s.big else 400
    R_ = 176 * f
    with s.el("scrim", "center", 0, 0, W, H, "ground", about="Darkens the station, so that only the collars are bright"):
        r = R_ + 40
        s.path(f"M{-W} {-H}H{2 * W}V{2 * H}H{-W}zM{x - r} {y}a{r} {r} 0 1 0 {2 * r} 0a{r} {r} 0 1 0 {-2 * r} 0z", INK, op=1, rule="evenodd", cls="scrim")
    off = (34, -22)
    with s.el("collar", "center", x - R_ - 30, y - R_ - 30, 2 * R_ + 60, 2 * R_ + 60, "world", dict(port=("station.port", "Port_01"), size=("port.size", "Small, 2.4 m")), "Their collar, with its 12 bolts, as the camera in our own port sees it"):
        s.circle(x, y, R_, INK, None, op=.78)
        s.circle(x, y, R_, "none", TEXT, 7)
        s.circle(x, y, 118 * f, "none", TEXT, 4)
        for i in range(12):
            a = math.radians(15 + 30 * i)
            s.circle(x + 147 * f * math.cos(a), y + 147 * f * math.sin(a), 8, SOFT)
        s.path(f"M{x - 14} {y}h28M{x} {y - 14}v28", "none", TEXT, 5)
    with s.el("our_collar", "center", x + off[0] * f - 120 * f, y + off[1] * f - 120 * f, 240 * f, 240 * f, "world", dict(sideways=("dock.offset_m[0]", .34), up=("dock.offset_m[1]", .22), turned=("dock.turned_deg", 4)), "Our own collar. Lay it over theirs.", live="collar"):
        cx, cy = x + off[0] * f, y + off[1] * f
        s.circle(cx, cy, 118 * f, "none", INK, 16)
        s.circle(cx, cy, 118 * f, "none", OWN, 9)
        s.path(f"M{cx - 26} {cy}h52M{cx} {cy - 26}v52", "none", OWN, 7, hud=True)
        a = math.radians(-90 + 4)
        s.path(f"M{cx + 118 * f * math.cos(a)} {cy + 118 * f * math.sin(a)}l14 -32h-28z", OWN, INK, 3)
    s.foot([("ls_move", "Turn"), ("rs_move", "Slide"), ("lb", "Roll left"), ("rb", "Roll right")], [("a", "Let the helm do it", "trade"), ("b", "Break off", "flight")], keys=dict(a="key_g"))
    steps = (("Permission", "done"), ("Line up", "now"), ("Port out", ""), ("Contact", ""), ("Air is equal", ""))
    with s.el("steps", "top", MX, MY - 4, W - 2 * MX, 84, data=dict(step=("dock.step", 2), steps=("dock.steps[]", [n for n, _ in steps]))) as box:
        if s.big:
            t = s._("Step {} of {}", 2, 5) + ": " + s._("Line up")
            z = s.z(BODY)
            s.plate(MX, MY - 14, width(t, z, True) + 48, z * 1.9, .95)
            s.t(MX + 24, MY - 14 + z * 1.28, Done(t), z, bold=True)
        else:
            z = BODY
            full = lambda z: sum(width(s._(n), z * (1.2 if k == "now" else 1), k == "now") + 48 for n, k in steps)
            z *= min(1, (W - 2 * MX - 80 - 4 * 24) / full(z))
            gap = (W - 2 * MX - 80 - full(z)) / 4
            s.plate(MX, MY - 4, W - 2 * MX, 84, .95)
            px = MX + 40
            for i, (n, k) in enumerate(steps):
                zz = z * (1.2 if k == "now" else 1)
                w = width(s._(n), zz, k == "now") + 48
                if k == "done":
                    s.icon("menu/check", px, MY + 20, 34, OWN, cls="")
                else:
                    s.t(px + 12, MY + 49, str(i + 1), STRONG, TEXT if k else SOFT, True, "middle")
                s.t(px + 48, MY + 49, n, zz, TEXT if k else SOFT, k == "now")
                if k == "now":
                    s.rect(px, MY + 72, w, 8, TEXT)
                px += w + gap
    wide = 1040 if not s.big else W - 2 * MX - 832
    with s.panel("next", "bottom", W / 2 - wide / 2, s.bottom, wide, grow="up", op=.95, pad=22, data=dict(words=("dock.next", "Slide left 0.34 m and down 0.22 m"), says=("hallin.hail.friendly", HAIL("hallin")["friendly"])), about="The one thing to do now, in words. It changes only when it has to.") as p:
        p.para(s._("Slide left {} m and down {} m", "0.34", "0.22"), HEAD if not s.big else STRONG, TEXT, True, at="middle")
        p.para(s._("Then roll left {}°", 4), BODY, SOFT, at="middle")
    w = 400 if not s.big else 400
    checks = (("Sideways", "0.34 m", False), ("Up, down", "0.22 m", False), ("Angle", "1.2°", True), ("Turned by", "4.0°", False))
    yy, way = (y, "both") if not s.big else (MY + 84, "down")
    with s.panel("offsets", "left", MX, yy, w, grow=way, op=.95, pad=24, data=dict(sideways=("dock.offset_m[0]", .34), up=("dock.offset_m[1]", .22), angle=("dock.angle_deg", 1.2), turned=("dock.turned_deg", 4), allowed=("dock.allowed", dict(m=.1, deg=2)))) as p:
        for i, (n, v, ok) in enumerate(checks):
            g = 32 * s.g
            s.icon("menu/check", p.x, p.y + 2, g, OWN, cls=f"good{i}" + ("" if ok else " off"))
            s.icon("menu/warning", p.x, p.y + 2, g, CAUTION, cls=f"bad{i}" + (" off" if ok else ""))
            p.x, p.w = p.x + g + 14, p.w - g - 14
            p.pair(n, v, cls=f"value{i}", size=BODY if not s.big else SMALL, vsize=BODY)
            p.x, p.w = p.x - g - 14, p.w + g + 14
            p.gap(6)
    with s.panel("closing", "right", W - MX - w, yy, w, grow=way, op=.95, pad=24, data=dict(distance=("dock.distance_m", 18.4), speed=("dock.closing_ms", .6), limit=("dock.limit_ms", 1))) as p:
        v = HEAD if not s.big else STRONG
        p.pair("Distance", "18.4 m", vsize=v, size=BODY if not s.big else SMALL).pair("Closing", "0.6 m/s", vsize=v, size=BODY if not s.big else SMALL, gauge=(.6, 2, 1)).para(s._("Not above {} m/s", "1.0"), SMALL, SOFT).para(s._("Contact in {} s", 31), BODY, bold=True)


@screen("orbit", "Orbit", "third person", "long-winter/home-system/renders/orbit/orbit_hallinhold.png", about="Over a world: what it is, what it does to people, and where a shuttlecraft can go down.")
def _(s):
    w_ = E["hallin_planet_3_moon_2"]
    wv = w_["values"]
    s.foot([("a", "Go down"), ("x", "Scan the place"), ("dpad_updown", "Choose")], [("y", "Raise or lower the orbit"), ("b", "Leave orbit", "flight")])
    w = 640 if not s.big else 820
    with s.panel("world", "top left", MX, MY - 4, w, most=s.bottom - MY, data=dict(name=("hallin_planet_3_moon_2.name", w_["name"]), short=("hallin_planet_3_moon_2.short", w_["short"]), gravity=("values.gravity_g", wv["gravity_g"]), temperature=("values.temperature_c", wv["temperature_c"]), air=("values.air", wv["air"]), day=("values.day_hours", wv["day_hours"]))) as p:
        p.title(w_["name"], s._("Ice moon of {}", E["hallin_planet_3"]["name"]), "map/world_ice")
        for k, n, v, ok in (("systems/life_support", "Air", "You can breathe it", True), ("systems/heat", "Outside", s._("−{} °C. Dress for it", abs(wv["temperature_c"])), False), ("systems/gravity", "Gravity", f"{wv['gravity_g']:.2f} g", True), ("menu/time", "Day and night", f"{num(wv['day_hours'])} h", True)):
            p.pair(n, v, k, TEXT if ok else CAUTION, icolor=SOFT)
    if not s.big:
        with s.panel("note", "bottom left", MX, s.bottom, 900, grow="up", op=.86, data=dict(text=("hallin_planet_3_moon_2.scan.scan", w_["scan"]["scan"]))) as p:
            p.para("Joon, sciences", SMALL, OWN, True).para(w_["scan"]["scan"])
    x, w = W - MX - w, w
    with s.panel("height", "top right", x, MY - 4, w, data=dict(height=("orbit.height_km", 420), air_top=("world.air_top_km", 160), period=("orbit.period_min", 128)), about="Height above the ground, with the mark at which the air begins") as p:
        p.pair("Height", "420 km", vsize=HEAD, gauge=(420, 1000, 160)).para(s._("Air begins at {} km. Once round: {} min", 160, 128), SMALL, SOFT)
    top = p.end
    with s.panel("shuttle", "bottom right", x, s.bottom, w, grow="up", data=dict(name=("human_shuttle.name", E["human_shuttle"]["name"]), seats=("human_shuttle.values.crew.most", E["human_shuttle"]["values"]["crew"]["most"]), down=("landing.minutes", 11))) as p:
        p.title(E["human_shuttle"]["name"], s._("Room for {}. Fueled. {} min down", E["human_shuttle"]["values"]["crew"]["most"], 11), "kinds/shuttlecraft", size=BODY)
    low = p.box[1]
    with s.panel("places_title", "right", x, top + 14, w, pad=14) as p:
        p.para("Where to go down", STRONG, bold=True)
    cap = E["hallin_capital"]
    rows = [dict(id=k, icon=ic, title=n, sub=sub, focus=i == 0, press="Send the shuttlecraft", go="dialogue" if i == 0 else None) for i, (k, ic, n, sub) in enumerate((("first_hearth", "kinds/capital", cap["name"], "Capital. 95,000 people. Landing field open"), ("long_lamp", "map/monument", cap["values"]["landmarks"][0]["name"], "Where tonight's calls are read out"),
            ("unlit_town", "map/ruin", "An unlit town", "No answer. Nobody there will tell you why"), ("drive_field", "map/outpost", "Warm crack, north", "Thin ice. Hold 2 m above it")))]
    s.list("places", rows, x, p.end + 4, w, low - p.end - 18, "right", op=.9, least=96, rule=False)


def jump_panels(s, cw, days, h):
    with s.panel("charge", "bottom right", W - MX - cw, s.bottom, cw, h=h, grow="up", data=dict(now=("jump.charged_s", 14), full=("human_ship.values.jump_charge_s", uv["jump_charge_s"])), live="charge") as p:
        p.pair("Jump drive", s._("{} s left", 6), "systems/jump_drive", vsize=HEAD, gauge=(14, uv["jump_charge_s"]), h=20, icolor=TEXT).para("Shields hold at 60% while it charges", SMALL)
    w = W - 2 * MX - cw - 24
    with s.panel("ready", "bottom left", MX, s.bottom, w, h=h, grow="up", data=dict(checks=("jump.checks[]", ["aboard", "cargo", "course", "held"]))) as q:
        rows = (("Aboard", s._("{} of {}", 310, 310), 1), ("Cargo", "Secured", 1), ("Fuel", s._("{} of {} ly left after", 173, uv["range_ly"]), 1), ("Course", s._("{}° off. Turn left", "2.1"), 0))
        if s.big:
            for n, v, ok in rows:
                q.pair(n, v, "menu/check" if ok else "menu/warning", TEXT if ok else CAUTION, icolor=OWN if ok else CAUTION, size=SMALL)
        else:
            x, w2, y0 = q.x, q.w / 2 - 20, q.y
            for c in (0, 1):
                q.x, q.w, q.y = x + c * (w2 + 40), w2, y0
                for n, v, ok in rows[c::2]:
                    q.row(n, None, SOFT, SMALL)
                    q.y -= 10
                    q.row(v, "menu/check" if ok else "menu/warning", TEXT if ok else CAUTION, bold=True, icolor=OWN if ok else CAUTION)
    return p, q


@screen("jump", "Travel between stars", "third person", CR + "66_view_science.png", about="Where to, how long, what it costs, and what still stands in the way. Then one button.")
def _(s):
    a, b = E["human_system"], E["hallin_system"]
    d = math.dist(a["values"]["position_ly"], b["values"]["position_ly"])
    days = d / uv["speed_ly_day"]
    s.foot([("ls_move", "Turn to the course"), ("a", "Jump when ready", "docking")], [("view", "Star map", "star_map"), ("b", "Cancel", "flight")], keys=dict(a="key_j", view="key_m"))
    cw = 560 if not s.big else 700
    was = s.mark()
    p, q = jump_panels(s, cw, days, 0)
    s.undo(was)
    p, q = jump_panels(s, cw, days, max(p.box[3], q.box[3]))
    top = min(p.box[1], q.box[1]) - 24
    h = 150 * s.g
    with s.el("route", "bottom", MX, top - h, W - 2 * MX, h, data=dict(start=("human_system.name", a["name"]), end=("hallin_system.name", b["name"]), distance=("distance_ly", round(d, 1)), days=("distance / human_ship.values.speed_ly_day", round(days)))):
        y = top - h
        s.plate(MX, y, W - 2 * MX, h)
        m, z, sm, ic = y + h / 2, s.z(STRONG), s.z(SMALL), 48 * s.g
        lw = max(width(s._(a["name"]), z, True), width(s._("You are here"), sm))
        rw = max(width(s._(b["name"]), z, True), width(s._("Ion storms"), sm, True))
        s.icon("map/you", MX + 28, m - ic / 2, ic)
        s.t(MX + 46 + ic, m - 4, a["name"], z, bold=True)
        s.t(MX + 46 + ic, m + sm * 1.2, "You are here", sm, SOFT)
        xr = W - MX - 28 - rw
        s.t(xr, m - 4, b["name"], z, bold=True)
        s.t(xr, m + sm * 1.2, "Ion storms", sm, CAUTION, True)
        s.icon("map/destination", xr - 18 - ic, m - ic / 2, ic)
        x0, x1 = MX + 46 + ic + lw + 50, xr - 18 - ic - 36
        s.line(x0, m, x1, m, TEXT, 4)
        for i in range(int(days) + 1):
            px = x0 + (x1 - x0) * i / days
            t = 16 if i % 7 == 0 else 7
            s.line(px, m - t, px, m + t, TEXT, 3)
        s.t((x0 + x1) / 2, m - 28 - sm * .1, s._("{} light-years, {} days", num(d), round(days)), s.z(BODY), bold=True, at="middle", fit=x1 - x0 + 40)
        if not s.big:
            for k in (1, 2, 3):
                s.t(x0 + (x1 - x0) * 7 * k / days, m + 24 + sm, s._("Week {}", k), sm, SOFT, at="middle")
    yy = 300 if not s.big else 180
    nose(s, (-70, -6), yy)
    with s.el("course", "center", W / 2 - 460, yy - 50, 280, 90, "world", about="Turn until the nose is on this ring"):
        nw = width(s._(b["name"]), s.z(BODY), True)
        s.plate(W / 2 - 300 - nw, yy - 12 - 27 * s.k, nw + 32, 54 * s.k, .82)
        s.circle(W / 2 - 230, yy - 12, 34, "none", OWN, 5, hud=True)
        s.t(W / 2 - 284, yy - 12 + s.z(BODY) * .36, b["name"], s.z(BODY), OWN, True, "end")


# ==================================================================== finding out
@screen("scan_result", "Scan result", "any", "long-winter/renders/33_derelict.png", about="Three steps, each one earned: what anybody sees, what a scan finds, what study understands.")
def _(s):
    e = E["hallin_derelict"]
    w = 600 if not s.big else 820
    x = W - MX - w
    s.foot([("a", "Go aboard", "away_team"), ("y", "Add to the quest log", "quest_log")], [("x", "Scan again"), ("b", "Close", "flight")], keys=dict(x="key_v"))
    for i, ((x0, y0), (x1, y1), words, sub) in enumerate((((1120, 520), (850, 300), "Lost section", "Torn open from outside"), ((560, 520), (330, 800), "Rescue lock", "Still on standby"), ((690, 420), (430, 190), "Lamp housing", "Burned eleven years"))):
        if s.big and i == 0:
            continue
        z, q = s.z(BODY), s.z(SMALL)
        h, lw = z * 1.2 + q * 1.3 + 22, 28 + max(width(s._(words), z, True), width(s._(sub), q))
        x1 = min(x1, x - 60 - lw)
        y = min(y1, s.bottom - h) if y1 > y0 else y1 - h
        y1 = y if y1 > y0 else y1
        with s.el(f"part_{i + 1}", "left", x1 - 14, y, lw, h, "world", dict(name=("scan.parts[].name", words), state=("scan.parts[].state", sub)), "Lines point to parts of the thing itself, at its markers"):
            s.line(x0, y0, x1, y1, TEXT, 3, hud=True)
            s.circle(x0, y0, 9, TEXT, INK, 3)
            s.plate(x1 - 14, y, lw, h, .82)
            s.t(x1, y + 10 + z * .86, words, z, bold=True)
            s.t(x1, y + 10 + z * 1.2 + q * .9, sub, q)
    with s.el("side", "right", x - 28, 0, W - x + 28, H, "ground"):
        s.rect(x - 28, 0, W - x + 28, H, INK, .92, "right-stretch ground")
    with s.panel("result", "right", x, MY - 10, w, most=s.bottom - MY + 10, op=0, pad=4, data=dict(name=("hallin_derelict.name", e["name"]), years=("values.abandoned_years", e["values"]["abandoned_years"]), glance=("hallin_derelict.scan.glance", e["scan"]["glance"]), scan=("hallin_derelict.scan.scan", e["scan"]["scan"]), study=("hallin_derelict.scan.study", e["scan"]["study"]), salvage=("hallin_derelict.values.salvage", e["values"]["salvage"]))) as p:
        p.title(e["name"], s._("Hallin rescue ship, empty for {} years", e["values"]["abandoned_years"]), "kinds/derelict")
        for k, n in (("glance", "Seen"), ("scan", "Scanned"), ("study", "Studied")):
            p.tag(n, "own", BODY)
            p.y -= 6
            p.para(e["scan"][k], lead=1.28).gap(6)
        p.rule().para("Could be brought home", SMALL, SOFT)
        for g in e["values"]["salvage"]:
            p.row(E[g]["name"], use["good_group"][E[g]["values"]["group"]])


@screen("mining", "Mining", "third person", "civilian-ships/renders/14_miner_at_work.png", about="A beam too strong for the rock throws it away as dust. The mark on the gauge is where it breaks clean.")
def _(s):
    rock = E["asteroid_metal_2"]
    s.foot([("rt", "Pull further for more"), ("lt", "Draw pieces in"), ("rs_move", "Aim")], [("x", "Find the next vein"), ("b", "Stop", "flight")], keys=dict(rt="mouse_left", lt="mouse_right", rs_move="mouse_move", x="key_v"))
    w = 540 if not s.big else 800
    with s.panel("rock", "top left", MX, MY - 4, w, data=dict(name=("asteroid_metal_2.name", rock["name"]), materials=("values.materials", rock["values"]["materials"]))) as p:
        p.title(rock["name"], s._("Metal, {} m. How rich it is in", num(max(rock["size_m"].values()))), "kinds/asteroid", size=STRONG, isize=52)
        for k, v in rock["values"]["materials"].items():
            price = E[k]["values"]["price"]
            p.pair(E[k]["name"], s._("{} marks/kg", num(price, 2 if price < 10 else 0)), "materials/" + k, lcolor=TEXT, bold=False, gauge=(v, 1), icolor=TEXT)
    w = 520 if not s.big else 800
    with s.panel("hold", "top right", W - MX - w, MY - 4, w, data=dict(hold_t=("ship.cargo_t", 1260), hold_full=("human_ship.values.cargo_t", uv["cargo_t"]), worth=("haul.marks", round(84000 * E["material_iron"]["values"]["price"])))) as p:
        p.pair("Hold", s._("{} of {}", num(1260), f"{num(uv['cargo_t'])} t"), "systems/cargo_hold", gauge=(1260, uv["cargo_t"]), icolor=TEXT).pair("This rock so far", "84 t").pair("Worth", s._("{} marks", num(84000 * E["material_iron"]["values"]["price"])))
    w = 860 if not s.big else 1200
    with s.panel("beam_power", "bottom", W / 2 - w / 2, s.bottom, w, grow="up", data=dict(power=("beam.power", .58), clean=("material.hardness", .66), heat=("beam.heat", .4)), about="Power of the mining beam. Between the two marks the rock breaks clean.", live="power") as p:
        p.pair("Beam power", "58%", vsize=STRONG)
        x, y = p.x, p.y + 10
        s.rect(x, y, p.w, 28, LINE, .55)
        s.rect(x + p.w * .55, y - 10, p.w * .2, 48, OWN, .35)
        s.rect(x, y, p.w * .58, 28, TEXT)
        for q in (.55, .75):
            s.line(x + p.w * q, y - 10, x + p.w * q, y + 38, OWN, 5)
        z = s.z(SMALL)
        p.gap(50 + z)
        s.t(x + p.w * .65, p.y + 6, "Breaks clean", z, OWN, True, "middle", fit=p.w * .34)
        s.t(x, p.y + 6, "Only warms it", z, SOFT, fit=p.w * .44)
        s.t(x + p.w, p.y + 6, "Dust", z, CAUTION, True, "end", fit=p.w * .16)
        p.gap(12)


# ==================================================================== talking
def choices(s, rows, words, who, script=None, top=0, size=42):
    """Words of somebody, and below them what can be answered. The words stand above the answers and never cover a face."""
    w = 1200 if not s.big else 1500
    made = [dict(id=f"answer_{i + 1}", icon="dialogue/" + k, title=text, sub=cost, focus=i == 0, press="Say this", go=go, data=dict(text=("dialogue.answers[].text", text), means=("dialogue.answers[].means", cost))) for i, (k, text, cost, go) in enumerate(rows)]
    size = size if not s.big else min(size, 38)
    ls = wrap(s._(words), s.z(size), w, True)
    th = s.z(BODY) * 1.5 + len(ls) * s.z(size) * 1.22 + (s.z(BODY) * 1.5 if script else 0) + 10
    y = s.list("answers", made, W / 2 - w / 2, s.bottom, w, s.bottom - max(top, H * .28) - th - 20, "center", op=.92, least=88, size=32, rule=False, grow="up")
    low = min(e["_box"][1] for e in s.elements if e["name"] == "answer_1")
    with s.el("words", "center", W / 2 - w / 2, low - th - 14, w, th, data=dict(speaker=("line.speaker", who), text=("line.text", words))):
        yy = low - th - 14 + s.z(BODY)
        s.t(W / 2, yy, who, s.z(BODY), SOFT, True, "middle")
        for l in ls:
            yy += s.z(size) * 1.22
            s.t(W / 2, yy, Done(l), s.z(size), bold=True, at="middle")
        if script:
            s.put(f'<text class="script" x="{W / 2}" y="{yy + s.z(BODY) * 1.5:.0f}" font-size="{s.z(30):.0f}" fill="{COLOR(script[0])}" text-anchor="middle" font-family="Script Stelk">{script[1]}</text>')
    return low - th - 14


@screen("hailing", "Hailing", "third person", "standing-order/renders/1_hero.png", about="A call between ships. Their writing runs under their words until the translator has it. Weapons and shields can still be reached.")
def _(s):
    s.fade(300, 470, .93)
    s.foot([("a", "Say it"), ("y", "Ask the crew"), ("x", "Mute them")], [("b", "End the call", "flight")])
    w = 560 if not s.big else 780
    with s.panel("caller", "top left", MX, MY - 4, w, data=dict(ship=("stelk_ship.name", THEM["name"]), culture=("stelk.name", E["stelk"]["name"]), stance=("human.relations.stelk", "rival"), why=("star-map.json", "humans shelter the Directorate's runaways, and it calls that theft"), distance=("target.distance_m", 2600))) as p:
        p.title(THEM["name"], "Directorate", "emblems/stelk", COLOR("stelk"), size=STRONG, isize=80)
        p.row("Rival. A cold peace", "status/wary", bold=True)
        if not s.big:
            p.row("Their shields are up", "systems/shield").row(s._("{} m. Their tractor reaches {}", num(2600), num(1500)), "menu/distance", size=SMALL)
    if not s.big:
        with s.panel("crew_word", "right", W - MX - 560, MY - 4, 560, data=dict(speaker=("crew.advice.who", "Ines"), text=("crew.advice.text", "Ten tractor emitters. Keep outside 1,500 m."))) as q:
            q.para("Ines, tactical", SMALL, OWN, True).para("Ten tractor emitters. Whatever you say, say it from more than 1,500 m.")
    top = choices(s, (("ask", "“Which documents, and for whom?”", "Buys time. The jump drive is charging: 11 s", "dialogue"), ("refuse", "“We carry medicine to a hospital. We won't stop.”", "True. They will call it a violation", "combat"),
                      ("offer", "“Send one inspector, unarmed. We'll hold here.”", "They may find the two people in our guest cabins", "dialogue")), HAIL("stelk")["wary"], "Presiding Registrar", ("stelk", "prepare your documents"), p.end + 10)


@screen("dialogue", "Dialogue", "first person", CR + "10_crew_face.png", about="Face to face. The face stays free: words stand below it and never cover it.")
def _(s):
    s.fade(350, 560, .93)
    s.foot([("a", "Say it"), ("x", "Hear it again"), ("y", "What was said")], [("b", "Leave", "first_person")])
    w = 420 * s.g
    with s.panel("trust", "top right", W - MX - w, MY - 4, w, data=dict(person=("person.name", "The captain"), trust=("person.trust", 72)), about="The mark is where the captain tells you things that are not in the record") as p:
        p.pair("Trusts you", "72", vsize=STRONG, gauge=(72, 100, 60))
    choices(s, (("say", "“The truth. They asked for shelter and we gave it.”", "The crew will remember it. So will the Directorate", "hailing"), ("consult", "“Let them decide. Ask the two of them first.”", "Takes 4 minutes", "hailing"),
                ("science", "“Their own record needs two signatures. Ask for the second.”", "You know this because you studied Central Registry", "hailing")), "Two people in our guest cabins wouldn't sign a page, and the Directorate wants them for it. What do I tell it?", "The captain", None, 420, 36)


# ==================================================================== goods
@screen("trade", "Trade", "menu", "compound-interest/renders/22_bay.png", about="What it costs here and elsewhere, who wants it, who forbids it, and whether it fits. Left and right set the amount.")
def _(s):
    s.ground(.9)
    s.foot([("a", "Buy"), ("dpad_leftright", "Amount"), ("x", "Ten at a time"), ("y", "Ask about it", "dialogue")], [("b", "Leave", "first_person")])
    s.head(E["ombrey_station"]["name"], s._("Your account: {} marks", num(148200)))
    goods = ["good_fever_medicine", "good_contract_seal", "good_field_coil", "good_antique", "good_medical_kit", "good_engine_part", "good_torpedo_body", "good_reference_clock"]
    stock = [2400, 30, 4, 11, 320, 65, 24, 9]
    w = 920 if not s.big else 940
    y = s.chips(["Buy", "Sell"], 0, MX, s.top, w * .5)
    for t, at in (("in stock", .74), ("marks", 1)):
        s.t(MX + w * at - 24, y - 26 - 20 * s.g + s.z(SMALL) * .35, t, s.z(SMALL), SOFT, at="end")
    price = lambda g: E[g]["values"]["price"] * (.8 if "ombrey" in E[g]["values"]["made_by"] else 1.3 if "ombrey" in E[g]["values"]["wanted_by"] else 1)
    rows = []
    for i, g in enumerate(goods):
        e, v = E[g], E[g]["values"]
        rows.append(dict(id=g, icon=use["good_group"][v["group"]], title=e["name"], tail=use["danger"][v["danger"]] if v["danger"] != "none" else None, mid=num(stock[i]), mid_right=True, value=num(price(g)), focus=i == 0, press="Buy the amount", also=dict(left="one fewer", right="one more"),
                         data=dict(name=(g + ".name", e["name"]), price=(g + ".values.price × place", round(price(g), 1)), stock=("shop.stock", stock[i]))))
    s.list("goods", rows, MX, y, w, s.bottom - y, least=76, mid=.74)
    e = E[goods[0]]
    v = e["values"]
    x = MX + w + 40
    w = W - MX - x
    n = 800
    with s.panel("bill", "center", x, s.bottom, w, grow="up", op=.96, data=dict(amount=("order.amount", n), cost=("order.cost", n * price(goods[0])), room=("order.volume_m3", n * v["volume_m3"]), cold=("ship.cold_room_m3", 40))) as p:
        z, ic = s.z(50 if not s.big else 40), 52 * s.g
        xx = s.key("dpad_left", p.x, p.y, ic) + 18
        xx = s.t(xx, p.y + ic / 2 + z * .35, num(n), z, bold=True) + 18
        s.key("dpad_right", xx, p.y, ic)
        total = s._("{} marks", num(n * price(goods[0])))
        zz = s.z(HEAD if not s.big else STRONG)
        if xx + ic + 30 + width(total, zz, True) < p.x + p.w:
            s.t(p.x + p.w, p.y + ic / 2 + zz * .35, total, zz, bold=True, at="end")
            p.gap(ic + 22)
        else:
            p.gap(ic + 16).pair("Together", total)
        p.pair("Cold room", s._("{} m³ still free", 27), gauge=(12 + n * v["volume_m3"], 40))
        p.tag("The Houses guarantee this lot", "own", BODY if not s.big else SMALL)
    with s.panel("details", "center", x, s.top, w, most=p.box[1] - 20 - s.top, op=.96, data=dict(name=(goods[0] + ".name", e["name"]), long=(goods[0] + ".long", e["long"]), wanted_by=("values.wanted_by", v["wanted_by"]), banned_by=("values.banned_by", v["banned_by"]), why=("values.why_banned", v.get("why_banned")))) as p:
        p.title(e["name"]).para(e["long"]).rule()
        for key, n_, c, f, ic in (("wanted_by", "Wanted by", OWN, 1.3, "status/wanted"), ("banned_by", "Banned by", CAUTION, 2.5, "status/banned")):
            m, y = 46 * s.g, p.y
            p.pair(n_, s._("{} marks", num(v["price"] * f)), ic, lcolor=SOFT if c == OWN else CAUTION, icolor=c)
            x0 = p.x + 58 * s.g
            beside = x0 + width(s._(n_), s.z(BODY)) + 24
            if beside + len(v[key]) * (m + 14) + width(s._("{} marks", num(v["price"] * f)), s.z(BODY), True) < p.x + p.w - 10:
                x0, y = beside, y - 4
                p.gap(4)
            else:
                y = p.y - 4
                p.gap(m + 12)
            for j, cu in enumerate(v[key]):
                s.icon("emblems/" + cu, x0 + j * (m + 14), y, m, COLOR(cu), cls="")
        p.para(v.get("why_banned", ""), SMALL, SOFT)


@screen("cargo", "Cargo and inventory", "menu", CR + "7_hangar_inside.png", about="One list for the hold, one for what a person carries. Each place shows how full it is.")
def _(s):
    s.ground(.9)
    s.foot([("a", "Move or use", "container"), ("x", "Throw out"), ("y", "Sort")], [("b", "Close", "first_person")])
    s.head("Cargo", tabs=TABS, here="Cargo")
    have = (("good_fever_medicine", 800, "Cold room"), ("good_medical_kit", 60, "Hold 2"), ("material_iron", 84000, "Hold 1"), ("material_platinum", 310, "Strongroom"), ("good_heat_pack", 2000, "Hold 2"), ("good_star_chart", 14, "Bridge"), ("good_tinned_food", 9300, "Hold 2"), ("good_hull_plate", 22, "Hold 1"))
    w = 1010 if not s.big else 980
    y = s.chips(["Ship's hold", "With you", "Shuttlecraft"], 0, MX, s.top, w)
    rows = []
    for i, (g, n, where) in enumerate(have):
        e, v = E[g], E[g]["values"]
        unit = {"kilogram": "kg"}.get(v["unit"], "")
        rows.append(dict(id=g, icon="materials/" + g if g in icons.MATERIAL else use["good_group"][v["group"]], title=e["name"], mid=where, value=f"{num(n / 1000)} t" if unit and n >= 10000 else f"{num(n)} {unit}".strip(), focus=i == 0, press="Move or use", also=dict(x="Throw out", y="Sort"),
                         data=dict(name=(g + ".name", e["name"]), amount=("cargo[].amount", n), place=("cargo[].place", where))))
    s.list("things", rows, MX, y, w, s.bottom - y, least=76, mid=.56)
    x = MX + w + 40
    w = W - MX - x
    e = E["good_fever_medicine"]
    with s.panel("room", "center", x, s.bottom, w, grow="up", op=.96, data=dict(mass=("ship.cargo_t", 1344), most=("human_ship.values.cargo_t", uv["cargo_t"]))) as p:
        for n, a, b, unit, c in (("Mass", 1344, uv["cargo_t"], "t", TEXT), ("Cold room", 12.8, 40, "m³", TEXT), ("Strongroom", .9, 1, "m³", CAUTION)):
            p.pair(n, s._("{} of {}", num(a, 1 if a % 1 else 0), f"{num(b)} {unit}"), color=c, gauge=(a, b), size=BODY if not s.big else SMALL)
        if not s.big:
            p.para("A full hold turns and brakes slower", SMALL, SOFT)
    with s.panel("details", "center", x, s.top, w, most=p.box[1] - 20 - s.top, op=.96, data=dict(name=("good_fever_medicine.name", e["name"]), look=("good_fever_medicine.look", e.get("look")))) as p:
        p.title(e["name"]).tag("Keep cold. Spoils in 6 h outside", "caution", BODY).row("For the wards at Near Shelter", "quests/quest").para(e["short"] + " " + e["long"])


# ==================================================================== map, quests, ship, crew
@screen("star_map", "Star map", "menu", None, about="Real positions in light-years. Turn and tilt it with the right stick; stems show height above or below the plane. The left stick snaps to the nearest star.")
def _(s):
    with s.el("space", "center", 0, 0, W, H, "ground"):
        s.rect(0, 0, W, H, "#05090E", 1, "stretch")
        s.put(f'<image href="{{root}}shared/sky/galaxy_band.png" x="0" y="0" width="{W}" height="{H}" opacity=".16" preserveAspectRatio="xMidYMid slice"/>')
    s.foot([("a", "Set a course"), ("x", "Worlds", "orbit"), ("y", "What to show")], [("rs_move", "Turn the map"), ("lt", "Farther"), ("rt", "Closer"), ("b", "Close", "first_person")], keys=dict(rs_move="mouse_move"))
    s.head("Star map", tabs=TABS, here="Map")
    dw = 554 if not s.big else 640
    right, top, low = W - MX - dw - 40, s.top, s.bottom
    k = 11.0 * (right - MX) / 1130
    turn, tilt, ox, oy = math.radians(-20), .72 * (low - top) / 770, MX + (right - MX) * .51, (top + low) / 2 + 10

    def at(p, flat=False):
        x, y, z = p
        u, v = x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)
        return ox + u * k, oy - v * k * tilt - (0 if flat else z * k * .8)
    sys_ = {e["culture"]: e for e in E.values() if e["kind"] == "system"}
    home = E["human"]["values"]["relations"]
    size = s.z(28) if not s.big else 32 + (s.k - 1.25) * 16
    taken = []
    with s.el("grid", "center", MX, top, right - MX, low - top, "world", dict(range_ly=("human_ship.values.range_ly", uv["range_ly"]))):
        for r in (20, 40, 60):
            pts = [at((r * math.cos(a / 60 * math.tau), r * math.sin(a / 60 * math.tau), 0)) for a in range(61)]
            pts = [(a, b) for a, b in pts if MX < a < right and top < b < low]
            d = ""
            for i, (a, b) in enumerate(pts):
                d += ("M" if i == 0 or math.dist(pts[i - 1], (a, b)) > 90 else "L") + f"{a:.0f} {b:.0f}"
            s.path(d, "none", LINE, 1.5, op=.6)
            px, py = at((r * math.cos(-1.9), r * math.sin(-1.9), 0))
            if MX + 40 < px < right and top + 20 < py < low and (r > 20 or not s.big):
                s.t(px, py - 6, f"{r} ly", SMALL, SOFT, at="middle")
                taken.append((px - 34, py - 32, 68, 32))
    a, b = at(sys_["human"]["values"]["position_ly"]), at(sys_["hallin"]["values"]["position_ly"])
    with s.el("course", "center", min(a[0], b[0]), min(a[1], b[1]), 200, 200, "world", dict(course=("course[]", ["human_system", "hallin_system"]))):
        s.line(*a, *b, TEXT, 5)
    order = sorted(sys_.items(), key=lambda q: (q[0] != "hallin", q[0] != "human"))
    for c, e in order:
        p = e["values"]["position_ly"]
        (x, y), (fx, fy) = at(p), at(p, True)
        st = "friendly" if c == "human" else dict(ally="friendly", trade="friendly", rival="wary", conflict="hostile").get(home.get(c, {}).get("stance"))
        st = st or ("friendly" if E[c]["values"]["opening_reputation"] >= 40 else "wary")
        away = not (MX + 40 < x < right - 30 and top + 30 < y < low - 20)
        if away:
            x, y = min(right - 30, max(MX + 30, x)), min(low - 30, max(top + 30, y))
            fx, fy = x, y
        nm = s._(e["name"] + (f", {math.dist(p, sys_['human']['values']['position_ly']):.0f} ly" if away else ""))
        bold = c in ("human", "hallin")
        tw = width(nm, size, bold) + 24 + size * .9
        best = None
        for side in (0, 1):
            for dy in (0, size * .7, -size * .7, size * 1.3, -size * 1.3, size * 2):
                bx = (x - 26 - tw if side else x + 26, y - size * .62 + dy, tw, size * 1.24)
                cost = abs(dy) * .4 + side * 6 + (1e6 if bx[0] < MX - 20 or bx[0] + tw > right + 30 else 0) + sum(max(0, min(bx[0] + tw, o[0] + o[2]) - max(bx[0], o[0])) * max(0, min(bx[1] + bx[3], o[1] + o[3]) - max(bx[1], o[1])) for o in taken)
                cost += sum(900 for cc, ee in sys_.items() if cc != c and bx[0] - 18 < at(ee["values"]["position_ly"])[0] < bx[0] + tw + 18 and bx[1] - 14 < at(ee["values"]["position_ly"])[1] < bx[1] + bx[3] + 14)
                cost += sum(900 for i in range(1, 30) if bx[0] - 6 < a[0] + (b[0] - a[0]) * i / 30 < bx[0] + tw + 6 and bx[1] < a[1] + (b[1] - a[1]) * i / 30 < bx[1] + bx[3]) if c not in ("human", "hallin") else 0
                if best is None or cost < best[0]:
                    best = (cost, side, dy, bx)
        _c, side, dy, bx = best
        plate = (min(bx[0] - 4, x - 24), min(y - 26, bx[1]), max(bx[0] + tw, x + 24) - min(bx[0] - 4, x - 24) + 2, max(y + 26, bx[1] + bx[3]) - min(y - 26, bx[1]))
        taken += [plate if c == "hallin" else bx, (x - 20, y - 20, 40, 40)]
        with s.el("star_" + c, "center", x - 30, y - 30, 60, 60, "world", dict(name=(e["id"] + ".name", e["name"]), position=(e["id"] + ".values.position_ly", p), stance=("human.relations", st)), item=dict(focus=c == "hallin", press="Set a course", go="jump" if c == "hallin" else None)):
            s.line(fx, fy, x, y, LINE, 2)
            s.plate(*plate, 0)
            s.icon("emblems/" + c, x - 17, y - 17, 34, COLOR(c), cls="t")
            ty = y + dy + size * .33
            if side:
                s.t(x - 30, ty, nm, size, TEXT, bold, "end")
                s.stance(st, x - 30 - width(nm, size, bold) - size * .86 - 10, ty - size * .76, size * .86)
            else:
                s.t(x + 30, ty, nm, size, TEXT, bold)
                s.stance(st, x + 40 + width(nm, size, bold), ty - size * .76, size * .86)
    e = sys_["hallin"]
    d = math.dist(sys_["human"]["values"]["position_ly"], e["values"]["position_ly"])
    with s.panel("details", "center", W - MX - dw, top, dw, most=low - top, op=.94, data=dict(name=("hallin_system.name", e["name"]), long=("hallin_system.long", e["long"]), star=("hallin_system.values.star.class", e["values"]["star"]["class"]), worlds=("hallin_system.values.worlds", len(e["values"]["worlds"])))) as p:
        p.title(e["name"], E["hallin"]["name"], "emblems/hallin", COLOR("hallin"))
        p.pair("Distance", s._("{} light-years", num(d))).pair("On the way", s._("{} days", round(d / uv["speed_ly_day"]))).tag("Ion storms on every lane", "caution", BODY).rule().para(e["long"])
        p.pair("Star", "Small, orange").pair("Worlds", str(len(e["values"]["worlds"]))).pair("Station", E["hallin_station"]["name"])


@screen("quest_log", "Quest log", "menu", "long-winter/renders/33_derelict.png", about="What was asked, by whom, what is at stake, and what is left to do.")
def _(s):
    s.ground(.9)
    s.foot([("a", "Follow"), ("x", "Show on the map", "star_map")], [("y", "Only open ones"), ("b", "Close", "first_person")])
    s.head("Quests", tabs=TABS, here="Quests")
    quests = (("second_call", "The second call", "Ember Reach. Followed", "quests/quest", s._("{} of {}", 2, 4)), ("medicine", "Cold chain", "Near Shelter. 19 days left", "quests/time_limit", s._("{} of {}", 1, 2)), ("two_guests", "Two guests", "Aboard", "quests/quest", s._("{} of {}", 0, 3)), ("treaty", "The treaty line", "Lantern. Go back and report", "quests/quest_ready", "Ready"),
              ("glass", "Measured twice", "Long Count", "quests/quest", s._("{} of {}", 1, 5)), ("wages", "Nine wages", "Done", "quests/quest_done", ""))
    w = 680 if not s.big else 740
    s.list("quests", [dict(id=k, icon=ic, title=n, sub=sub, value=v, vsize=BODY, vbold=False, size=STRONG, focus=i == 0, press="Follow") for i, (k, n, sub, ic, v) in enumerate(quests)], MX, s.top, w, s.bottom - s.top, least=100, size=STRONG)
    x = MX + w + 50
    d = E["hallin_derelict"]
    with s.panel("details", "center", x, s.top, W - MX - x, h=s.bottom - s.top, most=s.bottom - s.top, op=.96, pad=34, data=dict(name=("quest.name", "The second call"), asked_by=("hallin_derelict.scan.study", d["scan"]["study"]), steps=("quest.steps[]", 4))) as p:
        p.title("The second call").para(d["long"] + " " + d["scan"]["study"]).rule()
        for done, n, sub in ((1, "Go aboard Lamplighter", ""), (1, "Read the watch-keeper's note", ""), (0, "Find out who the second caller was", "The wall chart aboard has two positions on it"), (0, "Tell them that somebody was coming", "If anyone is left to tell")):
            p.row(n, "quests/objective_done" if done else "quests/objective", SOFT if done else TEXT, 32, not done, OWN if done else TEXT)
            if sub:
                p.y -= 8
                p.x, p.w = p.x + 38 * s.g + 16, p.w - 38 * s.g - 16
                p.para(sub, SMALL, SOFT)
                p.x, p.w = p.x - 38 * s.g - 16, p.w + 38 * s.g + 16
        p.rule().pair("Asked by", "The watch-keeper of Lamplighter, 97 years ago", "kinds/person", size=SMALL, icolor=SOFT).pair("Where", "Ember Reach, 4 days off the lane", "map/waypoint", size=SMALL, icolor=SOFT)


@screen("ship_status", "Ship status", "menu", None, about="The whole ship on one page: where it is hurt, who works there, and where the power goes. Left and right move power.")
def _(s):
    with s.el("space", "center", 0, 0, W, H, "ground"):
        s.rect(0, 0, W, H, INK, 1, "stretch")
    s.foot([("dpad_leftright", "Move power"), ("a", "Send a team"), ("x", "As she was built")], [("y", "Decks and rooms"), ("b", "Close", "first_person")])
    s.head("Common Resolve", tabs=TABS, here="Ship")
    sec = uv["hull"]["sections"]
    now = dict(bow=sec["bow"], port=sec["port"], starboard=410, stern=860, core=sec["core"])
    lw = 940 if not s.big else 820
    y0 = s.top
    scale = 1 if not s.big else .62
    dh = 316 * scale + 10
    with s.el("hull", "center", MX, y0, lw, dh, data=dict(sections=("ship.hull.sections", {a: round(b) for a, b in now.items()}), full=("human_ship.values.hull.sections", sec), total=("ship.hull.now", round(sum(now.values())))), about="The hull, bow to the left. Hatched is damaged."):
        s.put(HATCH)
        s.put(f'<g transform="translate({MX} {y0}) scale({scale}) translate({-MX} -210)">')
        shapes = dict(bow="M96 370L250 290V450z", core="M262 286H560V454H262z", stern="M572 300H780L810 330V410L780 440H572z", port="M262 462H560V512L520 526H300L262 500z", starboard="M262 278H560V228L520 214H300L262 240z")
        for n, d in shapes.items():
            q = now[n] / sec[n]
            c = TEXT if q > .8 else CAUTION
            s.path(d, RAISED if q > .8 else "url(#hatch)", c, 4)
        s.put("</g>")
        z = SMALL
        for n, px, py in (("bow", 200, 380), ("core", 411, 380), ("stern", 690, 380), ("port", 411, 505), ("starboard", 411, 258)):
            q = now[n] / sec[n]
            X, Y = MX + (px - MX) * scale, y0 + (py - 210) * scale
            t = Done(f"{s._(n.capitalize())} {round(q * 100)}%") if n != "bow" and not s.big else f"{round(q * 100)}%" if s.big and n != "bow" else s._("Bow") if not s.big else ""
            if not t:
                continue
            if q <= .8:
                tw = width(t, z, True) + 20
                s.rect(X - tw / 2, Y - z * 1.2, tw, z * 1.6, INK)
            s.t(X, Y, t, z, TEXT if q > .8 else CAUTION, True, "middle", fit=286 * scale)
        xx = MX + 740 * scale + 20
    with s.panel("hull_total", "center", xx, y0, MX + lw - xx, op=0, pad=0) as p:
        p.para("Hull", BODY, SOFT).para(num(sum(now.values())), HEAD, bold=True, lead=1.1)
        if not s.big:
            p.para(s._("of {}", num(uv["hull"]["strength"])), SMALL, SOFT).gap(10)
        p.para("Disabled below", SMALL, SOFT, lead=1.2).para(num(uv["hull"]["disabled_below"]), STRONG, bold=True)
    y = max(y0 + dh, p.end) + 14
    teams = (("drive", "Engines", "Running hot. Full thrust for 40 s more", s._("Team {}, {} min", 1, 6)), ("sensors", "Sensors", "Starboard side blind", s._("Team {}, {} min", 2, 14)), ("transporter", "Transporter", "Ready", ""), ("lifeboat", "Lifeboats", s._("{} of {}, {} places", 28, 28, uv["escape_places"]), ""))
    s.list("systems", [dict(id="system_" + ic, icon="systems/" + ic, title=n, sub=sub, value=v, vcolor=CAUTION, vsize=BODY, press="Send a repair team") for ic, n, sub, v in teams], MX, y, lw, s.bottom - y, least=86)
    x = MX + lw + 50
    w = W - MX - x
    split = uv["split"]
    names = dict(shield=("systems/shield", "Shields"), beams=("systems/beam", "Beams"), torpedoes=("systems/torpedo", "Torpedoes"), drive=("systems/drive", "Engines"), reach=("systems/sensors", "Sensors, tractor"), hull=("systems/hull", "Repair"))
    with s.panel("result", "center", x, s.bottom, w, grow="up", op=1, data=dict(recharge=("human_ship.values.shield.recharge_per_s", uv["shield"]["recharge_per_s"])), about="What the split does, in numbers that a captain can use") as p:
        p.pair("Shields come back", s._("{} a second", num(uv["shield"]["recharge_per_s"]))).pair("Beams deal", s._("{} a second", num(uv["beam"]["per_s_all"])))
    with s.panel("power_title", "center", x, s.top, w, op=0, pad=0, data=dict(total=("human_ship.values.power", uv["power"]))) as q:
        q.pair("Where the power goes", "100", size=STRONG, lcolor=TEXT)
    rows = [dict(id="power_" + kk, icon=ic, title=n, value=str(split[kk]), range=rng(0, 60, 2, split[kk], ""), mark=split[kk], focus=i == 0, data=dict(share=(f"ship.power.{kk}", split[kk]), built_for=(f"human_ship.values.split.{kk}", split[kk]))) for i, (kk, (ic, n)) in enumerate(names.items())]
    s.list("power", rows, x, q.end + 12, w, p.box[1] - q.end - 32, least=80, size=BODY)


@screen("crew", "Crew and playing together", "menu", CR + "12_bridge_wide.png", about="Who sits where. Any player can take any free station at any time; the crew holds what nobody takes.")
def _(s):
    s.ground(.9)
    s.foot([("a", "Sit here"), ("x", "Invite", "lobby"), ("y", "Talk to everyone")], [("b", "Close", "first_person")], keys=dict(y="key_t"))
    s.head("Crew", tabs=TABS, here="Crew")
    st = (("command", "menu/crew", "Command", "Ines", "player", "status/speaking"), ("helm", "systems/helm", "Helm", "You", "you", None), ("tactical", "systems/beam", "Tactical", "Tomas", "player", None), ("sciences", "actions/study", "Sciences", "Joon", "player", "kinds/shuttlecraft"),
          ("engineering", "systems/reactor", "Engineering", "Crew, on watch", "crew", None), ("signals", "systems/comms", "Communications", "Crew, on watch", "crew", None), ("operations", "systems/cargo_hold", "Operations", "Free", "free", None))
    w = 1010 if not s.big else 960
    s.list("stations", [dict(id="station_" + k, icon=ic, title=n, tail=tail, value=who, vbold=kind != "crew", focus=i == 0, size=32, press="Sit here" if kind in ("free", "crew") else "Ask to change places", go="first_person" if kind == "free" else None,
                             data=dict(station=("station.name", n), who=("station.player or crew", who))) for i, (k, ic, n, who, kind, tail) in enumerate(st)], MX, s.top, w, s.bottom - s.top, least=96)
    x = MX + w + 50
    w = W - MX - x
    with s.panel("aboard", "center", x, s.top, w, most=s.bottom - s.top, op=.96, data=dict(aboard=("ship.people", 310), most=("human_ship.values.crew.most", uv["crew"]["most"]), fewest=("human_ship.values.crew.fewest", uv["crew"]["fewest"]))) as p:
        p.pair("People aboard", "310", vsize=HEAD, gauge=(310, uv["crew"]["most"], uv["crew"]["fewest"]), sub=s._("Needs {}. Has room for {}", uv["crew"]["fewest"], uv["crew"]["most"]))
        for ic, n, v, c in (("status/on_watch", "On watch", "70", TEXT), ("status/wounded", "In the medical bay", "4", CAUTION), ("kinds/person", "Guests", "2", TEXT)):
            p.pair(n, v, ic, c, lcolor=TEXT)
        p.rule().pair("Playing together", s._("{} of {}", 4, 7), "menu/co_op").pair("Enemies", s._("As strong as for {}", 4)).pair("If someone leaves", "The crew takes over").tag(s._("{}: weak connection, {} ms", "Joon", 190))


# ==================================================================== playing together
@screen("invitation", "An invitation", "first person", CR + "12_bridge_wide.png", about="Comes in at the side without stopping the game. It says who, where they are, and what joining would do. It waits; nothing is accepted by accident, because the button has to be held.")
def _(s):
    with s.el("looking_at", "center", W / 2 - 4, H / 2 - 4, 8, 8, "world"):
        s.circle(W / 2, H / 2, 5, TEXT, INK, 2)
    quest(s, "The second call", "Set a course for Ember Reach", 560)
    w = 700 * s.g
    with s.panel("invitation", "right", W - MX - w, MY - 4, w, op=.94, pad=30, edge=OWN, data=dict(who=("invite.from", "Ines"), ship=("invite.ship", "Lamp Unbroken"), place=("invite.place", "Ember Reach"), ping=("invite.ms", 34))) as p:
        p.title("Ines asks you aboard", s._("{}, {}", E["amarit_ship"]["name"], "Ember Reach"), "map/player", OWN, size=STRONG)
        p.row("In a fight, with two players", "systems/beam").row("Tactical and Sciences are free", "systems/helm").row(s._("Good connection, {} ms", 34), "status/connected")
        p.rule().para("Your own ship stays in orbit, in the crew's hands.", SMALL, SOFT)
        p.keys([("a", "Hold to join", dict(keys=dict(a="key_j"), go="lobby")), ("b", "Not now", dict(go="first_person"))], 46, BODY)


@screen("lobby", "Lobby", "menu", CR + "18_station_hangar_inside.png", about="Who is here, which station each one takes, and whether they are ready. The captain starts; anyone can also join later.")
def _(s):
    s.ground(.86)
    s.foot([("a", "Ready", "loading"), ("x", "Invite"), ("y", "Change station")], [("dpad_leftright", "Next player"), ("b", "Leave", "main_menu")])
    s.head("Play together", s._("{} of {} players", 4, 7))
    w = 1060 if not s.big else 1000
    people = (("Ines", "Command", "Ready", "map/player", OWN, "status/speaking"), ("You", "Helm", "Not ready yet", "map/you", TEXT, None), ("Tomas", "Tactical", "Ready", "map/player", OWN, None), ("Joon", "Sciences", "Loading, 62%", "map/player", OWN, None), ("Free place", "Engineering", "Invite", "menu/plus", SOFT, None), ("Free place", "Communications", "Invite", "menu/plus", SOFT, None), ("Free place", "Operations", "Invite", "menu/plus", SOFT, None))
    rows = [dict(id=f"player_{i + 1}", icon=ic, icolor=c, title=n, sub=station, tail=tail, value=state, vbold=state in ("Ready",), vcolor=OWN if state == "Ready" else TEXT, focus=i == 1, press="Say that you are ready" if i == 1 else "Show", data=dict(name=("party[].name", n), station=("party[].station", station), state=("party[].state", state))) for i, (n, station, state, ic, c, tail) in enumerate(people)]
    s.list("players", rows, MX, s.top, w, s.bottom - s.top, least=96)
    x = MX + w + 50
    with s.panel("plan", "center", x, s.top, W - MX - x, most=s.bottom - s.top, op=.96, data=dict(save=("party.save", "The second call"), ship=("party.ship", US["name"]), code=("party.code", "4 7 2 0 9"))) as p:
        p.para("What you go on with", SMALL, SOFT).title("The second call", s._("{}, {}", US["name"], "Ember Reach"), size=STRONG)
        p.pair("Who may join", "Friends").pair("Enemies", s._("As strong as for {}", 4)).pair("If someone leaves", "The crew takes over").rule()
        p.pair("Code for friends", "4 7 2 0 9", vsize=STRONG, sub="Works on every machine until you close the lobby").tag(s._("{} of {} are ready", 2, 4), "plain", BODY)


# ==================================================================== files
STYLE = f"""text{{font-family:'Watchkeeper Sans',sans-serif}} text[font-family]{{font-family:'Script Stelk'}} .scrim{{fill-opacity:.8}}
.item.focus>.plate{{fill:{TEXT};fill-opacity:1}} .item.focus text.t,.item.focus text.ts{{fill:{INK}}} .item.focus svg{{color:{INK}}}
.item.focus .track{{fill:{INK};fill-opacity:.25}} .item.focus .fill{{fill:{INK}}} .item.focus .ts:not(text){{stroke:{INK}}}
.keys,.off{{display:none}}"""
FONTS = "".join(f"@font-face{{font-family:'Watchkeeper Sans';font-weight:{w};src:url({{fonts}}WatchkeeperSans-{f}.ttf)}}" for w, f in ((400, "Regular"), (700, "Bold"))) + "@font-face{font-family:'Script Stelk';src:url({fonts}scripts/stelk.ttf)}"
SIZES, LANGS = (1, 1.25, 1.5), ("en", "de", "fi")


def build(id, k=1, lang="en"):
    f, name, view, picture, about = SCREENS[id]
    s = Screen(id, name, view, picture, k=k, lang=lang, **json.loads(json.dumps(about)))
    f(s)
    body, info = s.finish()
    info["picture"] = picture
    if "url(#hatch)" in body and "<pattern" not in body:
        body = HATCH + body
    return s, body, info


def drawn(body):
    """The icons themselves, where the body only names them."""
    body = re.sub(r"\{ICON:([^}]+)\}", lambda m: ICON[m[1]]["body"], body)
    return re.sub(r"\{EDGE:([^}]+)\}", lambda m: solid_edge(ICON[m[1]]["body"]), body)


def main():
    for d in (OUT, MADE):
        os.makedirs(d, exist_ok=True)
        for f in glob.glob(os.path.join(d, "*.svg")) + glob.glob(os.path.join(d, "*.js*")):
            os.remove(f)
    missing, notes, needed, count = set(), [], set(), 0
    for lang in (*LANGS, "long"):
        for k in SIZES:
            data = []
            for id in SCREENS:
                s, body, info = build(id, k, lang)
                missing |= {(lang, m) for m in s.missing}
                notes += [f"{lang} {k:.0%} {id}: {n}" for n in s.notes]
                if lang == "en" and k == 1:
                    count += len(s.elements)
                    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><title>{s.name}</title><style>{FONTS.replace("{fonts}", "../fonts/")}{STYLE}</style>\n' + drawn(body).replace("{root}", "../../").replace('<g id="', '\n<g id="') + "\n</svg>\n")
                    open(os.path.join(OUT, id + ".svg"), "w", encoding="utf-8", newline="\n").write(svg)
                    json.dump(info, open(os.path.join(OUT, id + ".json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
                needed |= set(re.findall(r"\{(?:ICON|EDGE):([^}]+)\}", body))
                body = re.sub(r"\{ICON:([^}]+)\}", r'<use href="#\1"/>', body)
                body = re.sub(r"\{EDGE:([^}]+)\}", r'<use href="#\1"/>', body)
                data.append(dict(id=id, name=s.name, view=s.view, picture=s.picture, body=body.replace("{root}", "../../"), info=dict(first_focus=info["first_focus"], tabs=info.get("tabs"), elements=[{a: e[a] for a in ("name", "directions") if a in e} for e in info["elements"] if e.get("focusable")],
                            buttons=[{a: b[a] for a in ("button", "key", "go") if a in b} for b in info["buttons"]])))
            if lang != "long" or k == 1:
                open(os.path.join(MADE, f"{lang}_{round(k * 100)}.js"), "w", encoding="utf-8", newline="\n").write(f'MADE["{lang}_{round(k * 100)}"] = ' + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    dock = {}
    for l in LANGS:
        w = Screen("docking", "", "", lang=l)
        dock[l] = {f"{a}_{b}": w._(f"Slide {a} {{}} m and {b} {{}} m") for a in ("left", "right") for b in ("up", "down")} | dict(good=w._("In line. Hold it there"))
        missing |= {(l, m) for m in w.missing}
    symbols = "".join(f'<g id="{n}">{ICON[n]["body"]}</g>' for n in sorted(needed))
    open(os.path.join(MADE, "base.js"), "w", encoding="utf-8", newline="\n").write("// Built by ui/build/screens.py\nconst MADE = {};\nconst STYLE = " + json.dumps(FONTS.replace("{fonts}", "../fonts/") + STYLE) + ";\nconst COLORS = " + json.dumps(T["color_sets"]) + ";\nconst DOCK = " + json.dumps(dock, ensure_ascii=False) + ";\nconst ICONS = " + json.dumps(symbols) + ";\n")
    if "--words" in sys.argv:
        print(json.dumps(sorted({m for _, m in missing}), ensure_ascii=False, indent=0))
    for n in notes:
        print("NOTE", n)
    print("SCREENS", len(SCREENS), "elements", count, "; without translation:", len({m for _, m in missing}), "; notes:", len(notes), ";", sum(os.path.getsize(f) for f in glob.glob(MADE + "/*")) // 1024, "kB for the sample page")


if __name__ == "__main__":
    main()
