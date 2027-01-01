"""Tests what a player can see of space from a bridge: numbers for every station, then five situations as pictures.

    python run_blender.py bridge_view.py <set folder> [measure] [combat] [mining] [diplomacy] [science] [exploration] [from=Seat_01] [nohull]

With no words after the folder it does everything. Pictures go to <folder>/renders/66_view_<situation>.png, taken from the
best forward station, or the one named with from=. Numbers go to <folder>/bridge_view.json.

Rays leave the eye of someone sitting or standing at each Seat_nn and Stand_nn. Glass lets them through; walls, consoles,
frames and the ship's own hull stop them. The hull counts only if the bridge file has an empty named Ship_Origin, placed
and turned the way the ship lies as seen from the bridge. Without it, the bow is taken to be where the room faces.
  screen  share of a 90-degree-wide game view that shows space, looking the way the station faces
  best    the same after turning the head to the best direction, up to 60 degrees to either side
  ahead   share of the 40-degree-wide area straight ahead of the SHIP that is visible, for aiming and following
  around  share of everything ahead of, beside, above and below the ship that is visible
"""
import glob
import json
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world_look  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
FOLDER = os.path.abspath(args[0])
FLEET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCENES = ["combat", "mining", "diplomacy", "science", "exploration"]
words = [a for a in args[1:] if "=" not in a and a != "nohull"] or ["measure", *SCENES]
station = next((a[5:] for a in args[1:] if a.startswith("from=")), None)
HIDE = ("Collision", "Trigger", "Icosphere", "Helper")


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.name.startswith(HIDE):
            o.hide_render = True
        if o.animation_data:                       # rest pose, with any shutter that rests closed opened
            o.animation_data.action = None
            for t in list(o.animation_data.nla_tracks):
                t.mute = not ("Shutter" in t.name and "Open" in t.name)
                if not t.mute:
                    bpy.context.scene.frame_set(max(bpy.context.scene.frame_current, math.ceil(t.strips[-1].frame_end)))
    return new


def clear(m):
    """Glass, force fields and invisible helpers let sight through."""
    if m is None:
        return False
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.use_nodes else None
    see = b and (b.inputs["Transmission Weight"].default_value > .3 or (not b.inputs["Alpha"].is_linked and b.inputs["Alpha"].default_value < .6))
    return bool(see or "invisible" in m.name.lower())


def solid(objects):
    """One search tree of everything that blocks sight, in world space."""
    verts, faces = [], []
    for o in objects:
        if o.type != "MESH" or o.name.startswith(HIDE):
            continue
        see = [clear(s.material) for s in o.material_slots] or [False]
        at, w = len(verts), o.matrix_world
        verts += [w @ v.co for v in o.data.vertices]
        faces += [[at + i for i in p.vertices] for p in o.data.polygons if not see[min(p.material_index, len(see) - 1)]]
    return BVHTree.FromPolygons(verts, faces)


def crew_height():
    f = next(iter(sorted(glob.glob(os.path.join(FOLDER, "*_crew.glb")) + glob.glob(os.path.join(FOLDER, "crew", "officer_*.glb")))))
    b = open(f, "rb").read()
    g = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
    return max(g["accessors"][p["attributes"]["POSITION"]]["max"][1] for m in g["meshes"] for p in m["primitives"])


