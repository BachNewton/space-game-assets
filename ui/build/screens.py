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
    rows = [dict(id=k, icon="menu/" + k, title=n, go=go, focus=i == 0, press=n) for i, (k, n, go) in enumerate((("continue", "Continue", "loading"), ("new_game", "New game", "loading"), ("load", "Load", "save_load"), ("co_op", "Play together", "settings_together"), ("settings", "Settings", "settings"), ("quit", "Quit", None)))]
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


@screen("settings_together", "Settings: play together", "menu", CR + "12_bridge_wide.png", about="Who may join, and how players talk to each other.")
def _(s):
    def sample(p):
        p.para("Seen by others as", SMALL, SOFT).title("Ines", "Captain", "map/player", OWN, size=STRONG).rule()
        p.para("Only friends can find your ship.", BODY)
    settings(s, "settings_together", [
        dict(id="who_joins", title="Who may join", value="Friends", options=["Friends", "Invited only", "Anyone", "Nobody"]),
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
    saves = (("Under tow from Standing Order", "hallin_system", "Autosave, 4 min ago", "31 h 20 min", "standing-order/renders/21_combat.png", "first_person"), ("Aboard Lamplighter", "hallin_system", "Autosave, 1 h ago", "30 h 12 min", CR + "33_derelict_inside.png", "first_person"),
             ("Docked at Fair Exchange", "ombrey_system", "Saved by you, yesterday", "28 h 47 min", "compound-interest/renders/17_station_docked.png", "first_person"), ("Orbit of Verity", "human_system", "Saved by you, 3 days ago", "22 h 05 min", "common-resolve/home-system/renders/orbit/orbit_verity.png", "first_person"))
    w = W - 2 * MX
    rows = [dict(id=f"save_{i + 1}", title=n, sub=s._("{} system", E[y]["name"]) + ". " + s._(when), value=played, vbold=False, picture=pic, go=go, focus=i == 0, press="Load", also=dict(x="Delete", y="Rename"),
                 data=dict(place=("save.place", n), system=(y + ".name", E[y]["name"]), when=("save.when", when), played=("save.played", played), picture=("save.picture", pic))) for i, (n, y, when, played, pic, go) in enumerate(saves)]
    for r in rows:
        r["sub"] = Done(r["sub"])
    s.list("saves", rows, MX, s.top, w, s.bottom - s.top, least=184, size=STRONG)


# what each button does, and the key that does the same
SETS = {
    "On foot": ("controls_foot", (("lt", "Aim", "Hold", "mouse_right"), ("lb", "Carry or drop", "", "key_q"), ("ls", "Walk", "", "key_wasd"), ("ls_click", "Run", "", "key_shift"), ("dpad", "What you hold", "Four places", "key_1"), ("view", "Your notes", "", "key_m")),
                (("rt", "Use what you hold", "", "mouse_left"), ("rb", "Crouch", "", "key_c"), ("y", "Speak to the crew", "Hold, then choose", "key_tab"), ("x", "Scan", "Hold", "key_v"), ("b", "Put away", "", "key_r"), ("a", "Use, talk, climb", "", "key_f"), ("rs", "Look", "", "mouse_move"))),
    "At the helm": ("controls", (("lt", "Brake", "Hold", "key_x"), ("lb", "Roll left", "", "key_q"), ("ls", "Turn", "Nose up, down, left, right", "mouse_move"), ("ls_click", "Keep beside them", "", "key_f"), ("dpad", "What the glass shows", "", "key_1"), ("view", "Your notes", "", "key_m")),
                    (("rt", "Full thrust", "Hold", "key_shift"), ("rb", "Roll right", "", "key_e"), ("y", "Speak to the crew", "Hold, then choose", "key_tab"), ("x", "Look around", "Hold", "key_alt"), ("b", "Stand up", "", "key_r"), ("a", "Stop the ship", "", "key_space"), ("rs", "Slide", "Sideways, up, down", "key_wasd"))),
    "At tactical": ("controls_tactical", (("lt", "Launch torpedo", "Hold to lock, let go to launch", "mouse_right"), ("lb", "Enemy before", "", "key_q"), ("ls", "Choose the part to hit", "One push, one part", "key_wasd"), ("dpad", "What the glass shows", "", "key_1"), ("view", "Your notes", "", "key_m")),
                    (("rt", "Fire beams", "Hold", "mouse_left"), ("rb", "Next enemy", "", "key_e"), ("y", "Speak to the crew", "Hold, then choose", "key_tab"), ("x", "Cease fire", "", "key_x"), ("b", "Stand up", "", "key_r"), ("a", "Ask what it would do", "", "key_f"), ("rs", "Look around", "", "mouse_move"))),
    "Menus": ("controls_menus", (("lt", "List before", "", "key_z"), ("lb", "Tab before", "", "key_q"), ("ls", "Move", "", "mouse_move"), ("dpad", "Move, change a value", "", "key_updown")),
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
@screen("first_person", "Through your eyes", "first person", CR + "12_bridge_wide.png", about="The HUD is almost empty. One line appears beside a thing that can be used, when the player looks at it from near by, and goes again.")
def _(s):
    n = 46 * s.g
    w = s.key_width("a", n, "Take the helm", dict(a="key_f"), BODY)
    with s.el("use", "center", W / 2 - w / 2, H / 2 + 90, w, n, "world", data=dict(action=("target.action", "Take the helm")), about="What A does with the thing in the middle of the view"):
        s.key("a", W / 2 - w / 2, H / 2 + 90, n, "Take the helm", keys=dict(a="key_f"), hud=True, text=BODY)


@screen("defeated", "Losing the ship", "third person", CR + "32_wreck.png", about="Says what happened, who lived, and what can be done now. Nobody is mocked and nothing is lost that the player can't see here.")
def _(s):
    s.fade(430 if not s.big else 0, 700, .9)
    s.foot([("a", "Select"), ("dpad_updown", "Move"), ("y", "See the last minute again")], [("b", "Main menu", "main_menu")])
    big = s.big
    with s.panel("what", "top left", MX, MY + 6, W - 2 * MX, op=0, pad=0, data=dict(ship=("human_ship.name", US["name"]), cause=("defeat.cause", "sample"))) as p:
        p.para(s._("{} is lost", US["name"]), TITLE / (s.k if big else 1) * 1.15, bold=True, lead=1.15)
        p.para("The stern broke away. You held long enough for the lifeboats.", 34)
    w, up = 860, dict(grow="up") if not big else {}
    y = s.bottom if not big else p.end + 20
    with s.panel("people", "center", W - MX - w + 20, y, w - 20, most=s.bottom - p.end - 20, data=dict(saved=("defeat.saved", 301), lost=("defeat.lost", 9), aboard=("ship.people", 310)), about="The people first", **up) as q:
        q.pair("Saved", s._("{} of {}", 301, 310), "systems/lifeboat", OWN, vsize=HEAD, gauge=(301, 310), lcolor=TEXT).pair("Dead", "9", "status/wounded", ALERT, vsize=HEAD, lcolor=TEXT)
    rows = [dict(id="again", icon="menu/load", title="Before the fight", focus=True, go="loading", press="Load"), dict(id="lifeboat", icon="systems/lifeboat", title="Go on from the lifeboats", go="first_person", press="Go on"),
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


@screen("dialogue", "Talking", "first person", CR + "9_crew_moss_head.png", about="Face to face, also when the other one is on the main screen of the bridge. What they say is heard; the words below are subtitles and can be turned off. What the player can answer appears when it is their turn, and looking away or walking off is an answer too.")
def _(s):
    s.fade(420, 640, .9)
    choices(s, (("say", "Tell them the truth.", None, None), ("consult", "Ask the two of them first.", None, None), ("science", "Ask for the second signature.", None, None)), "The Directorate wants them for it. What do I tell it?", "The captain", None, 420, 36)


@screen("noted", "Something was noted", "first person", CR + "12_bridge_wide.png", about="After a choice or deed that a later story asks about. A small page and the line that the character writes, for about three seconds, with the sound of the pen. It says what was done, and never what may come of it.")
def _(s):
    n, text = 40 * s.g, "Told Sarkis to stay off nights."
    with s.el("note", "bottom left", MX, H - MY - 70 * s.g, 760 * s.g, 56 * s.g, data=dict(note=("dialogue.answer.note", text)), about="The line from the player's own notes"):
        s.icon("menu/log", MX, H - MY - 62 * s.g, n, hud=True)
        s.t(MX + n + 18, H - MY - 62 * s.g + n * .72, text, BODY, hud=True)


@screen("invitation", "An invitation", "first person", CR + "12_bridge_wide.png", about="A friend asks the player to come. It stands at the side while the world goes on, until it is answered. Joining takes a held button, so nobody joins by accident.")
def _(s):
    w = 560 * s.g
    with s.panel("invitation", "right", W - MX - w, MY - 4, w, op=.9, pad=30, data=dict(who=("invite.from", "Ines"))) as p:
        p.title("Ines calls your ship", size=STRONG)
        p.keys([("a", "Hold to join", dict(keys=dict(a="key_j"))), ("b", "Not now", dict(go="first_person"))], 46, BODY)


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
    symbols = "".join(f'<g id="{n}">{ICON[n]["body"]}</g>' for n in sorted(needed))
    open(os.path.join(MADE, "base.js"), "w", encoding="utf-8", newline="\n").write("// Built by ui/build/screens.py\nconst MADE = {};\nconst STYLE = " + json.dumps(FONTS.replace("{fonts}", "../fonts/") + STYLE) + ";\nconst COLORS = " + json.dumps(T["color_sets"]) + ";\nconst ICONS = " + json.dumps(symbols) + ";\n")
    if "--words" in sys.argv:
        print(json.dumps(sorted({m for _, m in missing}), ensure_ascii=False, indent=0))
    for n in notes:
        print("NOTE", n)
    print("SCREENS", len(SCREENS), "elements", count, "; without translation:", len({m for _, m in missing}), "; notes:", len(notes), ";", sum(os.path.getsize(f) for f in glob.glob(MADE + "/*")) // 1024, "kB for the sample page")


if __name__ == "__main__":
    main()
