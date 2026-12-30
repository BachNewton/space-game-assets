"""Writes spec.json, the recipe of the Amarit people kit. Plain Python: python make_spec.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DYES = dict(linen=(.50, .43, .32), oat=(.36, .27, .17), chalk=(.52, .50, .45), terracotta=(.33, .085, .038), rust=(.20, .055, .025), ochre=(.42, .22, .055), clay_rose=(.38, .16, .11), moss=(.13, .15, .06), sage=(.22, .27, .17),
            indigo=(.028, .034, .105), faded_blue=(.10, .15, .24), sky=(.27, .39, .47), plum=(.12, .040, .070), walnut=(.10, .055, .03), charcoal=(.045, .042, .046))
WARM, COOL, PALE = ["terracotta", "rust", "ochre", "clay_rose"], ["indigo", "faded_blue", "moss", "plum"], ["linen", "oat", "chalk"]
MENDS = ["ochre", "terracotta", "faded_blue", "sage", "clay_rose", "oat"]
role = lambda w, panel, trim: dict(weight=w, dyes={"Panel": panel, "Trim": trim})
ROLES = dict(watchkeeper=role(3, "indigo", "terracotta"), mender=role(2, "ochre", "indigo"), drive_tender=role(1, "terracotta", "indigo"), medic=role(1, "sky", "indigo"), grower=role(1, "moss", "walnut"), teacher=role(1, "plum", "faded_blue"))
crew_cloth = dict(Tunic=["linen", "chalk", "oat"], Trousers=["indigo", "faded_blue", "charcoal"])
FEM, MASC = dict(Slim=[.25, .3], Broad=[.05, .15], Curvy=[.6, .25], Belly=[.10, .2]), dict(Slim=[.2, .3], Broad=[.5, .3], Curvy=[0, .05], Belly=[.18, .25])
SHORT, TALL = [.92, 1.01], [.97, 1.07]
ALL = ["low_bun", "high_knot", "cropped", "curls", "coils", "tail", "shaven"]
face = lambda build, height, hair, head, weight=1, **k: dict(weight=weight, build=build, height=height, hair=hair, head=head, **k)
FACES = dict(
    ilma=face(FEM, SHORT, ALL, dict(width=.073, height=.110, jaw=.50, eyes=dict(w=.0140, h=.0200), nose=dict(size=.0125, wide=7.5), mouth=dict(wide=10, lips=.0044, smile=2.2), brows=dict(thick=1.5, arch=3.6))),
    sena=face(FEM, TALL, ALL, dict(width=.067, height=.127, jaw=.54, eyes=dict(w=.0120, h=.0150, slant=-6), nose=dict(size=.0195, wide=6.5, up=22), mouth=dict(wide=10.5, lips=.0034), brows=dict(thick=1.7, arch=2.4, el=22, tilt=-2))),
    mirre=face(FEM, SHORT, ALL, dict(width=.082, height=.107, jaw=.48, eyes=dict(az=27, w=.0138, h=.0170), nose=dict(size=.0130, wide=11.5), mouth=dict(wide=13.5, lips=.0052, smile=2.4), brows=dict(thick=2.4, arch=2.6))),
    torv=face(MASC, TALL, ["low_bun", "cropped", "coils", "curls", "receding", "shaven", "tail"], dict(width=.084, height=.116, jaw=.68, square=2.7, eyes=dict(w=.0118, h=.0138), nose=dict(size=.0215, wide=13), mouth=dict(wide=14.5, lips=.0024), brows=dict(thick=3.4, arch=1.0, el=20))),
    kesto=face(MASC, TALL, ["low_bun", "high_knot", "cropped", "coils", "receding", "shaven", "tail"], dict(width=.072, height=.125, jaw=.66, square=2.8, eyes=dict(az=24, w=.0115, h=.0145), nose=dict(size=.0230, wide=8.5, up=21), mouth=dict(wide=12, lips=.0026, smile=.8), brows=dict(thick=2.8, arch=1.4, el=20, tilt=0))),
    bram=face(MASC, SHORT, ["cropped", "curls", "coils", "low_bun", "shaven"], dict(width=.086, height=.107, jaw=.64, square=2.1, eyes=dict(az=26, w=.0128, h=.0165), nose=dict(size=.0165, wide=14.5, up=12), mouth=dict(wide=14, lips=.0034, smile=2.6), brows=dict(thick=2.6, arch=3.2, el=22))),
    old_anwe=face(FEM, SHORT, ["low_bun", "high_knot", "cropped", "tail"], dict(width=.071, height=.113, jaw=.56, eyes=dict(w=.0118, h=.0138, open_up=30), nose=dict(size=.0185, wide=8.5), mouth=dict(wide=10.5, lips=.0020), brows=dict(thick=1.3, arch=2.0, el=19.5), ears=dict(long=.030)), .5, age="old"),
    old_dorro=face(MASC, SHORT, ["cropped", "receding", "low_bun", "shaven"], dict(width=.080, height=.120, jaw=.66, square=2.5, eyes=dict(w=.0112, h=.0130, open_up=28), nose=dict(size=.0225, wide=12.5), mouth=dict(wide=12.5, lips=.0020, smile=1.0), brows=dict(thick=3.0, arch=1.6, el=19.5), ears=dict(long=.032)), .5, age="old"),
)
HAIR = dict(
    low_bun=dict(weight=1.2, hair=dict(front=50, temple=40, thick=.009, bun=.030)),
    high_knot=dict(weight=1, hair=dict(front=50, temple=42, thick=.007, bun=.034, bun_el=38)),
    cropped=dict(weight=1, hair=dict(front=52, temple=42, thick=.006)),
    curls=dict(weight=1, hair=dict(front=49, temple=38, thick=.013, lumps=.8, lump_size=30)),
    coils=dict(weight=1, hair=dict(front=51, temple=41, thick=.0075, lumps=.55, lump_size=22)),
    tail=dict(weight=.8, hair=dict(front=50, temple=40, thick=.008, long=.13)),
    receding=dict(weight=.9, hair=dict(front=66, temple=44, thick=.006)),
    shaven=dict(weight=.5, hair=None),
)
band = lambda mat, path, size, **k: dict(kind="band", mat=mat, path=path, size=size, **k)
YOUNG = [n for n, f in FACES.items() if f.get("age") != "old"]
EXTRAS = dict(
    beard=dict(chance=.4, slot="beard", faces=["torv", "kesto", "bram", "old_dorro"], signs=[
        dict(kind="patch", mat="hair", area=(-36, 36, -67, -48), high=.0060, bow=4, n=6, mirror=False),
        dict(kind="patch", mat="hair", area=(20, 82, -47, -31), high=.0050, skew=17, wedge=.6, n=8)]),
    gold_dots=dict(chance=.25, slot="cheek", faces=YOUNG, signs=[dict(kind="dots", mat="gold", path=[(47, -13), (54, -10), (61, -6)], size=.0026, tall=.6)]),
    freckles=dict(chance=.25, slot="cheek", faces=YOUNG, signs=[dict(kind="dots", mat="skin2", path=[(34, -17), (42, -14), (47, -21)], size=.0019, tall=.3)]),
    age_lines=dict(chance=1, slot="cheek", faces=["old_anwe", "old_dorro"], signs=[band("skin2", [(17, -20), (24, -29), (26, -38)], .0011, flat=.5)]),
)
spec = dict(
    species="amarit", name="amarit", base="../amarit_crew.glb", skin=["Skin"],
    outfits=dict(
        uniform=dict(file="parts/uniform.glb", roles=ROLES, dyes=crew_cloth, rank_choices=[0, 1, 1, 2, 2, 3]),
        uniform_mended=dict(file="parts/uniform_mended.glb", roles=ROLES, dyes=crew_cloth | dict(Mend=["ochre", "terracotta", "faded_blue", "sage", "clay_rose"]), rank_choices=[1, 2, 2, 3, 3]),
        apron=dict(file="parts/apron.glb", dyes=dict(Shirt=PALE + ["faded_blue"], Apron=WARM + ["moss"], Pocket=["indigo", "walnut", "ochre", "plum"], Trousers=["indigo", "faded_blue", "walnut", "charcoal"], Mend=MENDS, Scarf=WARM + COOL)),
        coat=dict(file="parts/coat.glb", dyes=dict(Coat=["indigo", "moss", "plum", "rust", "walnut"], Trim=["terracotta", "ochre", "oat"], Shirt=PALE, Trousers=["walnut", "charcoal", "faded_blue"], Mend=MENDS, Scarf=WARM + PALE)),
        gown=dict(file="parts/gown.glb", dyes=dict(Gown=PALE + ["clay_rose", "sage"], Stole=["indigo", "plum", "moss", "rust"], Hem=["terracotta", "ochre", "faded_blue"], Mend=MENDS, Scarf=WARM + COOL)),
        field=dict(file="parts/field.glb", not_hair=["tail"], dyes={"Quilt": ["moss", "walnut", "faded_blue", "rust", "charcoal"], "Yoke": ["terracotta", "ochre", "plum", "indigo"], "Sleeve left": ["indigo", "moss", "clay_rose", "faded_blue"],
                                                                "Sleeve right": ["oat", "sage", "terracotta", "linen"], "Mend": ["ochre", "clay_rose", "sky", "linen"], "Field trousers": ["walnut", "charcoal", "plum"],
                                                                "Leg wraps": PALE, "Scarf": ["terracotta", "ochre", "sky", "plum"]}),
    ),
    faces=FACES, hair=HAIR,
    hair_colors=dict(black=(.020, .020, .035), dark_brown=(.035, .018, .012), brown=(.095, .042, .020), chestnut=(.150, .048, .020), ash=(.21, .16, .11), grey=(.29, .285, .29), white=(.56, .54, .51)),
    tone_hair=dict(night=["black", "dark_brown", "grey", "white"], bronze=["black", "dark_brown", "brown", "grey", "white"]), old_hair_colors=["grey", "white"],
    face_extras=EXTRAS,
    gear=dict(pack=dict(file="parts/pack.glb", bone="chest", slot="back"), pouches=dict(file="parts/pouches.glb", bone="hips", slot="belt"), tool_roll=dict(file="parts/tool_roll.glb", bone="hips", slot="belt"),
              shoulder_lamp=dict(file="parts/shoulder_lamp.glb", bone="chest", slot="shoulder"), scarf=dict(file="parts/scarf.glb", bone="chest", slot="neck")),
    groups=dict(crew=dict(outfits=dict(uniform=1, uniform_mended=1)), away_team=dict(outfits=["field"], hair=[h for h in HAIR if h != "tail"], gear=dict(pack=.8, pouches=.75, tool_roll=.5, shoulder_lamp=.6, scarf=.4)),
                civilians=dict(outfits=dict(apron=1, coat=1, gown=.8), gear=dict(scarf=.35))),
    build=FEM, height=[.92, 1.07], dye_colors=DYES,
)
json.dump(spec, open(os.path.join(HERE, "spec.json"), "w", encoding="utf-8"), indent=1)
print("SPEC OK", len(FACES), "faces", len(HAIR), "haircuts")
