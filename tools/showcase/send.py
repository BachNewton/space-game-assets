"""python send.py [pictures|films] : a folder to send over WhatsApp, nothing to unpack.
Films that play inside the chat (1280 wide, each under 60 MB) and pictures with their caption in the image."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
from data import *
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.abspath(os.path.join(HERE, "..", ".."))
D = os.path.join(os.path.expanduser("~"), "Downloads")
SHOW = os.path.join(D, "Starship Universe Showcase")
OUT = SHOW + " - WhatsApp"
FONT = "C\\:/Windows/Fonts/bahnschrift.ttf"
root = lambda f: os.path.join(P, f)
want = sys.argv[1:] or ["films", "pictures"]
os.makedirs(OUT, exist_ok=True)


def text(t, size, y):
    t = t.replace("'", "\u2019").replace(":", "\\:")
    return f",drawtext=fontfile='{FONT}':text='{t}':x=64:y={y}:fontsize={size}:fontcolor=white:shadowcolor=black@0.7:shadowx=2:shadowy=2" if t else ""


def film(name, clips):
    tmp = tempfile.mkdtemp()
    rate = min(5000, int(54 * 8000 / sum(c[2] for c in clips)))

    def cut(a):
        i, (src, at, long, big, small) = a
        out = f"{tmp}/{i:03d}.mp4"
        f = "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p" + text(big, 60, "h-150") + text(small, 32, "h-80")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-t", str(long), "-i", src, "-an", "-vf", f, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k", "-map_metadata", "-1", out], check=True)
        return out
    with ThreadPoolExecutor(3) as ex:
        parts = list(ex.map(cut, enumerate(clips)))
    with open(f"{tmp}/list.txt", "w") as f:
        f.writelines(f"file '{p}'\n".replace("\\", "/") for p in parts)
    out = os.path.join(OUT, name + ".mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", "-c", "copy", "-movflags", "+faststart", out], check=True)
    shutil.rmtree(tmp)
    mb = os.path.getsize(out) / 1e6
    assert mb < 62, (name, mb)
    print(f"FILM {name} {mb:.0f} MB, {sum(c[2] for c in clips):.0f} s", flush=True)


def seconds(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout)


if "films" in want:
    V = lambda f, n: f"{root(f)}/video/{n}.mp4"
    film("1 Highlights", [(os.path.join(SHOW, "Highlights.mp4"), 0, seconds(os.path.join(SHOW, "Highlights.mp4")), "", "")])
    film("2 People talking", [(V(s[0], "people_talk"), 1, 3.6, s[2], "") for s in SETS] + [(V("made-people", "people_talk"), 1, 3.6, "Likewise", "Androids")])
    film("3 Small craft and stations", [(V(s[0], n), 1, 2.6, s[8][i].replace("_", " ").title().replace("Finders ", "Finders' "), f"{s[2]}. {w}") for s in SETS for i, (n, w) in ((1, (s[8][1], "Small craft")), (2, (s[8][2], "Station")))])
    film("4 Every movement", [(V("common-resolve", "people_moves"), 0, seconds(V("common-resolve", "people_moves")), "", "")])
    film("5 Explosions", [(V("shared", n), 0, seconds(V("shared", n)), "", w) for n, w in (("explosion_hit_small", "A small hit"), ("explosion_shield_impact", "A shot meets the shield"), ("explosion_system_blast", "A system blows out"), ("explosion_ship_destroyed", "A ship is lost"))])

if "pictures" in want:
    folder = {f.split(" ", 1)[1].split(" (")[0]: f for f in os.listdir(SHOW) if re.match(r"\d\d ", f)}
    pics = []
    for s in SETS:
        pics += [(s[1], "Bridge wide", f"{s[1]}. The bridge"), (s[1], "A full crew from the kit", f"{s[2]}. One crew, assembled from the people kit")]
    pics += [("Tenders and Likewise", "Tenders, no two alike", "Tenders. The robots"), ("Borrowed Fortune", "View combat", "A battle, seen from the bridge of Borrowed Fortune"), ("Common Resolve", "View exploration", "Arriving at a new world, seen from the bridge of Common Resolve"), ("Common Resolve", "Hangar inside", "Common Resolve. The hangar"), ("Common Resolve", "Engine room", "Common Resolve. The engine room"),
             ("Common Resolve", "Medical bay", "Common Resolve. The medical bay"), ("Common Resolve", "Capital telescope", "The human capital, seen from orbit"), ("Common Resolve", "Weapons and shield", "Common Resolve. Weapons and shield"),
             ("Common Resolve", "Wreck", "Common Resolve. The same ship as a wreck"), ("Civilian ships", "All six at true scale", "Six civilian ships at true scale"), ("Space itself", "Asteroid field", "Asteroid field"), ("Space itself", "Nebula emission", "Nebula")]
    big = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 44)

    def one(a):
        i, (where, name, words) = a
        base = os.path.join(SHOW, folder[where], "Pictures")
        hit = [f for f in os.listdir(base) if f == name + ".jpg" or f.endswith(" - " + name + ".jpg")]
        assert len(hit) == 1, (where, name, hit)
        im = Image.open(os.path.join(base, hit[0])).convert("RGB")
        im.thumbnail((1920, 1920))
        page = Image.new("RGB", (im.width, im.height + 92), (8, 11, 18))
        page.paste(im, (0, 0))
        ImageDraw.Draw(page).text((40, im.height + 46), words, font=big, fill=(232, 236, 244), anchor="lm")
        page.save(os.path.join(OUT, f"Picture {i:02d}.jpg"), quality=90)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, enumerate(pics, 1)))
    print("PICTURES", len(pics))
