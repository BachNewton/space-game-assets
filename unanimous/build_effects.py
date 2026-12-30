"""Builds the Assent's effect models, each its own .glb in effects/.

beam.glb          the Still Lance: one calm thread, 1 m along -Y, made to be stretched
torpedo.glb       a Reminder: a 5 m sealed porcelain pod that follows and does not hurry
tractor_beam.glb  the Invitation: nested open veils widening away from the dish, 1 m along -Y
shield.glb        a skin of slow currents measured from the finished ship, close to every part of it, at true scale

Run build_ship.py first.  python ../tools/run_blender.py build_effects.py [beam torpedo tractor shield]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hull
from kit import *
from mathutils.kdtree import KDTree

fresh(5)
CORE = add_mat(material("Lance thread", (1, .70, .74), 0, .5, 4.0, (1, .40, .48)))
HAZE = add_mat(material("Lance haze", (1, .35, .42), 0, 1, 1.5, (1, .24, .33), .24, both=True))
VEIL = add_mat(material("Invitation veil", (1, .62, .66), 0, 1, .8, (1, .42, .48), .13, both=True))
back = aim((0, 0, 0), (0, -1, 0))                     # lathe frame looking along -Y

if wanted("beam"):
    root = empty("StillLance_Beam", None)
    g = Geo()
    g.lathe(back, [(0, .045), (1, .045)], CORE, n=12)
    g.obj("Beam_Core", root)
    g = Geo()
    for r, sx in ((.11, 1.0), (.19, .45)):
        g.lathe(back, [(0, r), (1, r)], HAZE, (None, None), 16, sx=sx)
    g.obj("Beam_Haze", root)
    export("effects/beam.glb", root)

if wanted("torpedo"):
    root = empty("Reminder_Torpedo", None)
    g = Geo()
    g.lathe(back, [(-2.3, .46), (-1.9, .78), (-.9, 1.08), (.4, 1.10), (1.5, .86), (2.2, .46), (2.5, .10)], PORCELAIN, (BLACK, PORCELAIN), 32, sy=.86)
    for y, r in ((-.55, 1.105), (.75, 1.065)):
        g.lathe(back, [(y - .07, r - .03), (y - .05, r + .008), (y + .05, r + .006), (y + .07, r - .03)], BLACK, (None, None), 32, sy=.86)
    g.lathe(back, [(.08, 1.06), (.10, 1.118), (.16, 1.118), (.18, 1.06)], ROSE, (None, None), 32, sy=.86)
    for k in range(4):                                # steering vanes that lie almost flat, and thruster ports
        m = R(90 * k + 45, "Y")
        g.rings([[m @ V((x, y, z)) for x, y in ((-.045, 1.15), (.045, 1.15), (.045, 2.0), (-.045, 2.0))] for z in (.60, 1.02)], PORCELAIN)
        g.lathe(m @ aim((0, -1.55, .72), (0, 0, 1)), [(-.05, .10), (.10, .085), (.09, .06), (.0, .05)], [METAL, METAL, BLACK], (None, BLACK), 12)
        g.lathe(m @ aim((0, 1.05, .92), (0, 0, 1)), [(-.05, .09), (.10, .075), (.09, .055), (.0, .045)], [METAL, METAL, BLACK], (None, BLACK), 12)
    g.lathe(aim((0, 2.25, 0), (0, 1, 0)), [(-.1, .34), (.12, .42), (.42, .50), (.42, .44), (.12, .30)], [METAL, METAL, METAL, BLACK], (None, ROSE), 24)
    g.lathe(aim((0, -2.46, 0), (0, -1, 0)), [(-.05, .12), (.03, .09), (.06, .04)], ROSE, n=14)
    g.obj("Torpedo_Body", root)
    facing("Exhaust", root, (0, 2.67, 0), (0, 1, 0))
    collider("Collision_Torpedo", root, [(r * math.cos(a), y, r * math.sin(a)) for y, r in ((-2.5, .1), (-1.5, .9), (.9, 1.1), (2.67, .5)) for a in np.arange(0, 6.2, .785)])
    export("effects/torpedo.glb", root)

if wanted("tractor"):
    root = empty("Invitation_Field", None)
    for k, (r0, r1, wave) in enumerate(((.10, .36, .05), (.075, .25, .045), (.04, .14, .03))):
        g = Geo()
        t, a = np.linspace(0, 1, 9), 2 * np.pi * np.arange(36) / 36
        P = np.stack([np.stack([(r0 + (r1 - r0) * q ** 1.25) * (1 + wave * q * 3 * np.sin(5 * a + k)) * np.cos(a), np.full(36, -q),
                                (r0 + (r1 - r0) * q ** 1.25) * (1 + wave * q * 3 * np.sin(5 * a + k)) * np.sin(a)], 1) for q in t])
        g.grid(P, VEIL, wrap_v=True)
        g.obj(f"Tractor_Veil_{k + 1}", root, angle=80)
    g = Geo()
    for i in range(5):
        y = .10 + .2 * i
        g.torus(T(0, -y, 0) @ R(90, "X"), .085 + .25 * y ** 1.25, .006, HAZE, 30, 4)
    g.obj("Tractor_Rings", root)
    export("effects/tractor_beam.glb", root)

if wanted("shield"):
    ship = bring_in("unanimous.glb")
    ship.name = "x"
    US, VS = 75, 10
    su, sq = np.linspace(0, hull.FULL, 1400, endpoint=False), np.linspace(-1, 1, 33)
    UU, QQ = np.meshgrid(su, sq, indexing="ij")
    S = hull.surface(UU, QQ * hull.half_width(UU))
    c, t, w, n = hull.spine(UU)
    tree = KDTree(S.size // 3)
    for i, p in enumerate(S.reshape(-1, 3)):
        tree.insert(p, i)
    tree.balance()
    H, E = np.zeros((US, VS + 1)), np.zeros(US)
    pts = []
    for ob in visible_meshes(ship):
        if ob.name.startswith(("Hull", "BayField")):
            continue
        v = np.empty(len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get("co", v)
        pts.append(at(ob.matrix_world, v.reshape(-1, 3))[::1 if len(v) < 6000 else 2])
    pts = np.vstack(pts)
    idx = np.array([tree.find(p)[1] for p in pts])
    d = pts - S.reshape(-1, 3)[idx]
    high, out = (d * n.reshape(-1, 3)[idx]).sum(1), (d * w.reshape(-1, 3)[idx]).sum(1) * np.sign(QQ.ravel()[idx])
    ui, qi = UU.ravel()[idx] / hull.FULL * US, (QQ.ravel()[idx] + 1) / 2 * VS
    for du in (0, 1):
        for dq in (0, 1):
            np.maximum.at(H, ((np.floor(ui).astype(int) + du) % US, np.minimum(np.floor(qi).astype(int) + dq, VS)), np.maximum(high, 0))
    rim = np.abs(QQ.ravel()[idx]) > .9
    for du in (0, 1):
        np.maximum.at(E, (np.floor(ui[rim]).astype(int) + du) % US, np.maximum(out[rim], 0))
    half = US / 2                                     # the other side of the same rim is half the trip further on
    E = np.maximum(E, np.interp((np.arange(US) + half) % US, np.arange(US + 1), np.r_[E, E[0]]))
    fit, need = H + 5.0, H + 3.2
    for _ in range(14):
        P = np.concatenate([fit[:, :1], fit, fit[:, -1:]], 1)
        fit = (np.roll(fit, 1, 0) + np.roll(fit, -1, 0) + 4 * fit + P[:, :-2] + P[:, 2:]) / 8
        fit = np.maximum(fit, need)
    e = E + 6
    for _ in range(6):
        e = np.maximum((np.roll(e, 1) + 2 * e + np.roll(e, -1)) / 4, E + 4)
    print("CHECK shield gap: least", round(float((fit - H).min()), 1), "median", round(float(np.median(fit - H)), 1), "m; tallest thing on the hull", round(float(H.max())), "m")
    U = np.linspace(0, hull.FULL, US + 1)
    q = np.sin(np.linspace(-np.pi / 2, np.pi / 2, VS + 1))
    cc, tt, ww, nn = hull.spine(U)

    def skin(extra):
        f, g_ = np.vstack([fit, fit[:1]]) + extra, np.r_[e, e[0]] + extra
        lift = np.stack([np.interp(np.linspace(0, VS, VS + 1), np.arange(VS + 1), row) for row in f])
        side = np.sqrt(np.maximum(1 - np.abs(q) ** 2.4, 0))
        hw = hull.half_width(U)[:, None] + g_[:, None]
        return cc[:, None] + ww[:, None] * (hw * q)[..., None] + nn[:, None] * ((hull.half_thick(U)[:, None] + lift) * side)[..., None]

    h = 512
    ax = np.abs(np.arange(h)[:, None] / h * 2 - 1)
    FLOW = energy_material("Shield flow", .34 * drift(h, h, 8, 3, .16) + .012, 1.2)
    EDGE = energy_material("Shield edge", (.42 * np.exp(-(1 - ax) / .025) + .10 * np.exp(-(1 - ax) / .12)) * np.ones((h, h)), 1.3)
    discard(ship)
    root = empty("Assent_Shield", None)
    for name, mat, extra, tile in (("ShieldFlow", FLOW, 0, (14, 2)), ("ShieldEdge", EDGE, .4, (8, 1))):
        P = skin(extra)
        me = bpy.data.meshes.new(name)
        f = [(i * (VS + 1) + k, (i + 1) * (VS + 1) + k, (i + 1) * (VS + 1) + k + 1, i * (VS + 1) + k + 1) for i in range(US) for k in range(VS)]
        me.from_pydata(P.reshape(-1, 3).tolist(), [], f)
        me.materials.append(MATS[mat])
        me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
        uv = [((i + a) / US * tile[0], (k + b) / VS * tile[1]) for i in range(US) for k in range(VS) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uv, np.float32).ravel())
        link(bpy.data.objects.new(name, me), root)
    export("effects/shield.glb", root)
print("BUILD OK")
