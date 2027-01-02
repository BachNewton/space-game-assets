"""Gives one of our realistic people natural movement: every body clip, in place, shaped by their species and their own build.

    python tools/run_blender.py tools/retarget.py <person.glb> [out.glb] [species=human] [settings.json] [only=Walk,Run]
    from retarget import build;  build("in.glb", "out.glb", "human")                # the same from a script, without Blender

Needs the free Universal Animation Library (Quaternius, CC0), unpacked in tools/downloads/universal-animation-library/, and a person whose
skeleton has our shared bone names and three bones in every finger (make_person.py). Run it after movement.py, and again as often as
you like: it replaces the body clips, leaves the face alone, and writes <out>.movement.json. Then run finish.py and look at the person.

WHERE EACH CLIP COMES FROM
  library   Walk, Run, Sit, Stand_Up, Talk, Hit, Fall, Crouch, Pick_Up, Land, Guard, Strike_Light, Strike_Heavy, Press, Treat. The direction of every limb and finger is carried over, so other
            proportions keep the same gesture. The library's bent, head-forward fighting stance is taken out.
  ours      Turn_L, Turn_R, Console (movement.py, on straighter legs) and Talk_Firm, Listen, Aim, everything done with something in the hands, Idle, Seated, Greeting, Lying, Float, Push_Off, Catch_Grip, Block, Dodge,
            Stagger, Shoot, Crouch_Aim, Crouch_Shoot, Climb: the library has none of these, or a worse one.
  Tone      Composed, alert and economical: trained people, some of them in danger. Nobody bounces, waves or fidgets.

WHAT HOLDS FOR EVERY CLIP
  Feet      A planted shoe rolls over heel, ball and toe and never slides or sinks. It is set down again for every body, and the knees follow.
  Seats     Put the person ON the Seat_ marker, facing the way it points, for Sit, Seated and Stand_Up: the hips are over the origin while
            seated. Someone walking up stops `stand_in_front_m` ahead of the marker, which is where Sit begins and Stand_Up ends.
  Beds      Put the person ON the Bed_ marker for Lying: the origin is on the mattress, feet toward where the marker points.
  Weight    Float, Push_Off, Catch_Grip and Land keep the hips at standing height over the origin; the game moves the person.
  Hands     Hand_L and Hand_R, the sockets for things, are set into the closed fists. Aim, Shoot, Draw and the melee clips are shaped for the species' own weapons, read from
            the catalog: both fists lie on Grip_Main and Grip_Off to the millimeter. Change a weapon's grips and this has to run again.
  Ladders   Put the person on the _Climb_Foot marker, 0.36 m before rungs that start 0.30 m above the floor and are 0.30 m apart.
  Panels    Press touches what is 0.6 m ahead: a panel behind an Interact_ marker.
  Joins     Talk, Talk_Firm, Draw, Melee_Draw, Sit, Stand_Up, Hit, Stagger, Fall, Greeting, Press, Pick_Up, Push_Off and Land start or end in the first pose of Idle.
            Push_Off ends, and Catch_Grip and Land start, in the first pose of Float. Seated starts where Sit ends, and Stand_Up where it starts.
            Strike_Light, Strike_Heavy, Block and Dodge start and end in the first pose of Guard, Shoot in that of Aim, and Crouch_Shoot in that of Crouch_Aim.
            Draw ends in Aim, Melee_Draw in Melee_Guard or Melee_Guard_2H, and the Put_Away clips are the same backward. Melee hits start and end in their guard.

            Run folds.py afterward: it lets the clothes' folds follow the new clips.

SPEED     About ten seconds for all clips of a person, on two processor threads at most (set OPENBLAS_NUM_THREADS for another number). The library's clips are
          kept beside it, ready to use, in UAL1_Standard_RM.cache.npz, which is made again when the library changes and may be deleted at any time.

SETTINGS  A person's own settings are those of movement.py (stride, cadence, bounce, sway, arm_swing, stoop, energy, seat_height ...), found in
          <person>.movement.json or given as a file. CULTURE, below, holds what a whole species shares; the two are multiplied or added.
"""
import functools
import json
import math
import os
import sys
import zipfile

for _lib in ("OPENBLAS", "OMP", "MKL"):                                       # several people are often made at once: two threads each, unless the caller says otherwise
    os.environ.setdefault(f"{_lib}_NUM_THREADS", "2")
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import movement as mv  # noqa: E402
from movement import ARM, C, DIGITS, FPS, SIDE, T, Glb, curve, smooth, vec  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.path.join(HERE, "downloads", "universal-animation-library", "UAL1_Standard_RM.glb")
CLIPS = ["Idle", "Walk", "Run", "Turn_L", "Turn_R", "Sit", "Seated", "Stand_Up", "Console", "Talk", "Greeting", "Aim", "Hit", "Fall", "Crouch", "Pick_Up", "Lying", "Float",
         "Push_Off", "Catch_Grip", "Land", "Guard", "Strike_Light", "Strike_Heavy", "Block", "Dodge", "Stagger", "Shoot", "Crouch_Aim", "Crouch_Shoot", "Press", "Climb",
         "Talk_Firm", "Listen", "Draw", "Put_Away", "Melee_Guard", "Melee_Light", "Melee_Heavy", "Melee_Guard_2H", "Melee_Light_2H", "Melee_Heavy_2H", "Melee_Draw", "Melee_Put_Away",
         "Carry", "Carry_Walk", "Scan", "Treat"]
EXTRAS = ["Seated_Hand_Rest", "Seated_Press", "Seated_Listen", "Seated_Knit", "Seated_Floor", "Seated_Floor_Listen", "Kneel"]                 # only for whoever needs them: "also" in the settings names them
LOOPS = {"Seated_Knit", "Seated_Floor", "Seated_Floor_Listen", "Kneel", "Seated_Hand_Rest", "Seated_Listen", "Idle", "Walk", "Run", "Turn_L", "Turn_R", "Seated", "Console", "Talk", "Aim", "Crouch", "Lying", "Float", "Guard", "Crouch_Aim", "Climb",
         "Talk_Firm", "Listen", "Melee_Guard", "Melee_Guard_2H", "Carry", "Carry_Walk", "Scan", "Treat"}

# How a people moves. Human is 1 or 0 throughout, and the others are measured against it.
#   pace       steps a minute, and how quickly gestures, sitting and turning go     stride  length of a step
#   arm_swing  arms while walking        sway  side to side      bounce  up and down     hip_turn  hips twisting with each step
#   life       how much somebody standing, sitting or floating still moves: 0 is a statue      gesture  size of gestures
#   stoop      degrees the back bends forward, minus is held back      head  degrees the head looks down, minus is up
#   stance     distance between the feet     toe_out  degrees     arm_out  degrees the arms are held further from the body
#   curl       degrees the resting fingers are bent more, minus is straighter      style  how movement.py gestures at the console and in Talk
CULTURE = {
    "human":   dict(pace=1.00, stride=1.00, arm_swing=1.00, sway=1.00, bounce=1.00, hip_turn=1.00, life=1.00, gesture=1.00, stoop=0, head=0, stance=1.00, toe_out=8, arm_out=0, curl=0),
    "marowen": dict(pace=0.94, stride=1.08, arm_swing=1.10, sway=1.20, bounce=0.95, hip_turn=1.15, life=1.10, gesture=1.15, stoop=0, head=-2, stance=1.05, toe_out=9, arm_out=2, curl=-6),
    "oshene":  dict(pace=0.80, stride=0.92, arm_swing=0.30, sway=0.45, bounce=0.35, hip_turn=0.60, life=0.30, gesture=0.50, stoop=-2, head=3, stance=0.85, toe_out=3, arm_out=-2, curl=-4),
    "selvane": dict(pace=1.04, stride=0.95, arm_swing=0.40, sway=0.60, bounce=0.45, hip_turn=0.90, life=0.50, gesture=0.45, stoop=1, head=2, stance=0.80, toe_out=2, arm_out=-3, curl=4),
    "brannoc": dict(pace=0.90, stride=1.05, arm_swing=0.85, sway=1.60, bounce=1.10, hip_turn=0.75, life=0.80, gesture=1.20, stoop=4, head=-3, stance=0.80, toe_out=14, arm_out=7, curl=18),
    "pellin":  dict(pace=1.12, stride=0.95, arm_swing=1.20, sway=1.15, bounce=1.15, hip_turn=1.15, life=1.35, gesture=1.25, stoop=2, head=-2, stance=1.05, toe_out=11, arm_out=4, curl=-3),
    "ombrey":  dict(pace=0.86, stride=1.02, arm_swing=0.55, sway=0.80, bounce=0.65, hip_turn=0.80, life=0.60, gesture=0.85, stoop=-4, head=-4, stance=0.95, toe_out=12, arm_out=1, curl=-2),
    "hallin":  dict(pace=0.92, stride=0.96, arm_swing=0.90, sway=1.45, bounce=0.90, hip_turn=0.90, life=0.90, gesture=1.05, stoop=6, head=-4, stance=1.15, toe_out=10, arm_out=6, curl=8),
    "stelk":   dict(pace=1.06, stride=1.00, arm_swing=0.60, sway=0.35, bounce=0.60, hip_turn=0.40, life=0.25, gesture=0.45, stoop=-3, head=0, stance=0.95, toe_out=5, arm_out=-1, curl=14),
    "amarit":  dict(pace=0.95, stride=0.97, arm_swing=0.95, sway=1.10, bounce=0.90, hip_turn=1.10, life=1.05, gesture=1.10, stoop=1, head=1, stance=0.95, toe_out=7, arm_out=0, curl=-8),
    "lorune":  dict(pace=0.88, stride=1.00, arm_swing=0.60, sway=0.85, bounce=0.70, hip_turn=0.85, life=0.70, gesture=0.90, stoop=3, head=4, stance=0.90, toe_out=6, arm_out=0, curl=2),
    "kesh":    dict(pace=1.00, stride=1.06, arm_swing=0.75, sway=0.50, bounce=0.80, hip_turn=0.55, life=0.35, gesture=0.60, stoop=3, head=-2, stance=1.10, toe_out=4, arm_out=3, curl=20),
    "joined":  dict(pace=0.90, stride=0.95, arm_swing=0.35, sway=0.30, bounce=0.35, hip_turn=0.50, life=0.20, gesture=0.35, stoop=-1, head=0, stance=0.90, toe_out=4, arm_out=-1, curl=-6),
}

# How somebody stands, laid over the one resting stance that everybody shares. "manner" in a person's movement settings names one; "plain" is for whoever has none. All but `habit` are plain numbers:
#   seconds  length of Idle      weight   when the weight rests where: 1 on the left leg, -1 on the right       lean  how far the hips go over that leg
#   look     degrees the head turns, by time      nod  degrees it bends down, by time      tilt  degrees it lies to the right      still  how little everything else stirs (0 a statue, 1 ordinary)
#   slump    degrees the chest sinks forward      habit  what the hands or feet do by themselves: a method of Body named habit_<name>
MANNERS = {
    "plain": dict(seconds=12, weight=[(0, -.9), (.30, -1), (.42, .8), (.70, .95), (.83, -.85)], lean=1.0, look=[(0, 0), (.12, 0), (.17, 11), (.30, 9), (.37, 1), (.56, 0), (.62, -13), (.76, -11), (.83, 0)], nod=[(0, 0), (.2, -1), (.45, 2), (.7, -1)], tilt=0, still=1.0, slump=0, habit=None),
    "command": dict(weight=[(0, -.6), (.55, -.7), (.68, .5), (.88, .5)], lean=.7, look=[(0, 0), (.08, 0), (.20, 16), (.40, 14), (.58, -14), (.80, -12), (.92, 0)], nod=[(0, -2), (.5, -2)], still=.7, slump=-2),
    "curious": dict(look=[(0, 0), (.10, 0), (.14, 16), (.26, 14), (.31, -4), (.48, -2), (.53, -18), (.66, -15), (.72, 4), (.9, 0)], nod=[(0, 0), (.16, 5), (.27, 4), (.33, -3), (.55, 2), (.68, -4)], tilt=4, still=1.2),
    "ready": dict(seconds=10, weight=[(0, -.45), (.35, -.5), (.5, .45), (.8, .45)], lean=.7, look=[(0, 0), (.10, 0), (.14, 18), (.30, 16), (.36, 0), (.55, 0), (.60, -18), (.78, -15), (.84, 0)], still=.9, slump=-1),
    "tired": dict(seconds=13, weight=[(0, 1), (.62, 1.1), (.74, -.8), (.9, -.7)], lean=1.15, look=[(0, 0), (.3, -5), (.45, -4), (.7, 7), (.85, 2)], nod=[(0, 5), (.25, 9), (.42, 8), (.5, 2), (.75, 6)], tilt=-2, still=.8, slump=5, habit="shrug"),
    "hands": dict(look=[(0, 0), (.14, 0), (.24, 4), (.44, 3), (.52, -14), (.66, -12), (.74, 0)], nod=[(0, 0), (.16, 2), (.24, 15), (.42, 14), (.50, 0), (.8, 2)], habit="hands"),
    "steps": dict(seconds=10, weight=[(0, -.8), (.55, -.9), (.66, .6), (.88, .5)], look=[(0, 0), (.1, 0), (.2, -6), (.55, -5), (.62, 9), (.78, 8), (.86, 0)], nod=[(0, 0), (.12, 4), (.5, 5), (.6, -2), (.8, -1)], still=1.25, habit="steps"),
    "door": dict(seconds=14, weight=[(0, -.5), (.4, -.5), (.52, .5), (.85, .5)], lean=.6, look=[(0, 0), (.22, 0), (.28, 26), (.40, 24), (.47, 0), (.7, 0), (.76, 18), (.82, 17), (.88, 0)], still=.7, habit="door"),
    "still": dict(weight=[(0, -.9), (.5, -.95)], look=[(0, 0), (.3, 2), (.7, -2)], nod=[(0, 1), (.5, 2)], tilt=3, still=.45),
    "restless": dict(seconds=8, weight=[(0, -.9), (.14, -1), (.22, .9), (.44, 1), (.52, -.9), (.66, -.8), (.74, 1), (.90, .8)], lean=1.2, look=[(0, 0), (.08, 24), (.20, 20), (.27, -16), (.42, -20), (.5, 4), (.62, 14), (.72, -10), (.9, 0)], nod=[(0, 0), (.1, -6), (.25, 6), (.45, 10), (.6, -4), (.8, 3)], tilt=2, still=1.6, habit="restless"),
    "count": dict(weight=[(0, 1), (.7, 1), (.8, -.6), (.93, -.5)], lean=.8, look=[(0, 0), (.2, 5), (.5, 6), (.7, -4)], nod=[(0, 3), (.4, 6), (.7, 1)], tilt=1, still=.8, slump=4, habit="count"),
    "fold": dict(seconds=13, weight=[(0, .7), (.45, .8), (.58, -.7), (.88, -.6)], lean=.8, still=.8, habit="fold"),
    "good_ear": dict(seconds=13, weight=[(0, .7), (.45, .8), (.58, -.7), (.88, -.6)], lean=.8, look=[(0, 7), (.3, 9), (.42, 20), (.6, 18), (.7, 6)], tilt=-4, still=.75, habit="fold"),
    "asking": dict(seconds=13, weight=[(0, -.8), (.42, -.9), (.55, .6), (.88, .5)], lean=.9, look=[(0, 0), (.10, 2), (.15, 12), (.24, 10), (.34, -6), (.52, -4), (.66, 3), (.9, 0)], nod=[(0, -1), (.16, -4), (.30, 4), (.45, 6), (.6, 0)], tilt=6, still=1.05, slump=4, habit="ask"),
}
CUSHION = .437                                                                # height of a chair's cushion with somebody on it
STYLE = dict(oshene="precise", selvane="restrained", stelk="precise", joined="restrained", kesh="restrained", brannoc="broad", pellin="broad")

# Fighting with something in the hand. Each pose is the main hand in arm lengths from between the shoulders (x to the person's left, y minus is ahead, z up), the way
# the weapon points, and then degrees the chest turns left and bends, and how far the hips go back and down. guard, then light and heavy: poses by time, when it hits, how long it takes.
BATON = dict(guard=((-.34, -.56, -.42), (.22, -.52, .82), 0, 0, 0, 0),
             light=([(.18, (-.52, -.28, -.02), (-.30, .20, .93), -13, -1, .012, 0), (.33, (-.10, -.92, -.12), (.12, -.72, .68), 13, 5, -.035, .010),
                     (.46, (.10, -.74, -.30), (.52, -.50, .69), 20, 6, -.03, .014)], .33, .87),
             heavy=([(.25, (-.46, -.34, .14), (-.22, -.05, .97), -14, -3, .030, 0), (.46, (-.38, -.20, .36), (-.14, .34, .93), -22, -6, .045, 0),
                     (.68, (-.08, -.88, -.02), (.06, -.74, .67), 14, 12, -.065, .030), (.84, (.06, -.70, -.46), (.22, -.95, .10), 21, 19, -.065, .055)], .68, 1.43))
STAFF = dict(guard=((-.34, -.34, -.60), (.34, -.72, .60), -6, 1, 0, 0),
             light=([(.16, (-.42, -.18, -.52), (.26, -.84, .48), -15, 0, .020, 0), (.33, (-.18, -.58, -.36), (.14, -.95, .28), 2, 8, -.090, .030),
                     (.46, (-.20, -.53, -.39), (.16, -.93, .31), 2, 7, -.075, .028)], .33, .97),
             heavy=([(.26, (-.38, -.34, -.10), (.02, -.20, .98), -12, -2, .030, 0), (.48, (-.34, -.36, -.02), (.16, .22, .96), -16, -4, .040, 0),
                     (.68, (-.14, -.56, -.16), (.06, -.84, .54), 10, 13, -.070, .035), (.84, (-.08, -.52, -.52), (.16, -.96, -.05), 15, 20, -.070, .060)], .68, 1.5))
PANEL = (.595, 1.30)                                                          # how far ahead, and how high, Press touches: the face of a panel behind an Interact_ marker
TABLE = .74                                                                   # the top of a table to sit at, and the thing that lies on it under the right hand: its middle before the seat, its size (wide, deep, high), and the key on it
THING = dict(at=(-.045, -.50), size=(.105, .130, .034), key=.006)
SEAT_FRONT = .30                                                              # from a Seat_ marker to the front edge of the deepest cushion
CRATE = (.46, .34, .30)                                                       # wide, deep and high: what Carry is made for, in meters for a person of ordinary size


def held(species):
    """What matters to the hands about the species' own weapons and scanner, measured from their grip: from the catalog, or as a human's."""
    with open(os.path.join(os.path.dirname(HERE), "catalog", "catalog.json"), encoding="utf-8") as f:
        E = json.load(f)["entries"]

    def find(what):
        e = E.get(f"{species}_{what}")
        return e if e and "markers" in e and "Grip_Main" in e["markers"] else E[f"human_{what}"]
    at = lambda e, n: np.array(e["markers"][n]["position"], float)            # x to its left, y up, z ahead
    axes = lambda e, n: from_quat(np.array(e["markers"][n]["rotation"])[[3, 0, 1, 2]])      # second column: toward the thumb, third: out past the knuckles
    g, m, s = find("ranged_weapon"), find("melee_weapon"), find("scanner")
    main, mid, size = at(g, "Grip_Main"), np.array(g["center_m"]), g["size_m"]
    off = at(g, "Grip_Off") - main
    mark = axes(g, "Grip_Main")
    if mark[1, 1] < .7:                                                       # the catalog measures items at rest, and this grip folds: it stands up when unfolded
        mark = np.eye(3)
    gun = dict(off=tuple(off), mark=mark, elbow=(-1, .05, -.45), butt=float(main[2] - mid[2] + size["length"] / 2), sight=float(mid[1] + size["height"] / 2 - main[1]), length=size["length"],
               hands=g["values"].get("hands", 2), fore=axes(g, "Grip_Off")[1, 1] > .7)            # a second handle under the barrel, or the fore-end itself
    main, hand, sheet = at(m, "Grip_Main"), axes(m, "Grip_Main"), axes(s, "Grip_Main")[:, 1]
    tip = at(m, "Tip") - main
    way = tip / np.linalg.norm(tip)
    return dict(gun=gun, scanner=dict(shaft="level" if abs(sheet[0]) > .7 else "ahead" if sheet[2] > .7 else "up", off=at(s, "Grip_Off") - at(s, "Grip_Main") if "Grip_Off" in s["markers"] else None),
                melee=dict(tip=max(float(np.linalg.norm(tip)), float(m["values"]["reach_m"]) * .5), off=float((at(m, "Grip_Off") - main) @ hand[:, 1]) if "Grip_Off" in m["markers"] else .24, hands=m["values"].get("hands", 1),
                           length=max(m["size_m"].values()), shaft="fingers" if way @ hand[:, 2] > .7 > way @ hand[:, 1] else "thumb"))      # a cane goes on where the knuckles point


def flow(keys, t):
    """A curve that runs through (time, values) without stopping at any of them, except the first and the last."""
    x, y = np.array([k[0] for k in keys], float), np.array([k[1] for k in keys], float)
    m = np.zeros_like(y)
    if len(x) > 2:
        h, d = np.diff(x)[:, None], np.diff(y, axis=0) / np.diff(x)[:, None]
        m[1:-1] = (d[:-1] * h[1:] + d[1:] * h[:-1]) / (h[1:] + h[:-1])
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(x) - 2)
    h = (x[i + 1] - x[i])[:, None]
    u = np.clip((t - x[i])[:, None] / h, 0, 1)
    return (1 + 2 * u) * (1 - u) ** 2 * y[i] + u * (1 - u) ** 2 * h * m[i] + u * u * (3 - 2 * u) * y[i + 1] + u * u * (u - 1) * h * m[i + 1]


NAMES = {"hips": "pelvis", "neck": "neck_01", "head": "Head"}
PART = {"shoulder": "clavicle", "upper_arm": "upperarm", "forearm": "lowerarm", "hand": "hand", "thigh": "thigh", "shin": "calf", "foot": "foot", "toes": "ball"}
BACK = ("hips", "spine", "chest", "neck", "head")


# ================================================================ quick arithmetic: the same results as in movement.py, on whole clips and many bones at once
def rot(axis, deg):
    a = np.radians(np.atleast_1d(np.asarray(deg, float)))
    x, y, z = (float(v) for v in axis)
    n = math.sqrt(x * x + y * y + z * z)
    x, y, z = x / n, y / n, z / n
    s, c = np.sin(a), np.cos(a)
    k = 1 - c
    out = np.empty(a.shape + (3, 3))
    out[..., 0, 0], out[..., 1, 1], out[..., 2, 2] = c + k * x * x, c + k * y * y, c + k * z * z
    u, v = k * (x * y), s * z
    out[..., 0, 1], out[..., 1, 0] = u - v, u + v
    u, v = k * (x * z), s * y
    out[..., 0, 2], out[..., 2, 0] = u + v, u - v
    u, v = k * (y * z), s * x
    out[..., 1, 2], out[..., 2, 1] = u - v, u + v
    return out


rx, ry, rz = (lambda d: rot((1., 0, 0), d)), (lambda d: rot((0, 1., 0), d)), (lambda d: rot((0, 0, 1.), d))
euler = lambda yaw, pitch, roll: rz(yaw) @ rx(pitch) @ ry(roll)


def act(m, v):
    """Turns directions or places. Both may have any number of leading sizes."""
    v = np.asarray(v, float)
    return m @ v if v.ndim == 1 else (m @ v[..., None])[..., 0]


def unit(v):
    v = np.asarray(v, float)
    if v.ndim == 1:
        return v / max(math.sqrt(v @ v), 1e-9)
    return v / np.maximum(np.sqrt(np.einsum("...i,...i->...", v, v)), 1e-9)[..., None]


def cross(a, b):
    a, b = np.asarray(a), np.asarray(b)
    out = np.empty(np.broadcast_shapes(a.shape, b.shape))
    (ax, ay, az), (bx, by, bz) = (a[..., 0], a[..., 1], a[..., 2]), (b[..., 0], b[..., 1], b[..., 2])
    out[..., 0], out[..., 1], out[..., 2] = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    return out


def frame(along, side):
    """Right-handed frame whose first column is `along` and second is the part of `side` square to it."""
    a, side = unit(along), np.asarray(side, float)
    s = unit(side - a * np.einsum("...i,...i->...", *np.broadcast_arrays(side, a))[..., None])
    out = np.empty(s.shape + (3,))
    out[..., 0], out[..., 1], out[..., 2] = a, s, cross(a, s)
    return out


def to_quat(m):
    """w, x, y, z."""
    m = np.asarray(m)
    a, b, c = m[..., 0, 0], m[..., 1, 1], m[..., 2, 2]
    size = np.stack([1 + a + b + c, 1 + a - b - c, 1 - a + b - c, 1 - a - b + c], -1)
    best = size.argmax(-1)
    x, y, z = m[..., 2, 1] - m[..., 1, 2], m[..., 0, 2] - m[..., 2, 0], m[..., 1, 0] - m[..., 0, 1]
    q = np.empty(best.shape + (4,))
    q[..., 0], q[..., 1], q[..., 2], q[..., 3] = size[..., 0], x, y, z
    if best.any():                                                            # more than a third of a turn: start from the largest part, for accuracy
        xy, xz, yz = m[..., 0, 1] + m[..., 1, 0], m[..., 0, 2] + m[..., 2, 0], m[..., 1, 2] + m[..., 2, 1]
        for k, parts in ((1, (x, size[..., 1], xy, xz)), (2, (y, xy, size[..., 2], yz)), (3, (z, xz, yz, size[..., 3]))):
            on = best == k
            if on.any():
                for i, v in enumerate(parts):
                    q[..., i] = np.where(on, v, q[..., i])
    return unit(q)


def from_quat(q):
    q = unit(q)
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    x2, y2, z2 = 2 * x, 2 * y, 2 * z
    xx, yy, zz, xy, xz, yz, wx, wy, wz = x * x2, y * y2, z * z2, x * y2, x * z2, y * z2, w * x2, w * y2, w * z2
    out = np.empty(q.shape[:-1] + (3, 3))
    out[..., 0, 0], out[..., 0, 1], out[..., 0, 2] = 1 - (yy + zz), xy - wz, xz + wy
    out[..., 1, 0], out[..., 1, 1], out[..., 1, 2] = xy + wz, 1 - (xx + zz), yz - wx
    out[..., 2, 0], out[..., 2, 1], out[..., 2, 2] = xz - wy, yz + wx, 1 - (xx + yy)
    return out


