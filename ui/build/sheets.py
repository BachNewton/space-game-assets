"""python ui/build/sheets.py : pictures for the showcase site, into ui/renders/: every screen, the icons, emblems, drafts of a mark, and the lettering.

A file is called <number>_<chapter>--<title>.png. Run shots.py first. It takes the screens from there, and makes a few more in large text, in other languages and for the keyboard.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from browser import browser
from layout import C, ICON, SOFT, TEXT, INK, LINE, OWN
import icons
import marks

UI = os.path.join(HERE, "..")
OUT = os.path.join(UI, "renders")
CHAPTERS = [
    ("Flight and battle", ["flight", "combat", "orders_wheel", "docking", "orbit", "jump", "mining", "scan_result", "tutorial", "defeated"]),
    ("On foot", ["first_person", "away_team", "foot_fight", "treat_wounded", "container", "invitation"]),
    ("Talking and trading", ["hailing", "dialogue", "trade"]),
    ("Map, quests and crew", ["star_map", "quest_log", "cargo", "ship_status", "crew", "lobby"]),
    ("Menus", ["main_menu", "save_load", "settings", "settings_sound", "settings_picture", "settings_language", "settings_together", "controls_foot", "controls_flight", "controls", "controls_menus", "loading", "credits"])]
MORE = [("--text=150", "1920x1080_text150", "Text at 150%", ["combat", "docking", "settings", "trade"]), ("--lang=de", "1920x1080_de", "German", ["flight", "settings_together", "dialogue"]), ("--lang=fi", "1920x1080_fi", "Finnish", ["treat_wounded", "cargo"]),
        ("--keys", "1920x1080_keyboard", "Keyboard", ["controls", "controls_flight", "flight"])]
GROUPS = [("Kinds of things", ["kinds"]), ("Ship's systems", ["systems", "dangers"]), ("Actions", ["actions"]), ("Status", ["status"]), ("Goods and materials", ["goods", "materials"]), ("Map", ["map"]), ("Menus", ["menu"]), ("Quests and answers", ["quests", "dialogue"]), ("Controller", ["controller"]), ("Keyboard and mouse", ["keyboard"])]
number = [0]


def name(chapter, title):
    number[0] += 1
    return os.path.join(OUT, f"{number[0]:03d}_{re.sub('[^A-Za-z0-9%]+', '_', chapter)}--{re.sub('[^A-Za-z0-9%\']+', '_', title)}.png")


def svg(key, size, color=TEXT):
    e = ICON[key]
    return f'<svg width="{size * e["w"] / e["h"]:.0f}" height="{size}" viewBox="0 0 {e["w"]} {e["h"]}" style="color:{color}">{e["body"]}</svg>'


def head(title, sub):
    return f"<h1>{title}</h1><p class=sub>{sub}</p>"


def sheets():
    for title, groups in GROUPS:
        keys = [k for k in ICON if k.split("/")[0] in groups]
        named = title not in ("Keyboard and mouse",)
        cols = next(c for c in range(5, 16) if -(-len(keys) // c) * (184 if named else 104) < 830)
        cells = "".join(f'<div>{svg(k, 88 if named else 64)}{"<span>" + ICON[k]["name"] + "</span>" if named else ""}</div>' for k in keys)
        yield "Icons", title, head(title, f"{len(keys)} icons on one grid. They keep their shape down to 24 px.") + f'<div class="grid" style="grid-template-columns:repeat({cols},1fr);{"" if named else "row-gap:36px"}">{cells}</div>'
    people = [k.split("/")[1] for k in ICON if k.startswith("emblems/")]
    color = lambda k: icons.CATALOG[k]["values"]["signature_color"]
    who = lambda k: icons.CATALOG[k]["name"]
    yield "Emblems", "All together", '<div class="all">' + "".join(svg("emblems/" + k, 150, color(k)) for k in people) + "</div>"
    yield "Emblems", "One for each people", head("Emblems", "One for each people, in its own color.") + '<div class="grid emblems" style="grid-template-columns:repeat(5,1fr)">' + "".join(f"<div>{svg('emblems/' + k, 150, color(k))}<span>{who(k)}</span></div>" for k in people) + "</div>"
    rows = "".join(f'<div class="row" style="background:{b};color:{i}">' + "".join(svg("emblems/" + k, s, i) for k in people) + "</div>" for s, b, i in ((96, INK, TEXT), (48, INK, TEXT), (24, INK, TEXT), (96, TEXT, INK), (24, TEXT, INK)))
    yield "Emblems", "In one color and small", head("In one color, and small", "96, 48 and 24 px high. Each can be painted, cut or sewn in one color.") + f'<div class="rows">{rows}</div>'
    for id, (title, why, parts) in marks.MARKS.items():
        big = open(os.path.join(UI, "marks", id + "_icon.svg"), encoding="utf-8").read()
        plain = open(os.path.join(UI, "marks", id + ".svg"), encoding="utf-8").read()
        s = lambda t, n, more="": t.replace("<svg", f'<svg width="{n}" height="{n}" style="{more}"', 1)
        yield "Drafts of a mark", title, head(title, why) + f'<div class="mark">{s(big, 640)}<div><div class="line">{s(big, 192)}{s(big, 96)}{s(big, 48)}{s(big, 24)}{s(big, 16)}</div><div class="line">{s(plain, 260, f"background:{TEXT};color:{INK};padding:40px")}{s(plain, 260, f"background:#2D5E8C;color:{TEXT};padding:40px")}</div></div></div>'
    yield "Lettering", "Watchkeeper Sans", head("Watchkeeper Sans", "Drawn for these screens: open shapes that stay apart at 3 m from a television.") + '<div class="type"><p style="font-size:150px"><b>Stops in 15 s</b></p><p style="font-size:60px">ABCDEFGHIJKLMNOPQRSTUVWXYZ<br>abcdefghijklmnopqrstuvwxyz<br><b>0123456789</b> 0123456789 &nbsp;Il1 O0 rn m</p><p style="font-size:44px">Their tractor beam reaches us in 9 s.<br>Ääkkösiä, Größe, façade, łódź, šťastný, ığdır, −28 °C, 40 m³</p></div>'
    yield "Lettering", "Greek and Cyrillic", head("Greek and Cyrillic", "The same letters, for more languages.") + '<div class="type"><p style="font-size:84px"><b>Ο σταθμός μας καλεί</b><br>Станция вызывает нас</p><p style="font-size:50px">ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ<br>αβγδεζηθικλμνξοπρσςτυφχψω άέήίόύώ<br>АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ<br>абвгдежзийклмнопрстуфхцчшщъыьэюя ґєії ў ђћљњџ</p></div>'
    fonts = sorted(f[:-4] for f in os.listdir(os.path.join(UI, "fonts", "scripts")))
    people = [k for k in fonts if k in icons.CATALOG]
    face = "".join(f"@font-face{{font-family:'{k}';src:url(../fonts/scripts/{k}.ttf)}}" for k in people)
    yield "Lettering", "Their own writing", f"<style>{face}</style>" + head("Their own writing", "One font for each people. Here each says: we answer every call.") + '<div class="scripts">' + "".join(f"""<div>{svg("emblems/" + k, 44, color(k)) if "emblems/" + k in ICON else ""}<span>{who(k)}</span><b style="font-family:'{k}';color:{color(k)}">we answer every call</b></div>""" for k in people) + "</div>"


CSS = f"""@font-face{{font-family:W;font-weight:400;src:url(../fonts/WatchkeeperSans-Regular.ttf)}}@font-face{{font-family:W;font-weight:700;src:url(../fonts/WatchkeeperSans-Bold.ttf)}}
body{{margin:0;width:1920px;height:1080px;box-sizing:border-box;padding:54px 96px;background:{INK};color:{TEXT};font-family:W;overflow:hidden}} h1{{font-size:60px;margin:0;line-height:1.1}} .sub{{font-size:30px;color:{SOFT};margin:8px 0 36px;line-height:1.35}}
.grid{{display:grid;gap:22px 16px}} .grid div{{text-align:center}} .grid svg{{display:block;margin:auto}} .grid span{{display:block;font-size:24px;line-height:1.1;margin-top:10px;color:{SOFT}}} .emblems{{gap:60px 20px}} .emblems span{{font-size:32px;color:{TEXT};margin-top:16px}}
.row{{display:flex;justify-content:space-between;align-items:center;padding:28px 40px}} .rows{{display:grid;gap:12px}} .mark{{display:flex;gap:80px;align-items:start}} .line{{display:flex;gap:32px;align-items:end;margin-bottom:60px}} .line svg{{flex:none;box-sizing:border-box}}
.all{{display:grid;grid-template-columns:repeat(8,1fr);place-items:center;gap:70px 30px;padding-top:110px}} .type p{{margin:0 0 34px;line-height:1.3}} .scripts{{display:grid;grid-template-columns:1fr 1fr;gap:26px 70px}} .scripts div{{display:flex;align-items:center;gap:22px;height:72px}} .scripts span{{font-size:30px;width:190px;color:{SOFT}}} .scripts b{{font-weight:400;font-size:34px;white-space:nowrap}}"""


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    said = {f[:-5]: json.load(open(os.path.join(UI, "screens", f), encoding="utf-8"))["name"] for f in os.listdir(os.path.join(UI, "screens")) if f.endswith(".json")}
    left = set(said) - {n for _, ids in CHAPTERS for n in ids}
    assert not left, f"no chapter for {left}"
    for chapter, ids in CHAPTERS:
        for id in ids:
            shutil.copyfile(os.path.join(UI, "screens", "1920x1080", id + ".png"), name(chapter, said[id]))
    for arg, folder, title, ids in MORE:
        subprocess.run([sys.executable, os.path.join(HERE, "shots.py"), arg, *ids], check=True)
        for id in ids:
            shutil.copyfile(os.path.join(UI, "screens", folder, id + ".png"), name("Larger text and other languages", f"{title} {said[id]}"))
    page = pathlib.Path(UI, "preview", "_sheet.html").resolve()
    with browser() as b:
        p = b.new_page(viewport=dict(width=1920, height=1080))
        for chapter, title, body in sheets():
            page.write_text(f'<!doctype html><meta charset="utf-8"><style>{CSS}</style>{body}', encoding="utf-8")
            p.goto(page.as_uri())
            p.evaluate("document.fonts.ready")
            full = p.evaluate("[document.body.scrollWidth, document.body.scrollHeight]")
            if full[0] > 1920 or full[1] > 1080:
                print("NOTE", title, "is larger than its sheet", full)
            p.screenshot(path=name(chapter, title), timeout=300000)
    page.unlink()
    print("SHEETS", number[0])


if __name__ == "__main__":
    main()
