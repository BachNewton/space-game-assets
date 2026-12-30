"""python highlights.py : cuts the highlights film for the showcase from the finished films."""
import os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from data import *
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(os.path.expanduser("~"), "Downloads", "Starship Universe Showcase", "Highlights.mp4")
FONT = "C\\:/Windows/Fonts/bahnschrift.ttf"
root = lambda f: os.path.join(P, f)
clips = []
for folder, ship, species, culture, color, length, purpose, story, three, home in SETS:
    v = os.path.join(root(folder), "video")
    clips += [(f"{v}/{three[0]}.mp4", 1.0, 3.6, ship, f"{species}. {purpose}"), (f"{v}/people_walk.mp4", 2.0, 2.6, "", ""), (f"{v}/low_orbit.mp4", 8.5, 2.6, "", home)]
v = os.path.join(root("made-people"), "video")
clips += [(f"{v}/people_walk.mp4", 2.0, 3.0, "Likewise", "Androids")]
clips += [(f"{root('civilian-ships')}/video/{k}.mp4", 1.0, 1.8, "", CIVIL[k]) for k in CIVIL]
clips += [(f"{root('shared')}/video/explosion_ship_destroyed.mp4", 0, 3.6, "", "")]
gone = [c[0] for c in clips if not os.path.exists(c[0])]
if gone:
    sys.exit("MISSING " + "\n".join(gone))
tmp = tempfile.mkdtemp()


def text(t, size, y):
    t = t.replace("\\", "").replace("'", "\u2019").replace(":", "\\:")
    return f",drawtext=fontfile='{FONT}':text='{t}':x=96:y={y}:fontsize={size}:fontcolor=white:shadowcolor=black@0.7:shadowx=2:shadowy=2:alpha='min(1,t*3)'" if t else ""


def cut(a):
    i, (src, at, long, big, small) = a
    out = f"{tmp}/{i:03d}.mp4"
    f = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p" + text(big, 96, "h-250") + text(small, 50, "h-136")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-t", str(long), "-i", src, "-an", "-vf", f, "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", out], check=True)
    return out


with ThreadPoolExecutor(3) as ex:
    parts = list(ex.map(cut, enumerate(clips)))
with open(f"{tmp}/list.txt", "w") as f:
    f.writelines(f"file '{p}'\n".replace("\\", "/") for p in parts)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", "-c", "copy", "-movflags", "+faststart", OUT], check=True)
print("HIGHLIGHTS OK", len(parts), "cuts", round(sum(c[2] for c in clips)), "seconds")