def rays(yaw, wide, tall, n):
    """An even grid of directions over a game view; yaw turns it, 0 looks along -Y."""
    x, z = np.meshgrid(np.linspace(-1, 1, n) * math.tan(math.radians(wide / 2)), np.linspace(-1, 1, max(3, n * 9 // 16)) * math.tan(math.radians(tall / 2)))
    d = np.stack([x.ravel(), -np.ones(x.size), z.ravel()], 1)
    c, s = math.cos(yaw), math.sin(yaw)
    d = d @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    return d / np.linalg.norm(d, axis=1, keepdims=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
bridge_file = next(f for f in sorted(glob.glob(os.path.join(FOLDER, "*_bridge.glb"))))
room = load(bridge_file)
for o in room:                                   # this tool lights the room itself
    o.hide_render |= o.type == "LIGHT"
bpy.context.view_layer.update()
blocks = solid(room)
origin = next((o for o in room if o.name.startswith("Ship_Origin")), None) if "nohull" not in args else None
H = crew_height()
box = [o.matrix_world @ Vector(c) for o in room if o.type == "MESH" and not o.name.startswith(HIDE) for c in o.bound_box]
low, high = [Vector([f(v[i] for v in box) for i in range(3)]) for f in (min, max)]
hull, hull_blocks = [], None
SHIP = Matrix.LocRotScale(origin.matrix_world.translation, origin.matrix_world.to_quaternion(), None) if origin else Matrix()
TURN = np.array(SHIP.to_3x3())                     # some rooms are not turned the way the ship flies
if origin:
    ship_file = bridge_file.replace("_bridge.glb", ".glb")
    hull = load(ship_file)
    for o in hull:
        if o.parent is None:
            o.matrix_world = SHIP @ o.matrix_world
    bpy.context.view_layer.update()
    for o in hull:                                 # the hull is modeled closed, so open it around the room and its windows
        if o.type != "MESH":
            continue
        o.data = o.data.copy()
        b, w = bmesh.new(), o.matrix_world
        b.from_mesh(o.data)
        gone = [f for f in b.faces if all(low[k] - .9 < v < high[k] + .9 for k, v in enumerate(w @ f.calc_center_median()))]
        bmesh.ops.delete(b, geom=gone, context="FACES")
        b.to_mesh(o.data)
        b.free()
    hull_blocks = solid(hull)
def outside(eye, d):
    """True if someone looking from eye along d sees space."""
    d = Vector(d)
    return blocks.ray_cast(eye, d)[0] is None and (hull_blocks is None or hull_blocks.ray_cast(eye, d)[0] is None)


share = lambda eye, dirs: float(np.mean([outside(eye, d) for d in dirs]))
i = np.arange(900) + .5                            # even directions over the sphere, keeping those not behind the ship
ball = np.stack([np.sin(math.pi * (1 + 5 ** .5) * i) * np.sqrt(1 - (1 - 2 * i / 900) ** 2), np.cos(math.pi * (1 + 5 ** .5) * i) * np.sqrt(1 - (1 - 2 * i / 900) ** 2), 1 - 2 * i / 900], 1)
ball = ball[ball[:, 1] < .26] @ TURN.T
posts = {}
for o in sorted(room, key=lambda o: o.name):
    parts = o.name.split("_")
    if o.type != "EMPTY" or parts[0] not in ("Seat", "Stand") or not parts[-1].split(".")[0].isdigit():
        continue
    m = o.matrix_world
    f = (m.to_3x3() @ Vector((0, -1, 0))).normalized()
    eye = m.translation + Vector((0, 0, H * (.70 if parts[0] == "Seat" else .93))) + f * .08
    yaw = math.atan2(f.x, -f.y)
    turns = {a: share(eye, rays(yaw + math.radians(a), 90, 59, 32)) for a in range(-60, 61, 20)}
    best = max(turns, key=turns.get)
    posts[o.name] = dict(eye=[round(v, 3) for v in eye], faces_deg_from_bow=round(math.degrees(yaw)), screen=round(turns[0], 3), best=round(turns[best], 3),
                         best_turn_deg=best, ahead=round(share(eye, rays(0, 40, 24, 32) @ TURN.T), 3), around=round(share(eye, ball), 3))
if not posts:
    sys.exit("PROBLEM no Seat_nn or Stand_nn empties in " + bridge_file)
report = dict(bridge=os.path.basename(bridge_file), eye_height_standing=round(H * .93, 2), hull_included=bool(origin), stations=posts)
json.dump(report, open(os.path.join(FOLDER, "bridge_view.json"), "w", encoding="utf-8", newline="\n"), indent=1)
print(f"BRIDGE {os.path.basename(FOLDER)}, own hull {'included' if origin else 'NOT included: no Ship_Origin'}")
for k, p in posts.items():
    print(f"  {k:9s} faces {p['faces_deg_from_bow']:4d}  screen {p['screen']:4.0%}  best {p['best']:4.0%} at {p['best_turn_deg']:+d}  ahead {p['ahead']:4.0%}  around {p['around']:4.0%}")

# ---------------------------------------------------------------- the five situations
wanted = [s for s in SCENES if s in words]
if not wanted:
    sys.exit(0)
name = station or max(posts, key=lambda k: posts[k]["ahead"] * 2 + posts[k]["screen"] + posts[k]["around"])
eye, scene = Vector(posts[name]["eye"]), bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 32
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Medium High Contrast"
os.makedirs(os.path.join(FOLDER, "renders"), exist_ok=True)
for m in {t.material for o in room for t in o.material_slots if clear(t.material)}:      # clean window glass, not fogged by the room lights
    nt = m.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if nt and out:
        g = nt.nodes.new("ShaderNodeBsdfTransparent")
        g.inputs[0].default_value = (.93, .95, .96, 1)
        nt.links.new(g.outputs[0], out.inputs["Surface"])
        m.surface_render_method = "BLENDED"
for loc, power in (((0, 0, .85), 1400), ((0, .5, .85), 1000)):       # soft cabin light, so the room is neither black nor bright
    l = bpy.data.objects.new("Room light", bpy.data.lights.new("Room light", "POINT"))
    l.data.energy, l.data.color, l.data.shadow_soft_size = power, (1, .86, .7), .5
    l.data.specular_factor = 0                                     # no lamp spots mirrored in the glass
    l.location = [low[k] + (high[k] - low[k]) * (.5 + loc[k] * .5 if k < 2 else loc[k]) for k in range(3)]
    scene.collection.objects.link(l)
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy, sun.rotation_euler = 5, (math.radians(-58), 0, math.radians(48))   # over the viewer's shoulder: day side with some shadow
scene.collection.objects.link(sun)
bpy.context.view_layer.update()
cam = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
scene.collection.objects.link(cam)
scene.camera, cam.data.sensor_width, cam.data.angle, cam.data.clip_start, cam.data.clip_end, cam.location = cam, 36, math.radians(75), .05, 60000, eye


def sky(picture=None):
    w = scene.world = bpy.data.worlds.new("Sky")
    w.use_nodes = True
    nt, bg = w.node_tree, w.node_tree.nodes["Background"]
    if picture:
        t = nt.nodes.new("ShaderNodeTexEnvironment")
        t.image = bpy.data.images.load(picture)
        co, turn = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
        turn.inputs["Rotation"].default_value[2] = math.pi / 2                # the nebula, in the middle of the picture, goes to the front
        nt.links.new(co.outputs["Generated"], turn.inputs["Vector"])
        nt.links.new(turn.outputs["Vector"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.6
        return
    c, v, r = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB")
    v.inputs["Scale"].default_value = 160
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = .02, (1.4, 1.4, 1.5, 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = .06, (.002, .004, .011, 1)
    nt.links.new(c.outputs["Generated"], v.inputs["Vector"])
    nt.links.new(v.outputs["Distance"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], bg.inputs["Color"])


def place(path, size, distance, right, up, turn=0):
    """Puts a model outside: size in meters (None keeps it), distance ahead of the eye, right and up in degrees."""
    new = load(path)
    for o in new:
        if o.name.startswith("NightLights") or "_LOD1" in o.name or "_LOD2" in o.name:
            o.hide_render = True
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    a, b = [Vector([f(v[k] for v in pts) for k in range(3)]) for f in (min, max)]
    s = size / max(b - a) if size else 1
    r, u = math.radians(right), math.radians(up)
    to = eye + distance * Vector((-math.sin(r) * math.cos(u), -math.cos(r) * math.cos(u), math.sin(u)))
    m = Matrix.Translation(to) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Scale(s, 4) @ Matrix.Translation(-(a + b) / 2)
    for o in new:
        if o.parent is None:
            o.matrix_world = m @ o.matrix_world
    return new


other = lambda f, g: os.path.join(FLEET, f, g) if os.path.basename(FOLDER) != f else os.path.join(FLEET, "common-resolve", "common_resolve.glb")
for s in wanted:
    keep = set(bpy.data.objects)
    sky(os.path.join(FLEET, "shared", "nebulae", "remnant_sky.png") if s == "science" else None)
    aim = (0, 0)
    if s == "combat":                              # an attacker crossing ahead, and a second one higher and farther
        place(other("oathkeepers-anvil", "oathkeepers_anvil.glb"), None, 420, 7, 3, 60)
        place(other("oathkeepers-anvil", "oathkeepers_anvil.glb"), None, 900, -16, 9, 130)
    elif s == "mining":                            # a rock filling much of the view, a little low
        place(os.path.join(FLEET, "shared", "asteroids", "rocky_boulder.glb"), 160, 230, 4, -7)
        place(os.path.join(FLEET, "shared", "asteroids", "metal_nugget.glb"), 40, 330, -24, 6)
    elif s == "diplomacy":                         # another ship holding station close by, face to face
        place(other("open-horizon", "open_horizon.glb"), None, 260, -5, 1, 155)
    elif s == "exploration":                       # low over a living world
        worlds = os.path.join(FLEET, "common-resolve", "home-system", "bodies")
        place(os.path.join(worlds, "verity.glb"), 9000, 7600, 14, -24)
        world_look._suns.clear()
        world_look.dress(worlds, radius=4500 / world_look.SHELL)
        world_look.sun(sun.matrix_world.to_quaternion() @ Vector((0, 0, 1)))
    cam.rotation_euler = (Vector((0, -1, math.tan(math.radians(-2))))).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(FOLDER, "renders", f"66_view_{s}.png")
    bpy.ops.render.render(write_still=True)
    for o in [o for o in bpy.data.objects if o not in keep]:
        bpy.data.objects.remove(o)
print("VIEWS OK from", name)