def between(qa, qb, w):
    """Blends quaternions along the shortest way; w has one value for each."""
    d = np.einsum("...i,...i->...", qa, qb)
    th = np.arccos(np.minimum(np.abs(d), 1))
    s = np.sin(th)
    flat = s < 1e-5
    s = np.where(flat, 1, s)
    ka, kb = np.where(flat, 1 - w, np.sin((1 - w) * th) / s), np.where(flat, w, np.sin(w * th) / s)
    return ka[..., None] * qa + np.where(d < 0, -kb, kb)[..., None] * qb


def slerp(a, b, w):
    """Blends rotation matrices a to b by w (0 to 1 per frame). Further sizes may stand before the frames."""
    return from_quat(between(*np.broadcast_arrays(to_quat(a), to_quat(b)), np.asarray(w, float).reshape(-1)))


class Turns(dict):
    """The turns of a pose by bone name. A bone that gets a new turn takes the remembered places of everything that hangs from it along."""

    def __init__(self, pose, turns=()):
        super().__init__(turns)
        self.pose = pose

    def __setitem__(self, name, m):
        super().__setitem__(name, m)
        known = self.pose.known
        if known:
            for n in self.pose.rig.below[name]:
                known.pop(n, None)

    def update(self, other):
        for n, m in other.items():
            self[n] = m


class Pose(mv.Pose):
    """movement.py's pose, which remembers where its bones are in the world until one of them turns."""

    def __init__(self, rig, F):
        self.known = {}
        super().__init__(rig, F)

    @property
    def Q(self):
        return self._Q

    @Q.setter
    def Q(self, turns):
        self.known.clear()
        self._Q = Turns(self, turns)

    def place(self, name):
        """World turn of a bone, and its place against the hips."""
        if name in self.known:
            return self.known[name]
        r, k = self.rig, self.rig.at[name]
        pk = r.parent[k]
        if name == "hips" or pk < 0:
            out = self.q(name), None if name == "hips" else r.P[k]
        else:
            D, p = self.place(r.names[pk])
            step = D @ (r.P[k] - r.P[pk])
            out = D @ self.q(name), step if p is None else p + step
        self.known[name] = out
        return out

    def world(self, name):
        D, p = self.place(name)
        if p is None:
            return D, self.root
        return D, p + self.root if name in self.rig.hung else np.broadcast_to(p, (self.F, 3))

    def above(self, name):
        pk = self.rig.parent[self.rig.at[name]]
        return self.place(self.rig.names[pk])[0] if pk >= 0 else np.broadcast_to(np.eye(3), (self.F, 3, 3))

    def turn(self, name, q):
        if name in self.rig.at:
            self.Q[name] = np.broadcast_to(q, (self.F, 3, 3))

    def all(self):
        names = self.rig.names
        D, p = np.empty((self.F, len(names), 3, 3)), np.empty((self.F, len(names), 3))
        for k, n in enumerate(names):
            D[:, k], p[:, k] = self.world(n)
        return D, p

    def skin(self, idx, axes=slice(None)):
        """Places of skinned points: frames x points x 3, or x the chosen axes."""
        joints, M = self.rig.plan(np.asarray(idx))
        names = self.rig.names
        A = np.empty((self.F, 3, len(joints), 4), M.dtype)
        for i, k in enumerate(joints):
            A[:, :, i, :3], A[:, :, i, 3] = self.world(names[k])
        A = A[:, axes]
        return np.moveaxis((A.reshape(-1, 4 * len(joints)) @ M).reshape(self.F, -1, M.shape[1]), 1, 2)

    def heights(self, idx):
        return self.skin(idx, slice(2, 3))[..., 0]

    def reach(self, t, wrist, point, palm, elbow, sleeve=.6):
        """Arm that puts the wrist at a place, fingers along `point`, palm facing `palm`, elbow toward `elbow`."""
        r = self.rig
        d, back = r.dir[t], np.array([0, 1., 0])
        h, t0, s0, t1, s1 = self.two_bone(f"upper_arm_{t}", f"forearm_{t}", f"hand_{t}", wrist, unit(elbow), 148)
        h0 = cross(back, d)
        fore = frame(s1, h) @ T(frame(s0, h0))
        hand = frame(np.broadcast_to(point, s1.shape), np.broadcast_to(palm, s1.shape)) @ T(frame(r.along[t], r.palm[t]))
        q = to_quat(T(fore) @ hand)                                           # share the wrist's roll with the sleeve
        q = np.where(q[:, :1] < 0, -q, q)
        roll = np.degrees(2 * np.arctan2(q[:, 1:] @ d, q[:, 0]))
        roll = (roll + 180) % 360 - 180
        self.aim(f"upper_arm_{t}", frame(t1, h) @ T(frame(t0, h0)))
        self.aim(f"forearm_{t}", fore @ rot(d, roll * sleeve))
        self.aim(f"hand_{t}", hand)

    def curl(self, t, deg, s):
        """movement.py's curl: every finger bone turns by its share of `deg`."""
        deg = np.asarray(deg, float)
        if self.F > 1 and (deg == deg.flat[0]).all():                         # a hand that holds still is worked out for one frame
            one = Pose(self.rig, 1)
            mv.Pose.curl(one, t, float(deg.flat[0]), s)
            for n, m in one.Q.items():
                self.turn(n, m)
        else:
            super().curl(t, deg, s)

    def mix(self, other, w, names):
        """Blends named bones toward another pose, w from 0 to 1 a frame."""
        names = [n for n in names if n in self.rig.at]
        blend(self, names, np.stack([self.q(n) for n in names]), np.stack([np.broadcast_to(other.q(n), (self.F, 3, 3)) for n in names]), np.broadcast_to(w, (self.F,)))

    def copy(self):
        o = Pose(self.rig, self.F)
        o.Q, o.root, o.pitch = self.Q, self.root.copy(), getattr(self, "pitch", 0)
        o.known = dict(self.known)
        return o


def blend(p, names, a, b, w):
    """Gives the named bones turns between a and b: bones x frames x 3 x 3."""
    for n, m in zip(names, slerp(a, b, w)):
        p.Q[n] = m


class Rig(mv.Rig):
    """movement.py's rig, which remembers how much every bone holds of every vertex."""

    def __init__(self, glb, s):
        self.held_by, self.plans, self.settled = {}, {}, True
        super().__init__(glb, s)
        self.below = {n: [] for n in self.names}
        self.hung = set()                                                     # bones that go where the hips go
        for k, n in enumerate(self.names):
            up = k
            while up >= 0:
                self.below[self.names[up]].append(n)
                if self.names[up] == "hips":
                    self.hung.add(n)
                up = self.parent[up]

    def weight(self, *names):
        names = [n for n in names if n in self.at]
        if not self.settled:
            return super().weight(*names)
        out = np.zeros(len(self.V)) if names else 0
        for n in names:
            if n not in self.held_by:
                i, c = np.nonzero(self.J == self.at[n])
                self.held_by[n] = np.bincount(i, self.W[i, c], len(self.V))
            out += self.held_by[n]
        return out

    def fix_weights(self, sole, hem):
        self.settled = False                                                  # weights are on the move
        super().fix_weights(sole, hem)
        self.settled = True
        self.held_by.clear(), self.plans.clear()

    def plan(self, idx):
        """The bones that hold some points, and a matrix that turns 3 x 4 frames of those bones into the places of the points. Small sets are kept to full precision."""
        key = idx.tobytes()
        if key not in self.plans:
            J, W = self.J[idx], self.W[idx]
            joints, at = np.unique(np.where(W > 0, J, J[np.arange(len(J)), W.argmax(1)][:, None]), return_inverse=True)
            at = at.reshape(J.shape)
            M = np.zeros((len(joints), 4, len(idx)))
            n = np.arange(len(idx))
            for c in range(4):
                for a in range(3):
                    np.add.at(M, (at[:, c], a, n), W[:, c] * (self.V[idx, a] - self.P[joints[at[:, c]], a]))
                np.add.at(M, (at[:, c], 3, n), W[:, c])
            self.plans[key] = joints, M.reshape(-1, len(idx)).astype(float if len(idx) < 400 else np.float32)
        return self.plans[key]

    def inside(self, pose, idx, least=-9.0):
        """How deep the deepest of some points sits inside the torso: frames x 1, meters, negative outside. Nothing shallower than `least` is looked at."""
        q = pose.skin(idx).transpose(2, 0, 1)
        kind = q.dtype.type
        best = np.full(pose.F, least)
        cuts = [("hips", -9, self.p("spine" if "spine" in self.at else "chest")[2])]
        if "spine" in self.at:
            cuts.append(("spine", self.p("spine")[2], self.p("chest")[2]))
        cuts.append(("chest", self.p("chest")[2], 9))
        tz, tall = self.tz, self.tz[1] - self.tz[0]
        most, widest = self.prof.max(1).astype(q.dtype), float(self.prof.max() + np.abs(self.cy - self.cy.mean()).max())
        for b, lo, hi in cuts:
            D, p = pose.world(b)
            D, p, o = D.astype(q.dtype), p.astype(q.dtype), self.p(b)
            lo, hi = max(lo, tz[0]) - o[2], min(hi, tz[-1]) - o[2]
            side = np.array([-o[0], self.cy.mean() - o[1], (lo + hi) / 2])    # the middle of this part of the torso, and a ball around it
            mid = p + act(D, side).astype(q.dtype)
            round_ = kind((math.hypot((hi - lo) / 2, widest - min(least, 0)) + 1e-4) ** 2) if least > -1 else kind(1e9)
            for at in range(0, pose.F, 64):                                   # a stretch that stays in the processor's own memory
                cut = slice(at, at + 64)
                x, y, z = q[:, cut]
                m = mid[cut, :, None]
                near = np.flatnonzero((x - m[:, 0]) ** 2 + (y - m[:, 1]) ** 2 + (z - m[:, 2]) ** 2 < round_) if least > -1 else np.arange(x.size)
                if not len(near):
                    continue
                f = near // x.shape[1]
                x, y, z = (v.ravel()[near] - w[f] for v, w in zip((x, y, z), p[cut].T))
                d = D[cut].transpose(1, 2, 0)
                up = x * d[0, 2][f] + y * d[1, 2][f] + z * d[2, 2][f]
                ok = np.flatnonzero((up >= lo) & (up < hi))
                if not len(ok):
                    continue
                f, x, y, z, up = f[ok], x[ok], y[ok], z[ok], up[ok]
                i = np.clip(np.round((up + (o[2] - tz[0])) / tall).astype(int), 0, len(tz) - 1)
                vx = x * d[0, 0][f] + y * d[1, 0][f] + z * d[2, 0][f] + o[0]
                vy = x * d[0, 1][f] + y * d[1, 1][f] + z * d[2, 1][f] + o[1] - self.cy[i]
                far = np.sqrt(vx * vx + vy * vy)
                hope, top = most[i] - far, best[cut]                          # no point is deeper than the widest part of its slice allows
                some = np.flatnonzero(hope[::7] > top[f[::7]]) * 7
                np.maximum.at(top, f[some], self._depth_at(vx[some], vy[some], i[some], far[some]))
                go = np.flatnonzero(hope > top[f])
                np.maximum.at(top, f[go], self._depth_at(vx[go], vy[go], i[go], far[go]))
        return best[:, None]

    def _depth_at(self, x, y, i, far):
        k = (np.degrees(np.arctan2(y, x)) + 180) / 10 - .5
        k0 = np.floor(k).astype(int)
        u = k - k0
        return self.prof[i, k0 % 36] * (1 - u) + self.prof[i, (k0 + 1) % 36] * u - far


mv.Pose, mv.Rig = Pose, Rig                                                   # movement.py's own clips use these too
mv.rot, mv.rx, mv.ry, mv.rz, mv.act, mv.unit, mv.frame, mv.to_quat, mv.from_quat, mv.slerp, mv.euler = rot, rx, ry, rz, act, unit, frame, to_quat, from_quat, slerp, euler


def kept(make):
    """A clip that others start from is made once for each set of settings."""
    @functools.wraps(make)
    def get(self, *args):
        key = make.__name__, args, self.more, self.arm_out, self.seat, self.sit_back, repr(self.s), repr(self.c)
        if key not in self.made:
            p, note = make(self, *args)
            self.made[key] = p.copy(), note
        p, note = self.made[key]
        return p.copy(), dict(note) if isinstance(note, dict) else np.array(note)
    return get


def lean(D):
    """Degrees an upright part tips forward."""
    z = D[..., :, 2]
    return np.degrees(np.arctan2(-z[..., 1], z[..., 2]))


def toes_of(p, t):
    """Turn and place of the toes; a shoe without them moves as one piece."""
    return p.world(f"toes_{t}" if f"toes_{t}" in p.rig.at else f"foot_{t}")


def heading(fwd):
    """Degrees a direction points away from straight ahead."""
    return np.degrees(np.unwrap(np.arctan2(fwd[:, 0], -fwd[:, 1])))


def around(axis, deg):
    """Turns by so many degrees around one axis a frame."""
    a, w, K = np.asarray(axis, float), np.radians(deg)[:, None, None], np.zeros((len(deg), 3, 3))
    K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -a[:, 2], a[:, 1], a[:, 2], -a[:, 0], -a[:, 1], a[:, 0]
    return np.eye(3) + np.sin(w) * K + (1 - np.cos(w)) * (K @ K)


def soft(v, width, loop):
    """A running average over `width` frames on each side."""
    k = np.hanning(2 * width + 3)[1:-1]
    k /= k.sum()
    if loop:
        v = np.concatenate([v[-width - 1:-1], v, v[1:width + 1]])
    else:
        v = np.concatenate([np.repeat(v[:1], width, 0), v, np.repeat(v[-1:], width, 0)])
    return np.lib.stride_tricks.sliding_window_view(v, len(k), 0) @ k


def runs(mask):
    """Start and end of each stretch of True, the end not included."""
    d = np.diff(np.r_[0, mask.astype(int), 0])
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


# ================================================================ the library
def spot(t, now):
    """Where moments lie among keys: the key before, the key after, and how far between them."""
    i = np.clip(np.searchsorted(t, now, side="right") - 1, 0, max(len(t) - 2, 0))
    j = np.minimum(i + 1, len(t) - 1)
    return i, j, np.clip((now - t[i]) / np.maximum(t[j] - t[i], 1e-9), 0, 1)


class Library:
    """The clips, read from the .glb once and kept beside it in a form that loads at once."""
    FORM = 1                                                                  # raise it when what is kept changes

    def __init__(self, path=LIBRARY):
        if not os.path.exists(path):
            raise SystemExit(f"retarget: {path} is missing. It is the free Universal Animation Library by Quaternius (CC0)")
        side, was = os.path.splitext(path)[0] + ".cache.npz", os.stat(path)
        stamp = np.array([self.FORM, was.st_size, was.st_mtime_ns])
        data = None
        try:
            with np.load(side) as f:
                if (f["stamp"] == stamp).all():
                    data = {k: f[k] for k in f.files}
        except (OSError, KeyError, ValueError, EOFError, zipfile.BadZipFile):
            pass
        if data is None:
            data = self.read(path)
            part = f"{side}.{os.getpid()}.npz"                                # several people may be made at once
            try:
                np.savez(part, stamp=stamp, **data)
                os.replace(part, side)
            except OSError:
                if os.path.exists(part):
                    os.remove(part)
        self.data, self.bones, self.played = data, [str(n) for n in data["bones"]], {}
        self.R, self.P = dict(zip(self.bones, data["R"])), dict(zip(self.bones, data["P"]))
        self.shoe = {t: (data[f"shoe_{t}"], data[f"ball_{t}"]) for t in "LR"}
        self.hip_h = self.P["thigh_l"][2]
        idle = self.play("Idle_Loop")
        self.idle = {b: idle.D[b][0] for b in idle.D}
        self.idle_hips = (idle.P["thigh_l"][0] + idle.P["thigh_r"][0]) / 2

    @staticmethod
    def read(path):
        g = Glb(path)
        nodes = g.j["nodes"]
        up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
        skin = g.j["skins"][0]
        joint = [nodes[i]["name"] for i in skin["joints"]]
        world = np.linalg.inv(g.floats(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1))
        out = dict(bones=np.array(joint), R=np.array([C @ (w[:3, :3] / np.linalg.norm(w[:3, :3], axis=0)) for w in world]), P=np.array([C @ w[:3, 3] for w in world]))
        mesh = next(n for n in nodes if "mesh" in n and "skin" in n)
        V, J, W = [], [], []
        for prim in g.j["meshes"][mesh["mesh"]]["primitives"]:
            a = prim["attributes"]
            V.append(g.floats(a["POSITION"]) @ C.T), J.append(g.array(a["JOINTS_0"]).astype(int)), W.append(g.floats(a["WEIGHTS_0"]))
        V, J, W = map(np.concatenate, (V, J, W))
        for t in "LR":
            f, b = (np.where(J == joint.index(f"{n}_{t.lower()}"), W, 0).sum(1) for n in ("foot", "ball"))
            low = (f + b > .95) & (V[:, 2] < .05)
            out[f"shoe_{t}"], out[f"ball_{t}"] = V[low], b[low]
        need = set()                                                          # the joints and whatever they hang from, parents first
        for i in skin["joints"]:
            while i is not None and i not in need:
                need.add(i)
                i = up.get(i)

        def depth(i):
            return 1 + depth(up[i]) if i in up else 0
        order = sorted(need, key=lambda i: (depth(i), i))
        out["up"] = np.array([order.index(up[i]) if i in up else -1 for i in order])
        out["joint"] = np.array([order.index(i) for i in skin["joints"]])
        for a in g.j["animations"]:
            ch = {}
            for c in a["channels"]:
                sm = a["samplers"][c["sampler"]]
                ch[c["target"]["node"], c["target"]["path"]] = g.floats(sm["input"])[:, 0], g.floats(sm["output"])
            keys = np.unique(np.concatenate([t for t, _ in ch.values()]))     # every bone on the same keys; a turn halfway between two keys stays on its way
            Q, X = np.empty((len(keys), len(order), 4)), np.empty((len(keys), len(order), 3))
            for k, i in enumerate(order):
                t, v = ch.get((i, "rotation"), (np.zeros(1), np.array([nodes[i].get("rotation", [0, 0, 0, 1.])])))
                j, l, w = spot(t, keys)
                Q[:, k] = unit(between(unit(v[j][:, [3, 0, 1, 2]]), unit(v[l][:, [3, 0, 1, 2]]), w))
                t, v = ch.get((i, "translation"), (np.zeros(1), np.array([nodes[i].get("translation", [0, 0, 0.])])))
                X[:, k] = np.stack([np.interp(keys, t, v[:, c]) for c in range(3)], -1)
            out[f"{a['name']}/t"], out[f"{a['name']}/q"], out[f"{a['name']}/x"] = keys, Q, X
        return out

    def bone(self, ours):
        """Our bone name, in the library's words."""
        b, _, t = ours.partition("_L") if ours.endswith("_L") else ours.partition("_R")
        side = ours[-1].lower()
        if ours in NAMES:
            return NAMES[ours]
        if b in PART:
            return f"{PART[b]}_{side}"
        return f"{b.replace('little', 'pinky')}_{side}"

    def play(self, name, start=0.0, end=None, tempo=1.0, back=False):
        """A clip at 30 frames a second. D: turn of each bone away from the T-pose, P: where it is."""
        asked = name, start, end, tempo, back
        if asked not in self.played:
            self.played[asked] = self.sample(*asked)
        return self.played[asked].copy()                                      # clips get bent to fit

    def sample(self, name, start, end, tempo, back):
        t, q, x = (self.data[f"{name}/{k}"] for k in "tqx")
        end = t[-1] if end is None else end
        F = max(2, round((end - start) / tempo * FPS) + 1)
        now = np.linspace(start, end, F)[::-1 if back else 1]
        out = Clip()
        out.F, out.seconds = F, (F - 1) / FPS
        i, j, w = spot(t, now)
        M, X = from_quat(between(q[i], q[j], w[:, None])), x[i] + (x[j] - x[i]) * w[:, None, None]
        for k, up in enumerate(self.data["up"]):
            if up >= 0:
                X[:, k] = X[:, up] + act(M[:, up], X[:, k])
                M[:, k] = M[:, up] @ M[:, k]
        for b, k in zip(self.bones, self.data["joint"]):
            out.D[b], out.P[b] = C @ M[:, k] @ self.R[b].T, X[:, k] @ C.T
        out.ground = (out.P["root"] - out.P["root"][:1]) * (1, 1, 0)           # how far the library moved the whole person
        return out


class Clip:
    def __init__(self):
        self.D, self.P = {}, {}

    def copy(self):
        o = Clip()
        o.F, o.seconds, o.ground = self.F, self.seconds, self.ground.copy()
        o.D, o.P = ({b: m.copy() for b, m in d.items()} for d in (self.D, self.P))
        return o

    def mirrored(self):
        """The same clip with left and right changed over."""
        o, S = Clip(), np.diag([-1., 1, 1])
        o.F, o.seconds, o.ground = self.F, self.seconds, self.ground @ S
        for b in self.D:
            other = b[:-2] + {"_l": "_r", "_r": "_l"}[b[-2:]] if b[-2:] in ("_l", "_r") else b
            o.D[other], o.P[other] = S @ self.D[b] @ S, self.P[b] @ S
        return o


