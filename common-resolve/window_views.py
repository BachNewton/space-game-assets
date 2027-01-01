"""Makes cabins.jpg: what one sees through the windows of the Common Resolve from outside, taken from its real rooms.

    python tools/run_blender.py common-resolve/window_views.py <folder with the rooms' .glb> <out folder> [samples] [folder for the views]

Behind each window of build_ship_heart.py lies a box of five plain faces, about 5 m deep. Each view is a half sphere seen from a place inside a
finished room, cast onto the faces of that box: from the window it looks like the room itself, and it moves with the eye like a real one.
4096 x 4096, sixteen cells of 1024. Each cell: back wall, floor, ceiling, left and right wall. The last cell: plain bulkhead, tones, curtains.
"""
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[sys.argv.index("--") + 1:]
ROOMS, OUT, SAMPLES = A[0], A[1], int(A[2]) if len(A) > 2 else 96
KEEP = A[3] if len(A) > 3 else ""                # a folder where the views stay, to try other strengths without taking them again
RES, CELL = 2048, 1024
FACES = {"back": (0, 0, 1024, 352), "floor": (0, 352, 1024, 224), "ceiling": (0, 576, 1024, 160), "left": (0, 736, 512, 288), "right": (512, 736, 512, 288)}      # x, y from the top, width, height
SKIN, BACK, LOW, HIGH = 32.6, 27.4, -1.5, 1.4   # the box, seen from the middle of the window: its outer and inner radius round the ship's axis, floor and ceiling
WIDE, HALF = 7.25, 3.6                          # degrees from the middle of a box to its side walls

CREW, OFFICER, MEDICAL = "common_resolve_crew_quarters.glb", "common_resolve_officer_quarters.glb", "common_resolve_medical_bay.glb"
Z, M = -2.7, .55                                # eye height on the quarters' deck
ALL, EVENING, NIGHT = ".", "Canopy|Niche|Bunk|Bench|Mirror|Cove", "Niche|Bunk|Cove|Mirror"
# cell: one wide view or two narrow ones. Each: room, place of the eye, where it looks (degrees from port, toward the stern), lamps, strength, color of the light
W, N, K = (1, 1, 1), (1, .90, .76), (.84, .93, 1)
VIEWS = [
    [(CREW, (-24.6, -92.7, Z), 37.5, ALL, .55, W)],                                                                             # the crew quarters themselves
    [(OFFICER, (23.0, -93.9, Z), 139, ALL, .5, W), (OFFICER, (25.9, -91.1, Z), 146, ALL, .5, W)],                                # the officer's bedroom and living room
    [(OFFICER, (24, -92, Z), 143, ALL, .42, W)],
    [(OFFICER, (24, -90, Z), 90, EVENING, .9, N)],
    [(OFFICER, (20, -90, Z), 180, ALL, .30, N)],
    [(OFFICER, (24, -89.5, Z), -90, EVENING, .8, N)],
    [(CREW, (-23.5, -93, Z), 37, EVENING, .35, W)],
    [(OFFICER, (24, -92, Z), 143, NIGHT, 2.2, N)],
    [(OFFICER, (20, -90, Z), 180, EVENING, 1.1, W)],
    [(OFFICER, (22.5, -95, Z), 180, ALL, .40, N), (CREW, (-14, -94, Z), 0, ALL, .36, W)],
    [(OFFICER, (22.5, -95, Z), 180, NIGHT, 2.0, N), (CREW, (-15, -90, Z), 0, ALL, .30, N)],
    [(CREW, (-14, -94, Z), 0, NIGHT, 1.3, N), (OFFICER, (19, -94.5, Z), -90, ALL, .30, W)],
    [(OFFICER, (19, -95, Z), 180, EVENING, 1.0, N), (CREW, (-15, -90, Z), 0, NIGHT, 1.3, K)],
    [(OFFICER, (22, -94.2, Z), 200, ALL, .26, N), (CREW, (-14.5, -92.5, Z), 0, NIGHT, 1.1, W)],
    [(MEDICAL, (16.5, -72.2, .55), 180, ALL, .30, K)],                                                                          # stands in for the science lab, which has no model yet
]
TONES = [(.50, .51, .52), (.085, .125, .18), (.16, .10, .065), (.22, .15, .10), (.07, .13, .24), (.30, .32, .34), (.035, .075, .035), (.06, .11, .045),
         (.13, .12, .11), (.20, .17, .13), (.42, .43, .43), (.24, .25, .26), (.11, .10, .13), (.06, .10, .11), (.02, .02, .022), (.33, .30, .25)]


def room(name):
    sys.path.insert(0, ROOT + "/tools")
    import room_lamps
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new("W")
    sc.world.color = (0, 0, 0)
    sc.render.engine, sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CYCLES", "GPU", SAMPLES, True
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    bpy.ops.import_scene.gltf(filepath=f"{ROOMS}/{name}")
    obs = list(bpy.data.objects)
    inv = next(o for o in obs if o.name.startswith("Ship_Origin")).matrix_world.inverted()
    for o in obs:
        if o.animation_data:
            o.animation_data_clear()
        if o.parent is None:
            o.matrix_world = inv @ o.matrix_world
        if o.type == "MESH" and re.match("Collision|Trigger|Corridor|Icosphere|.*Unsafe", o.name):
            o.hide_render = True
    lamps = [o for o in obs if o.type == "LIGHT"]
    room_lamps.as_area(lamps)
    room_lamps.glow_for_the_eye()
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type, cam.data.panorama_type, cam.data.clip_start = "PANO", "EQUIRECTANGULAR", .02
    cam.data.longitude_min, cam.data.longitude_max = -math.pi / 2, math.pi / 2
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "16"
    return lamps


