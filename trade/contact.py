"""Puts pictures from look.py together on a sheet, each with its name.    python contact.py <out.jpg> <columns> <width of each> <picture.png[=name]> ..."""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

out, cols, w, *files = sys.argv[1:]
cols, w = int(cols), int(w)
pics = [f.partition("=") for f in files]
ims = [Image.open(f).convert("RGB") for f, _, _ in pics]
h = max(round(w * i.height / i.width) for i in ims)
bar, rows = 34, -(-len(ims) // cols)
sheet = Image.new("RGB", (cols * w, rows * (h + bar)), (22, 23, 25))
d, font = ImageDraw.Draw(sheet), ImageFont.truetype("bahnschrift.ttf", 20)
for k, (im, (f, _, name)) in enumerate(zip(ims, pics)):
    x, y = k % cols * w, k // cols * (h + bar)
    im = im.resize((w, round(w * im.height / im.width)), Image.LANCZOS)
    sheet.paste(im, (x, y + (h - im.height) // 2))
    d.text((x + w / 2, y + h + bar / 2), name or os.path.basename(f)[:-4].replace("_", " "), font=font, fill=(225, 226, 228), anchor="mm")
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
sheet.save(out, quality=88)
