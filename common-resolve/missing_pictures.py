"""The pictures of Open Door's Register of the Missing: a card for every name, each in the script of its own people, and the room's signs. Ordinary Python, and the build of the room runs it by itself.

    python common-resolve/missing_pictures.py <folder>      writes missing_cards_1.jpg, missing_cards_2.jpg, missing_sheet.jpg, and the floor and the big table: missing_floor.jpg, missing_table.jpg and their _orm.jpg

The names are made up from the sound of each language (`sound` in catalog/entries/culture) and belong to nobody in a story. A person whom a story looks for has a card that a game writes: Screen_Case_nn.
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arrivals_pictures import HERE, ICE, MID, NAVY, PEOPLES, WHITE, arrow, fit, font, own_name, papers  # noqa: E402

CARD, COLS, LINES = (160, 70), 25, 58            # pixels of a card, and how many stand on a sheet
COUNT = {"human": 480, "selvane": 12, "joined": 6, "kesh": 140, "idrin": 60, "likewise": 90, "tender": 90}      # different cards of a people. All others: 200
SIGNS = {"Found": "found", "Ask for a name": "ask for a name", "Register of the Missing": "register of the missing", "Arrivals": "arrivals"}
SIZE = 4096
FLOOR = 25.0, (11.5, -33.8)                      # the floor's picture: how many meters it covers, and where it begins
RECTS = {"LOOKING": (0, 0, 2560, 416), "CASE": (2560, 0, 640, 280), "FIND": (3200, 0, 672, 416)}
RECTS.update({n: (3880 + 106 * (k % 2), 8 + 204 * (k // 2), 100, 196) for k, n in enumerate(("NOTE_0", "NOTE_1", "FORM", "LABEL"))})
RECTS.update({n: (k % 4 * 1024, 416 + k // 4 * 224, 1024, 224) for k, n in enumerate(SIGNS)})
RECTS.update({f"name_{p}": (k % 8 * 512, 640 + k // 8 * 160, 512, 160) for k, p in enumerate(PEOPLES)})
SOUND = {"amarit": ("ma ri mar sa te ta me re sim", "m r t"), "brannoc": ("bra gar dor bur rho gra dun bor har", "gh r n d"), "hallin": ("ha li lae nae hael il en lo hi", "n l "), "idrin": ("i dre li sa ren ca the ve", "th n s"),
         "kesh": ("ka sha ti dik ra ke sek ta", "k t sh"), "lorune": ("lo ru ne ve la ri no le va", "n l r "), "marowen": ("ma we lo wa mo ela ro wi", "n la ra "), "ombrey": ("om bau ra be mo bri um da", "r i m"),
         "oshene": ("o she hi sha ha mi e shu", " h"), "pellin": ("pe to ki ba lu mi so ta", "lla kka tti nno"), "stelk": ("ste kor ve tra ek dar ter vi", "k t r"), "selvane": ("se va this", "s")}
FIRST = ("Amina Jonas Mirela Tadeo Ingrid Kwame Noor Pavel Lucia Ravi Sofia Emeka Hana Bruno Yusuf Elin Marta Kenji Zola Ivo Leila Oskar Priya Tomas Nadia Felix Chidi Rosa Anders Mei Karim Julia Viktor Ana Samir Greta Diego Ayo Lena Minh "
         "Clara Idris Petra Joao Saga Omar Irina Mateo Thandi Erik").split()
LAST = ("Okafor Lindgren Moreau Tanaka Haddad Petrov Silva Nkosi Varga Novak Demir Castillo Bergman Rahimi Adisa Keller Mori Costa Dube Ferreira Halloran Ibarra Jansen Kaya Lund Mensah Nair Orlov Pham Quist Rossi Santos Toure Ueda Vega "
        "Weiss Yilmaz Zeller Abara Bakker").split()
CHOSEN = {"likewise": "Tomorrow Juniper Second Harbor Winter Ask Linden Marble Thursday Almost Echo North Paper Willow Early Comma Lantern Other Slate Still".split(), "tender": "Anvil Rivet Patch Ladle Broom Kettle Latch Gauge Mallet Spool Hinge Trowel Bobbin Wrench Ledger".split()}


def names(people, n):
    """n different names, in the order of the alphabet, as they stand on the wall."""
    r, got = random.Random(people), set()
    if people == "joined":
        return [""] * n
    if people == "selvane":                      # they say that somebody is missing, and not who
        return [""] * n
    while len(got) < n:
        if people == "human":
            got.add(f"{r.choice(LAST)}, {r.choice(FIRST)}")
        elif people in CHOSEN:
            got.add(r.choice(CHOSEN[people]) + (" " + r.choice(CHOSEN[people]).lower() if len(got) > 12 else ""))
        else:
            syllables, ends = SOUND[people]
            word = lambda k: ("".join(r.choice(syllables.split()) for _ in range(k)) + r.choice(ends.split(" "))).title()       # noqa: E731
            got.add(word(2) if people == "kesh" else word(1) + " " + word(2))
    return sorted(got)


def order():
    """Every card on the two sheets: which people it belongs to, and its name."""
    return [(p, s) for p in PEOPLES for s in names(p, COUNT.get(p, 200))]


def draw(folder):
    from PIL import Image, ImageDraw
    cards = order()
    assert len(cards) <= 2 * COLS * LINES, len(cards)
    r, (w, h) = random.Random(3), CARD
    for n in range(2):
        sheet = Image.new("RGB", (SIZE, SIZE), (180, 174, 158))
        for i, (people, name) in enumerate(cards[n * COLS * LINES:(n + 1) * COLS * LINES]):
            age = r.random() ** 2                # the older the card, the browner
            paper = tuple(round(a + (b - a) * age) for a, b in zip((150, 147, 137), (120, 107, 81)))
            if r.random() < .05:                 # written this month
                age, paper = 0, (180, 179, 174)
            ink = tuple(round(a + (b - a) * age * .6) for a, b in zip((18, 25, 42), (62, 55, 50)))
            im = Image.new("RGB", (w * 3, h * 3), paper)
            d = ImageDraw.Draw(im)
            if name:
                own = name.lower().replace(",", "") if people != "idrin" else name
                d.text((w * .15, h * 1.15), own, font=fit(d, own, h * 1.30, w * 2.7, people), fill=ink, anchor="lm")
                d.text((w * .15, h * 2.42), name, font=fit(d, name, h * .78, w * 2.3, bold=False), fill=ink, anchor="lm")
            else:
                d.line([(w * .15, h * 1.6), (w * 1.9, h * 1.6)], ink, 5)
            d.ellipse([w * 2.78, h * 2.25, w * 2.88, h * 2.25 + w * .10], fill=(176, 120, 52))                # the eyelet of the thread that ties it to its file
            sheet.paste(im.resize((w, h), Image.LANCZOS), (i % COLS * w, i // COLS * h))
        sheet.save(os.path.join(folder, f"missing_cards_{n + 1}.jpg"), quality=92)
    sheet = Image.new("RGB", (SIZE, SIZE // 4), NAVY)

    def put(name, paint, back=NAVY):
        x, y, w, h = RECTS[name]
        im = Image.new("RGB", (w * 2, h * 2), back)
        paint(ImageDraw.Draw(im), w * 2, h * 2)
        sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y))

    def looking(d, w, h):
        d.text((w / 2, h * .38), "We are still looking", font=fit(d, "We are still looking", h * .52, w * .94), fill=WHITE, anchor="mm")
        d.text((w / 2, h * .82), "we are still looking", font=font(h * .15, "human"), fill=ICE, anchor="mm")
    put("LOOKING", looking)

    def case(d, w, h):                           # a card without a name: a game writes one on it
        d.line([(w * .05, h * .55), (w * .62, h * .55)], (150, 146, 136), 5)
    put("CASE", case, (154, 151, 142))
    for name, small in SIGNS.items():
        def paint(d, w, h):
            left = name == "Arrivals"
            if left:
                arrow(d, h * .55, h * .40, h * .26, "^", (226, 166, 74))
            d.text((w / 2, h * .37), name, font=fit(d, name, h * .47, w * .90), fill=WHITE, anchor="mm")
            d.line([(w * .32, h * .65), (w * .68, h * .65)], MID, 5)
            d.text((w / 2, h * .81), small, font=fit(d, small, h * .17, w * .6, "human"), fill=ICE, anchor="mm")
        put(name, paint)
    for p in PEOPLES:
        own, common = own_name(p)

        def paint(d, w, h):
            d.text((w / 2, h * .38), own.lower() if p != "idrin" else own, font=fit(d, own.lower(), h * .50, w * .90, p), fill=WHITE, anchor="mm")
            d.text((w / 2, h * .82), common, font=fit(d, common, h * .20, w * .8, bold=False), fill=ICE, anchor="mm")
        put(f"name_{p}", paint)
    papers(put)
    x, y, w, h = RECTS["FIND"]                   # what stands on the table's glass until somebody asks
    sheet.paste(Image.open(os.path.join(HERE, "..", "ui", "instruments", "station_register.png")).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
    sheet.save(os.path.join(folder, "missing_sheet.jpg"), quality=93)


TABLE = 5.0, (-2.5, -2.5)                        # the big table's picture, in meters of the table itself


def floor(folder):
    """The carpet: along the walls its pile is trodden flat, most of all where most people stood. And the top of the table, polished by the arms of those who sat at it."""
    import worn_floor
    wall = [(13.35, -10.1), (28.3, -10.0), (26.95, -13.3), (24.35, -17.6), (21.6, -20.9), (17.0, -22.9), (13.35, -23.6), (13.35, -10.1)]
    worn_floor.draw(os.path.join(folder, "missing_floor.jpg"), *FLOOR, [dict(outline=[(11, -35), (36, -35), (36, -8), (11, -8)], color=(.020, .036, .068), worn=(.128, .146, .176), rough=.97, worn_rough=.62)],
                    [(wall, .95, .85), ([(12.3, -15), (15.0, -14.0)], 1.0, .9), ([(12.3, -15), (17, -18.5), (20.6, -23.6)], .9, .75), ([(13.5, -15), (18.5, -14.6)], .8, .55)],
                    [(16.3, -10.15, 1.15, 1), (21.1, -10.15, 1.15, 1), (22.9, -20.0, 1.3, 1), (14.9, -13.6, .8, .9), (19.6, -24.4, 1.6, .65)], 9)
    worn_floor.draw(os.path.join(folder, "missing_table.jpg"), *TABLE, [dict(outline=[(-2.4, -1), (2.4, -1), (2.4, 1), (-2.4, 1)], color=(.300, .195, .108), worn=(.430, .318, .205), rough=.56, worn_rough=.24, tiles=(2.4, .125), joint=.45, grain=.34)],
                    [([(x - .22, s * .66), (x + .22, s * .66)], .22, 1) for s in (-1, 1) for x in (-1.35, -.45, .45, 1.35)], [(x, s * .48, .20, .45) for s in (-1, 1) for x in (-1.35, -.45, .45, 1.35)], 4, 2048, .06)


if __name__ == "__main__":
    draw(sys.argv[1])
    floor(sys.argv[1])
