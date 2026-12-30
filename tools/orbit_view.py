"""run_blender.py orbit_view.py <home-system folder> <out folder> <Body[:lat,lon[,heading[,sun]]]> ... [km=400] : each body from low orbit, the way a pilot sees it."""
import bpy, sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world_look
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index("--") + 1:]
H, OUT = map(os.path.abspath, a[:2])
km = next((float(x[3:]) for x in a if x.startswith("km=")), 400)
data = json.load(open(os.path.join(H, "system_data.json"), encoding="utf-8"))
flat = {}
def walk(l):
    for p in l:
        flat[p["name"]] = p
        walk(p.get("moons") or [])
walk(data["planets"]); flat[data["star"]["name"]] = data["star"]
if data.get("companion"): flat[data["companion"]["name"]] = data["companion"]
cap = next((c for c in data["cities"] if c["capital"]), None)
for spec in a[2:]:
    if "=" in spec: continue
    name, _, rest = spec.partition(":")
    v = [float(x) for x in rest.split(",")] if rest else []
    lat, lon = v[:2] if len(v) > 1 else (cap["lat"] - 6, cap["lon"] - 6) if cap and name == data["home"] else (18, 35)
    head, high = v[2] if len(v) > 2 else 40, v[3] if len(v) > 3 else 38
    bpy.ops.wm.read_factory_settings(use_empty=True); world_look._suns.clear(); sc = bpy.context.scene
    f = flat[name]; R = f["radius_km"]
    bpy.ops.import_scene.gltf(filepath=os.path.join(H, f.get("model") or "bodies/" + name.lower().replace(" ", "_") + ".glb"))
    world_look.dress(os.path.join(H, "bodies"))
    la, lo, hd = map(math.radians, (lat, lon, head))
    up = Vector((math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)))
    east = Vector((-math.sin(lo), math.cos(lo), 0)); north = up.cross(east)
    fwd = north * math.cos(hd) + east * math.sin(hd); side = fwd.cross(up)
    alt = max(km / R, .05) if R < 20000 else .06
    s = (up * math.sin(math.radians(high)) + (side * .8 + fwd * .6).normalized() * math.cos(math.radians(high))).normalized()
    world_look.sun(s)
    if f is not data["star"]:
        l = bpy.data.lights.new("s", "SUN"); l.energy = 4.5; l.angle = .01; o = bpy.data.objects.new("s", l); sc.collection.objects.link(o); o.rotation_euler = s.to_track_quat("Z", "Y").to_euler()
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.002, .003, .006, 1)
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(c); sc.camera = c
    dip = math.acos(1 / (1 + alt)); look = (fwd * math.cos(dip + .30) - up * math.sin(dip + .30))
    c.location = up * (1 + alt); c.rotation_mode = "QUATERNION"
    z = -look; x = fwd.cross(up).normalized(); y = z.cross(x).normalized()
    c.rotation_quaternion = Matrix((x, y, z)).transposed().to_quaternion()
    c.data.angle = math.radians(62); c.data.clip_start, c.data.clip_end = .001, 100
    sc.render.engine = "BLENDER_EEVEE_NEXT"; sc.eevee.taa_render_samples = 48; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.filepath = os.path.join(OUT, f"orbit_{name.lower().replace(' ', '_')}.png"); bpy.ops.render.render(write_still=True)
    print("ORBIT", name, f"{alt * R:.0f} km up")
