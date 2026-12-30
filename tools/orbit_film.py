"""run_blender.py orbit_film.py <home-system folder> <out.mp4> [Body] [draft] : a low orbit from the night side, through dawn, into full day.
The home world by default, on a path over its capital."""
import bpy, sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world_look
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--") + 1:]
draft = "draft" in a
a = [x for x in a if x != "draft"]
H, OUT = map(os.path.abspath, a[:2])
data = json.load(open(os.path.join(H, "system_data.json"), encoding="utf-8"))
flat = {}
def walk(l):
    for p in l:
        flat[p["name"]] = p
        walk(p.get("moons") or [])
walk(data["planets"])
home = data["home"] if isinstance(data["home"], str) else data["home"]["name"]
name = a[2] if len(a) > 2 else home
f = flat[name]; R = f["radius_km"]
cap = next((c for c in data["cities"] if c["capital"]), None) if name == home else None
la, lo = map(math.radians, (cap["lat"], cap["lon"]) if cap else (12, 30))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(H, f.get("model") or "bodies/" + name.lower().replace(" ", "_") + ".glb"))
world_look.dress(os.path.join(H, "bodies"))
up = Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)))
east = Vector((-math.sin(lo), math.cos(lo), 0)); north = up.cross(east)
fwd = (east * math.cos(.35) + north * math.sin(.35)).normalized()
axis = up.cross(fwd).normalized()                                   # the path is a great circle round this axis, through the capital
sun = (Matrix.Rotation(math.radians(108), 3, axis) @ up + axis * .22).normalized()       # the capital is still in the dark, dawn is just ahead
world_look.sun(sun)
l = bpy.data.lights.new("s", "SUN"); l.energy = 4.5; l.angle = .01
o = bpy.data.objects.new("s", l); sc.collection.objects.link(o); o.rotation_euler = sun.to_track_quat("Z", "Y").to_euler()
for m in [x for x in bpy.data.objects if x.type == "MESH"]:
    m.visible_shadow = m.name.startswith("Surface") or "Rings" in m.name
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree
co, vo, ra = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexVoronoi", "ShaderNodeValToRGB"))
vo.inputs["Scale"].default_value = 130
ra.color_ramp.elements[0].position, ra.color_ramp.elements[0].color = .03, (.8, .85, .9, 1)
ra.color_ramp.elements[1].position, ra.color_ramp.elements[1].color = .07, (.002, .003, .006, 1)
nt.links.new(co.outputs["Generated"], vo.inputs["Vector"]); nt.links.new(vo.outputs["Distance"], ra.inputs["Fac"]); nt.links.new(ra.outputs["Color"], nt.nodes["Background"].inputs["Color"])
c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(c); sc.camera = c
c.rotation_mode = "QUATERNION"; c.data.angle = math.radians(62); c.data.clip_start, c.data.clip_end = .001, 100
alt = max(500 / R, .055) if R < 20000 else .07
last, was = 16 * 24, None
for fr in range(1, last + 1, 4):
    t = (fr - 1) / (last - 1)
    m = Matrix.Rotation(math.radians(-24 + 84 * t), 3, axis)
    u, d = m @ up, m @ fwd
    dip = math.acos(1 / (1 + alt)) + .24
    look = d * math.cos(dip) - u * math.sin(dip)
    z = -look; x = d.cross(u).normalized(); y = z.cross(x).normalized()
    q = Matrix((x, y, z)).transposed().to_quaternion()
    if was and was.dot(q) < 0:
        q.negate()
    was = q
    c.location, c.rotation_quaternion = u * (1 + alt), q
    c.keyframe_insert("location", frame=fr); c.keyframe_insert("rotation_quaternion", frame=fr)
for fc in c.animation_data.action.fcurves:
    fc.extrapolation = "LINEAR"
r = sc.render
sc.frame_start, sc.frame_end, r.fps = 1, last, 24
r.engine = "BLENDER_EEVEE_NEXT"; sc.eevee.taa_render_samples = 12
sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
r.resolution_x, r.resolution_y = 1920, 1080
os.makedirs(os.path.dirname(OUT), exist_ok=True)
if draft:                                                           # four stills instead of a film
    r.resolution_percentage = 50
    for k, fr in enumerate((190, 250, 344, 380)):
        sc.frame_set(fr); r.filepath = f"{OUT[:-4]}_{k}.png"; bpy.ops.render.render(write_still=True)
    print("DRAFT OK"); sys.exit()
r.image_settings.file_format = "FFMPEG"; r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"; r.ffmpeg.constant_rate_factor, r.ffmpeg.gopsize = "HIGH", 24
r.filepath = OUT
bpy.ops.render.render(animation=True)
print("VIDEO OK", OUT, f"{os.path.getsize(OUT) / 1e6:.1f} MB")
