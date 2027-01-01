"""Builds the hand equipment of the Standing Order's crew.

Run:  python ../tools/run_blender.py build_equipment.py [--draft]

Writes compliance_rod.glb, lance_carbine.glb, inspection_set.glb and renders/19 and 20.
Metres. Origin at the main grip, working end along -Y, +Z up. Shapes repeat the ship: slabs, square grids, one lit edge.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "build_ship.py")).read().split("# ================================================================ CAPTURE GATE")[0])
GRIP = SHADOW


def item(name):
    return empty(name, size=.1)


def part(b, name, parent, pivot=(0, 0, 0)):
    return b.done(name, parent, pivot, .25)


def slab(b, y0, y1, w, h, m, z=0.0, c=.003, x=0.0):
    b.box((x - w / 2, y0, z - h / 2), (x + w / 2, y1, z + h / 2), m, chamfer=c)


def ribbed_grip(b, y0, y1, w, h, n):
    slab(b, y0, y1, w, h, GRIP, 0, .005)
    for k in range(n):
        y = y0 + (k + .5) * (y1 - y0) / n
        slab(b, y - .003, y + .003, w + .004, h + .004, OLIVE, 0, .002)


# ================================================================ COMPLIANCE ROD: telescoping control rod with a restraint clamp
rod = item("ComplianceRod")
b = Build()
ribbed_grip(b, -.070, .075, .034, .040, 11)
slab(b, .075, .150, .044, .050, OLIVE, c=.006)                    # power cell
slab(b, .150, .164, .034, .038, STEEL)
slab(b, .085, .140, .006, .004, LAMP, .026, 0)
slab(b, -.105, -.070, .052, .058, OLIVE, c=.006)                  # guard and controls
slab(b, -.098, -.078, .016, .010, OCHRE, .031, .002)
slab(b, -.320, -.105, .040, .046, ARMOR, c=.005)
for s in (-1, 1):
    for k in range(6):                                            # square vent cells along the housing
        y = -.135 - k * .030
        b.box((s * .0195, y - .009, -.011), (s * .0212, y + .009, .011), STEEL)
        b.box((s * .0200, y - .0065, -.0085), (s * .0216, y + .0065, .0085), SHADOW)
slab(b, -.330, -.314, .046, .052, STEEL)
part(b, "ComplianceRod_Handle", rod)
b = Build()
slab(b, -.336, -.112, .030, .036, STEEL)
slab(b, -.344, -.332, .036, .042, OLIVE)
for s in (-1, 1):
    b.box((s * .0145, -.325, -.003), (s * .0156, -.135, .003), LAMP)
stage1 = part(b, "ComplianceRod_Stage1", rod, (0, -.22, 0))
b = Build()
slab(b, -.352, -.128, .021, .027, WORN, c=.002)
slab(b, -.392, -.350, .044, .050, OLIVE, c=.005)                  # clamp housing
slab(b, -.384, -.360, .048, .030, STEEL, c=.002)
slab(b, -.397, -.390, .030, .030, SHADOW)
slab(b, -.399, -.394, .018, .018, LAMP, 0, 0)
stage2 = part(b, "ComplianceRod_Stage2", stage1, (0, -.25, 0))
stage2.location = (0, -.03, 0)
jaws = []
for s, n in ((1, "Upper"), (-1, "Lower")):
    b = Build()
    P = [(-.372, .026), (-.402, .044), (-.452, .046), (-.478, .030), (-.486, .012)]
    for (y0, z0), (y1, z1) in zip(P, P[1:]):
        b.beam((0, y0, s * z0), (0, y1, s * z1), .026, .013, STEEL)
    for y, z in P[1:-1]:
        b.box((-.014, y - .008, s * z - .008), (.014, y + .008, s * z + .008), OLIVE, chamfer=.002)
    b.beam((0, -.410, s * .036), (0, -.450, s * .038), .020, .010, GRIP)              # soft pads face inward
    b.drum((0, -.372, s * .026), (1, 0, 0), .009, .009, .034, STEEL, sides=14)
    b.box((-.013, -.489, s * .008), (.013, -.480, s * .016), OCHRE)
    j = part(b, f"ComplianceRod_Jaw{n}", stage2, (0, -.372, s * .026))
    j.location = (0, -.122, s * .026)
    jaws.append((j, s))
ALONG = (math.radians(90), 0, 0)                                 # a hand along the handle: thumb toward the working end, knuckles down
empty("Grip_Main", rod, (0, 0, 0), .04).rotation_euler = ALONG
empty("Grip_Off", rod, (0, -.21, 0), .04).rotation_euler = ALONG
empty("Holster", rod, (.026, -.08, 0), .04)
empty("Tip", stage2, (0, -.20, 0), .04)
helper_box("Collision_ComplianceRod", (-.026, -.490, -.055), (.026, .164, .055), rod)

# ================================================================ LANCE CARBINE: slab-sided emitter with a vent grid and carrying handle
gun = item("LanceCarbine")
b = Build()
G = lambda y, z: Vector((0, y, z))
b.beam(G(.012, .030), G(.026, -.085), .034, .050, GRIP, up=FORE)                       # pistol grip, raked back
for k in range(6):
    c = G(.012, .030).lerp(G(.026, -.085), .30 + k * .12)
    b.box((-.019, c.y - .026, c.z - .003), (.019, c.y + .026, c.z + .003), OLIVE, chamfer=.001)
for p, q in ((G(-.058, .030), G(-.054, -.012)), (G(-.054, -.012), G(.000, -.012))):     # trigger guard and trigger
    b.beam(p, q, .014, .006, STEEL)
b.beam(G(-.030, .028), G(-.026, .002), .008, .008, OCHRE)
prof = lambda x, k=0: [Vector((x, y + (.004 * k if y < 0 else -.004 * k), z)) for y, z in (
    (-.300, .036), (-.330, .060), (-.330, .108), (-.300, .128), (.170, .128), (.205, .112), (.205, .050), (.180, .030), (-.20, .030))]
b.skin([prof(-.030, 1), prof(-.027), prof(.027), prof(.030, 1)], (ARMOR,), cap=(ARMOR, ARMOR), plain=(0, 1, 2))
for s in (-1, 1):                                                 # square vent grid on both flanks
    b.box((s * .029, -.215, .045), (s * .0325, -.020, .117), OLIVE)
    for i in range(6):
        for j in range(2):
            y, z = -.198 + i * .032, .063 + j * .036
            b.box((s * .031, y - .013, z - .014), (s * .0345, y + .013, z + .014), STEEL)
            b.box((s * .032, y - .0095, z - .0105), (s * .0350, y + .0095, z + .0105), LAMP if (i, j) == (0, 1) else SHADOW)
    b.box((s * .029, .015, .050), (s * .0325, .075, .112), WORN, chamfer=.001)           # power cell surround
    for y in (.110, .165):
        b.drum((s * .031, y, .045), (1, 0, 0), .004, .004, .006, STEEL, sides=10)
    b.box((s * .0295, .095, .078), (s * .0315, .190, .086), OCHRE)
slab(b, -.352, -.326, .050, .062, STEEL, .084)                    # square emitter
slab(b, -.420, -.350, .036, .046, WORN, .084)
for k in range(4):
    slab(b, -.366 - k * .016, -.358 - k * .016, .046, .056, OLIVE if k % 2 else STEEL, .084, .002)
b.box((-.013, -.4215, .066), (.013, -.419, .102), SHADOW)
b.box((-.007, -.4230, .074), (.007, -.420, .094), LAMP)
slab(b, .200, .218, .052, .098, GRIP, .078, .006)                 # shoulder pad
for y in (-.165, .085):                                           # carrying handle with the sight under it
    b.box((-.010, y - .012, .124), (.010, y + .012, .186), STEEL, chamfer=.003)
b.box((-.014, -.185, .180), (.014, .105, .200), OLIVE, chamfer=.005)
b.box((-.0165, -.110, .176), (.0165, .040, .196), GRIP, chamfer=.005)
b.box((-.012, -.070, .128), (.012, -.010, .150), STEEL, chamfer=.003)
b.box((-.008, -.0715, .132), (.008, -.0695, .146), LAMP)
b.box((-.0205, -.250, .004), (.0205, -.150, .032), GRIP, chamfer=.006)                  # fore grip
for k in range(5):
    b.box((-.022, -.241 + k * .020, .003), (.022, -.235 + k * .020, .030), OLIVE, chamfer=.001)
part(b, "LanceCarbine_Body", gun)
b = Build()
slab(b, .022, .068, .066, .050, OLIVE, .081, .003)                # power cell slides out to the right
b.box((-.036, .030, .066), (-.032, .060, .096), STEEL)
b.box((.0325, .036, .072), (.0345, .054, .090), LAMP)
b.box((-.0375, .038, .078), (-.0355, .052, .084), OCHRE)
cell = part(b, "LanceCarbine_Cell", gun, (0, .045, .081))
empty("Grip_Main", gun, (0, 0, 0), .04)
empty("Grip_Off", gun, (0, -.200, .016), .04).rotation_euler = Matrix(((0, 1, 0), (0, 0, -1), (-1, 0, 0))).to_euler()      # palm up under the fore-end, thumb forward
empty("Holster", gun, (0, -.035, .190), .04)
empty("Muzzle", gun, (0, -.424, .084), .06)
helper_box("Collision_LanceCarbine_Body", (-.036, -.424, .002), (.036, .218, .200), gun)
helper_box("Collision_LanceCarbine_Grip", (-.019, -.030, -.090), (.019, .052, .010), gun)

# ================================================================ INSPECTION SET: wand, reader block and tag printer on one cable
kit = item("InspectionSet")
b = Build()
ribbed_grip(b, -.060, .065, .032, .036, 9)
slab(b, .065, .090, .036, .040, OLIVE, c=.004)
slab(b, -.115, -.060, .038, .042, OLIVE, c=.005)
slab(b, -.105, -.080, .014, .008, OCHRE, .022, .002)
slab(b, -.250, -.115, .024, .024, STEEL, c=.002)
for k in range(4):
    slab(b, -.140 - k * .028, -.132 - k * .028, .030, .030, WORN, c=.001)
b.box((-.055, -.285, -.012), (.055, -.250, .012), OLIVE, chamfer=.004)                   # square loop head
for s in (-1, 1):
    b.box((s * .055, -.375, -.010), (s * .040, -.283, .010), ARMOR, chamfer=.002)
    b.box((s * .041, -.372, -.0035), (s * .0385, -.288, .0035), LAMP)
b.box((-.055, -.390, -.010), (.055, -.374, .010), ARMOR, chamfer=.002)
b.box((-.038, -.3755, -.0035), (.038, -.373, .0035), LAMP)
part(b, "InspectionSet_Wand", kit)
RP = Vector((.340, -.060, -.020))                                 # reader block, carried in the left hand
b = Build()
rb = lambda x0, y0, z0, x1, y1, z1, m, c=0.0: b.box(RP + Vector((x0, y0, z0)), RP + Vector((x1, y1, z1)), m, chamfer=c)
rb(-.075, -.110, -.022, .075, .105, .022, ARMOR, .006)
rb(-.080, -.115, -.012, .080, -.085, .012, OLIVE, .004)
rb(-.080, .080, -.012, .080, .110, .012, OLIVE, .004)
rb(-.058, -.075, .021, .058, .020, .025, SHADOW, .001)            # display: plain bars, no writing
for k, w in enumerate((.090, .060, .075, .040)):
    rb(-.048, -.062 + k * .020, .0245, -.048 + w, -.052 + k * .020, .0258, LAMP)
for i in range(4):
    rb(-.054 + i * .029, .034, .021, -.034 + i * .029, .052, .027, OCHRE if i == 3 else STEEL, .001)
rb(-.050, .062, .020, .050, .078, .030, WORN, .002)               # tag printer slot
rb(-.040, .066, .029, .040, .071, .0308, SHADOW)
for s in (-1, 1):
    rb(s * .074, -.060, -.018, s * .086, .060, .018, GRIP, .003)
    for k in range(5):
        rb(s * .084, -.048 + k * .022, -.016, s * .088, -.040 + k * .022, .016, OLIVE)
part(b, "InspectionSet_Reader", kit)
b = Build()                                                       # cable hanging between the two
P = [Vector((0, .088, 0)), Vector((0, .150, -.015)), Vector((.05, .215, -.075)), Vector((.17, .235, -.115)), Vector((.29, .200, -.085)),
     RP + Vector((0, .140, -.006)), RP + Vector((0, .104, 0))]
line = []
for i in range(len(P) - 1):
    q0, q1, q2, q3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
    for u in (k / 6 for k in range(6)):
        line.append(.5 * (2 * q1 + (q2 - q0) * u + (2 * q0 - 5 * q1 + 4 * q2 - q3) * u * u + (3 * q1 - q0 - 3 * q2 + q3) * u ** 3))
line.append(P[-1])
rings = []
for k, p in enumerate(line):
    d = (line[min(k + 1, len(line) - 1)] - line[max(k - 1, 0)]).normalized()
    u = d.cross(UP).normalized()
    v = u.cross(d)
    rings.append([p + (u * math.cos(t) + v * math.sin(t)) * .0048 for t in (2 * math.pi * j / 8 for j in range(8))])
for r0, r1 in zip(rings, rings[1:]):
    b.hull(r0, r1, (sum(r0, Vector()) + sum(r1, Vector())) / 16, GRIP, (False, False))
for p in (P[0], P[-1]):
    b.box(p - Vector((.009, .010, .009)), p + Vector((.009, .010, .009)), OCHRE, chamfer=.002)
part(b, "InspectionSet_Cable", kit)
b = Build()                                                       # the tag, blank but for a punched square and an ochre edge
rb(-.034, .0675, -.012, .034, .0690, .0300, PALE)
rb(-.034, .0672, .022, .034, .0693, .0290, OCHRE)
rb(-.006, .0670, .006, .006, .0695, .016, SHADOW)
tag = part(b, "InspectionSet_Tag", kit, RP + Vector((0, .068, .009)))
empty("Grip_Main", kit, (0, 0, 0), .04).rotation_euler = Matrix(((0, -1, 0), (0, 0, -1), (1, 0, 0))).to_euler()      # the probe lies in the upturned palm: thumb forward, knuckles to the left
empty("Grip_Off", kit, RP + Vector((.082, 0, 0)), .04)
empty("Holster", kit, (0, .02, -.020), .04)
empty("Sensor", kit, (0, -.330, 0), .06)
helper_box("Collision_InspectionSet_Wand", (-.055, -.390, -.022), (.055, .092, .024), kit)
helper_box("Collision_InspectionSet_Reader", RP + Vector((-.088, -.115, -.022)), RP + Vector((.088, .110, .031)), kit)

# ================================================================ CLIPS AND EXPORT
one_shot(stage1, "Rod_Extend", "location", 1, -.200, 25)
one_shot(stage2, "Rod_Extend", "location", 1, -.200, 25)
for j, s in jaws:                                                 # opens wide, then shuts on a wrist or a hatch wheel
    key(j, "rotation_euler", 0, [(f, -s * math.radians(34) * (ease(1, 10, f) - ease(16, 25, f))) for f in range(1, 26, 2)])
    bake(j, "Clamp_Grab")
one_shot(cell, "Cell_Eject", "location", 0, -.085, 25)
one_shot(tag, "Tag_Print", "location", 2, .040, 25)
for root, name in ((rod, "compliance_rod"), (gun, "lance_carbine"), (kit, "inspection_set")):
    export(name + ".glb", root, 25)
    obs = visible(root.children_recursive)
    pts = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
    print("BUILD", name, "triangles", triangles(obs), "size", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 3) for i in range(3)],
          "materials", len({p.material_index for o in obs for p in o.data.polygons}))

# ================================================================ RENDERS, with the crew member from stelk_crew.blend
crew = {"__name__": "crew", "__file__": os.path.join(HERE, "build_character.py")}
exec(open(crew["__file__"]).read().split("# ================================================================ CREW")[0], crew)
crew["studio"]()
scene = bpy.context.scene


def bring(name, at, turn, clips=()):
    have = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, name + ".glb"))
    new = [o for o in bpy.data.objects if o not in have]
    for o in new:
        o.hide_render = o.name.startswith("Collision_")
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = t.name not in clips
    top = next(o for o in new if o.parent is None)
    top.rotation_mode = "XYZ"
    top.location, top.rotation_euler = at, turn
    return top


def lights(energy, distance):
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.data.energy *= energy
            o.location *= distance


tops = [bring("compliance_rod", (-.42, .10, .058), (0, 0, 0), ("Rod_Extend",)), bring("lance_carbine", (-.10, .06, .038), (0, math.pi / 2, 0)),
        bring("inspection_set", (.30, .02, .125), (0, 0, 0), ("Tag_Print",))]
scene.frame_set(25)
lights(.26, .55)
crew["shoot"]("19_equipment", (.40, -1.75, 1.35), (.08, -.13, .03), 42, (1600, 900))
lights(1 / .26, 1 / .55)
for t in tops:
    for o in [t, *t.children_recursive]:
        o.hide_render = True
with bpy.data.libraries.load(os.path.join(HERE, "stelk_crew.blend")) as (src, dst):
    dst.objects = ["StelkRig", "StelkOfficial", "StelkHead"]
for o in dst.objects:
    bpy.context.collection.objects.link(o)
rig = bpy.data.objects["StelkRig"]


def arm_to(tag, palm, direction, pole):
    """Aims for one arm so that its palm lands on a point with the hand along a direction."""
    B, d = crew["BONES"], Vector(direction).normalized()
    s, a, c = B[f"upper_arm_{tag}"][0], .29, .265
    v = Vector(palm) - d * .10 - s
    r = min(v.length, (a + c) * .998)
    u = v.normalized()
    side = (Vector(pole) - u * Vector(pole).dot(u)).normalized()
    k = (a * a + r * r - c * c) / (2 * r)
    elbow = u * k + side * math.sqrt(max(a * a - k * k, 0))
    return {f"upper_arm_{tag}": tuple(elbow), f"forearm_{tag}": tuple(u * r - elbow), f"hand_{tag}": tuple(d)}


AT = Vector((-.125, -.285, 1.245))
# right hand round the pistol grip with the index finger in the guard; left palm under the fore grip, fingers up its far side
aims = {**arm_to("R", AT + Vector((-.034, .002, -.034)), (.06, -1, -.06), (-.6, .3, -1)),
        **arm_to("L", AT + Vector((.004, -.222, -.026)), (-1, -.12, .04), (.8, .1, -1))}
aims.update({"fingers_R": (1, -.10, 0), "fingertips_R": (.15, 1, .02), "finger_index_R": (.42, -1, .02),
             "fingers_L": (-.30, -.05, 1), "fingertips_L": (1, 0, .25), "finger_index_L": (-.05, -.12, 1)})
rig.animation_data_clear()
crew["pose"](rig, 1, aims=aims, turns={"head": [((0, 0, 1), 8)]})
bring("lance_carbine", AT, (0, 0, 0))
scene.frame_set(1)
crew["shoot"]("20_equipment_held", (-2.6, -3.75, 1.40), (-.02, -.10, .94), 74, (900, 1200))
print("ALL DONE")
