"""Joins a set's pictures into one small sheet for a quick look: python contact_sheet.py out.png picture.png ..."""
import sys
from PIL import Image

out, *paths = sys.argv[1:]
W, H, COLS = 400, 225, 6
sheet = Image.new("RGB", (COLS * W, -(-len(paths) // COLS) * H))
for i, p in enumerate(paths):
    im = Image.open(p).convert("RGB")
    im.thumbnail((W, H))
    sheet.paste(im, (i % COLS * W, i // COLS * H))
sheet.save(out)