# ================================================================ our person
class Body(mv.Mover):
    """movement.py's clips on straighter legs and with feet that stand as a person's do, plus everything taken from the library."""

    def __init__(self, rig, s, culture, lib, species="human"):
        self.held, self.made, self.sit_back, self.lap_legs = held(species), {}, 0, (None, None)
        self.c, self.lib, self.seated_y = culture, lib, 0
        self.r = rig
        self.more = 0
        hip, foot = abs(rig.p("thigh_L")[0]), abs(rig.p("foot_L")[0])
        s["stance_width"] = .98 * hip / max(foot, .01) * (s["stance_width"] / .8) ** .6        # feet under the hips, however wide the body was modeled
        self.ease, self.whole_hand = {}, all(f"{f}_0{n}_L" in rig.at for f in ("thumb", "index", "middle", "ring", "little") for n in (1, 2, 3))
        super().__init__(rig, s)
        r = rig
        self.ease = self.hanging()
        self.arm_out = max(self.ease[t]["out"] for t in "LR")
        self.made = {}                                                        # what was made before the arms knew how to hang
        self.k = r.hip_h / lib.hip_h
        self.sign_up()
        self.sole_points()
        self.sockets()
        if not s["seat_height"]:
            self.seat = min(self.seat, .412 * r.size ** .6)
        self.sit_back = .055 * r.size                                         # a little behind the middle of the seat, close to the backrest
        self.fits_seat = False
        self.still = self.stand(1)
        if not s["seat_height"]:                                              # grown people of ordinary size share the same chairs, others have their own
            want = CUSHION * (1 if .85 < r.size < 1.15 else r.size ** .6)
            under = np.where(r.weight("hips", "thigh_L", "thigh_R") > .9)[0][::2]
            least, most = self.seat - .012, self.seat + .07                   # short legs still reach the floor
            for _ in range(3):
                end, b = self.seated_pose()
                v = end.skin(under)[0]
                v = v[(np.abs(v[:, 0]) < .14) & (np.abs(v[:, 1] - b[1] - .05) < .07)]
                self.seat = float(np.clip(self.seat + want - v[:, 2].min(), least, most))

    # ---- standing: nearly straight legs, one foot a little ahead
    def stand_z(self):
        return self.r.hip_h - (.0030 + self.s["crouch"]) * self.r.leg + self.hip_off[2]

    def feet_down(self, p, spread=0.0):
        for t, s in SIDE.items():
            p.foot(t, s * self.half * (1 + spread), self.y0 + (-.034 if t == "L" else .022) * self.r.size, s * (self.s["toe_out"] + (6 if t == "L" else 0)))

    def hanging(self):
        """How far each arm must be held out so that it hangs by gravity and just touches what the body wears."""
        ease = {}
        for t in "LR":
            mine = self.r.armpart[[self.r.names[k].endswith("_" + t) for k in self.r.J[self.r.armpart, self.r.W[self.r.armpart].argmax(1)]]]
            how = dict(forward=1.0 if t == "L" else 2.5, bend=self.s["elbow"] + (4 if t == "L" else 6), mine=mine)
            for out in np.arange(max(1.0, self.c["arm_out"]), 24, .5):
                p = self.stand(1)
                p.hang(t, how["forward"], out, how["bend"])
                if self.r.inside(p, mine).max() < -.002 * self.r.size:
                    break
            ease[t] = dict(how, out=float(out))
        return ease

    def arms_down(self, p, extra=0.0):
        if not self.ease:
            return super().arms_down(p, extra)
        for t in "LR":
            e = self.ease[t]
            p.hang(t, e["forward"], e["out"] + extra, e["bend"])
            self.rest_hand(p, t)

    def rest_hand(self, p, t, more=0.0):
        """A hand that nobody thinks about: the fingers lie together and curl a little more toward the little one, the thumb lies beside the index finger."""
        r, deg = self.r, np.asarray(more, float) + self.s["finger_curl"] - 18
        if not self.whole_hand:
            return p.curl(t, self.s["finger_curl"] + np.asarray(more, float), self.s)
        ax, side = np.cross(r.along[t], r.palm[t]), np.cross(r.palm[t], r.along[t])
        side = side * np.sign((r.p(f"index_01_{t}") - r.p(f"little_01_{t}")) @ side)
        for f, a in dict(index=(13, 20, 9), middle=(19, 25, 12), ring=(25, 29, 14), little=(30, 31, 16)).items():
            for n, g in zip((1, 2, 3), a):
                bone = f"{f}_0{n}_{t}"
                q = rot(ax, np.maximum(g + deg * (.9 + .1 * n), 0))
                if n == 1:
                    d = unit(r.p(f"{f}_02_{t}") - r.p(bone))
                    q = q @ rot(r.palm[t], -.92 * np.degrees(np.arctan2(d @ np.cross(r.palm[t], r.along[t]), d @ r.along[t])))
                p.turn(bone, q)
        d = unit(r.p(f"thumb_02_{t}") - r.p(f"thumb_01_{t}"))
        to = unit(.86 * r.along[t] + .34 * side + .38 * r.palm[t])
        p.turn(f"thumb_01_{t}", slerp(np.eye(3)[None], mv.swing(d, to)[None], [.62]))
        flex = unit(np.cross(d, unit(r.palm[t] - .8 * side)))
        p.turn(f"thumb_02_{t}", rot(flex, 9 + .3 * deg))
        p.turn(f"thumb_03_{t}", rot(flex, 14 + .4 * deg))

    def near(self, p, t, forward, bend, inward=12.0, least=0.0, gap=.0015, wrist=0.0):
        """Lets an arm hang by gravity in every frame: as close as clothes and hips leave room for, without a jump."""
        F, mine = p.F, self.ease[t]["mine"][::2]
        key = np.unique(np.linspace(0, F - 1, max(2, F // 8)).round().astype(int))
        q, full = Pose(self.r, len(key)), lambda v: np.broadcast_to(np.asarray(v, float), (F,))
        q.Q, q.root, q.pitch = {n: (m[key] if len(m) == F else m) for n, m in p.Q.items()}, p.root[key], np.broadcast_to(p.pitch, (F,))[key]
        tries = np.arange(0, 27, 3.0)
        deep = []
        for o in tries:
            q.hang(t, full(forward)[key], o, full(bend)[key], full(inward)[key], full(wrist)[key])
            deep.append(self.r.inside(q, mine)[:, 0])
        deep = np.minimum.accumulate(np.stack(deep), 0)                       # further out is never deeper
        need = np.array([np.interp(gap * self.r.size, -d, tries) for d in deep.T])
        out = np.maximum(np.interp(np.arange(F), key, need), least)
        out = np.maximum(soft(np.maximum(out, np.roll(out, 4)), 10, False), out - .6)
        p.hang(t, forward, out, bend, inward, wrist)
        return out

    # ---- how the two skeletons compare at rest
    def sign_up(self):
        r, lib = self.r, self.lib
        self.A, self.hinge_s = {}, {}
        for t, s in SIDE.items():
            k = t.lower()
            P = lambda b: lib.P[b]
            us, fs = P(f"lowerarm_{k}") - P(f"upperarm_{k}"), P(f"hand_{k}") - P(f"lowerarm_{k}")
            ut, ft = r.p(f"forearm_{t}") - r.p(f"upper_arm_{t}"), r.p(f"hand_{t}") - r.p(f"forearm_{t}")
            hs, ht = np.array([0, 0, -s]), unit(cross(ut, ft)) if unit(ut) @ unit(ft) < .995 else unit(cross(unit(ut), [0, -1., 0]))
            self.hinge_s[t], self.fore = hs, {**getattr(self, "fore", {}), t: (fs, ft, ht)}
            self.A[f"upper_arm_{t}"] = frame(us, hs) @ T(frame(ut, ht))
            a_s, a_t = P(f"middle_01_{k}") - P(f"hand_{k}"), r.along[t]
            side_s = P(f"index_01_{k}") - P(f"pinky_01_{k}")
            palm_s = s * unit(cross(unit(a_s), side_s))
            self.A[f"hand_{t}"] = frame(a_s, palm_s) @ T(frame(a_t, r.palm[t]))
            for f in ("index", "middle", "ring", "little", "thumb"):
                for n in (1, 2, 3):
                    ours = f"{f}_0{n}_{t}"
                    if ours not in r.at:
                        continue
                    b = lib.bone(ours)
                    ds = P(b.replace(f"0{n}", f"0{n + 1}") + "" if n < 3 else b.replace("03_", "04_leaf_")) - P(b)
                    dt = r.p(f"{f}_0{n + 1}_{t}") - r.p(ours) if n < 3 else r.p(ours) - r.p(f"{f}_02_{t}")
                    self.A[ours] = (frame(ds, unit(a_s)) @ T(frame(dt, a_t))) if f == "thumb" else frame(ds, cross(unit(a_s), palm_s)) @ T(frame(dt, cross(a_t, r.palm[t])))

    def sole_points(self):
        """Underside of each shoe, and how much of it bends with the toes."""
        r, self.under_shoe = self.r, {}
        for t in "LR":
            foot, toe = (r.weight(f"{b}_{t}") + np.zeros(len(r.V)) for b in ("foot", "toes"))
            shoe = (foot + toe > .6) & (r.V[:, 2] < r.p(f"foot_{t}")[2] * .75)
            keep = np.where(shoe & ~r.loose if (shoe & ~r.loose).any() else shoe)[0]
            lowest = [keep[(np.abs(r.V[keep, 1] - y) < .006 * r.size)] for y in np.arange(r.V[keep, 1].min(), r.V[keep, 1].max() + .006, .008 * r.size)]
            keep = np.unique(np.concatenate([b[np.argsort(r.V[b, 2])[:10]] for b in lowest if len(b)]))
            self.under_shoe[t] = r.V[keep], toe[keep] / np.maximum(foot[keep] + toe[keep], 1e-9), keep

    def offsets(self, t, D, Dt):
        """Sole points against the ankle, for turns D of the foot and Dt of the toes: frames x points x 3."""
        r = self.r
        V, w, _ = self.under_shoe[t]
        a = r.p(f"foot_{t}")
        whole = (V - a) @ T(D)
        if f"toes_{t}" not in r.at:
            return whole
        b = r.p(f"toes_{t}")
        return whole * (1 - w)[None, :, None] + (act(D, b - a)[:, None] + (V - b) @ T(Dt)) * w[None, :, None]

    # ---- upper body from the library
    def borrow(self, src, straight=1.0, square=False, arms="world", hands=None, chest=0.0, head=0.0, swing=1.0, arms_of=None, calm=1.0, draw_in=0.0):
        """The library's back, arms and fingers on our person. straight: how much of the library's hunch goes. square: also take out the sideways stance.
        arms: "chest" turns gestures with the straightened back, "world" leaves hanging arms to gravity. hands: degrees of resting curl instead of the library's fingers.
        arms_of: another clip of the same length for the arms. calm: how much of the chest's twist and sideways lean stays. draw_in: degrees the arms come closer."""
        r, lib, c, p = self.r, self.lib, self.c, Pose(self.r, src.F)
        Ds = {b: src.D[lib.bone(b)] for b in ("hips", "neck", "head")}
        Ds["spine"], Ds["chest"] = slerp(src.D["spine_01"], src.D["spine_02"], np.full(src.F, .5)), src.D["spine_03"]
        N = {b: lib.idle[lib.bone(b)] for b in ("hips", "neck", "head")}
        N["spine"], N["chest"] = slerp(lib.idle["spine_01"][None], lib.idle["spine_02"][None], [.5])[0], lib.idle["spine_03"]
        stoop, look = c["stoop"] + self.s["stoop"], c["head"] + self.s["head_pitch"]
        more = dict(hips=.15 * stoop, spine=.5 * stoop + .5 * chest, chest=stoop + chest, neck=.55 * stoop + .5 * look + .5 * (chest + head), head=.12 * stoop + look + head)
        D = {}
        for b in BACK:
            away = T(N[b]) if square else rx(-straight * lean(N[b]))[0]
            D[b] = Ds[b] @ away @ rx(more[b])[0]
            if b == "hips":
                p.Q["hips"] = D[b]
            else:
                p.aim(b, D[b])
        carry = D["chest"] @ T(Ds["chest"])
        if calm != 1:
            for b in ("spine", "chest", "neck"):
                p.aim(b, self.around(D[b], calm))
            p.aim("head", D["head"])
            D["chest"] = p.world("chest")[0]
        arm = arms_of or src
        for t, s in SIDE.items():
            k = t.lower()
            shrug = T(arm.D["spine_03"]) @ arm.D[f"clavicle_{k}"]
            rest = T(lib.idle["spine_03"]) @ lib.idle[f"clavicle_{k}"]
            p.turn(f"shoulder_{t}", slerp(np.eye(3)[None], shrug @ rest.T, np.full(src.F, .6)))
            out = D["chest"] @ ry(-s * (self.more + c["arm_out"] - draw_in)) @ T(D["chest"])
            M = out @ carry if arms == "chest" else out
            Du, Df, Dh = (arm.D[f"{b}_{k}"] for b in ("upperarm", "lowerarm", "hand"))
            if swing != 1:                                                    # arms swing more or less about their middle
                Du, Df, Dh = (self.around(m, swing) for m in (Du, Df, Dh))
            p.aim(f"upper_arm_{t}", M @ Du @ self.A[f"upper_arm_{t}"])
            fs, ft, ht = self.fore[t]
            self.sleeve(p, t, unit(act(M @ Df, fs)), act(M @ Du, self.hinge_s[t]), M @ Dh @ self.A[f"hand_{t}"])
            if hands is None:
                for n in r.names:
                    if n.endswith(f"_{t}") and n in self.A and n.startswith(DIGITS):
                        p.aim(n, M @ arm.D[lib.bone(n)] @ self.A[n])
            else:
                p.curl(t, hands + c["curl"], self.s)
        p.pitch = lean(D["chest"])
        return p

    @staticmethod
    def around(m, amount):
        q = to_quat(m[:-1] if len(m) > 2 else m)
        q = np.where(q @ q[0][:, None] < 0, -q, q)
        mid = from_quat(unit(q.mean(0)))
        return np.broadcast_to(mid, m.shape) @ scaled(mid.T @ m, amount)

    def sleeve(self, p, t, along, hinge, hand, share=.6):
        """Forearm along a direction, and the turn of the hand shared with it, so that the wrist never looks wrung."""
        r = self.r
        _, ft, ht = self.fore[t]
        fore = frame(along, hinge) @ T(frame(ft, ht))
        q = to_quat(T(fore) @ hand)
        d = unit(ft)
        roll = np.degrees(2 * np.arctan2(q[:, 1:] @ d, q[:, 0]))
        roll = np.unwrap((roll + 180) % 360 - 180, period=360)
        p.aim(f"forearm_{t}", fore @ rot(d, share * roll))
        p.aim(f"hand_{t}", hand)

    # ---- legs
    def knees(self, p, t, ankle, D, Dt, hinge):
        """A leg that reaches the ankle with its knee bending about `hinge`."""
        r = self.r
        line = unit(ankle - p.world(f"thigh_{t}")[1])
        h, t0, s0, t1, s1 = p.two_bone(f"thigh_{t}", f"shin_{t}", f"foot_{t}", ankle, cross(line, np.broadcast_to(hinge, line.shape)), 152)
        X = np.array([1., 0, 0])
        p.aim(f"thigh_{t}", frame(t1, h) @ T(frame(t0, X)))
        p.aim(f"shin_{t}", frame(s1, h) @ T(frame(s0, X)))
        p.aim(f"foot_{t}", D)
        p.aim(f"toes_{t}", Dt)

    def steps(self, src, t, loop, speed=0.0, planted=None, stride=1.0, width=1.0, hug=.010, slow=.5):
        """Where the library puts a foot, and when it stands on the floor. The ankle is given for a person whose ground doesn't move."""
        lib, k, r = self.lib, t.lower(), self.r
        D, a = src.D[f"foot_{k}"], src.P[f"foot_{k}"] - src.ground
        toe0 = lib.P[f"ball_{k}"] - lib.P[f"foot_{k}"]
        fwd = act(D, unit(toe0 * (1, 1, 0)))
        V, w = lib.shoe[t]
        Dt = src.D[f"ball_{k}"]
        V_ = lambda D_, b: src.P[b][:, None] + (V - lib.P[b]) @ T(D_)
        shoe = V_(D, f"foot_{k}") * (1 - w)[None, :, None] + V_(Dt, f"ball_{k}") * w[None, :, None]
        low = shoe[..., 2].min(1)
        pace = np.linalg.norm(np.gradient(shoe, axis=0)[..., :2], axis=-1).min(1) * FPS      # the stillest point of the shoe, against the floor
        if planted is None:
            floor = np.percentile(low, 5)
            planted = clean((low < floor + hug) & (pace < slow))
            while loop and planted.mean() < .2 and slow < 20:                  # in a quick step the frames lie far apart: the shoe seems faster, and a toe that dips weighs more
                slow, hug = slow * 1.15, hug * 1.15
                planted = clean((low < floor + hug) & (pace < slow))
        bend = np.degrees(np.arcsin(np.clip(-fwd[:, 2], -1, 1))) - np.degrees(np.arcsin(np.clip(-act(Dt, unit(toe0 * (1, 1, 0)))[:, 2], -1, 1)))
        return dict(yaw=heading(fwd), pitch=np.degrees(np.arcsin(np.clip(-fwd[:, 2], -1, 1))), bend=np.clip(bend, -5, 50), full=D,
                    ankle=a * self.k * (width, stride, 1) + vec(0, 0, r.p(f"foot_{t}")[2] - lib.P[f"foot_{k}"][2] * self.k), planted=planted, low=low, hinge=act(src.D[f"thigh_{k}"], np.array([1., 0, 0])))

    def plant(self, t, f, loop, speed=0.0, flat=5.0, clear=.005, free=0.0, spin=0.0, up=0.0):
        """Sets a foot down so that it rolls without sliding or sinking, on ground that passes by at `speed` or turns by `spin` degrees a second. Changes f: ankle, and D and Dt, the turns of foot and toes."""
        F = len(f["yaw"])
        tile = (lambda v: np.concatenate([v[:-1]] * 3 + [v[:1]])) if loop else (lambda v: v)
        on, yaw, pitch, bend = (tile(f[k]).copy() for k in ("planted", "yaw", "pitch", "bend"))
        ankle, n = tile(f["ankle"]).copy(), len(on)
        full = tile(f["full"])
        drift = speed / FPS * np.arange(n)
        angle = spin / FPS * np.arange(n)
        ankle, yaw, full = act(rz(angle), ankle), yaw + angle, rz(angle) @ full
        R = [(a, b) for a, b in runs(on) if b - a > 1]
        on[:] = False
        for a, b in R:
            on[a:b] = True

        def fill(target, raw):
            """Correction on the ground, eased from one footfall to the next while the foot is in the air."""
            e = np.zeros_like(raw, float)
            for a, b in R:
                e[a:b] = target[a:b] - raw[a:b]
            for (a, b), (c, d) in zip(R, R[1:]):
                w = smooth(np.arange(b, c), b - 1, c)
                e[b:c] = e[b - 1] + (e[c] - e[b - 1]) * (w if e.ndim == 1 else w[:, None])
            if R:
                e[:R[0][0]], e[R[-1][1]:] = e[R[0][0]], e[R[-1][1] - 1]
            return raw + e

        want = yaw.copy()
        for a, b in R:
            want[a:b] = np.median(yaw[a:b])
        yaw = fill(want, yaw)
        level = np.sign(pitch) * np.maximum(np.abs(pitch) - flat, 0)           # nearly flat is flat
        pitch = fill(level, pitch)
        ease = soft(on.astype(float), 2, False)
        down = np.clip(pitch, 0, 50)
        bend = bend * (1 - ease) + down * ease
        D = rz(yaw) @ rx(pitch)
        if free:                                                              # feet in the air keep the library's own roll
            D = slerp(D, full, free * (1 - ease))
        Dt = D @ rx(-bend)
        O = self.offsets(t, D, Dt)
        g = ankle[:, :2] - np.c_[np.zeros(n), drift]
        fixed = g.copy()
        for a, b in R:
            x = g[a:b].copy()
            for i in range(a + 1, b):
                z = O[i - 1, :, 2] + O[i, :, 2]
                v = int(np.argmin(z))
                x[i - a] = x[i - a - 1] + O[i - 1, v, :2] - O[i, v, :2]
            mid = (pitch[a:b] == 0) if (pitch[a:b] == 0).any() else np.ones(b - a, bool)
            fixed[a:b] = x + (g[a:b][mid] - x[mid]).mean(0)
        g = fill(fixed, g)
        g = np.where(on[:, None], g, soft(g, 2, False))                        # a foot slows down before it lands
        ankle[:, :2] = g + np.c_[np.zeros(n), drift]
        ankle, D, Dt = act(rz(-angle), ankle), rz(-angle) @ D, rz(-angle) @ Dt
        h = -O[..., 2].min(1) + up * self.r.size
        z = fill(h, ankle[:, 2])
        z = np.where(on, h, np.maximum(z, h + clear * self.r.size))
        half = -(self.offsets(t, slerp(D[:-1], D[1:], np.full(n - 1, .5)), slerp(Dt[:-1], Dt[1:], np.full(n - 1, .5)))[..., 2].min(1) + (z[1:] + z[:-1]) / 2)
        half = np.maximum(half - .0045 * self.r.size, 0)                      # nor may it sink between two frames, more than a sole gives
        z = z + np.maximum(np.r_[half, 0], np.r_[0, half])
        ankle[:, 2] = z
        cut = slice(F - 1, 2 * F - 1) if loop else slice(None)
        f.update(ankle=ankle[cut], D=D[cut], Dt=Dt[cut], on=on[cut])
        if loop:
            f["ankle"][-1] = f["ankle"][0]
            f["D"][-1], f["Dt"][-1] = f["D"][0], f["Dt"][0]

    def reachable(self, p, feet, loop, most=.9965, width=3):
        """Lowers the hips where a planted foot would be out of reach, and pulls a foot in the air back."""
        r, over = self.r, np.zeros(p.F)
        for t in "LR":
            g = feet[t]["ankle"] - p.world(f"thigh_{t}")[1]
            room = np.sqrt(np.maximum((r.leg * most) ** 2 - g[:, 0] ** 2 - g[:, 1] ** 2, 0))
            over = np.maximum(over, np.where(feet[t]["on"], -g[:, 2] - room, 0))
        if over.max() > 0:
            ring = np.r_[over[:-1]] if loop else over
            wide = np.max([np.roll(ring, k) if loop else np.r_[np.repeat(ring[0], max(k, 0)), ring, np.repeat(ring[-1], max(-k, 0))][max(-k, 0):][:len(ring)] for k in range(-width, width + 1)], 0)
            wide = np.r_[wide, wide[0]] if loop else wide
            p.root[:, 2] -= soft(wide, width, loop)
        for t in "LR":
            j = p.world(f"thigh_{t}")[1]
            g = feet[t]["ankle"] - j
            far = np.linalg.norm(g, axis=1)
            keep = np.minimum(1, r.leg * .999 / np.maximum(far, 1e-9))
            feet[t]["ankle"] = np.where(feet[t]["on"][:, None], feet[t]["ankle"], j + g * keep[:, None])

    def walk_on(self, p, feet, loop):
        self.reachable(p, feet, loop)
        for t in "LR":
            f = feet[t]
            self.knees(p, t, f["ankle"], f["D"], f["Dt"], f["hinge"])

    # ---- walking and running
    def gait_from(self, name, tempo, stride, rise, bob, swing, hands, narrow, lift=1.0, arms=None, vault=.030, **how):
        lib, r, c, s = self.lib, self.r, self.c, self.s
        src = lib.play(name, tempo=tempo)
        N = src.F - 1
        speed = -src.ground[-1, 1] * self.k * stride / src.seconds
        p = self.borrow(src, hands=hands, swing=swing, arms_of=lib.play(arms, tempo=tempo) if arms else None, **how)
        twist = lambda m, a: rz(a) @ m
        yaw = np.degrees(np.arctan2(p.Q["hips"][:, 1, 0], p.Q["hips"][:, 0, 0]))
        keep = {b: p.world(b)[0] for b in BACK}
        p.Q["hips"] = twist(keep["hips"], (c["hip_turn"] * s["hip_turn"] - 1) * yaw)
        for b in BACK[1:]:
            p.aim(b, keep[b])
        mid = (src.P["thigh_l"] + src.P["thigh_r"]) / 2 - src.ground
        mid = mid * self.k
        side, up = mid[:, 0] - mid[:-1, 0].mean(), mid[:, 2] - mid[:-1, 2].mean()
        feet = {}
        for t in "LR":
            feet[t] = f = self.steps(src, t, True, stride=stride, hug=.016 if name.startswith("Walk") else .025, slow=.9 if name.startswith("Walk") else 1.6)
            f["ankle"][:, 0] = SIDE[t] * max(narrow * self.half * c["stance"], max(r.inner.values()) + .008 * r.size) + .6 * (f["ankle"][:, 0] - np.median(f["ankle"][:, 0]))
            z = f["ankle"][:, 2]
            f["ankle"][:, 2] = z.min() + lift * (z - z.min())
            f["yaw"] = f["yaw"] - np.median(f["yaw"][f["planted"]]) + SIDE[t] * .7 * (c["toe_out"] + s["toe_out"] - 6)
            if not name.startswith("Walk"):                                       # from heel to flat in a single frame: a steep foot would hover between the two
                f["pitch"] = np.where(f["planted"], np.maximum(f["pitch"], .6 * f["pitch"]), f["pitch"])
            self.plant(t, f, True, speed)
        hips = vec(side * c["sway"] * s["sway"], mid[:, 1], up * bob * c["bounce"] * s["bounce"] + mid[:-1, 2].mean())
        p.root = hips + act(p.Q["hips"], self.hip_off)

        walk = name.startswith("Walk")                                        # the library walks on bent knees: stand up as far as the legs allow

        def room(d):
            """How far the hips could rise in every frame if they were d further back."""
            out = np.full(p.F, 9.0)
            for t in "LR":
                g = feet[t]["ankle"] - p.world(f"thigh_{t}")[1] - vec(0, d, 0)
                on = feet[t]["on"][:-1]
                if walk:                                                      # and a foot about to be set down reaches it with a soft knee
                    on = on | np.roll(on, -1) | np.roll(on, -2) | np.roll(on, -3) | np.roll(on, -4)
                out = np.minimum(out, np.where(np.r_[on, on[0]], np.sqrt(np.maximum((r.leg * (.984 if walk else .992)) ** 2 - g[:, 0] ** 2 - g[:, 1] ** 2, 0)) + g[:, 2], 9.0))
            return out

        d = max(np.arange(0, .1, .01) * r.size, key=lambda d: room(d).min()) if walk else 0
        free = room(d)
        p.root[:, 1] += d
        p.root[:, 2] += rise * free.min() if free.min() > 0 else free.min()
        if walk:                                                              # and ride up over the straight leg, as people do
            p.root[:, 2] += rise * np.r_[soft(np.minimum(free[:-1] - free.min(), vault * r.size * c["bounce"] ** .5 * s["bounce"]), 3, True), 0]
            p.root[-1, 2] = p.root[0, 2]
        self.walk_on(p, feet, True)
        loopy(p)
        on = {t: [round(float(x) / N, 3) for x in next(((a % N, b % N) for a, b in runs(np.tile(feet[t]["on"][:-1], 3)) if a >= N), (0, 0))] for t in "LR"}
        return p, dict(speed_mps=round(float(speed), 4), stride_m=round(float(speed * N / FPS), 4), steps_per_min=round(120 * FPS / N, 1), foot_contact=on, planted={t: feet[t]["on"] for t in "LR"})

    def Walk(self):
        c, s = self.c, self.s
        return self.gait_from("Walk_Formal_Loop", 1.24 * c["pace"] * s["cadence"] / math.sqrt(self.r.hip_h / 1.0), .94 * c["stride"] * s["stride"], .92, .6, .80 * c["arm_swing"] * s["arm_swing"],
                              20, .80, lift=.78, arms="Walk_Loop", head=-1, chest=1, draw_in=6)

    def Run(self):
        c, s = self.c, self.s
        return self.gait_from("Jog_Fwd_Loop", 1.20 * c["pace"] * s["run_cadence"] / math.sqrt(self.r.hip_h / 1.0), .62 * c["stride"] * s["run_stride"], .6, .55, .8 * c["arm_swing"] * s["arm_swing"],
                              52, .62, straight=1, head=-2, chest=-5, calm=.6, draw_in=14)

    # ---- clips that start and end standing
    def from_home(self, t, f, first=True, last=False):
        """Shifts a foot of a borrowed clip so that it starts, and if asked ends, where our person stands. The shift happens while the foot is in the air."""
        home = self.still.world(f"foot_{t}")
        yaw = float(heading(act(home[0], np.array([0, -1., 0])))[0])
        gaps = [g for g in runs(~f["planted"]) if 0 < g[0] and g[1] < len(f["yaw"])]
        n = np.arange(len(f["yaw"]))
        for wanted, i, gap in ((first, 0, gaps[:1]), (last, -1, gaps[-1:])):
            if not wanted:
                continue
            d, y = (home[1][0] - f["ankle"][i]) * (1, 1, 0), yaw - f["yaw"][i]
            w = np.ones(len(n))
            if gap:
                w = smooth(n, gap[0][0] - 1, gap[0][1])
                w = 1 - w if i == 0 else w
            elif i == -1:
                w = smooth(n, len(n) * .55, len(n) - 1)
            f["ankle"], f["yaw"] = f["ankle"] + d * w[:, None], f["yaw"] + y * w

    def over_feet(self, p, src=None, part=1.0):
        """Our own stance under a borrowed upper body: the hips follow the library's shift of weight, the shoes stay where they stand."""
        p.root = np.repeat(self.still.root, p.F, 0)
        if src is not None:
            mid = (src.P["thigh_l"] + src.P["thigh_r"]) / 2 - self.lib.idle_hips
            p.root = p.root + mid * self.k * part

    def join(self, p, other, w):
        """Blends the whole upper body and the place of the hips toward another pose."""
        w = np.broadcast_to(np.asarray(w, float), (p.F,))
        here = {b: p.world(b)[0] for b in BACK}
        there = {b: other.world(b)[0] for b in BACK}
        if other.F == 1:
            there = {b: np.repeat(m, p.F, 0) for b, m in there.items()}
        names = [n for n in self.r.names if n not in BACK and not n.startswith(("thigh", "shin", "foot", "toes"))]
        p.mix(other, w, names)
        D = dict(zip(BACK, slerp(np.stack([here[b] for b in BACK]), np.stack([there[b] for b in BACK]), w)))
        p.Q["hips"] = D["hips"]
        for b in BACK[1:]:
            p.aim(b, D[b])
        p.root = p.root + (other.root - p.root) * w[:, None]

    def settle(self, p):
        """Stands the legs in the resting stance, lowering the hips where they would overreach."""
        on = np.ones(p.F, bool)
        feet = {}
        for t in "LR":
            D = self.still.world(f"foot_{t}")
            feet[t] = dict(ankle=np.repeat(D[1], p.F, 0), D=np.repeat(D[0], p.F, 0), Dt=np.repeat(D[0], p.F, 0), on=on, hinge=act(D[0], np.array([1., 0, 0])))
        self.walk_on(p, feet, False)

    def manner(self):
        return {**MANNERS["plain"], **MANNERS[self.s.get("manner") or "plain"]}

    def Idle(self):
        """Weight rests on one leg and then on the other, the arms hang, a slow breath, a look around; over it lies the manner of this person. It begins and ends with the arms hanging."""
        r, s, c, m = self.r, self.s, self.c, self.manner()
        F = int(round(m["seconds"] * FPS / 2)) * 2 + 1
        e = s["energy"] * c["life"] * m["still"]
        u = np.arange(F) / (F - 1)
        a = 2 * math.pi * u
        breaths = max(2, round(m["seconds"] / 3.9))
        breath = (1 - np.cos(a * breaths + .3 * np.sin(a))) / 2
        shift = curve(m["weight"] + [(1, m["weight"][0][1])], u, False) * m["lean"] * min(1, c["life"] ** .5)
        late = np.interp((u - .025) % 1, u, shift)
        most = max(c["life"], .3)
        look, nod = (curve(m[k] + [(1, m[k][0][1])], u, False) * min(1.1, most) for k in ("look", "nod"))
        drift = (.6 * np.sin(a * 2 + 1) + .4 * np.sin(a * 5 + .3)) * e                       # nobody is ever quite still
        p = Pose(r, F)
        self.trunk(p, (2.5 * shift, .4 * np.abs(shift), -4.3 * shift), (-.8 * shift + .15 * look + .5 * drift, m["slump"] - 1.3 * breath * min(e, 1) - .4, 2.6 * late + .3 * drift),
                   (look + .6 * drift, .5 * m["slump"] + nod + .3 * breath, m["tilt"] - .8 * late))
        p.root = self.still.root + vec(.043 * s["sway"] ** .5 * shift + .0016 * drift, .004 * np.sin(a + 1) * e, 0) * r.size
        for t, sd in SIDE.items():
            p.turn(f"shoulder_{t}", ry(-sd * 1.5 * breath * min(e, 1) + 1.2 * late) @ rz(sd * .6 * late))
        hands = {t: dict(forward=self.ease[t]["forward"] + .8 * m["slump"] - sd * 1.6 * late + (1.4 * np.sin(a * 2 + sd) + .5 * np.sin(a * 5 - sd)) * e, bend=self.ease[t]["bend"] + 1.8 * np.sin(a + 2 * sd) * e, curl=(3 if t == "R" else 0) + 3 * np.sin(a * 2 + 1.3 * sd) * e)
                 for t, sd in SIDE.items()}
        habit = getattr(self, f"habit_{m['habit']}", None) if m["habit"] else None
        if habit:
            habit(p, u, hands, "before")
        for t in "LR":
            self.near(p, t, hands[t]["forward"], hands[t]["bend"])
            self.rest_hand(p, t, hands[t]["curl"])
        self.settle(p)
        if habit:
            habit(p, u, hands, "after")
            loopy(p)
        return p, {}

    # ---- habits: each is called before the arms are hung, to change `hands`, and after everybody has come to stand, to do more
    def front(self, p, z):
        """The front of the clothes at a height in meters, for every frame: where hands that meet before the body can lie."""
        r = self.r
        if not hasattr(self, "_front"):
            self._front = np.where(r.trunk & (np.abs(r.V[:, 0]) < .09 * r.size) & (r.V[:, 1] < r.cy.mean()))[0][::2]
        v = p.skin(self._front)
        hit = np.abs(v[..., 2] - np.broadcast_to(z, (p.F,))[:, None]) < .05 * r.size
        return np.where(hit, v[..., 1], 9).min(1)

    def together(self, p, w, high=.02, rub=0.0, over="L"):
        """Brings both hands together before the body, w from 0 to 1: one holds the back of the other. high: where, in meters over the hips. rub: meters that the upper hand strokes along the other."""
        r, k = self.r, self.r.size
        q = p.copy()
        z = p.root[:, 2] + high * k
        mid = p.root[:, 0]
        y = soft(self.front(p, z), 6, False) - .030 * k
        under = "R" if over == "L" else "L"
        su, so = SIDE[under], SIDE[over]
        rub = np.broadcast_to(rub, (p.F,))
        on = np.broadcast_to(w, (p.F,)) > .5
        for k_ in range(9):                                                   # the hands go up and the elbows out until no sleeve is inside the clothes
            far, up, pole = .004 * k_ * k, .022 * k_ * k, lambda sd: vec(sd * (.8 + .3 * k_), .55 - .16 * k_, -.6 + .05 * k_)
            self.reach(q, under, np.stack([mid + su * .070 * k, y - .012 * k - far, z + .020 * k + up], 1), vec(-su * .86, -.20, -.46), vec(0, 1, -.12), pole(su))
            self.reach(q, over, np.stack([mid + so * (.062 * k + rub), y - .047 * k - far, z + .030 * k + up], 1), vec(-so * .86, -.10, -.50), vec(0, 1, -.16), pole(so))
            if not on.any() or self.r.inside(q, self.r.armpart, 0.0)[on].max() < .004:
                break
        self.rest_hand(q, under, 4)
        self.rest_hand(q, over, 9)
        for t in "LR":
            p.mix(q, w, ARM(t, r.names))

    def habit_door(self, p, u, hands, when):
        """Waits as one waits at a door: hands together before him, and now and then his weight goes to the toes and back."""
        if when == "after":
            self.together(p, smooth(u, .05, .13) * (1 - smooth(u, .86, .95)), .0)

    def habit_fold(self, p, u, hands, when):
        if when == "after":
            self.together(p, smooth(u, .08, .17) * (1 - smooth(u, .80, .90)), .05, over="R")

    def habit_hands(self, p, u, hands, when):
        """Hands that look for something to do: they meet, one thumb rubs the other palm, they part, and the right one taps the leg."""
        if when == "after":
            w = smooth(u, .13, .21) * (1 - smooth(u, .44, .52))
            self.together(p, w, .09, rub=.014 * np.sin(2 * math.pi * 7 * u) * w)
            tap = smooth(u, .66, .69) * (1 - smooth(u, .84, .87))
            for f, late in (("index", 0), ("middle", .25), ("ring", .5), ("little", .75)):
                beat = np.maximum(np.sin(2 * math.pi * (18 * u - late)), 0) ** 2 * tap
                p.turn(f"{f}_01_R", rot(np.cross(self.r.along["R"], self.r.palm["R"]), -15 * beat) @ p.q(f"{f}_01_R"))

    def habit_steps(self, p, u, hands, when):
        """Goes through the steps of a job in the head: beside the leg one finger after the other touches the thumb, twice."""
        on = smooth(u, .08, .14) * (1 - smooth(u, .52, .58))
        if when == "before":
            hands["R"]["bend"] = hands["R"]["bend"] + 24 * on
            hands["R"]["forward"] = hands["R"]["forward"] + 2 * on
        elif self.whole_hand:
            ax = np.cross(self.r.along["R"], self.r.palm["R"])
            for k, f in enumerate(("index", "middle", "ring", "little")):
                beat = sum(smooth(u, .14 + .045 * (k + 4 * n), .16 + .045 * (k + 4 * n)) * (1 - smooth(u, .175 + .045 * (k + 4 * n), .20 + .045 * (k + 4 * n))) for n in range(2))
                for n, g in ((1, 30), (2, 34), (3, 14)):
                    p.turn(f"{f}_0{n}_R", rot(ax, g * beat - 6 * on * (n == 1)) @ p.q(f"{f}_0{n}_R"))

    def habit_count(self, p, u, hands, when):
        """Counts seconds with one finger against the leg."""
        if when == "after" and self.whole_hand:
            n = self.manner()["seconds"]
            beat = np.exp(-(((u * n) % 1 - .5) / .13) ** 2)
            p.turn("index_01_R", rot(np.cross(self.r.along["R"], self.r.palm["R"]), 16 * beat - 8) @ p.q("index_01_R"))

    def habit_ask(self, p, u, hands, when):
        """The left hand starts a gesture and forgets it halfway; later one hand holds the other's sleeve."""
        if when == "before":
            on = smooth(u, .11, .15) * (1 - smooth(u, .25, .38))
            hands["L"]["bend"] = hands["L"]["bend"] + 58 * on
            hands["L"]["forward"] = hands["L"]["forward"] + 9 * on
        else:
            self.together(p, smooth(u, .46, .56) * (1 - smooth(u, .84, .94)), .03, over="L")

    def habit_shrug(self, p, u, hands, when):
        """Rolls a stiff shoulder."""
        if when == "before":
            roll, a = smooth(u, .44, .47) * (1 - smooth(u, .57, .61)), 2 * math.pi * smooth(u, .45, .60)
            p.Q["shoulder_R"] = ry(9 * roll * np.sin(a / 2) ** 2) @ rz(-7 * roll * np.sin(a)) @ p.q("shoulder_R")

    def habit_restless(self, p, u, hands, when):
        """A child who waits: the arms swing round, one heel comes up."""
        a = 2 * math.pi * u
        if when == "before":
            swing = np.sin(4 * a) * smooth(u, .46, .54) * (1 - smooth(u, .88, .97))
            p.Q["chest"] = p.q("chest") @ rz(7 * swing)
            for t, sd in SIDE.items():
                hands[t]["forward"] = hands[t]["forward"] + sd * 15 * np.sin(4 * a - .5) * smooth(u, .46, .54) * (1 - smooth(u, .88, .97))
                hands[t]["curl"] = hands[t]["curl"] + 10 * np.sin(3 * a + sd)

    def Hit(self):
        """Struck in the chest: thrown back in a tenth of a second, then a second to find the balance again."""
        src = self.lib.play("Hit_Chest", tempo=.45)
        lead, tail = 3, 14
        p = self.borrow(src, square=True, arms="chest", hands=None)
        self.over_feet(p, src, 1.0)
        F = lead + src.F + tail
        k = np.clip(np.arange(F) - lead, 0, src.F - 1)
        p2 = Pose(self.r, F)
        p2.Q, p2.root = {n: m[k] for n, m in p.Q.items()}, p.root[k].copy()
        t = np.arange(F)
        knock = np.where(t > lead, np.exp(-(t - lead) / 7.), smooth(t, 0, lead))
        for b, deg in (("chest", 2), ("neck", 7), ("head", 13)):
            p2.Q[b] = p2.q(b) @ rx(deg * knock * self.s["energy"] ** .5)
        p2.root += vec(0, .035 * self.r.size * knock, -.030 * self.r.size * np.where(t > lead, np.exp(-(t - lead - 3) ** 2 / 50.), smooth(t, 0, lead) * .8))
        self.join(p2, self.idle_start(1), np.maximum(1 - .80 * smooth(t, 0, lead + 1), smooth(t, lead + 6, F - 1)))
        self.settle(p2)
        return p2, {}

    # ---- sitting: the hips come to rest over the origin
    def sunk(self, p, t):
        """How far the hand of a seated pose reaches below the top of the legs under it, meters."""
        r, wide = self.r, .012 * self.r.size
        hand = np.where(r.weight(*[n for n in r.names if n.endswith(f"_{t}") and n.startswith(("hand", *DIGITS))]) > .7)[0]
        legs = np.where(r.weight("thigh_L", "thigh_R", "shin_L", "shin_R") > .5)[0]
        stand = b"".join(m.tobytes() for b in ("thigh", "shin", "foot") for k in "LR" for m in p.world(f"{b}_{k}")) + p.root.tobytes() + p.q("hips").tobytes()
        if self.lap_legs[0] != stand:                                         # the hands feel their way over legs that keep still
            self.lap_legs = stand, p.skin(legs)[0]
        h, g = p.skin(hand)[0], self.lap_legs[1]
        g = g[((g[:, :2] > h[:, :2].min(0) - wide) & (g[:, :2] < h[:, :2].max(0) + wide)).all(1)]
        g = g[np.argsort(g[:, 0])]
        lo, hi = np.searchsorted(g[:, 0], h[:, 0] - wide), np.searchsorted(g[:, 0], h[:, 0] + wide, side="right")
        n = hi - lo                                                           # for each point of the hand, the leg's points in a narrow strip under it
        i = np.repeat(np.arange(len(h)), n)
        j = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + np.repeat(lo, n)
        near = (h[i, 0] - g[j, 0]) ** 2 + (h[i, 1] - g[j, 1]) ** 2 < wide ** 2
        top = np.full(len(h), -9.0)
        np.maximum.at(top, i[near], g[j[near], 2])
        return float(np.percentile(top - h[:, 2], 99))

    def lap(self, p, part, lift=None):
        """Hands resting on the thighs of the pose as it stands; part 0 is at the hip, 1 at the knee. The right one lies a little further back, and no arm is stretched to get there."""
        r = self.r
        for t, sd in SIDE.items():
            hip, knee, sh = p.world(f"thigh_{t}")[1], p.world(f"shin_{t}")[1], p.world(f"upper_arm_{t}")[1]
            along = unit(knee - hip)
            up = unit(np.cross(np.cross(along, [0, 0, 1.]), along))
            hand = .08 * r.size
            want = np.broadcast_to(np.asarray(part, float).ravel() - (.09 if t == "R" else 0), (p.F,)).copy()
            for _ in range(12):
                thick = np.interp(want, np.linspace(0, 1, 11), r.thigh_front)[:, None]
                wrist = hip + along * r.L1 * want[:, None] + up * (np.minimum(thick, 1.6 * r.thigh_r) + .030 * r.size + (lift or {}).get(t, 0)) + vec(sd * .016 * r.size, 0, 0)
                far = np.linalg.norm(wrist - sh, axis=1) > .955 * r.arm       # an elbow bent by some 35 degrees
                if not far.any():
                    break
                want -= .05 * far
            p.reach(t, wrist, along + vec(-sd * (.12 if t == "L" else .26), 0, -.10 - .1 * hand), -up + vec(-sd * .1, 0, 0), vec(sd * .75, .65, -.35))
            self.rest_hand(p, t, -5) if self.whole_hand else p.curl(t, 13, self.s)

    def seated_pose(self):
        p, b = super().sit_down(np.array([0., .999, 1.]), False)
        q = Pose(self.r, 1)
        q.Q, q.root = {n: m[-1:] for n, m in p.Q.items()}, p.root[-1:]
        return q, b

    def sitting(self, name, back):
        c, s = self.c, self.s
        src = self.lib.play(name, tempo=(.84 if not back else .76) * c["pace"])
        p = self.borrow(src, arms="chest", straight=.8, square=False, chest=-1)
        end, b = self.seated_pose()
        mid = (src.P["thigh_l"] + src.P["thigh_r"]) / 2
        lo, hi = (0, -1) if not back else (-1, 0)
        w = (mid - mid[lo]) / np.where(np.abs(mid[hi] - mid[lo]) < .02, 1, mid[hi] - mid[lo])
        a = self.still.root[0]
        p.root = vec(0, a[1] + (b[1] - a[1]) * w[:, 1], a[2] + (b[2] - a[2]) * np.clip(w[:, 2], 0, 1.02))
        u = np.arange(p.F) / (p.F - 1)
        done = u if not back else 1 - u                                       # 0 standing, 1 seated
        q = p.copy()
        self.lap_hands(q)
        for t in "LR":
            p.mix(q, smooth(done, .42, .78), ARM(t, self.r.names))
        self.join(p, end, smooth(done, .74, 1))
        self.join(p, self.idle_start(1), 1 - smooth(done, 0, .30))
        self.settle(p)
        self.on_marker(p, b)
        return p, self.seat_note(b)

    def lap_hands(self, p):
        """Hands on the thighs of this very pose; legs must stand first."""
        self.settle(p)
        try:
            self.lap(p, .90, dict(L=.01, R=.01))
        except ValueError:
            pass

    def on_marker(self, p, b):
        if not self.fits_seat:                                                # short legs don't reach past a deep cushion from the backrest: sit further forward
            end, r = self.seated_pose()[0], self.r
            calf = np.where(np.maximum(r.weight("shin_L"), r.weight("shin_R")) > .6)[0][::3]
            v = end.skin(calf)[0] + vec(0, self.sit_back - b[1], 0)
            v = v[(v[:, 2] > .2) & (v[:, 2] < self.seat - .01)]
            if len(v):
                self.sit_back = max(self.sit_back - max(float(v[:, 1].max()) + SEAT_FRONT + .01, 0), -.12)
            self.fits_seat = True
        p.root = p.root + vec(0, self.sit_back - b[1], 0)
        self.seated_y = float(b[1] - self.sit_back)

    def seat_note(self, b):
        return dict(seat_height_m=round(self.seat, 3), hips_xyz_m=dict(x=0, y_blender=round(self.sit_back, 3), z_blender=round(float(b[2]), 3)), stand_in_front_m=round(float(b[1] - self.sit_back - self.still.root[0, 1]), 3),
                    place="put the person on the Seat_ marker: the origin is the middle of the seat while seated")

    def Sit(self):
        return self.sitting("Sitting_Enter", False)

    def Stand_Up(self):
        return self.sitting("Sitting_Exit", True)

    def Seated(self):
        """Sitting at ease: breath, a small shift of weight, a look to each side. Hands stay on the thighs."""
        r, s, c = self.r, self.s, self.c
        end, b = self.seated_pose()
        F, e = 181, s["energy"] * c["life"]
        u = np.arange(F) / (F - 1)
        a = 2 * math.pi * u
        breath = (1 - np.cos(a * 2)) / 2
        look = curve([(0, 0), (.08, 0), (.16, 12), (.34, 10), (.43, 0), (.58, -9), (.74, -8), (.84, 0)], u, True) * e
        p = Pose(r, F)
        p.Q, p.root = {n: np.repeat(m, F, 0) for n, m in end.Q.items()}, np.repeat(end.root, F, 0)
        grip = {t: p.world(f"hand_{t}") for t in "LR"}
        for n, deg in (("spine", -.7), ("chest", -.9), ("neck", .5), ("head", .6)):
            p.Q[n] = p.q(n) @ rx(deg * breath * e)
        p.Q["chest"] = p.q("chest") @ rz(.15 * look) @ ry(.6 * np.sin(a) * e)
        p.Q["neck"], p.Q["head"] = p.q("neck") @ rz(.35 * look), p.q("head") @ rz(.5 * look) @ rx(-1.5 * np.sin(a) ** 2 * e)
        for t, sd in SIDE.items():                                            # the chest moves, the hands don't
            p.turn(f"shoulder_{t}", ry(-sd * 1.4 * breath * e) @ end.q(f"shoulder_{t}"))
            D, at = grip[t]
            self.hold(p, t, at, D, vec(sd * .75, .65, -.35))
        self.settle(p)
        self.on_marker(p, b)
        return p, self.seat_note(b)

    # ---- at a table, a hand on something that lies there
    def at_table(self, p, listen=0.0):
        """Everybody's seat at a table: bent a little over it, the right hand flat on the thing before them, the left at rest beside it. listen: degrees the head turns an ear toward somebody."""
        r, s, c = self.r, self.s, self.c
        end, b = self.seated_pose()
        F, e = p.F, s["energy"] * c["life"]
        a = 2 * math.pi * np.arange(F) / max(F - 1, 1)
        breath = (1 - np.cos(a * 2)) / 2
        p.Q, p.root = {n: np.repeat(m, F, 0) for n, m in end.Q.items()}, np.repeat(end.root, F, 0)
        for n, deg in (("spine", 5 - .6 * breath * e), ("chest", 5 - .8 * breath * e), ("neck", 5 + .4 * breath * e), ("head", 9 + (.5 * breath - 1.2 * np.sin(a) ** 2) * e)):
            p.Q[n] = p.q(n) @ rx(np.broadcast_to(deg, (F,)))
        if np.any(listen):
            q = np.broadcast_to(listen, (F,))
            p.Q["neck"], p.Q["head"] = p.q("neck") @ rz(.40 * q), p.q("head") @ rz(.60 * q) @ rx(-7 * np.abs(q) / 50) @ ry(np.sign(q) * 8 * np.abs(q) / 50)
        self.on_marker(p, b)
        return b

    def rest_hands(self, p, lift=0.0):
        """Both hands on the table in every frame; lift: how far the right one is raised, in meters."""
        r, one = self.r, Pose(self.r, 1)
        one.Q, one.root = {n: m[:1].copy() for n, m in p.Q.items()}, p.root[:1].copy()
        skin = {t: np.where(r.weight(*[n for n in r.names if n.endswith("_" + t) and n.startswith(("hand", *DIGITS))]) > .8)[0][::2] for t in "LR"}
        long = (THING["at"][1] + .085 * r.size)
        place = dict(R=(THING["at"][0] - .012 * r.size, long, TABLE + THING["size"][2], 7), L=(.165 * r.size, -.41, TABLE, 12))
        for t, (x, y, top, bend) in place.items():
            sd, z = SIDE[t], top + .05 * r.size
            point, palm, elbow = vec(-sd * (.16 if t == "R" else .42), -1, -.05), vec(0, .02, -1), vec(sd * .75, .45, -.45)
            one.curl(t, bend, self.s), p.curl(t, bend, self.s)
            for _ in range(5):                                                # lower the hand until its lowest point lies on what is under it
                self.reach(one, t, vec(x, y, z), point, palm, elbow)
                z += top + .0015 - float(one.heights(skin[t]).min())
            up = np.broadcast_to(lift if t == "R" else 0.0, (p.F,))
            self.reach(p, t, vec(x, y + .3 * up, z + up), point, palm, elbow)
            if t == "R":
                wrist = np.array([x, y, z])
        return wrist

    def table_note(self, b):
        x, y = THING["at"]
        return dict(self.seat_note(b), table_top_m=TABLE, thing_xyz_m=[x, round(y, 3), TABLE], thing_size_m=dict(zip(("wide", "deep", "high"), THING["size"])))

    def Seated_Hand_Rest(self):
        """At a table, bent a little over it: the right hand lies flat on a small thing and stays there."""
        p = Pose(self.r, 181)
        b = self.at_table(p)
        self.rest_hands(p)
        self.settle(p)
        return p, self.table_note(b)

    def Seated_Listen(self):
        """The same, with an ear turned to whoever speaks, to the left of straight ahead."""
        p = Pose(self.r, 181)
        b = self.at_table(p, 46.0)
        self.rest_hands(p)
        self.settle(p)
        return p, self.table_note(b)

    def Seated_Press(self):
        """The hand on the thing rises, waits, and one finger presses its key down. Then it lies there again."""
        r, F, k = self.r, 97, 45
        t = np.arange(F)
        p = Pose(r, F)
        b = self.at_table(p)
        up = np.minimum(smooth(t, 2, 20), 1 - smooth(t, k + 16, F - 8))
        wrist = self.rest_hands(p, .030 * r.size * up)
        q = p.copy()
        q.curl("R", 46, self.s)
        for n in ("index_01_R", "index_02_R", "index_03_R"):
            q.turn(n, rot(cross(r.along["R"], r.palm["R"]), 10))
        pad = np.where(r.weight("index_03_R") > .9)[0] if "index_03_R" in r.at else r.tips["R"]
        down = smooth(t, k - 5, k) - smooth(t, k + 12, k + 18)
        want = np.array([THING["at"][0], THING["at"][1] + .012, TABLE + THING["size"][2] + THING["key"]])
        spot = wrist + [0, .02, .05]
        for _ in range(5):
            self.reach(q, "R", spot + vec(0, 0, .022 * r.size * (1 - down) - THING["key"] * .8 * down), vec(.10, -1, -.62), vec(.05, .6, -1), vec(-.75, .45, -.45))
            tip = q.skin(pad)[k + 4]
            low = tip[tip[:, 2].argmin()]
            spot = spot + want - [0, 0, THING["key"] * .8] - low
        p.mix(q, up, ARM("R", r.names))
        p.Q["head"] = p.q("head") @ rx(4 * up)
        self.settle(p)
        return p, dict(self.table_note(b), presses_at_s=round(k / FPS, 2), lets_go_at_s=round((k + 12) / FPS, 2), key_xyz_m=[round(float(v), 3) for v in want], key_travel_m=round(THING["key"] * .8, 4), hand="R", starts_and_ends="in the first pose of Seated_Hand_Rest")

    def hold(self, p, t, wrist, D, elbow):
        """An arm that keeps its hand where it is."""
        r = self.r
        self.reach(p, t, wrist, act(D, r.along[t]), act(D, r.palm[t]), elbow)

    def Seated_Knit(self):
        """Knitting without a look at it: the left hand holds the needle with the work, the right one goes round its tip, stitch after stitch, and after a row both turn it."""
        p, note = self.Seated()
        p, r, k = p.copy(), self.r, self.r.size
        u = np.arange(p.F) / (p.F - 1)
        a = 2 * math.pi * 14 * u
        rest = smooth(u, .46, .49) * (1 - smooth(u, .55, .58))                # the end of a row
        go = 1 - rest
        z = float(p.world("thigh_L")[1][0, 2]) + .165 * k
        y = soft(self.front(p, np.full(p.F, z)), 6, True) - .150 * k
        for t, sd in SIDE.items():
            big = (1.0 if t == "R" else .3) * go
            at = np.stack([sd * (.138 * k - .004 * np.cos(a) * big), y - .008 * np.sin(a) * big, z + .009 * np.cos(a) * big + .02 * rest], 1)
            self.reach(p, t, at, vec(-sd * .22, -.90, -.38), vec(-sd * .62, .22, -.75), vec(sd * .8, .5, -.6))
            p.curl(t, 52, self.s)
        return p, dict(note, place=note["place"] + "; the knitting hangs on Hand_L")

    def Seated_Floor(self, listen=0.0):
        """On the floor with the knees drawn up, the forearms on the knees. listen: how far the head leans over, to an ear at the wall on the left."""
        r, s, c = self.r, self.s, self.c
        end, b = self.seated_pose()
        F, e = 181, s["energy"] * c["life"]
        u = np.arange(F) / (F - 1)
        a = 2 * math.pi * u
        breath = (1 - np.cos(a * 2)) / 2
        look = curve([(0, 0), (.10, 0), (.20, 16), (.40, 14), (.50, 0), (.64, -12), (.82, -10), (.92, 0)], u, True) * e * (1 - listen)
        p = Pose(r, F)
        p.Q = {n: np.repeat(m, F, 0) for n, m in end.Q.items()}
        p.root = np.repeat(np.reshape(vec(0, 0, .13 * r.size), (1, 3)), F, 0)
        p.Q["hips"] = p.q("hips") @ rx(-10.0)
        for n, deg in (("spine", 9 - .6 * breath * e), ("chest", 9 - .9 * breath * e), ("neck", -2 + .4 * breath * e), ("head", 2 + .5 * breath * e - 4 * listen)):
            p.Q[n] = p.q(n) @ rx(np.broadcast_to(deg, (F,)))
        for n, lean, turn in (("spine", 3, 0), ("chest", 5, .15), ("neck", 7, .35), ("head", 9, .5)):
            p.Q[n] = p.q(n) @ ry(np.full(F, lean * listen)) @ rz(turn * look - 14 * listen * (n in ("neck", "head")))
        feet = {}
        for t, sd in SIDE.items():
            D, at = (m[0] for m in self.still.world(f"foot_{t}"))
            D = np.reshape(rz(-sd * 4.0) @ D, (1, 3, 3))
            feet[t] = dict(ankle=np.repeat(np.reshape(vec(sd * .105 * r.size, -.50 * r.leg, at[2]), (1, 3)), F, 0), D=np.repeat(D, F, 0), Dt=np.repeat(D, F, 0), on=np.ones(F, bool), hinge=act(D, np.array([1., 0, 0])))
        for _ in range(2):
            self.walk_on(p, feet, False)
            self.rest_on_floor(p, True)
        self.walk_on(p, feet, False)
        for t, sd in SIDE.items():
            knee = p.world(f"shin_{t}")[1]
            far = .0
            for _ in range(8):                                                # the sleeves lie on the trousers, not in them
                self.reach(p, t, knee + vec(-sd * .035, -.055, .075 + far) * r.size, vec(-sd * .30, -.62, -.72), vec(-sd * .10, .62, -.74), vec(sd * .9, .35, -.35))
                self.rest_hand(p, t, 4)
                if self.r.inside(p, self.r.armpart, 0.0).max() < .004:
                    break
                far += .010
        head = p.world("head")[1][0]
        return p, dict(hips_xyz_m=[round(float(v), 3) for v in p.root[0]], head_xyz_m=[round(float(v), 3) for v in head], place="the origin is the floor under the hips" + ("; the wall is on the left of the head" if listen else ""))

    def Seated_Floor_Listen(self):
        """On the floor with an ear at the wall on the left, quite still."""
        return self.Seated_Floor(1.0)

    # ---- falling, kneeling, crouching
    def rest_on_floor(self, p, loop=False, width=2, keep=None, floor=0.0):
        """Lifts the body wherever part of it would be under the floor."""
        r = self.r
        if keep is None:
            hem = r.hem()
            keep = np.where(~hem)[0][::7]
        under = np.maximum(floor - p.heights(keep).min(1), 0)
        ring = [np.r_[under[k:], np.repeat(under[-1], k)] for k in range(width + 1)] + [np.r_[np.repeat(under[0], k), under[:len(under) - k]] for k in range(1, width + 1)]
        up = np.maximum(soft(np.max(ring, 0), width, loop), under)
        p.root[:, 2] += up
        return up

    def Fall(self):
        """Staggers, sits down hard and rolls onto the back. The legs end loose, knees and feet fallen outward."""
        r, src = self.r, self.lib.play("Death01", tempo=1.0)
        hold = 8
        k = np.minimum(np.arange(src.F + hold), src.F - 1)
        for d in (src.D, src.P):
            for b in d:
                d[b] = d[b][k]
        src.ground, src.F = src.ground[k], len(k)
        src.ground = src.ground * 0
        F = src.F
        u = np.arange(F) / FPS
        p = self.borrow(src, arms="chest", straight=1)
        mid = (src.P["thigh_l"] + src.P["thigh_r"]) / 2
        p.root = (mid - self.lib.idle_hips * (1, 1, 0)) * self.k + act(p.Q["hips"], self.hip_off) + vec(0, self.still.root[0, 1] - self.hip_off[1], 0)
        down = smooth(u, 1.05, 1.5)
        feet = {}
        for t, sd in SIDE.items():
            f = feet[t] = self.steps(src, t, False, hug=.02)
            f["planted"] = clean(f["planted"] & (u < 1.0))
            f["ankle"] -= vec(*(self.lib.idle_hips * (1, 1, 0) * self.k)) - vec(0, self.still.root[0, 1] - self.hip_off[1], 0)
            self.from_home(t, f)
            self.plant(t, f, False, free=1.0)
            f["D"] = slerp(f["D"], src.D[f"foot_{t.lower()}"], smooth(u, .9, 1.15))
            f["Dt"] = slerp(f["Dt"], f["D"], smooth(u, .9, 1.15))
        self.join(p, self.idle_start(1), 1 - smooth(u, 0, .22))
        self.walk_on(p, feet, False)
        up = self.rest_on_floor(p)
        loose = smooth(u, 1.25, 2.0)
        for t, sd in SIDE.items():                                            # the legs give up last: they lie, and roll out
            deg = 24 if t == "L" else 32
            thigh, shin, foot = (p.world(f"{b}_{t}")[0] for b in ("thigh", "shin", "foot"))
            hip, knee, ank = (p.world(f"{b}_{t}")[1] for b in ("thigh", "shin", "foot"))
            at = ank.copy()
            lie = hip + vec(sd * (.05 if t == "L" else .11) * r.size, -r.leg * (.990 if t == "L" else .965), 0)
            lie[:, 2] = .085 * r.size
            at = at + (lie - at) * loose[:, None]
            D = slerp(foot, rz(sd * deg * .5) @ rx(-52) @ rz(sd * deg), loose)
            h = act(slerp(frame(unit(knee - hip), act(thigh, np.array([1., 0, 0]))), frame(unit(knee - hip), act(rot((0, 1, 0), sd * deg), np.array([1., 0, 0]))), loose), np.array([0, 1., 0]))
            self.knees(p, t, at, D, D, h)
        q = p.copy()
        for t, sd in SIDE.items():                                            # and the arms lie down flat
            sh, wr = p.world(f"upper_arm_{t}")[1], p.world(f"hand_{t}")[1]
            way = unit((wr - sh) * (1, 1, 0) + vec(0, 0, 0))
            arm = np.where(r.weight(*[n for n in r.names if n.endswith(f"_{t}") and n.startswith(("forearm", "hand", *DIGITS))]) > .8)[0][::4]
            z = .07 * r.size
            for _ in range(4):
                far = np.sqrt(np.maximum((.965 * r.arm) ** 2 - (sh[:, 2] - z) ** 2, .01))
                wrist = np.c_[(sh + way * far[:, None])[:, :2], np.full(F, z)]
                self.reach(q, t, wrist, way, vec(0, 0, -1) if t == "L" else vec(.25 * sd, 0, 1), cross(way, [0, 0, sd]) * 1.0 + vec(0, 0, .15))
                q.curl(t, 24, self.s)
                z -= q.heights(arm)[-1].min() - .002
            p.mix(q, smooth(u, 1.25, 1.75), ARM(t, r.names))
        self.rest_on_floor(p)
        return p, dict(lands_at_s=round(float(u[np.argmax(mid[:, 2] < .25)]), 2), ends="lying on the back, head toward +Y in Blender (-Z in glTF), legs loose")

    def low(self, src, loop, square=False, arms="world", width=.9, chest=0.0, head=0.0, straight=.5, hands=None, home=False):
        """A clip close to the ground, with the library's own footing."""
        p = self.borrow(src, arms=arms, straight=straight, square=square, chest=chest, head=head, hands=hands)
        origin = (src.P["thigh_l"] + src.P["thigh_r"])[:1] / 2 * (1, 1, 0) * self.k
        mid = (src.P["thigh_l"] + src.P["thigh_r"]) / 2 * self.k
        p.root = mid - origin + act(p.Q["hips"], self.hip_off)
        feet = {}
        for t in "LR":
            f = feet[t] = self.steps(src, t, loop, hug=.03)
            f["ankle"] = f["ankle"] - origin
            if home:
                self.from_home(t, f, True, True)
            self.plant(t, f, loop, free=1.0, flat=4)
        return p, feet

    def Crouch(self):
        """Down on the balls of the feet, one knee low, watching. The feet hold still."""
        c, s = self.c, self.s
        src = self.lib.play("Crouch_Idle_Loop", tempo=.75)
        p, feet = self.low(src, True, chest=-12, head=-16, straight=.9, hands=26)
        for t in "LR":                                                        # nothing may creep while crouching
            f = feet[t]
            f["ankle"], f["D"], f["Dt"] = (np.repeat(f[k][:1], p.F, 0) for k in ("ankle", "D", "Dt"))
            f["on"][:] = True
        self.walk_on(p, feet, True)
        self.rest_on_floor(p, True)
        q = p.copy()                                                          # one forearm rests on the raised knee
        self.more = max(self.more, 4)
        loopy(p)
        return p, dict(eye_height_m=round(float(p.world("head")[1][0, 2] + self.r.eye - self.r.p("head")[2]), 3))

    def Pick_Up(self):
        """Down on one knee, the right hand to the floor beside the front foot, and up again."""
        lib, r = self.lib, self.r
        down, up = lib.play("Fixing_Kneeling", 0, 1.10, tempo=1.0), lib.play("Fixing_Kneeling", 3.95, 5.2, tempo=.95)
        hold, over = 16, 8
        F = down.F + hold + up.F
        src = Clip()
        src.F, src.seconds = F, (F - 1) / FPS
        i, j = np.minimum(np.arange(F), down.F - 1), np.clip(np.arange(F) - down.F - hold, 0, up.F - 1)
        w = smooth(np.arange(F), down.F - over, down.F + hold + over)
        for b in lib.R:
            src.D[b] = slerp(down.D[b][i], up.D[b][j], w)
            src.P[b] = down.P[b][i] * (1 - w[:, None]) + up.P[b][j] * w[:, None]
        src.ground = np.zeros((F, 3))
        p, feet = self.low(src, False, straight=.8, home=True)
        t_ = np.arange(F)
        for f in feet.values():                                               # a foot on its way clears the floor at once
            for i, j in runs(~f["on"]):
                f["ankle"][i:j, 2] += .022 * r.size * np.sin(math.pi * (np.arange(j - i) + .5) / (j - i)) ** .5
                if i:                                                         # and eases off it, or its toe dips between two frames
                    f["ankle"][i - 1, 2] += .002 * r.size
        a, b = self.still, down.F + hold / 2
        self.join(p, a, np.maximum(1 - smooth(t_, 0, 14), smooth(t_, F - 16, F - 1)))
        self.walk_on(p, feet, False)
        self.rest_on_floor(p)
        self.walk_on(p, feet, False)
        w = smooth(t_, down.F - 16, down.F + 2) * (1 - smooth(t_, down.F + hold - 2, down.F + hold + 16))
        q = p.copy()
        front = feet["L"]["ankle"][int(b)]
        spot = np.array([front[0] - .20 * r.size, front[1] - .10 * r.size, .012])
        tips = np.where(r.weight("middle_03_R", "index_03_R", "ring_03_R") > .6)[0]
        grip = curve([(0, 20), (down.F - 12, 12), (down.F + 1, 16), (down.F + 8, 48), (F - 20, 46), (F - 1, 20)], t_)
        wrist = spot + np.array([-.02, .06, .17]) * r.size
        for _ in range(4):
            self.reach(q, "R", np.repeat(wrist[None], F, 0), vec(.10, -.42, -1), vec(.75, .25, -.25), vec(-.8, .5, .3))
            q.curl("R", grip, self.s)
            wrist[2] += spot[2] - q.heights(tips)[int(b)].min()
        p.mix(q, w, ARM("R", r.names))
        for _ in range(3):                                                    # no finger goes through the floor on the way
            under = np.maximum(.002 - p.heights(tips).min(1), 0)
            if under.max() < .001:
                break
            under = np.maximum(soft(under, 3, False) * 1.3, under)
            D, at = p.world("hand_R")
            self.hold(p, "R", at + vec(0, 0, 1) * under[:, None], D, vec(-.8, .5, .3))
        D = p.world("head")[0]
        gaze = smooth(t_, 6, down.F - 10) * (1 - smooth(t_, down.F + hold + 2, F - 14))
        p.aim("head", D @ rx(10 * gaze) @ ry(-4 * gaze))
        return p, dict(takes_hold_at_s=round((down.F + 6) / FPS, 2), item_xyz_m=[round(float(x), 3) for x in spot], hand="R")

    # ---- lying on a bed
    def Lying(self):
        """Asleep or cared for, on the back: one hand on the belly, feet fallen open, a slow breath."""
        r, s, c = self.r, self.s, self.c
        F, e = 151, c["life"] ** .5
        a = 2 * math.pi * np.arange(F) / (F - 1)
        breath = (1 - np.cos(a)) / 2
        p = Pose(r, F)
        back = 90
        p.spine((0, -back, 0), (0, -back + 2 - 1.2 * breath * e, 0), (0, 0, 0))
        p.aim("neck", euler(0, -back + 9, 0))
        p.aim("head", rx(-back + 13) @ rz(7 + 1.0 * np.sin(a) * e))
        tall = r.height * .5
        p.root = np.tile([0, -tall + r.p("hips")[2] + .02 * r.size, 0], (F, 1))
        body = np.where((r.weight("hips", "spine", "chest", "upper_arm_L", "upper_arm_R") > .9) & ~r.hem())[0][::3]

        def legs():
            for t, sd in SIDE.items():
                hip = p.world(f"thigh_{t}")[1]
                at = hip + vec(sd * (.045 if t == "L" else .065) * r.size, -r.leg * (.995 if t == "L" else .985), 0)
                at[:, 2] = heel[t]
                out = 20 if t == "L" else 27
                D = np.repeat(rot((0, 1, 0), sd * out) @ rx(-62), F, 0)
                self.knees(p, t, at, D, D, act(rot((0, 1, 0), sd * out * .7), np.array([1., 0, 0])))

        heel = dict(L=.08 * r.size, R=.08 * r.size)
        under = np.where((r.weight("hips", "spine", "chest", "thigh_L", "thigh_R") > .5) & ~r.hem())[0]
        for _ in range(4):
            legs()
            p.root[:, 2] -= min(np.percentile(p.heights(body)[0], .5), p.heights(under)[0].min() + .004 * r.size) + .010 * r.size           # the mattress gives a little
            for t in "LR":
                shoe = np.where(r.weight(f"foot_{t}", f"toes_{t}", f"shin_{t}") > .9)[0][::3]
                heel[t] -= p.heights(shoe)[0].min() + .004 * r.size
        legs()
        firm = np.where((r.weight("head", "neck", *[n for n in r.names if n.startswith(("forearm", "hand", *DIGITS))]) < .1) & ~r.hem())[0][::3]
        low = max(-.007 * r.size - p.heights(firm)[0].min(), 0)               # a broad back sinks in no deeper than a narrow one
        p.root[:, 2] += low
        legs()
        skull = np.where(r.weight("head") > .6)[0][::5]
        for _ in range(40):                                                   # the head comes to rest in the pillow, whatever hangs from it
            deep = np.percentile(p.heights(skull)[0], 2) - .075
            if abs(deep) < .003:
                break
            turn = float(np.clip(deep * 120, -2, 2))
            p.Q["neck"] = p.q("neck") @ rx(-turn)
            p.Q["head"] = p.q("head") @ rx(.5 * turn)
        sh = {t: p.world(f"upper_arm_{t}")[1] for t in "LR"}
        rise = .010 * r.size * breath * e
        belly = np.where((r.weight("spine", "hips", "chest") > .9) & (np.abs(r.V[:, 2] - r.p("spine")[2] - .03 * r.size) < .05 * r.size) & (r.V[:, 1] < r.p("spine")[1]))[0]
        top = p.heights(belly).max(1)
        y = p.world("spine")[1][:, 1]
        palm = np.where(r.weight("hand_R", "middle_01_R", "middle_02_R") > .7)[0][::3]
        mine = np.array([i for i in r.armpart if r.names[r.J[i, r.W[i].argmax()]].endswith("_R")])

        def rest(q, high, slope, bend):                                       # the hand over the belly, its fingers rising by `slope`
            self.reach(q, "R", vec(-.125 * r.size, y[:q.F] + .01 * r.size, top[:q.F] + high), vec(1, -.25, slope), vec(.1, 0, -1), vec(-1, -.15, -.25))
            q.curl("R", bend, s)

        one, best = Pose(r, 1), None                                          # the way in which it lies closest, on one frame
        one.Q, one.root = {k: v[:1].copy() for k, v in p.Q.items()}, p.root[:1].copy()
        for slope in (-.12, 0, .12, .24, .36):
            for bend in (4, 12):
                lift = .05 * r.size
                for _ in range(7):
                    rest(one, lift, slope, bend)
                    deep = float(r.inside(one, mine).max()) - .004
                    lift += float(np.clip(deep, -.03, .03))
                gap = float(-r.inside(one, palm).mean()) + 3 * max(0, abs(deep) - .002)
                if best is None or gap < best[0]:
                    best = gap, lift, slope, bend
        rest(p, *best[1:])
        flat = np.where(r.weight(*[n for n in r.names if n.endswith("_L") and n.startswith(("forearm", "hand", *DIGITS))]) > .8)[0][::3]
        z = .05 * r.size
        for _ in range(4):
            self.reach(p, "L", vec(sh["L"][:, 0] + .17 * r.size, sh["L"][:, 1] - .90 * r.arm, z), vec(.10, -1, -.06), vec(-.20, 0, -1), vec(1, .1, .05))
            p.curl("L", 9, s)
            z = z - p.heights(flat).min() + .006
        return p, dict(place="put the person on the Bed_ marker: the origin is on the mattress, the head toward +Y in Blender (-Z in glTF)", length_m=round(float(r.height), 2))

    # ---- without weight
    def adrift(self, F, a=None, hold=1.0):
        """The pose a body takes when nothing pulls: knees and elbows half bent, arms risen in front, back a little round. a: phase of a slow drift."""
        r, s, c = self.r, self.s, self.c
        a = np.zeros(F) if a is None else a
        e = s["energy"] ** .5 * c["life"] ** .5 * hold
        breath = (1 - np.cos(2 * a)) / 2
        p = Pose(r, F)
        hips = (1.5 * np.sin(a), 10 + 2.0 * np.sin(a + .6) * e, 2.0 * np.sin(a) * e)
        p.spine(hips, (-2.5 * np.sin(a - .5) * e, 15 - 1.2 * breath + 2.5 * np.sin(a + .2) * e, 2.5 * np.sin(a - .7) * e), (4.0 * np.sin(a - .9) * e, 3 + 2 * np.sin(a) * e, 0))
        p.root = np.tile(self.still.root, (F, 1)) + vec(0, 0, .012 * r.size * np.sin(a) * e)
        for t, sd in SIDE.items():
            ph = a + (0 if t == "L" else 1.9)
            p.turn(f"shoulder_{t}", ry(-sd * (5 + 1.5 * np.sin(ph) * e)) @ rz(-sd * 4))
            p.hang(t, 27 + (5 if t == "L" else 0) + 7 * np.sin(ph) * e, max(self.arm_out, 14) + 16 + self.more + 4 * np.sin(ph + .8) * e, 54 + (0 if t == "L" else 9) + 9 * np.sin(ph - .6) * e, 2, 6 + 5 * np.sin(ph - 1.1) * e)
            p.curl(t, 30 + 6 * np.sin(ph - 1.4) * e, s)
            self.free_leg(p, t, 24 + (7 if t == "L" else 0) + 5 * np.sin(ph + 1) * e, 46 + (12 if t == "L" else 0) + 7 * np.sin(ph + .3) * e, 4 + 2 * np.sin(ph) * e, 24 + 4 * np.sin(ph) * e)
        return p

    def free_leg(self, p, t, hip, knee, out, point):
        """A leg by its joints: degrees the thigh swings forward and out, the knee bends, the toes point."""
        sd = SIDE[t]
        p.turn(f"thigh_{t}", ry(-sd * np.asarray(out, float)) @ rx(-np.asarray(hip, float)) @ rz(sd * 6))
        p.turn(f"shin_{t}", rx(knee))
        p.turn(f"foot_{t}", rx(point))
        p.turn(f"toes_{t}", rx(.25 * np.asarray(point, float)))

    def Float(self):
        F = 241
        p = self.adrift(F, 2 * math.pi * np.arange(F) / (F - 1))
        return p, dict(place="hips at standing height over the origin; the game moves and turns the person")

    def whole(self, p, q, w):
        """Blends every joint, legs too, from p to q."""
        p.mix(q, w, self.r.names)
        p.root = p.root + (q.root - p.root) * np.reshape(w, (-1, 1))

    def leap(self, src, straight=.7):
        p = self.borrow(src, arms="chest", straight=straight, chest=-3, head=-4)
        self.over_feet(p, src)
        return p

    def Push_Off(self):
        """From standing: knees bend, both feet push, and the body leaves the floor stretched out, then settles into Float."""
        r, F = self.r, 61
        t = np.arange(F) / FPS
        leave = .60
        p = self.stand(F)
        bend = curve([(0, 0), (.34, 1), (.40, 1), (leave, .10), (2, 0)], t)
        ahead = curve([(0, 0), (.36, 20), (leave, 9), (1.1, 4), (2, 10)], t)
        self.trunk(p, (0, .8 * ahead, 0), (0, ahead, 0), (0, curve([(0, 0), (.3, 4), (.55, -16), (1.0, -12), (2, 3)], t), 0))
        p.root = self.still.root + vec(0, .05 * r.size * np.maximum(bend, 0), -.16 * r.leg * bend)
        self.arms_down(p)
        arms = curve([(0, 2), (.34, -26), (.62, 64), (.95, 74), (2, 40)], t)
        for s_, sd in SIDE.items():
            p.hang(s_, arms, self.arm_out + curve([(0, 0), (.34, 6), (.62, 8), (2, 16)], t) + self.more, curve([(0, self.s["elbow"]), (.34, 30), (.62, 22), (1, 34), (2, 62)], t), 14)
            p.curl(s_, 20, self.s)
        self.settle(p)
        tip = curve([(0, 0), (.42, 0), (leave, 44), (2, 44)], t)               # the heels rise and carry the hips up; the toes push last
        feet = {}
        for s_ in "LR":
            D0, at = self.still.world(f"foot_{s_}")
            D, Dt = D0 @ rx(tip), np.repeat(D0, F, 0)
            O, O0 = self.offsets(s_, D, Dt), self.offsets(s_, D0, D0)
            _, w, _ = self.under_shoe[s_]
            v = int(np.argmin(O0[0, :, 2] + (w < .9)))
            feet[s_] = dict(ankle=at + O0[0, v] - O[:, v], D=D, Dt=Dt, on=t <= leave, hinge=act(D0, np.array([1., 0, 0])))
        p.root[:, 2] += feet["L"]["ankle"][:, 2] - feet["L"]["ankle"][0, 2]
        self.walk_on(p, feet, False)
        free = p.copy()
        for s_ in "LR":
            self.free_leg(free, s_, curve([(0, 0), (leave, 2), (.9, 2 if s_ == "L" else 8), (2, 31 if s_ == "L" else 24)], t), curve([(0, 0), (leave, 6), (.9, 10 if s_ == "L" else 20), (2, 58 if s_ == "L" else 46)], t),
                          curve([(0, 3), (2, 9)], t), curve([(0, 20), (leave, 44), (.9, 46), (2, 24)], t))
        w = smooth(t, leave, leave + .22)
        p.mix(free, w, [n for n in self.r.names if n.startswith(("thigh", "shin", "foot", "toes"))])
        self.whole(p, self.adrift(1), smooth(t, .95, 2.0))
        shoes = np.concatenate([self.under_shoe[x][2] for x in "LR"])
        p.root[:, 2] += -p.root[:, 2] * 0 + np.where(t > leave, np.maximum(.004 - p.heights(shoes).min(1), 0), 0)
        return p, dict(leaves_floor_at_s=leave, direction="straight up; turn the person to push off along another way")

    def Catch_Grip(self):
        """Arriving: the right hand reaches out, closes on a grip, the arm gives, and the legs swing past and settle. Ends holding on."""
        r, F = self.r, 76
        t = np.arange(F) / FPS
        p = self.adrift(F, .7 * 2 * math.pi * t / 8)
        self.whole(p, self.adrift(1), 1 - smooth(t, 0, .4))
        grab = .70
        over = np.where(t > grab, np.sin((t - grab) * 4.2) * np.exp(-(t - grab) * 1.5), 0)
        chest = p.world("chest")[0]
        keep = {b: p.world(b)[0] for b in BACK}
        turn_ = 14 * smooth(t, .1, grab) - 8 * smooth(t, grab, 1.4)
        p.Q["hips"] = rz(.4 * turn_ + 10 * over) @ rx(-16 * over) @ keep["hips"]
        for b, k in (("spine", .6), ("chest", 1), ("neck", .7), ("head", .25)):
            p.aim(b, rz(k * turn_ + 5 * over) @ rx(-(9 if b != "head" else 3) * over) @ keep[b])
        for s_, d in (("L", 0), ("R", .12)):
            o = np.where(t > grab + d, np.sin((t - grab - d) * 3.9) * np.exp(-(t - grab - d) * 1.4), 0)
            p.Q[f"thigh_{s_}"] = p.q(f"thigh_{s_}") @ rx(-30 * o)
            p.Q[f"shin_{s_}"] = p.q(f"shin_{s_}") @ rx(14 * np.maximum(o, -.6))
        size = r.size
        grip = np.array([-.18 * size, self.still.root[0, 1] - .96 * r.arm, r.p("upper_arm_R")[2] - .02 * size])
        palm = .088 * np.linalg.norm(r.p("middle_01_R") - r.p("hand_R")) / .125
        q = p.copy()
        wrist = grip + np.array([-.01, palm, .022 * size])
        sh = p.world("upper_arm_R")[1]
        give = .05 * size * (smooth(t, grab, grab + .25) - .6 * smooth(t, grab + .5, 1.8))
        need = np.linalg.norm(wrist - sh, axis=1)
        p.root[:, 1] += -np.maximum(need - .93 * r.arm, 0) * smooth(t, .2, grab) - give
        q.root = p.root.copy()
        self.reach(q, "R", np.repeat(wrist[None], F, 0), vec(.05, -1, .10), vec(.15, -.12, -1), vec(-.7, .2, -.8))
        q.curl("R", curve([(0, 30), (.35, 4), (grab - .06, 6), (grab + .08, 74), (3, 74)], t), self.s)
        q.more = 0
        p.mix(q, smooth(t, .05, grab - .04), ARM("R", r.names))
        gaze = smooth(t, 0, .3) * (1 - smooth(t, 1.5, 2.4))
        p.aim("head", p.world("head")[0] @ rx(-4 * gaze) @ rz(-10 * gaze))
        return p, dict(grips_at_s=grab, grip_xyz_m=[round(float(v), 3) for v in grip], grip="a horizontal bar, 3 to 4 cm thick, in the right hand", ends="holding on: keep the last pose, or go back to Float")

    def Land(self):
        """Coming back to a floor: legs stretch toward it, the feet touch, knees and back take the weight, and the person stands."""
        r, src = self.r, self.lib.play("Jump_Land", .10, 1.2667, tempo=.95)
        p = self.borrow(src, square=False, straight=.9, arms="chest", chest=-4, head=-8, swing=.75)
        lead = 20
        F = lead + src.F
        k = np.clip(np.arange(F) - lead, 0, src.F - 1)
        mid = (src.P["thigh_l"] + src.P["thigh_r"]) / 2
        q = Pose(r, F)
        q.Q = {n: m[k] for n, m in p.Q.items()}
        low = (self.lib.idle_hips[2] - mid[k, 2]) * self.k
        low = np.maximum(low, 0) * .62
        t = np.arange(F)
        q.root = self.still.root + vec(0, .25 * low, -low)
        q.root[:, 2] += 0
        self.join(q, self.idle_start(1), smooth(t, F - 20, F - 1))
        self.settle(q)
        air, touch = self.adrift(F), Pose(r, F)                               # the legs reach for the floor
        touch.Q, touch.root = {n: np.repeat(m[lead:lead + 1], F, 0) for n, m in q.Q.items()}, np.repeat(q.root[lead:lead + 1], F, 0)
        legs_ = {t_: air.world(f"foot_{t_}")[1].copy() for t_ in "LR"}
        self.whole(air, touch, smooth(t, 0, lead + 2))
        feet = {}
        for t_ in "LR":
            D0, at = self.still.world(f"foot_{t_}")
            w = smooth(t, 0, lead - 5)
            high = .05 * r.size * (1 - smooth(t, lead - 9, lead + 1))
            D = slerp(air.world(f"foot_{t_}")[0], D0 @ rx(18 * (1 - smooth(t, lead - 7, lead))), w)
            h = -self.offsets(t_, D, D)[..., 2].min(1)
            goal = at * (1, 1, 0) + vec(0, 0, h + high)
            ankle = legs_[t_] + (goal - legs_[t_]) * w[:, None]
            ankle[:, 2] = np.maximum(ankle[:, 2], h + high * (t < lead))
            feet[t_] = dict(ankle=ankle, D=D, Dt=D, on=t >= lead - 3, hinge=act(air.world(f"thigh_{t_}")[0], np.array([1., 0, 0])))
        self.walk_on(air, feet, False)
        for n in r.names:
            m = q.q(n).copy()
            m[:lead] = air.q(n)[:lead]
            q.Q[n] = m
        q.root[:lead] = air.root[:lead]
        return q, dict(touches_floor_at_s=round(lead / FPS, 2))

    # ---- a formal greeting, fighting, working
    def on_chest(self, p, t, wrist, point, palm, elbow, w, curl=14):
        """Brings a hand to lie on the front of the coat, weight w, just touching it."""
        r, q = self.r, p.copy()
        pad = np.where(r.weight(*[n for n in r.names if n.endswith(f"_{t}") and n.startswith(("hand", *DIGITS))]) > .7)[0][::3]
        full = int(np.argmax(w))
        for _ in range(6):
            self.reach(q, t, wrist, point, palm, elbow)
            q.curl(t, curl, self.s)
            wrist = wrist + act(p.world("chest")[0], np.array([0, -1., 0])) * (float(r.inside(q, pad)[full].max()) + .004)
        p.mix(q, w, ARM(t, r.names))

    def Greeting(self):
        """Formal and measured: the person straightens, lays the right hand flat on the chest, bows the head and holds it a moment."""
        r, F = self.r, 91
        t = np.arange(F) / FPS
        up, bow = smooth(t, .05, .85) * (1 - smooth(t, 1.95, 2.85)), smooth(t, .65, 1.25) * (1 - smooth(t, 1.70, 2.40))
        p = self.idle_start(F)
        for b, deg in (("hips", 1.5 * bow), ("spine", 2.5 * bow - .5 * up), ("chest", 3 * bow - .7 * up), ("neck", 3.5 * bow), ("head", 4.5 * bow + .2 * up)):
            p.Q[b] = p.q(b) @ rx(deg)
        p.root = p.root + vec(0, .010 * r.size * bow, 0)
        D, o = p.world("chest")
        at = o + act(D, np.array([-.085 * r.size, -.20 * r.size, .115 * r.size]))
        self.on_chest(p, "R", at, act(D, unit(np.array([1., -.12, .42]))), act(D, np.array([0, 1., .05])), act(D, np.array([-1., .25, -.9])), up, 8)
        self.settle(p)
        return p, {}

    def Guard(self):
        """Ready to fight: fists up, elbows in, the weight between both feet."""
        src = self.lib.play("Punch_Jab", 0, .02)
        F, a = 91, 2 * math.pi * np.arange(91) / 90
        for d in (src.D, src.P):
            for b in d:
                d[b] = np.repeat(d[b][:1], F, 0)
        src.ground, src.F = np.zeros((F, 3)), F
        p, feet = self.fight(src, True)
        e = self.c["life"] ** .5
        for b, k in (("spine", .6), ("chest", 1.0), ("head", -1.2)):
            p.Q[b] = p.q(b) @ rx(k * np.sin(a) * e)
        p.root += vec(.006 * np.sin(a), .004 * np.sin(a + 1), -.006 * (1 - np.cos(a)) / 2) * self.r.size * e
        self.walk_on(p, feet, True)
        return p, {}

    def fight(self, src, loop=False):
        p, feet = self.low(src, loop, arms="chest", straight=.75, chest=2, head=-4)
        return p, feet

    def strike(self, name, tempo, hand):
        src = self.lib.play(name, tempo=tempo)
        p, feet = self.fight(src)
        self.walk_on(p, feet, False)
        out = -(p.world(f"hand_{hand}")[1] - p.root)[:, 1]
        k = int(np.argmax(out))
        return p, dict(strikes_at_s=round(k / FPS, 2), fist_xyz_m=[round(float(v), 3) for v in p.world(f"middle_01_{hand}")[1][k]], hand=hand)

    def Strike_Light(self):
        return self.strike("Punch_Jab", 1.15, "L")

    def Strike_Heavy(self):
        return self.strike("Punch_Cross", 1.0, "R")

    def from_guard(self, F):
        g, _ = self.Guard()
        p = Pose(self.r, F)
        p.Q, p.root = {n: np.repeat(m[:1], F, 0) for n, m in g.Q.items()}, np.repeat(g.root[:1], F, 0)
        feet = {}
        for t in "LR":
            (D, at), (Dt, _) = g.world(f"foot_{t}"), toes_of(g, t)
            feet[t] = dict(ankle=np.repeat(at[:1], F, 0), D=np.repeat(D[:1], F, 0), Dt=np.repeat(Dt[:1], F, 0), on=np.ones(F, bool), hinge=np.repeat(act(g.world(f"thigh_{t}")[0], np.array([1., 0, 0]))[:1], F, 0))
        return p, feet

    def Block(self):
        """Both forearms come up before the face, the body sinks behind them and takes the blow."""
        r, F = self.r, 34
        t = np.arange(F) / FPS
        p, feet = self.from_guard(F)
        w, blow = smooth(t, 0, .17) * (1 - smooth(t, .62, 1.1)), np.where(t > .27, np.exp(-(t - .27) * 7) * np.minimum((t - .27) * 20, 1), 0)
        p.root += vec(0, (.035 * w + .05 * blow) * r.size, (-.045 * w - .02 * blow) * r.size)
        p.Q["spine"], p.Q["chest"] = p.q("spine") @ rx(5 * w - 4 * blow), p.q("chest") @ rx(7 * w - 6 * blow)
        p.Q["head"] = p.q("head") @ rx(4 * w)
        q = p.copy()
        D, head = p.world("chest")[0], p.world("head")[1]
        mid = head * (1, 0, 1) + (p.world("upper_arm_L")[1] + p.world("upper_arm_R")[1]) * (0, .5, 0)
        for s_, sd in SIDE.items():
            wrist = mid + vec(sd * .055 * r.size, (-.27 - (.03 if s_ == "L" else 0) + .05 * blow) * r.size, (.10 if s_ == "L" else .07) * r.size)
            self.reach(q, s_, wrist, vec(-sd * .25, -.05, 1), vec(-sd * .55, .85, 0), vec(sd * .28, -.25, -1))
            q.curl(s_, 72, self.s)
        for s_ in "LR":
            p.mix(q, w, ARM(s_, r.names))
        self.walk_on(p, feet, False)
        return p, dict(covers_from_s=.17, covers_to_s=.65)

    def Dodge(self):
        """Ducks away to the right under a blow, both feet planted, eyes on the opponent."""
        r, F = self.r, 30
        t = np.arange(F) / FPS
        p, feet = self.from_guard(F)
        w, side = smooth(t, 0, .24) * (1 - smooth(t, .44, .95)), smooth(t, .02, .28) * (1 - smooth(t, .46, .97))
        p.root += vec(-.13 * side, .03 * w, -.17 * w) * r.size
        p.Q["hips"] = ry(-4 * side) @ p.q("hips") @ rx(8 * w)
        for b, lean_, bend in (("spine", -6, 7), ("chest", -9, 8)):
            p.Q[b] = ry(lean_ * side) @ p.q(b) @ rx(bend * w)
        p.Q["neck"] = ry(5 * side) @ p.q("neck") @ rx(-7 * w)
        p.Q["head"] = ry(9 * side) @ p.q("head") @ rx(-9 * w)
        self.walk_on(p, feet, False)
        return p, dict(clear_from_s=.20, clear_to_s=.50, side="the person's right")

    def Stagger(self):
        """Hit hard: reels, catches the weight on a step back, and comes back to standing. The feet end where they began."""
        r, src, F = self.r, self.lib.play("Hit_Head", tempo=1), 55
        t = np.arange(F) / FPS
        k = np.clip(np.round((t - .07) / .9 * (src.F - 1)).astype(int), 0, src.F - 1)
        h = self.borrow(src, square=True, arms="chest")
        p = Pose(r, F)
        p.Q, p.root = {n: m[k] for n, m in h.Q.items()}, np.repeat(self.still.root, F, 0)
        reel = curve([(0, 0), (.10, 1), (.26, .9), (.50, .15), (.72, -.25), (1.1, 0), (2, 0)], t)
        fold = curve([(0, 0), (.14, 0), (.55, 1), (.85, .9), (1.45, 0), (2, 0)], t)
        for b, a_, c_, y_ in (("hips", -4, 8, 10), ("spine", -5, 9, 8), ("chest", -8, 10, 10), ("neck", -5, -4, -8), ("head", -10, -9, -14)):
            p.Q[b] = p.q(b) @ rx(a_ * reel + c_ * fold) @ rz(y_ * (.6 * np.maximum(reel, 0) + .5 * fold))
        back = curve([(0, 0), (.12, .05), (.45, .17), (.85, .15), (1.5, 0), (2, 0)], t) * r.size
        p.root += vec(-.02 * r.size * fold, back, -.085 * r.size * fold - .02 * r.size * np.maximum(reel, 0))
        for s_, sd in SIDE.items():                                           # the arms fly out to find the balance
            o = curve([(0, 0), (.16, .7), (.42, 1), (.85, .45), (1.4, 0), (2, 0)], t)
            q = p.copy()
            q.pitch = np.zeros(F)
            q.hang(s_, (34 if s_ == "L" else 12) * o, self.arm_out + 24 * o + self.more, self.s["elbow"] + 42 * o, 14)
            q.curl(s_, 24, self.s)
            p.mix(q, smooth(t, .02, .2), ARM(s_, r.names))
        self.join(p, self.idle_start(1), np.maximum(1 - smooth(t, 0, .12), smooth(t, 1.1, F / FPS - 1 / FPS)))
        feet = {}
        for s_ in "LR":
            D0, at = self.still.world(f"foot_{s_}")
            go = np.zeros(F) if s_ == "L" else smooth(t, .14, .40) - smooth(t, 1.0, 1.36)
            air = np.zeros(F) if s_ == "L" else ((t > .14) & (t < .40)) * np.sin(math.pi * np.clip((t - .14) / .26, 0, 1)) + ((t > 1.0) & (t < 1.36)) * np.sin(math.pi * np.clip((t - 1.0) / .36, 0, 1))
            D = rz(-16 * go) @ np.repeat(D0, F, 0) @ rx(14 * air)
            O = self.offsets(s_, D, D)
            ankle = at + vec(-.03 * go, .36 * go, 0) * r.size
            ankle[:, 2] = -O[..., 2].min(1) + .035 * r.size * air
            feet[s_] = dict(ankle=ankle, D=D, Dt=D, on=air == 0, hinge=act(D, np.array([1., 0, 0])))
        self.walk_on(p, feet, False)
        return p, {}

    def one_shot(self, loop):
        p, note = getattr(self, loop)()
        q, F = Pose(self.r, 19), 19
        q.Q, q.root = {n: np.repeat(m[:1], F, 0) for n, m in p.Q.items()}, np.repeat(p.root[:1], F, 0)
        self.kick(q, np.arange(F) / FPS)
        return q, {**note, "fires_at_s": .07}

    def Shoot(self):
        return self.one_shot("Aim")

    def Crouch_Aim(self):
        """Steady on one knee behind cover, aiming as in Aim."""
        r, F = self.r, 91
        a, note = self.Aim()
        src = self.lib.play("Fixing_Kneeling", 1.9, 1.95)
        for d in (src.D, src.P):
            for b in d:
                d[b] = np.repeat(d[b][:1], F, 0)
        src.ground, src.F = np.zeros((F, 3)), F
        p, feet = self.low(src, False, straight=.8)
        for b in BACK[1:]:
            p.aim(b, a.world(b)[0])
        for n in r.names:
            if n.startswith(("shoulder", "upper_arm", "forearm", "hand", *DIGITS)):
                p.Q[n] = a.q(n)
        p.Q["hips"] = slerp(p.q("hips"), a.q("hips"), np.full(F, .75))
        for b in BACK[1:]:
            p.aim(b, a.world(b)[0])
        for n in r.names:
            if n.startswith("shoulder"):
                p.Q[n] = a.q(n)
        for f in feet.values():
            f["on"][:] = True
        self.walk_on(p, feet, False)
        self.rest_on_floor(p)
        for k in p.Q:
            p.Q[k] = np.array(p.Q[k])
        self.walk_on(p, feet, False)
        note = self.gun(p)
        loopy(p)
        return p, dict(aim_height_m=note["grip_main_xyz_m"][2], **note)

    def Crouch_Shoot(self):
        return self.one_shot("Crouch_Aim")

    def Press(self):
        """One sure touch with the right hand on a panel at chest height."""
        r, src = self.r, self.lib.play("Interact", tempo=1.25).mirrored()
        p = self.borrow(src, square=True, arms="chest", hands=18, straight=1)
        self.over_feet(p, None)
        F = p.F
        t = np.arange(F)
        out = -(p.world("hand_R")[1])[:, 1]
        k = int(np.argmax(out))
        for n in ARM("R", r.names):                                           # straight from hanging to the panel: nothing may pass through what is under it
            p.Q[n] = np.repeat(self.idle_start(1).q(n)[:1], F, 0)
        w = np.minimum(smooth(t, 2, k - 1), 1 - smooth(t, k + 4, F - 4))
        q = p.copy()
        sh = p.world("upper_arm_R")[1]
        want = np.array([sh[k, 0] + .05 * r.size, -PANEL[0], float(np.clip(PANEL[1], sh[k, 2] - .32 * r.size, sh[k, 2] + .08 * r.size))])
        push = .025 * r.size * np.exp(-((t - k) / 2.5) ** 2)
        spot, lean = want + [0, .17 * r.size, 0], max(0, sh[k, 1] + PANEL[0] - .17 * r.size - .93 * r.arm)
        near = np.minimum(smooth(t, 0, k), 1 - smooth(t, k + 4, F - 4)) * lean
        for o in (p, q):                                                      # short arms: the body goes along
            o.root = o.root - vec(0, near, 0)
        q.curl("R", 42, self.s)
        for n in ("index_01_R", "index_02_R", "index_03_R"):
            q.turn(n, rot(cross(r.along["R"], r.palm["R"]), 4))
        pad = np.where(r.weight("index_03_R") > .9)[0] if "index_03_R" in r.at else r.tips["R"]
        for _ in range(3):
            self.reach(q, "R", spot + vec(0, .025 * r.size - push + .14 * r.size * (1 - w), -.005), vec(.02, -1, .12), vec(.25, .1, -1), vec(-.6, .3, -1))
            tip = q.skin(pad)[k]
            spot = spot + want - tip[tip[:, 1].argmin()]
        w = np.minimum(smooth(t, 2, k - 1), 1 - smooth(t, k + 4, F - 4))
        p.mix(q, w, ARM("R", r.names))
        gaze = np.minimum(smooth(t, 0, 8), 1 - smooth(t, k + 2, F - 4))
        p.aim("head", p.world("head")[0] @ rx(9 * gaze) @ rz(-5 * gaze))
        self.join(p, self.idle_start(1), np.maximum(1 - smooth(t, 0, 8), smooth(t, F - 14, F - 1)))
        self.settle(p)
        return p, dict(presses_at_s=round(k / FPS, 2), press_xyz_m=[round(float(v), 3) for v in want], hand="R", place="an Interact_ marker stands 0.6 m before its panel")

    def Climb(self):
        """Up a ladder, hand over hand, each hand with the opposite foot. The rungs are 0.30 m apart and one loop climbs two of them."""
        best = None
        for away in (0, .03, .06, .09, .12, .15):                             # a deep chest keeps further from the ladder, so that the arms clear it
            p, note = self.climbing(away)
            deep = float(self.r.inside(p, self.r.armpart, 0.0).max())
            if best is None or deep < best[0] - .004:
                best = deep, p, note
            if deep < .010:
                break
        return best[1:]

    def climbing(self, away):
        r, F, rung = self.r, 49, .30
        u = np.arange(F) / (F - 1)
        step, wall = 2 * rung, -.36
        back = .45 * r.size + wall + away                                            # the ladder's marker stands 0.36 m before the rungs, whatever the climber's size
        speed = step / ((F - 1) / FPS)
        a = 2 * math.pi * u
        p = Pose(r, F)
        p.spine((5 * np.sin(a), 9, 3.0 * np.sin(a)), (-4 * np.sin(a), 11, -2.0 * np.sin(a)), (0, -13, 0))
        p.root = vec(.022 * r.size * np.sin(a), back, self.still.root[0, 2] - .10 + .010 * r.size * np.cos(2 * a))
        hold, land_foot = .68, rung
        reach_ = round((r.p("upper_arm_L")[2] - .10 + .32 * r.size - land_foot) / rung) * rung + land_foot

        def path(off, top):
            f = (u + off) % 1
            g = np.clip((f - hold) / (1 - hold), 0, 1)
            e = smooth(g)
            return np.where(f < hold, top - step * f, top - step * hold + step * hold * e), np.where(f < hold, 0, np.sin(math.pi * g)), f < hold

        for t, sd in SIDE.items():
            z, out, on = path(0 if t == "L" else .5, land_foot)
            pitch = 10 + 14 * out
            D = rz(sd * 10 + np.zeros(F)) @ rx(pitch)
            ball = act(D, r.p(f"toes_{t}") - r.p(f"foot_{t}")) if f"toes_{t}" in r.at else act(D, np.array([0, -.13 * r.size, -.07 * r.size]))
            at = vec(sd * .125 * r.size, wall + .010 + .10 * r.size * out, z + .037 * r.size + .016) - ball
            self.knees(p, t, at, D, D, act(rz(sd * 16), np.array([1., 0, 0])))
            z, out, on = path(.5 if t == "L" else 0, reach_)
            self.grasp(p, t, vec(sd * .17 * r.size, wall + .09 * out * r.size, z + .02 * out), vec(-sd, 0, 0), None, vec(sd * .50, .15, -1), 78 - 45 * out)
            p.curl(t, 76 - 50 * out, self.s)
        loopy(p)
        return p, dict(climb_mps=round(speed, 4), rung_gap_m=rung, rungs_y_blender=round(float(wall), 3), a_rung_at_z_m=round(land_foot, 3), place="rungs run sideways in front of the person; move the person up at climb_mps, or play it backward to go down")

    # ---- things in the hands
    def sockets(self):
        """Where a closed fist holds something: the place against the wrist, and a frame of three columns. The second points out of the fist at the thumb,
        along a handle; the third along the fingers, the way a pistol points; the first is square to both. Hand_L and Hand_R in the file are these."""
        r, self.grip, self.slip = self.r, {}, {}
        for t, s in SIDE.items():
            F = unit(r.along[t])
            thumb = r.p(f"index_01_{t}") - r.p(f"little_01_{t}") if f"index_01_{t}" in r.at and f"little_01_{t}" in r.at else s * cross(r.palm[t], F)
            U = unit(thumb - F * (thumb @ F))
            far = np.linalg.norm(r.p(f"middle_01_{t}") - r.p(f"hand_{t}")) if f"middle_01_{t}" in r.at else .095 * r.size
            self.grip[t] = F * far * .96 + r.palm[t] * .36 * far, np.stack([cross(U, F), U, F], -1)

    def reach(self, p, t, wrist, point, palm, elbow):
        """movement.py's reach, for arms whose rest pose has a bent elbow: rolling the sleeve doesn't carry the hand away."""
        p.reach(t, wrist, point, palm, elbow)
        (fore, at), (hand, now) = p.world(f"forearm_{t}"), p.world(f"hand_{t}")
        u, v = unit(now - at), unit(wrist - at)
        k = cross(u, v)
        K = np.stack([np.stack([0 * k[:, 0], -k[:, 2], k[:, 1]], -1), np.stack([k[:, 2], 0 * k[:, 0], -k[:, 0]], -1), np.stack([-k[:, 1], k[:, 0], 0 * k[:, 0]], -1)], -2)
        p.aim(f"forearm_{t}", (np.eye(3) + K + K @ K / (1 + np.sum(u * v, -1))[:, None, None]) @ fore)
        p.aim(f"hand_{t}", hand)

    def grasp(self, p, t, at, U, F=None, elbow=(0, .3, -1), curl=74):
        """The fist at a place, holding a handle that runs along U. F: where the fingers point; left out, the hand turns about the handle to where the wrist is straightest."""
        r, (off, M) = self.r, self.grip[t]
        at, U = np.broadcast_to(at, (p.F, 3)), np.broadcast_to(unit(np.asarray(U, float)), (p.F, 3))
        elbow = np.broadcast_to(np.asarray(elbow, float), (p.F, 3))

        def put(F, p=p, at=at, U=U, elbow=elbow):
            F = unit(F - U * np.sum(F * U, -1, keepdims=True))
            D = np.stack([cross(U, F), U, F], -1) @ M.T
            self.reach(p, t, at - act(D, off), act(D, r.along[t]), act(D, r.palm[t]), elbow)
            Dh, w = p.world(f"hand_{t}")
            return w + act(Dh, off), unit(w - p.world(f"forearm_{t}")[1]), act(Dh, r.along[t])

        if F is None:
            side = unit(cross(U, np.array([0, 0, 1.]) + 1e-3))
            front = cross(side, U)
            turn = np.radians(np.arange(0, 360, 15))
            way = lambda a: side * np.cos(a)[:, None] + front * np.sin(a)[:, None]
            n = len(turn)
            every = Pose(r, p.F * n)                                          # one long clip that tries each way in turn
            every.root = np.tile(p.root, (n, 1))
            for b in ("hips", *self.r.below["hips"]):                         # what the arm hangs from stands as it stands
                if f"upper_arm_{t}" in r.below[b] and b != f"upper_arm_{t}":
                    D, o = p.place(b)
                    every.known[b] = np.tile(D, (n, 1, 1)), None if o is None else np.tile(o, (n, 1))
            a, still = np.repeat(turn, p.F)[:, None], lambda v: np.tile(v, (n, 1))
            there, fore, hand = put(still(side) * np.cos(a) + still(front) * np.sin(a), every, still(at), still(U), still(elbow))
            bent = np.degrees(np.arccos(np.clip(np.sum(fore * hand, -1), -1, 1)))
            cost = (bent + .03 * np.maximum(bent - 45, 0) ** 2 + 400 * np.linalg.norm(there - still(at), axis=-1)).reshape(n, p.F).T
            far = np.abs((np.arange(n)[:, None] - np.arange(n) + n // 2) % n - n // 2)
            total, back = cost[0], []                                         # the cheapest way through all frames that never spins
            for c in cost[1:]:
                step = total[None] + 12. * far ** 2
                back.append(step.argmin(1))
                total = step.min(1) + c
            best = [int(total.argmin())]
            for b in back[::-1]:
                best.append(int(b[best[-1]]))
            F = way(soft(np.unwrap(turn[best[::-1]]), 3, False) if p.F > 7 else turn[best[::-1]])
        there = put(np.broadcast_to(np.asarray(F, float), (p.F, 3)))[0]
        p.curl(t, curl, self.s)
        self.slip[t] = max(self.slip.get(t, 0), float(np.linalg.norm(there - at, axis=-1).max()))

    def shoulders(self, p):
        return (p.world("upper_arm_L")[1] + p.world("upper_arm_R")[1]) / 2

    def wrists(self, p):
        """How far each hand bends from the line of its forearm, in degrees: the most of both, in each frame."""
        out = []
        for t in "LR":
            line = unit(p.world(f"hand_{t}")[1] - p.world(f"forearm_{t}")[1])
            out.append(np.degrees(np.arccos(np.clip(np.sum(act(p.world(f"hand_{t}")[0], self.r.along[t]) * line, -1), -1, 1))))
        return np.maximum(*out)

    def gun(self, p, up=0.0, back=0.0):
        """Both arms on the species' own long-range weapon, held where this build's wrists stay easy: as near as possible to the plain place, with neither bent more than 70 degrees."""
        key = round(float(p.world("chest")[0][0, 1, 2]), 2)                   # standing, or on one knee
        easy = self.__dict__.setdefault("easy_gun", {})
        if key not in easy:
            one = Pose(self.r, 1)
            one.Q, one.root = {n: np.array(m[:1]) for n, m in p.Q.items()}, np.array(p.root[:1])
            best = None
            for x in (0, .03, .06, -.03):
                for y in (0, .04, .08, -.04):
                    for z in (0, -.03, -.06, .03):
                        for lift in (0, .4, -.4, .8):
                            if best and best[0] == 0:
                                continue
                            q = one.copy()
                            self.gun_at(q, shift=(x, y, z, lift))
                            cost = max(0, float(self.wrists(q)[0]) - 70) * 10 + 100 * (abs(x) + abs(y) + 1.5 * abs(z)) + 5 * abs(lift)
                            if best is None or cost < best[0]:
                                best = cost, (x, y, z, lift)
            q = one.copy()                                                    # and the second hand keeps one turn about its handle, however the weapon jumps
            self.gun_at(q, shift=best[1])
            easy[key] = best[1], (q.world("hand_L")[0] @ self.grip["L"][1])[0, :, 2] @ np.stack([np.array([1., 0, 0]), np.array([0, 0, 1.]), np.array([0, -1., 0])], -1)
        return self.gun_at(p, up, back, *easy[key])

    def gun_at(self, p, up=0.0, back=0.0, shift=(0, 0, 0, 0), second=None):
        """Its butt in the shoulder, the sights before the eye. up: degrees the muzzle rises. back: meters it kicks. shift: meters inward, ahead and up from there, and how much the elbows lift.
        second: where the fingers of the second hand point, in the weapon's own frame."""
        r, g = self.r, self.held["gun"]
        ix, ahead, rise, lift = shift
        k, sh = r.size, p.world("upper_arm_R")[1]
        D, head = p.world("head")
        eye = head + act(D, vec(0, -.09 * k, r.eye - r.p("head")[2]))
        W = np.stack([np.array([1., 0, 0]), np.array([0, 0, 1.]), np.array([0, -1., 0])], -1)
        up, back = np.broadcast_to(np.asarray(up, float), (p.F,)), np.broadcast_to(np.asarray(back, float), (p.F,))
        tilt = rx(-up) @ W                                                    # the weapon: its left, up and ahead
        F, U = tilt[..., 2], tilt[..., 1]
        fist = tilt @ g["mark"]                                               # the hand on its handle
        z = np.clip(eye[:, 2] - g["sight"], sh[:, 2] - .10 * k, sh[:, 2] + .06 * k)
        if g["hands"] == 2:
            far = max(.080 * k + min(g["butt"], .36), .34 * k) if g["butt"] > .17 else .60 * r.arm
            at = vec((-.085 + ix) * k, sh[:, 1] - far - ahead * k, z + rise * k) - F * back[:, None]
            self.grasp(p, "R", at, fist[..., 1], fist[..., 2], np.add(g["elbow"], (0, 0, lift)))
            x, y, f = g["off"]
            f = min(f, .30 * k + .02)
            off = at + cross(U, F) * x + U * y + F * f
            U = fist[..., 1] if g["fore"] else F                              # a handle below, or the barrel itself in the palm
            self.grasp(p, "L", off - tilt[..., 1] * (0 if g["fore"] else .02), U, None if second is None else act(tilt, second), (.55, .1, -1 + lift), 74 if g["fore"] else 48)
        else:
            at = vec((-.045 + ix) * k, sh[:, 1] - .86 * r.arm - ahead * k, z + rise * k) - F * back[:, None]
            self.grasp(p, "R", at, fist[..., 1], fist[..., 2], (-.75, .1, -.7 + lift))
        return dict(grip_main_xyz_m=[round(float(v), 3) for v in at[0]], two_hands=g["hands"] == 2, butt_to_grip_m=round(g["butt"], 3))

    def Aim(self):
        """The weapon in the shoulder, both eyes open, breathing."""
        was, self.s = self.s, {**self.s, "aim_hands": 1}
        p, _ = mv.Mover.Aim(self)
        self.s = was
        if self.held["gun"]["hands"] == 2:                                    # into the weapon: weight forward, cheek down
            breath = .5 * np.sin(2 * math.pi * np.arange(p.F) / (p.F - 1))
            for b, turn in dict(spine=(-27, 5 - .4 * breath, 0), chest=(-38, 9 - breath, 2), neck=(-18, 15, -4), head=(0, 9, -9)).items():
                p.aim(b, euler(*np.broadcast_arrays(*(np.broadcast_to(np.asarray(v, float), (p.F,)) for v in turn))))
        note = self.gun(p)
        return p, dict(aim_height_m=note["grip_main_xyz_m"][2], **note)

    def kick(self, p, t, at=.07):
        """The jolt of a shot: the weapon comes back into the shoulder and its muzzle up, the chest gives, the aim returns."""
        k = np.where(t > at, np.exp(-(t - at) * 9) * np.minimum((t - at) * 30, 1), 0) / .77
        feet = {n: p.world(f"foot_{n}") for n in "LR"}
        hinge = {n: act(p.world(f"thigh_{n}")[0], np.array([1., 0, 0])) for n in "LR"}
        toes = {n: toes_of(p, n)[0] for n in "LR"}
        face = p.world("head")[0]
        p.Q["chest"] = p.q("chest") @ rx(-2.6 * k)
        p.aim("head", rx(-.8 * k) @ face)
        p.root = p.root + vec(0, .009 * self.r.size * k, 0)
        self.gun(p, 2.6 * k, .012 * k)
        for n in "LR":
            self.knees(p, n, feet[n][1], feet[n][0], toes[n], hinge[n])

    def swing_at(self, keys, F, two=False, off=0.0):
        """A fighting move with a weapon in hand, from keys of (time, main hand, where the weapon points, turn of the chest, its bend, shift of the hips back, and down).
        Hands are measured in arm lengths from between the shoulders, x to the person's left."""
        r, t = self.r, np.arange(F) / FPS
        p, feet = self.from_guard(F)
        K = flow([(k[0], (*k[1], *unit(np.array(k[2], float)), *k[3:])) for k in keys], t)
        face = p.world("head")[0]
        yaw, bend, back, down = K[:, 6], K[:, 7], K[:, 8], K[:, 9]
        p.root = p.root + vec(0, back, -down) * r.size
        p.Q["hips"] = rz(.35 * yaw) @ p.q("hips")
        p.Q["spine"], p.Q["chest"] = p.q("spine") @ rz(.25 * yaw) @ rx(.4 * bend), p.q("chest") @ rz(.4 * yaw) @ rx(.6 * bend)
        p.aim("head", slerp(face, p.world("head")[0], np.full(F, .2)))
        at, U, m = K[:, :3] * r.arm, unit(K[:, 3:6]), self.held["melee"]
        if two and m["off"] < 0:                                              # the second hand holds the lower end: the left one, at the left hip
            at, U = at * (-1, 1, 1), U * (-1, 1, 1)
            high = smooth(at[:, 2] / r.arm, -.55, -.15)                       # raised, it goes up before the middle of the chest: no right arm reaches back over the left shoulder
            at[:, 0] *= 1 - .9 * high
            at[:, 1] = np.minimum(at[:, 1], -(.30 + .22 * high) * r.arm)
            at = at - U * m["off"]
        at = self.shoulders(p) + at + vec(0, -1, 0) * np.reshape(off, (-1, 1))
        apart = np.clip(m["off"], -.30, .26 * r.size) * min(1, r.size) if two else 0
        for _ in range(4):                                                    # no further than both arms reach
            for t_, d in (("R", 0), ("L", apart)) if two else (("R", 0),):
                gap = at + U * d - p.world(f"upper_arm_{t_}")[1]
                far = np.linalg.norm(gap, axis=-1, keepdims=True)
                at = at - gap / far * np.maximum(far - (r.arm + .045 * r.size), 0)
        hold = dict(elbow=(-.75, .45, -.7))
        if m["shaft"] == "fingers" and not two:                               # a cane held by its crook: the shaft goes on where the fingers point
            for _ in range(4):
                self.grasp(p, "R", at, vec(0, .5, 1), U, **hold)
                f = unit(p.world("hand_R")[1] - p.world("forearm_R")[1])
                c = np.sum(f * U, -1, keepdims=True)
                U = np.where(c < .5, f * .5 + unit(U - f * c) * .866, U)      # the cane no steeper than the wrist allows
            self.grasp(p, "R", at, vec(0, .5, 1), U, **hold)
        else:
            for _ in range(4):                                                # no wrist can lay a shaft along its own forearm
                self.grasp(p, "R", at, U, None, **hold)
                f = unit(p.world("hand_R")[1] - p.world("forearm_R")[1])
                c = np.sum(f * U, -1, keepdims=True)
                most = math.cos(math.radians(30))
                aside = unit(U - f * c)
                U = np.where(np.abs(c) > most, f * most * np.sign(c) + aside * math.sin(math.radians(30)), U)
            self.grasp(p, "R", at, U, None, **hold)
        if not two:                                                           # the free hand covers the chest
            left = self.shoulders(p) + vec(.20 + .0015 * yaw, -.50, -.10) * r.arm
            self.reach(p, "L", left, vec(-.35, -.35, 1), vec(-.55, .75, .1), vec(.45, .2, -1))
            p.curl("L", 38, self.s)
        if two:
            self.grasp(p, "L", at + U * apart, U, None, (.9, -.25, -.35))
        self.walk_on(p, feet, False)
        tip = at + U * m["tip"]
        return p, tip

    def Melee_Guard(self, two=False):
        F = 91
        a = 2 * math.pi * np.arange(F) / (F - 1)
        g = (STAFF if two else BATON)["guard"]
        p, _ = self.swing_at([(0, *g), (3, *g)], F, two)
        for out in range(1, 12 if two else 1):                                # a broad body or a thick coat holds it farther out
            if self.r.inside(p, self.r.armpart, 0.0).max() < .012:
                break
            p, _ = self.swing_at([(0, *g), (3, *g)], F, two, np.full(F, .02 * out * self.r.size))
        e = self.c["life"] ** .5                                              # breath: the whole upper body, so that the hands keep their hold
        p.Q["spine"] = p.q("spine") @ rx(.7 * np.sin(a) * e)
        p.Q["neck"] = p.q("neck") @ rx(-.6 * np.sin(a) * e)
        return p, {}

    def melee(self, what, two):
        keys, hit, secs = (STAFF if two else BATON)[what]
        g = (STAFF if two else BATON)["guard"]
        F = round(secs * FPS) + 1
        p, tip = self.swing_at([(0, *g), *keys, (secs, *g)], F, two)
        off, best = np.zeros(F), None
        for _ in range(7 if two else 0):                                      # both hands swing further out where an arm would go through the body
            deep = self.r.inside(p, self.r.armpart, 0.0)[:, 0]
            if best is None or deep.max() < best[0]:
                best = deep.max(), p, tip
            if deep.max() < .010:
                break
            more = np.maximum(deep - .006, 0) * 1.6
            off = np.minimum(off + np.maximum(soft(more, 4, False), more), .22 * self.r.size)
            p, tip = self.swing_at([(0, *g), *keys, (secs, *g)], F, two, soft(off, 3, False))
        if best:
            _, p, tip = best
        k = round(hit * FPS)
        return p, dict(strikes_at_s=round(hit, 2), tip_xyz_m=[round(float(v), 3) for v in tip[k]], hand="both" if two else "R", weapon_length_m=round(self.held["melee"]["tip"], 3))

    def Melee_Light(self):
        return self.melee("light", False)

    def Melee_Heavy(self):
        return self.melee("heavy", False)

    def Melee_Guard_2H(self):
        return self.Melee_Guard(True)

    def Melee_Light_2H(self):
        return self.melee("light", True)

    def Melee_Heavy_2H(self):
        return self.melee("heavy", True)

    def restance(self, a, b, t, windows):
        """Feet that step from the stance of pose a to that of pose b, each in its own stretch of time."""
        feet, r = {}, self.r
        for n in "LR":
            (D0, p0), (D1, p1), (T0, _), (T1, _) = a.world(f"foot_{n}"), b.world(f"foot_{n}"), toes_of(a, n), toes_of(b, n)
            lo, hi = windows[n]
            w, air = smooth(t, lo, hi), np.sin(math.pi * np.clip((t - lo) / (hi - lo), 0, 1))
            D = slerp(np.repeat(D0[:1], len(t), 0), np.repeat(D1[:1], len(t), 0), w) @ rx(10 * air)
            Dt = slerp(np.repeat(T0[:1], len(t), 0), np.repeat(T1[:1], len(t), 0), w) @ rx(10 * air)
            at = p0[:1] + (p1[:1] - p0[:1]) * w[:, None]
            low = -self.offsets(n, D, Dt)[..., 2].min(1)
            at[:, 2] = np.where(air > 0, low + .030 * r.size * air, at[:, 2])
            h0, h1 = (act(q.world(f"thigh_{n}")[0][0], np.array([1., 0, 0])) for q in (a, b))
            feet[n] = dict(ankle=at, D=D, Dt=Dt, on=air == 0, hinge=unit(h0 + (h1 - h0) * w[:, None]))
        return feet

    def drawing(self, ready, long):
        """From standing to ready, the right hand fetching the weapon on the way: from the back if it is long, from the left hip if it is short."""
        r, k = self.r, self.r.size
        F = 46
        t = np.arange(F) / FPS
        end, _ = getattr(self, ready)()
        b = Pose(r, 1)
        b.Q, b.root = {n: np.array(m[:1]) for n, m in end.Q.items()}, end.root[:1]
        p = Pose(r, F)
        p.Q, p.root = {n: np.repeat(m[:1], F, 0) for n, m in self.idle_start(1).Q.items()}, np.repeat(self.idle_start(1).root[:1], F, 0)
        q = p.copy()                                                          # the moment the hand closes
        q.Q["chest"] = q.q("chest") @ rz(-9 if long else 12) @ rx(3 if long else 4)
        mid = q.copy()
        if long:                                                              # the grip stands behind the shoulder, the barrel down the back
            sh = q.world("upper_arm_R")[1]
            self.grasp(q, "R", sh + vec(.045 * k, .125 * k, .09 * k), vec(-.9, -.25, 0), vec(.25, .30, -1), (-.35, -.35, 1), 66)
            self.grasp(mid, "R", sh + vec(-.01 * k, -.24 * k, .02 * k), vec(.15, .85, .35), vec(-.10, -.40, 1), (-.8, .1, -.7), 74)
        else:
            hip = q.world("hips")[1]
            self.grasp(q, "R", hip + vec(.145 * k, -.245 * k, .050 * k), vec(.15, .55, -.8), None, (-.8, -.7, -.3), 66)
            self.grasp(mid, "R", q.world("upper_arm_R")[1] + vec(.10 * k, -.36 * k, -.24 * k), vec(.35, -.35, .8), None, (-.7, .2, -.8), 74)
        take, done = .48, 1.25
        self.join(p, q, smooth(t, 0, take))
        later = smooth(t, take + .03, done)
        arm = ARM("R", r.names)
        c = p.copy()
        if long or ready != "Aim":
            c.mix(mid, smooth(t, take + .03, .88), arm)
            later = smooth(t, .74, done)
        self.join(c, b, later)
        right = {n: c.Q[n] for n in arm}
        left = smooth(t, .55, 1.15)
        self.join(p, b, smooth(t, .30, done))
        d = p.copy()
        d.Q.update({n: np.repeat(self.idle_start(1).q(n)[:1], F, 0) for n in ARM("L", r.names)})
        for n in ARM("L", r.names):
            p.Q[n] = slerp(d.q(n), np.broadcast_to(b.q(n), (F, 3, 3)), left)
        p.Q.update(right)
        self.walk_on(p, self.restance(self.still, b, t, dict(L=(.40, .72), R=(.74, 1.08))), False)
        return p, dict(hand_takes_it_at_s=take, **{"from": "the back, over the right shoulder" if long else "the left hip"})

    @staticmethod
    def backward(p, note, when, name):
        p.Q = {n: m[::-1].copy() for n, m in p.Q.items()}
        p.root = p.root[::-1].copy()
        t = note.pop(when)
        return p, {name: round((p.F - 1) / FPS - t, 2), **{{"from": "to"}.get(a, a): v for a, v in note.items()}}

    def Draw(self):
        return self.drawing("Aim", self.held["gun"]["length"] > .5)

    def Put_Away(self):
        return self.backward(*self.Draw(), "hand_takes_it_at_s", "hand_lets_go_at_s")

    def Melee_Draw(self):
        two = self.held["melee"]["hands"] == 2
        return self.drawing("Melee_Guard_2H" if two else "Melee_Guard", self.held["melee"]["length"] > .9)

    def Melee_Put_Away(self):
        return self.backward(*self.Melee_Draw(), "hand_takes_it_at_s", "hand_lets_go_at_s")

    # ---- carrying, measuring, treating
    def load(self, p):
        """Both hands under the lower edges of a crate held against the body. Short arms or a broad body carry it higher."""
        best = None
        for up in (0, .05, .10, .15, .20):
            note = self.hold_crate(p, up)
            deep = float(self.r.inside(p, self.r.armpart, 0.0).max())
            if best is None or deep < best[0] - .002:
                best = deep, up
            if deep < .012:
                return note
        return self.hold_crate(p, best[1])

    def hold_crate(self, p, up):
        r, k = self.r, self.r.size
        wide, deep, high = (v * min(k, 1.1) for v in CRATE)
        s = self.still
        front = np.where(r.weight("spine", "chest", "hips") > .8)[0]
        front = front[(r.V[front, 2] > r.p("hips")[2] + .13 * k) & (r.V[front, 2] < r.p("hips")[2] + .13 * k + high)]
        mid = np.array([0, s.skin(front)[0, :, 1].min() - deep / 2 - .012, s.root[0, 2] + (.130 + up) * k + high / 2])
        D0, at0 = s.world("chest")
        loc = act(T(D0[0]), mid - at0[0])                                     # it goes where the chest goes
        D, at = p.world("chest")
        m = at + act(D, loc)
        turn = D @ T(D0[0])
        for t, sd in SIDE.items():
            pt = m + act(turn, np.array([sd * (wide / 2 - .05 * k), .05 * k, -high / 2 - .030 * k]))
            off = r.along[t] * .085 * k
            pn, pl = act(turn, unit(np.array([-sd * .22, -1, .06]))), act(turn, unit(np.array([-sd * .18, .05, 1])))
            for out in (.55, .85, 1.2, 1.7, 2.4):                             # a broad body needs the elbows farther out
                self.reach(p, t, pt - pn * .085 * k, pn, pl, (sd * out, .75, -.8))
                if r.inside(p, r.armpart, 0.0).max() < .012:
                    break
            p.curl(t, 16, self.s)
        return dict(crate_center_xyz_m=[round(float(v), 3) for v in m[0]], crate_size_m=dict(wide=round(wide, 2), deep=round(deep, 2), high=round(high, 2)), place="hang the crate on the chest bone: the hands follow the chest")

    def Carry(self):
        """Standing with a crate held against the body."""
        F = 121
        a = 2 * math.pi * np.arange(F) / (F - 1)
        p = self.stand(F)
        p.root = np.repeat(self.still.root, F, 0) + vec(.007 * np.sin(a) * self.c["life"], .012, -.004) * self.r.size
        self.trunk(p, (0, -1, 0), (0, -3.5 + .7 * np.sin(2 * a), 0), (0, 1, 0))
        note = self.load(p)
        self.settle(p)
        return p, note

    def Carry_Walk(self):
        """Walking with the same crate: shorter steps, the back held still so that the load doesn't swing."""
        c = self.c
        self.c = {**c, "stride": c["stride"] * .84, "pace": c["pace"] * .96, "sway": c["sway"] * .9, "hip_turn": c["hip_turn"] * .6, "bounce": c["bounce"] * .6}
        p, note = self.Walk()
        self.c = c
        for b in ("spine", "chest"):
            p.aim(b, self.around(p.world(b)[0], .35) @ rx(-3))
        p.aim("head", self.around(p.world("head")[0], .4))
        note.update(self.load(p))
        return p, note

    def Scan(self):
        """A scanner in the right hand, swept slowly over something ahead. The eyes go from its screen to the thing and back."""
        r, F = self.r, 211
        u = np.arange(F) / (F - 1)
        sweep = curve([(0, 0), (.22, -12), (.34, -12), (.66, 13), (.80, 13)], u, True)
        up = curve([(0, 0), (.13, 0), (.20, 1), (.36, 1), (.43, 0), (.64, 0), (.71, 1), (.86, 1), (.93, 0)], u, True)
        p = self.stand(F)
        p.root = np.repeat(self.still.root, F, 0) + vec(.006 * np.sin(2 * math.pi * u), 0, -.002) * r.size
        self.trunk(p, (.2 * sweep, 0, 0), (.75 * sweep, 3, 0), (.8 * sweep, 21 - 18 * up, 0))
        self.arms_down(p)
        D = p.world("chest")[0]
        out = rz(sweep * .9)
        g = self.held["scanner"]
        at = self.shoulders(p) + act(out, np.array([-.16, -.66, -.44])) * r.arm
        up = np.array([-1., 0, 0]) if g["shaft"] == "level" else unit(np.array([0, .12, 1.]))       # a slate lies on the upturned palm
        if g["shaft"] == "ahead":                                             # a probe held out like a torch
            at = at + vec(0, .10 * r.arm, 0)
            self.grasp(p, "R", at, act(out, np.array([0., -1, 0])), act(out, np.array([1., 0, 0])), (-1, .5, -.5))
            if g["off"] is not None:                                          # its other half lies in the left hand
                x, y, z = g["off"]
                self.grasp(p, "L", at + act(out, np.array([x, -z, y])), act(out, np.array([0., 0, 1])), None, (.6, .35, -1))
        else:
            self.grasp(p, "R", at, act(out, up), act(out, np.array([0, -1, .12])), (-.6, .35, -1))
        self.settle(p)
        loopy(p)
        return p, dict(grip_main_xyz_m=[round(float(v), 3) for v in at[0]])

    def Treat(self):
        """Kneeling beside someone on the floor, both hands at work on them."""
        src = self.lib.play("Fixing_Kneeling", 1.35, 3.75, tempo=.8)
        p, feet = self.low(src, False, straight=.8)
        for t in "LR":
            f = feet[t]
            f["ankle"], f["D"], f["Dt"] = (np.repeat(f[k][:1], p.F, 0) for k in ("ankle", "D", "Dt"))
            f["hinge"], f["on"][:] = np.repeat(f["hinge"][:1], p.F, 0), True
        self.walk_on(p, feet, False)
        self.rest_on_floor(p)
        self.walk_on(p, feet, False)
        loopy(p)
        at = (p.world("middle_01_L")[1] + p.world("middle_01_R")[1]).mean(0) / 2 if "middle_01_L" in self.r.at else p.world("hand_R")[1].mean(0)
        return p, dict(hands_work_at_xyz_m=[round(float(v), 3) for v in at])

    def Kneel(self):
        """On one knee, upright and in no hurry: one hand on the raised knee, the other hangs."""
        r, s, c = self.r, self.s, self.c
        t0, note = self.Treat()
        F, e = 181, s["energy"] * c["life"]
        u = np.arange(F) / (F - 1)
        a = 2 * math.pi * u
        breath = (1 - np.cos(a * 2)) / 2
        p = Pose(r, F)
        p.Q, p.root = {n: np.repeat(m[:1], F, 0) for n, m in t0.Q.items()}, np.repeat(t0.root[:1], F, 0)
        i = self.idle_start(1)
        look = curve([(0, 0), (.12, 0), (.22, 9), (.42, 8), (.52, 0), (.66, -10), (.82, -8), (.92, 0)], u, True) * e
        for n, lean, part in (("spine", 4 - .6 * breath * e, 0), ("chest", 5 - .8 * breath * e, .15), ("neck", 5 + .4 * breath * e, .35), ("head", 7 + .5 * breath * e, .5)):
            p.aim(n, np.repeat(i.world(n)[0], F, 0) @ rx(np.broadcast_to(lean, (F,))) @ rz(part * look))
        up = max("LR", key=lambda t: float(p.world(f"shin_{t}")[1][0, 2]))    # the raised knee
        for t, sd in SIDE.items():
            p.Q[f"shoulder_{t}"] = np.repeat(i.q(f"shoulder_{t}"), F, 0)
            if t == up:
                at, far = p.world(f"shin_{t}")[1] * .78 + p.world(f"thigh_{t}")[1] * .22, 0.0      # on the thigh, short of the knee
                for _ in range(8):
                    self.reach(p, t, at + vec(-sd * .01, .045, .128 + far) * r.size, vec(-sd * .22, -.80, -.45), vec(0, .45, -.89), vec(sd * .9, .4, -.3))
                    self.rest_hand(p, t, 0)
                    if self.r.inside(p, self.r.armpart, 0.0).max() < .004:
                        break
                    far += .008
            else:
                hip = p.world(f"thigh_{t}")[1]
                self.reach(p, t, hip + vec(sd * .135, -.06, -.02) * r.size, vec(-sd * .10, -.50, -.86), vec(-sd * .95, .1, -.15), vec(sd * .8, .6, -.1))
                self.rest_hand(p, t, 2)
        return p, dict(eye_height_m=round(float(p.world("head")[1][0, 2] + r.eye - r.p("head")[2]), 3))

    # ---- talking and listening
    def idle_start(self, F):
        """Standing as in the first moment of Idle, for F frames."""
        i, _ = self.Idle()                                                    # kept by `get`, so it is made once
        p = Pose(self.r, F)
        p.Q, p.root = {n: np.repeat(m[:1], F, 0) for n, m in i.Q.items()}, np.repeat(i.root[:1], F, 0)
        return p

    def Talk(self):
        """Explaining: the right hand speaks, rests, the left adds something, and the right again with a little of the left. Between them the hands hang."""
        c, s, F = self.c, self.s, 223
        t, big = np.arange(F) / FPS, np.clip(.84 * c["gesture"] ** .5 * s["gesture_size"], .3, 1)
        a = self.lib.play("Idle_Talking_Loop", tempo=.9 * c["pace"])
        q = self.borrow(a, square=True, arms="chest", chest=1.5)
        k = np.arange(F) % (a.F - 1)
        q.Q, q.root, q.F = {n: m[k] for n, m in q.Q.items()}, np.repeat(self.still.root, F, 0), F
        p = self.idle_start(F)
        said = smooth(t, .1, .8) * (1 - smooth(t, F / FPS - 1.0, F / FPS - .05))
        here = {b: p.world(b)[0] for b in BACK}
        for b, w in (("spine", .35), ("chest", .5), ("neck", .5), ("head", .6)):
            p.aim(b, slerp(here[b], q.world(b)[0], w * said))
        for arm, parts in (("R", ((.35, .95, 1.65, 2.35, 1.0), (4.75, 5.30, 6.15, 6.90, .9))), ("L", ((2.55, 3.15, 3.65, 4.35, .72), (5.05, 5.60, 5.95, 6.65, .38)))):
            w = sum(amp * smooth(t, i, j) * (1 - smooth(t, m, n)) for i, j, m, n, amp in parts) * big
            p.mix(q, w, ARM(arm))
            p.mix(q, np.minimum(w * 1.3, 1), [n for n in ARM(arm, self.r.names) if n.startswith(DIGITS)])
        p.root += vec(.008 * np.sin(2 * math.pi * np.arange(F) / (F - 1)) * c["sway"], 0, 0) * self.r.size
        self.settle(p)
        loopy(p)
        return p, {}

    def Talk_Firm(self):
        """Bad news or an order: level eyes, nearly still, one short gesture of the right hand that closes the matter."""
        r, F = self.r, 181
        t = np.arange(F) / FPS
        p = self.idle_start(F)
        up = smooth(t, 1.5, 2.15) * (1 - smooth(t, 3.2, 4.0))
        beat = curve([(0, 0), (2.15, 0), (2.38, 1), (2.75, .8), (3.2, .6), (3.6, 0), (7, 0)], t)
        nod = curve([(0, 0), (.5, 0), (.85, 2.2), (1.3, 0), (2.15, -.8), (2.4, 3.2), (3.0, 1), (4.3, 0), (4.65, 1.8), (5.2, 0), (7, 0)], t)
        p.Q["chest"] = p.q("chest") @ rx(-1.2 * smooth(t, 0, 1) * (1 - smooth(t, 5, 6)) + .5 * nod)
        p.Q["head"] = p.q("head") @ rx(.9 * nod)
        q = p.copy()
        sh = p.world("upper_arm_R")[1]
        at = sh + vec(.02, -.62, -.60 - .07 * beat) * r.arm * vec(1, 1, 1)
        self.reach(q, "R", at, vec(.28, -1, -.02), vec(-.06, -.10, -1), vec(-.5, .5, -1))
        q.curl("R", 9, self.s)
        p.mix(q, up * np.clip(self.c["gesture"] ** .4, .6, 1), ARM("R", r.names))
        self.settle(p)
        loopy(p)
        return p, {}

    def Listen(self):
        """Weight on one leg as Idle begins, the head a little to one side, two small nods."""
        r, F = self.r, 241
        t, u = np.arange(F) / FPS, np.arange(F) / (F - 1)
        e = self.c["life"] ** .5 * min(self.manner()["still"], 1)
        p = self.idle_start(F)
        a = 2 * math.pi * u
        nod = curve([(0, 0), (2.2, 0), (2.5, 5.5), (2.85, 1), (3.1, 3), (3.5, 0), (5.9, 0), (6.25, 4), (6.8, 0), (9, 0)], t)
        here = {b: p.world(b)[0] for b in BACK}
        nod = nod * (.5 + .5 * e)
        p.aim("chest", here["chest"] @ ry(1.2)[0] @ rx(.9 * np.sin(2 * a) * e))
        p.aim("neck", here["neck"] @ rx(.35 * nod) @ rz(2.0)[0])
        p.aim("head", here["head"] @ rz(4 + .8 * np.sin(a) * e) @ ry(3.5)[0] @ rx(nod + 1))
        p.root += vec(.003 * np.sin(a) * e, 0, 0) * r.size
        self.settle(p)
        loopy(p)
        return p, {}

    def easy_wrists(self, p, most=66):
        """No hand bends further back than `most` degrees: what is too much goes back toward the line of the forearm."""
        r = self.r
        for t in "LR":
            Df, Dh = p.world(f"forearm_{t}")[0], p.world(f"hand_{t}")[0]
            line = unit(p.world(f"hand_{t}")[1] - p.world(f"forearm_{t}")[1])
            a = act(Dh, r.along[t])
            deg = np.degrees(np.arccos(np.clip(np.sum(a * line, -1), -1, 1)))
            over = np.maximum(soft(np.maximum(deg - most, 0), 2, False), np.maximum(deg - most, 0))
            axis = unit(cross(a, line))
            p.aim(f"hand_{t}", around(axis, over) @ Dh)

    def easy_elbows(self, p, most=143):
        """No elbow closes further than `most` degrees: the forearm opens by what is too much, and the hand keeps its turn."""
        for t in "LR":
            (Da, a), (Df, b), (Dh, h) = (p.world(f"{n}_{t}") for n in ("upper_arm", "forearm", "hand"))
            u, v = unit(b - a), unit(h - b)
            deg = np.degrees(np.arccos(np.clip(np.sum(u * v, -1), -1, 1)))
            over = np.maximum(soft(np.maximum(deg - most, 0), 2, False), np.maximum(deg - most, 0))
            p.aim(f"forearm_{t}", around(unit(cross(v, u)), over) @ Df)
            p.aim(f"hand_{t}", Dh)

    def clear_arms(self, p, most=.006, lying=False):
        """Where an arm is inside the body, it opens to the side for a moment."""
        out = np.zeros(p.F)
        q = p
        Dc = p.world("chest")[0] if lying else np.broadcast_to(np.eye(3), (p.F, 3, 3))       # away from the body, whichever way that is
        for _ in range(8):
            deep = self.r.inside(q, self.r.armpart, 0.0)[:, 0]
            if deep.max() < most:
                break
            out += soft(np.minimum(np.maximum(deep - most * .5, 0) * 250, 5), 4, False) + np.minimum(np.maximum(deep - most * .5, 0) * 150, 3)
            q = p.copy()
            q.Q = dict(p.Q)
            for t, sd in SIDE.items():
                Dh = p.world(f"hand_{t}")[0]
                q.aim(f"upper_arm_{t}", around(act(Dc, vec(0, -sd, 0)), soft(out, 3, False)) @ p.world(f"upper_arm_{t}")[0])
                q.aim(f"hand_{t}", Dh)
        return q

    # ---- our own clips, kept: toes that stay flat while the heel lifts
    def toes_flat(self, p):
        for t in "LR":
            if f"toes_{t}" not in self.r.at:
                continue
            D = p.world(f"foot_{t}")[0]
            f = act(D, np.array([0, -1., 0]))
            down = np.degrees(np.arcsin(np.clip(-f[:, 2], -1, 1)))
            p.aim(f"toes_{t}", D @ rx(-np.clip(down, 0, 50)))

    def replant(self, p, note):
        """Our turning steps again, on shoes that bend at the toes."""
        feet, ph = {}, np.arange(p.F) / (p.F - 1)
        for t in "LR":
            D, at = p.world(f"foot_{t}")
            fwd = act(D, np.array([0, -1., 0]))
            pitch = np.degrees(np.arcsin(np.clip(-fwd[:, 2], -1, 1)))
            on = (ph + (0 if t == "L" else .5)) % 1 < note["duty"]
            on[-1] = on[0]
            f = feet[t] = dict(yaw=heading(fwd), pitch=pitch, bend=np.clip(pitch, 0, 40), full=D, ankle=at.copy(), planted=on, hinge=act(p.world(f"thigh_{t}")[0], np.array([1., 0, 0])))
            self.plant(t, f, True, spin=note["turn_deg_per_s"])
        self.walk_on(p, feet, True)
        loopy(p)

    def make(self, name):
        if name in ("Turn_L", "Turn_R", "Console"):
            p, note = super().make(name)
            if "turn_deg_per_s" in note:
                self.replant(p, note)
            self.toes_flat(p)
            return p, note
        best = None
        self.more = 0
        for _ in range(8):                                                    # open the arms until they clear the body
            p, note = getattr(self, name)()
            if name in ("Sit", "Stand_Up", "Seated", *EXTRAS, "Idle", "Lying", "Greeting", "Aim", "Shoot", "Crouch_Aim", "Crouch_Shoot", "Climb", "Guard", "Strike_Light", "Strike_Heavy", "Block", "Dodge",
                        "Talk", "Talk_Firm", "Listen", "Draw", "Put_Away", "Carry", "Carry_Walk", "Scan", "Treat") or name.startswith("Melee"):
                break
            deep = max(0, self.r.inside(p, self.r.armpart, 0.0).max() - .004)
            if best is None or deep < best[0] - .002:
                best = deep, p, note
            if deep <= 0:
                break
            self.more += 2
        if best:
            _, p, note = best
        if name in ("Sit", "Stand_Up", "Fall", "Hit", "Stagger"):
            self.easy_wrists(p)
        if name in ("Draw", "Put_Away", "Melee_Draw", "Melee_Put_Away", "Catch_Grip"):
            self.easy_wrists(p, 71)
        if name in ("Melee_Light_2H", "Melee_Heavy_2H"):
            self.easy_wrists(p, 76)
        if name in ("Catch_Grip", "Melee_Light", "Melee_Light_2H", "Melee_Heavy_2H"):
            self.easy_elbows(p)
        if name in ("Crouch_Aim", "Crouch_Shoot", "Push_Off", "Pick_Up", "Run"):     # nothing sinks more than a few millimeters into the floor
            some = np.where(~self.r.hem())[0][::3]
            low = -p.heights(some).min(1) - .0035
            m = p.copy()                                                      # and halfway between two frames, as a game shows it
            m.Q = {b: slerp(q, q[np.minimum(np.arange(p.F) + 1, p.F - 1)], np.full(p.F, .5)) if len(q) == p.F else q for b, q in p.Q.items()}
            m.root = (p.root + p.root[np.minimum(np.arange(p.F) + 1, p.F - 1)]) / 2
            half = -m.heights(some).min(1) - .0042
            low = np.maximum(low, np.maximum(half, np.r_[half[:1], half[:-1]]))
            p.root = p.root + vec(0, 0, 1) * (np.maximum(low, 0).max() if name in LOOPS else np.maximum(soft(np.maximum(low, 0), 3, False), np.maximum(low, 0)))[..., None] if low.max() > 0 else p.root
        if name in ("Sit", "Stand_Up", "Greeting", "Pick_Up", "Strike_Heavy", "Melee_Guard", "Melee_Light", "Melee_Heavy", "Scan", "Draw", "Put_Away", "Melee_Draw", "Melee_Put_Away", "Lying"):
            p = self.clear_arms(p, lying=name == "Lying")
            if name == "Lying":
                self.easy_wrists(p, 71)
        if self.s["extra"]:
            self.chains(p, name in LOOPS, note.get("speed_mps", 0))
        return p, note


def scaled(m, k):
    """The same turn, k times as far."""
    q = to_quat(m)
    q = np.where(q[:, :1] < 0, -q, q)
    half = np.arctan2(np.linalg.norm(q[:, 1:], axis=1), q[:, 0]) * k
    return from_quat(np.c_[np.cos(half), unit(q[:, 1:]) * np.sin(half)[:, None]])


def clean(on):
    """Drops contacts and gaps of a frame or two."""
    on = np.r_[on].copy()
    for value, least in ((False, 4), (True, 3)):
        for a, b in runs(on == value):
            if b - a < least and a > 0 and b < len(on):
                on[a:b] = not value
    return on


def loopy(p):
    """Spreads what little gap is left between the last and the first frame over the end of a loop."""
    F = p.F
    w = smooth(np.arange(F), F - 1 - max(6, F // 6), F - 1)
    names = [n for n, m in p.Q.items() if len(m) == F]
    M = np.stack([p.Q[n] for n in names])
    for n, m in zip(names, M @ slerp(np.eye(3), T(M[:, -1:]) @ M[:, :1], w)):
        p.Q[n] = m
    p.root = p.root + (p.root[:1] - p.root[-1:]) * w[:, None]


for _n in ("Idle", "Guard", "Aim", "Crouch_Aim", "Melee_Guard", "Draw", "Melee_Draw", "seated_pose"):      # clips that others start from
    setattr(Body, _n, kept(getattr(Body, _n)))


# ================================================================ writing and measuring
def tidy(j, blob):
    """Leaves out data that no mesh, picture or clip uses any more."""
    used = set()
    for m in j.get("meshes", []):
        for prim in m["primitives"]:
            used |= {*prim["attributes"].values(), *([prim["indices"]] if "indices" in prim else []), *(i for t in prim.get("targets", []) for i in t.values())}
    used |= {s["inverseBindMatrices"] for s in j.get("skins", []) if "inverseBindMatrices" in s}
    used |= {i for a in j.get("animations", []) for s in a["samplers"] for i in (s["input"], s["output"])}
    new_a = {old: k for k, old in enumerate(sorted(used))}
    j["accessors"] = [j["accessors"][i] for i in sorted(used)]
    views = []

    def seen(o):
        if isinstance(o, dict):
            if "bufferView" in o:
                views.append(o)
            for v in o.values():
                seen(v)
        elif isinstance(o, list):
            for v in o:
                seen(v)
    seen({k: v for k, v in j.items() if k != "bufferViews"})
    keep = sorted({o["bufferView"] for o in views})
    out, new_v, made = bytearray(), {}, []
    for i in keep:
        v = dict(j["bufferViews"][i])
        out += b"\0" * (-len(out) % 4)
        at = v.get("byteOffset", 0)
        new_v[i], v["byteOffset"] = len(made), len(out)
        out += blob[at:at + v["byteLength"]]
        made.append(v)
    for o in views:
        o["bufferView"] = new_v[o["bufferView"]]
    j["bufferViews"] = made
    for m in j.get("meshes", []):
        for prim in m["primitives"]:
            prim["attributes"] = {k: new_a[v] for k, v in prim["attributes"].items()}
            if "indices" in prim:
                prim["indices"] = new_a[prim["indices"]]
            for t in prim.get("targets", []):
                t.update({k: new_a[v] for k, v in t.items()})
    for s in j.get("skins", []):
        if "inverseBindMatrices" in s:
            s["inverseBindMatrices"] = new_a[s["inverseBindMatrices"]]
    for a in j.get("animations", []):
        for s in a["samplers"]:
            s["input"], s["output"] = new_a[s["input"]], new_a[s["output"]]
    return out


def read_clip(rig, anim, fine=4):
    """Plays a clip from the saved file at 120 samples a second, the way an engine would."""
    g, ch, known = rig.glb, {}, {}
    for c in anim["channels"]:
        sm = anim["samplers"][c["sampler"]]
        if sm["input"] not in known:
            known[sm["input"]] = g.floats(sm["input"])[:, 0]
        ch[c["target"]["node"], c["target"]["path"]] = sm["input"], g.floats(sm["output"])
    end = max(t[-1] for t in known.values())
    F = int(round(end * FPS)) * fine + 1
    now = np.linspace(0, end, F)
    p = Pose(rig, F)
    turn = {}                                                                 # bones with the same keys go together
    for k, n in enumerate(rig.ids):
        if (n, "rotation") in ch:
            turn.setdefault(ch[n, "rotation"][0], []).append(k)
    for keys, bones in turn.items():
        i, j, w = spot(known[keys], now)
        q = unit(np.stack([ch[rig.ids[k], "rotation"][1] for k in bones])[..., [3, 0, 1, 2]])
        M = from_quat(between(q[:, i], q[:, j], w))
        up = np.stack([rig.R[rig.parent[k]] if rig.parent[k] >= 0 else C @ rig.base[k][:3, :3] for k in bones])
        for k, m in zip(bones, up[:, None] @ M @ T(rig.R[bones])[:, None]):
            p.Q[rig.names[k]] = m
    k = rig.at["hips"]
    if (rig.ids[k], "translation") in ch:
        keys, v = ch[rig.ids[k], "translation"]
        v = np.stack([np.interp(now, known[keys], v[:, c]) for c in range(3)], -1)
        p.root = (v @ rig.base[k][:3, :3].T + rig.base[k][:3, 3]) @ C.T
    return p, now


def measure(body, anim, name, note, planted):
    """What was really written, played at 120 frames a second."""
    rig = body.r
    p, now = read_clip(rig, anim)
    out, n = {}, p.F
    if name not in ("Fall", "Lying", "Float", "Catch_Grip", "Climb"):
        sink = gap = slide = worst = 0
        for t in "LR":
            _, w, idx = body.under_shoe[t]
            firm = (w < .05) | (w > .95)                                      # the sole's crease stretches when the heel lifts, which is no slide
            v = p.skin(idx)
            low = v[..., 2].min(1)
            sink = max(sink, -low.min())
            g = v.copy()
            g[..., 1] -= note.get("speed_mps", 0) * now[:, None]
            if "turn_deg_per_s" in note:
                g = act(rz(note["turn_deg_per_s"] * now)[:, None], v)
            if planted and t in planted:
                on = np.repeat(planted[t], 4)[:n] if len(planted[t]) * 4 >= n else np.ones(n, bool)
                solid = np.array([on[max(0, i - 4):i + 5].all() for i in range(n)])
                gap = max(gap, low[solid].max(initial=0))
            touch = v[..., 2] < .0015
            for k in np.where(touch.any(0) & firm)[0]:
                for a, b in runs(touch[:, k]):
                    if b - a > 8:
                        slide = max(slide, np.linalg.norm(g[a:b, k, :2] - g[a, k, :2], axis=1).max())
                        worst = max(worst, np.linalg.norm(g[b - 1, k, :2] - g[a, k, :2]) / ((b - a) / 120))
        out["feet_cm"] = dict(sink=round(100 * max(sink, 0), 2), float=round(100 * gap, 2), slide=round(100 * slide, 2))
    some = np.arange(0, len(rig.V), 9)
    few = np.arange(0, n, 8)
    q = Pose(rig, len(few))
    q.Q, q.root = {k: v[few] for k, v in p.Q.items()}, p.root[few]
    hem = rig.hem()
    out["lowest_point_cm"] = round(100 * float(q.heights(some[~hem[some]]).min()), 2)
    ang = {}
    for t in "LR":
        P = {b: p.world(f"{b}_{t}")[1] for b in ("thigh", "shin", "foot", "upper_arm", "forearm", "hand")}
        ang.setdefault("knee", []).append(mv.bend(P["shin"] - P["thigh"], P["foot"] - P["shin"]))
        ang.setdefault("elbow", []).append(mv.bend(P["forearm"] - P["upper_arm"], P["hand"] - P["forearm"]))
        ang.setdefault("wrist", []).append(mv.bend(P["hand"] - P["forearm"], act(p.world(f"hand_{t}")[0], rig.along[t])))
    out["joints_deg"] = {k: [round(float(np.min(v))), round(float(np.max(v)))] for k, v in ang.items()}
    out["arm_in_body_cm"] = round(100 * max(0, float(rig.inside(p, rig.armpart, 0.0).max())), 1)
    D, at = p.all()
    step = np.linalg.norm(np.diff(at[::4], axis=0), axis=-1)
    out["fastest_joint_cm_per_frame"] = round(100 * float(step.max()), 1)
    jerk = np.linalg.norm(np.diff(at[::4], 2, axis=0), axis=-1).max(1)
    out["hardest_change_cm"] = round(100 * float(jerk.max()), 2)
    if name in LOOPS:
        out["loop_gap_cm"] = round(100 * float(np.linalg.norm(at[0] - at[-1], axis=-1).max()), 3)
        seam = np.linalg.norm((at[4] - at[0]) - (at[-1] - at[-5]), axis=-1).max()
        out["loop_jerk_cm"] = round(100 * float(seam), 2)
        out["loop_jerk_ratio"] = round(float(seam / max(jerk.max(), 1e-9)), 2)
    f = out.get("feet_cm", {})
    limit = mv.LIMITS
    out["check"] = [f"feet {k} {v} cm" for k, v in f.items() if v > (1 if k == "slide" else .5)] + [f"{k} {v}" for k, v in out["joints_deg"].items() if v[1] > limit[k][1]] \
        + [f"{-out['lowest_point_cm']} cm under the floor"] * (out["lowest_point_cm"] < (-1.6 if name in ("Lying", "Fall") else -.8) and name not in ("Float", "Catch_Grip", "Push_Off", "Land", "Climb")) \
        + ["arm in body"] * (out["arm_in_body_cm"] > 1.5) + ["loop jumps"] * (name in LOOPS and (out["loop_gap_cm"] > .05 or out["loop_jerk_ratio"] > 1.3 and out["loop_jerk_cm"] > .2))
    return out


def spared(values, step, kind):
    """Whether every step-th key is enough: a straight line between those left stays within a fiftieth of a degree, or a twentieth of a millimeter, of all the others."""
    at = np.arange(len(values))
    line = np.stack([np.interp(at, at[::step], values[::step, c]) for c in range(values.shape[1])], 1)
    if kind == "VEC4":
        line /= np.linalg.norm(line, axis=1, keepdims=True)
        return 2 * np.linalg.norm(line - values, axis=1).max() < math.radians(.02)
    return np.abs(line - values).max() < 5e-5


def build(source, target=None, species="human", settings=None, only=None):
    target = target or source
    side = os.path.splitext(source)[0] + ".movement.json"
    if isinstance(settings, str):
        with open(settings, encoding="utf-8") as f:
            settings = json.load(f)
    old = json.load(open(side, encoding="utf-8")) if os.path.exists(side) else {}
    if settings is None:
        settings = old.get("settings", {})
    if species not in CULTURE:
        raise SystemExit(f"retarget: no species {species}. There are: {', '.join(CULTURE)}")
    c = CULTURE[species]
    glb = Glb(source)
    j = glb.j
    mark = j["asset"].setdefault("extras", {}).get("movement", {})
    fixed = mark.get("fixed", {})
    s = {**mv.DEFAULTS, **settings}
    base = dict(s)
    s["stance_width"] *= c["stance"]                                          # movement.py's own clips follow the same table
    s["toe_out"] += c["toe_out"] - 6
    s["stoop"], s["head_pitch"] = s["stoop"] + c["stoop"], s["head_pitch"] + c["head"]
    s["arm_out"], s["finger_curl"] = s["arm_out"] + c["arm_out"], max(4, s["finger_curl"] + c["curl"])
    s["energy"], s["cadence"] = s["energy"] * max(c["life"], .2) ** .7, s["cadence"] * c["pace"]
    s["gesture"] = STYLE.get(species, s["gesture"])
    rig = mv.Rig(glb, s)
    rig.fix_weights(s["sole_fix"] and not fixed.get("sole"), 0 if fixed.get("hem") else s["hem_fix"])
    fixed = dict(sole=bool(s["sole_fix"] or fixed.get("sole")), hem=fixed.get("hem") or s["hem_fix"])
    rig.soles()
    rig.torso()
    lib = Library()
    body = Body(rig, s, c, lib, species)
    neutral = {**c, "stoop": 0, "head": 0}                                    # already in the settings
    body.c = neutral
    nodes = j["nodes"]
    for t, (off, M) in body.grip.items():                                     # the sockets sit in the closed fist
        k = rig.at[f"hand_{t}"]
        hand = rig.ids[k]
        size = np.linalg.norm(rig.P[k] - rig.P[rig.parent[k]]) / max(np.linalg.norm(nodes[hand].get("translation", [0, 0, 0])), 1e-9)
        q = to_quat((T(rig.R[k]) @ M)[None])[0]
        spot = dict(translation=[float(v) for v in rig.R[k].T @ off / size], rotation=[float(v) for v in q[[1, 2, 3, 0]]], scale=[float(1 / size)] * 3)
        here = next((i for i in nodes[hand].get("children", []) if nodes[i].get("name") == f"Hand_{t}"), None)
        if here is None:
            here = len(nodes)
            nodes.append(dict(name=f"Hand_{t}"))
            nodes[hand].setdefault("children", []).append(here)
        nodes[here].update(spot)
    names = [n for n in CLIPS + [n for n in EXTRAS if n in s.get("also", [])] if not only or n in only]
    anims = j.setdefault("animations", [])
    anims[:] = [a for a in anims if a["name"] not in names and not a["name"].endswith("_Original")]
    info = {} if not only else {k: v for k, v in old.get("clips", {}).items() if k in CLIPS + EXTRAS}
    planted = {}
    for name in names:
        p, note = body.make(name)
        planted[name] = note.pop("planted", None)
        note = {k: v for k, v in note.items() if k != "on_floor"}
        D, _ = p.all()
        anim, times = dict(name=name, channels=[], samplers=[], extras=dict(made_by="retarget.py", loop=name in LOOPS)), {}

        def channel(node, path, values, kind):
            still = np.abs(values - values[0]).max() < 1e-6
            step = p.F - 1 if still else next(k for k in (6, 5, 4, 3, 2, 1) if (p.F - 1) % k == 0 and (k == 1 or spared(values, k, kind)))
            values = values[::step]
            if step not in times:
                times[step] = glb.add(np.arange(0, p.F, step) / FPS, "SCALAR")
            anim["samplers"].append(dict(input=times[step], output=glb.add(values, kind), interpolation="LINEAR"))
            anim["channels"].append(dict(sampler=len(anim["samplers"]) - 1, target=dict(node=node, path=path)))

        for k, n in enumerate(rig.ids):
            pk = rig.parent[k]
            up = D[:, pk] @ rig.R[pk] if pk >= 0 else np.broadcast_to(C @ rig.base[k][:3, :3], (p.F, 3, 3))
            q = to_quat(T(up) @ D[:, k] @ rig.R[k])
            if name in LOOPS:
                q[-1] = q[0]
            flip = np.cumprod(np.r_[1, np.where(np.sum(q[1:] * q[:-1], -1) < 0, -1, 1)])
            channel(n, "rotation", (q * flip[:, None])[:, [1, 2, 3, 0]], "VEC4")
            if rig.names[k] == "hips":
                M = np.linalg.inv(rig.base[k])
                channel(n, "translation", (p.root @ C) @ M[:3, :3].T + M[:3, 3], "VEC3")
        anims.append(anim)
        info[name] = dict(length_s=round((p.F - 1) / FPS, 4), frames=p.F - 1, loops=name in LOOPS, **note)
        print("made", name, p.F, flush=True)
    order = {n: i for i, n in enumerate(CLIPS + EXTRAS)}
    anims.sort(key=lambda a: order.get(a["name"], -1))
    j["asset"]["extras"]["movement"] = dict(accessors=[0, -1], views=0, bytes=0, fixed=fixed)
    glb.bin = tidy(j, glb.bin)
    glb.save(target)

    done = Glb(target)
    body.r = rig2 = mv.Rig(done, s)
    rig2.torso()
    if np.array_equal(rig2.V, rig.V) and hasattr(rig, "_hem"):                # the same cloth
        rig2._hem = rig._hem
    print(f"\n{os.path.basename(target)} ({species})\n{'clip':11}{'sec':>5} {'m/s':>5} | {'sink':>5} {'float':>5} {'slide':>5} cm | {'loop gap':>8} {'jerk':>5} ratio | {'hardest':>7} | {'lowest':>6} | arm in | knee / elbow / wrist")
    for a in done.j["animations"]:
        n = a["name"]
        if n not in info or n not in names:
            continue
        m = info[n]["measured"] = measure(body, a, n, info[n], planted.get(n))
        f, d = m.get("feet_cm", {}), m["joints_deg"]
        print(f"{n:11}{info[n]['length_s']:5.2f} {info[n].get('speed_mps', 0):5.2f} | {f.get('sink', 0):5.2f} {f.get('float', 0):5.2f} {f.get('slide', 0):5.2f}    | {m.get('loop_gap_cm', 0):8.3f} {m.get('loop_jerk_cm', 0):5.2f} {m.get('loop_jerk_ratio', 0):5.2f} | "
              f"{m['hardest_change_cm']:7.2f} | {m['lowest_point_cm']:6.2f} | {m['arm_in_body_cm']:6.1f} | " + "  ".join(f"{d[k][0]}..{d[k][1]}" for k in ("knee", "elbow", "wrist")) + ("   CHECK " + "; ".join(m["check"]) if m["check"] else ""))
    with open(os.path.splitext(target)[0] + ".movement.json", "w", encoding="utf-8") as f:
        json.dump(dict(fps=FPS, forward="+Z in glTF, -Y in Blender", species=species, settings=settings, sole_weights_adjusted=fixed["sole"], hem_weights_adjusted=fixed["hem"],
                       other_clips=[a["name"] for a in anims if a["name"] not in info], clips={n: info[n] for n in CLIPS + EXTRAS if n in info}), f, indent=1)
    return info


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    opt = dict(a.split("=", 1) for a in args if "=" in a)
    glbs, sets = [a for a in args if a.endswith(".glb")], [a for a in args if a.endswith(".json")]
    if not glbs:
        raise SystemExit(__doc__)
    build(glbs[0], glbs[1] if len(glbs) > 1 else None, opt.get("species", "human"), sets[0] if sets else None, opt["only"].split(",") if "only" in opt else None)
    print("RETARGET OK", glbs[-1])