def look(lamps, at, turn, on):
    sc = bpy.context.scene
    for o in lamps:
        o.hide_render = not re.search(on, o.name)
    sc.camera.location = at
    sc.camera.rotation_euler = Vector((math.cos(math.radians(turn)), math.sin(math.radians(turn)), 0)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(bpy.app.tempdir, "view.exr")
    bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(sc.render.filepath)
    a = np.empty(len(i.pixels), "f4")
    i.pixels.foreach_get(a)
    bpy.data.images.remove(i)
    return a.reshape(RES, RES, -1)[::-1, :, :3]


def cast(view, half):
    """The view from the window, laid on the faces of the box behind it."""
    out = np.zeros((CELL, CELL // (1 if half == WIDE else 2), 3), "f4")
    h = math.radians(half)
    share = 1 if half == WIDE else 2
    for face, (x, y, w, t) in FACES.items():
        w, x = w // share, x // share
        q = 3                                    # supersampled
        s, v = np.meshgrid((np.arange(w * q) + .5) / (w * q), (np.arange(t * q) + .5) / (t * q))
        if face == "back":
            r, side, z = np.full_like(s, BACK), 2 * s - 1, HIGH + (LOW - HIGH) * v
        elif face in ("floor", "ceiling"):       # the top of the picture is at the back wall
            r, side, z = BACK + (SKIN - BACK) * v, 2 * s - 1, np.full_like(s, LOW if face == "floor" else HIGH)
        else:                                    # as seen from the middle of the room: the back wall is on the right of the left wall
            r = SKIN + (BACK - SKIN) * s if face == "left" else BACK + (SKIN - BACK) * s
            side, z = np.full_like(s, -1 if face == "left" else 1), HIGH + (LOW - HIGH) * v
        X, Y = side * r * math.sin(h), SKIN + .12 - r * math.cos(h)
        lon, lat = np.arctan2(X, np.maximum(Y, .01)), np.arctan2(z, np.hypot(X, Y))
        i, j = np.clip((lon / math.pi + .5) * RES, 0, RES - 1).astype(int), np.clip((.5 - lat / math.pi) * RES, 0, RES - 1).astype(int)
        out[y:y + t, x:x + w] = np.clip(view[j, i], 0, 4).reshape(t, q, w, q, 3).mean((1, 3))
    return out


def plain():
    """Bulkhead as in the finished rooms, 16 tones, four curtains."""
    c = np.zeros((CELL, CELL, 3), "f4")
    px = 1024 / 5.1
    X, Y = np.meshgrid(np.arange(1024) / px, (400 - np.arange(400)) / px)
    a = np.where(Y[..., None] < .86, np.array((.035, .085, .20)), np.array((.48, .49, .49)))
    a[(Y > .86) & (Y < .90)] = (.20, .12, .06)
    a[(X % 1.275 < .012)] *= .35
    a[(np.abs(Y - 1.75) < .005) & (Y > .9)] *= .5
    a *= (.16 + .34 * np.exp(-((1.9 - Y) / .9) ** 2))[..., None] * (1 + .25 * np.cos(X * math.tau / 2.55))[..., None]
    c[:400] = a * (1, .96, .90)
    for k, t in enumerate(TONES):
        x, y = k % 8 * 128, 400 + k // 8 * 192
        c[y:y + 192, x:x + 128] = np.array(t) * np.linspace(.62, .22, 192)[:, None, None]
    u = np.arange(256) / 256
    for k, t in enumerate(((.34, .33, .30), (.10, .15, .23), (.22, .23, .24), (.24, .18, .13))):
        fold = .62 + .30 * np.sin(u * math.tau * 9 + .8 * np.sin(u * 17 + k)) + .08 * np.sin(u * math.tau * 23 + k)
        c[784:, k * 256:k * 256 + 256] = np.array(t) * fold[None, :, None] * np.linspace(.16, .30, 240)[:, None, None]
    return c


atlas = np.zeros((4096, 4096, 3), "f4")
jobs = [(v[0], k, n, len(c), v) for k, c in enumerate(VIEWS) for n, v in enumerate(c)]
for name in (CREW, OFFICER, MEDICAL):
    lamps = room(name)
    for _, k, n, of, (_, at, turn, on, strong, tint) in [j for j in jobs if j[0] == name]:
        kept = os.path.join(KEEP, f"{k}_{n}.npy") if KEEP else ""
        v = np.load(kept) if os.path.exists(kept) else look(lamps, at, turn, on)
        if KEEP:
            np.save(kept, v)
        c = cast(v, WIDE if of == 1 else HALF) * strong * tint
        y, x = k // 4 * CELL, k % 4 * CELL + n * CELL // 2
        atlas[y:y + CELL, x:x + c.shape[1]] = c
        print("VIEW", k, n, f"mean {c.mean():.3f}", flush=True)
atlas[3 * CELL:, 3 * CELL:] = plain()
atlas = atlas / (1 + .35 * atlas)                                               # lamps stay below white
s = np.where(atlas <= .0031308, atlas * 12.92, 1.055 * np.maximum(atlas, 1e-6) ** (1 / 2.4) - .055)
img = bpy.data.images.new("cabins", 4096, 4096)
img.pixels.foreach_set(np.dstack([s, np.ones((4096, 4096))])[::-1].astype("f4").ravel())
img.filepath_raw, img.file_format = f"{OUT}/cabins.jpg", "JPEG"
bpy.context.scene.render.image_settings.file_format, bpy.context.scene.render.image_settings.quality = "JPEG", 90
img.save(quality=90)
print("WROTE cabins.jpg")
