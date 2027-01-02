"""Adds the twelve shared movement clips to any character .glb that uses the shared bone names.

    python run_blender.py movement.py <in.glb> <out.glb> [settings.json] [--only Walk,Run]
    from movement import build;  build("in.glb", "out.glb", {"stride": 1.1})        # same thing from a script

It edits the .glb directly with numpy, so the mesh, materials, skeleton and older clips stay exactly as they were, and
it finishes in under a minute. It writes <out>.movement.json beside the .glb: length, loop flag, ground speed, turn rate,
seat and console positions, foot contacts and all measurements. Run it on its own output as often as you like: it
replaces what it made before. An older clip that shares a name, such as Idle, is kept as Idle_Original.
Always run it last, after your own script has exported the character.

CLIPS   loops: Idle, Walk, Run, Turn_L, Turn_R, Console, Talk, Aim.   once: Sit, Stand_Up, Hit, Fall.
        30 fps, in place. Turn clips step on the spot while the game turns the character at `turn_deg_per_s`.
        Sit, Stand_Up, Hit and Fall start or end in the first pose of Idle. Sit ends exactly where Stand_Up starts.
        The character must face -Y in Blender (+Z in glTF) with its feet on the floor, in metres.

SETTINGS (all optional; 1.0 means "as a person of this build would"; lengths scale with your skeleton by themselves)
  stride, cadence            walking step length and step rate               run_stride, run_cadence   the same for Run
  bounce    1.0  how far the hips rise and fall                              sway        1.0  side to side weight shift
  hip_turn  1.0  hip rotation and drop at each step                          arm_swing   1.0
  stoop     0    degrees the upper back bends forward (about -5 to 35)       head_pitch  0    degrees, + looks down
  lean      0    extra degrees the whole body leans while walking, running   crouch      0    0 to 0.15: bent-knee posture
  stance_width 1.0  distance between the feet                                toe_out     6    degrees
  toe_off   48   degrees the heel lifts at push-off (reduce for flat feet)   heel_strike 18   degrees the toes lift at landing
  foot_lift 1.0  height of the swinging foot                                 elbow       14   degrees of bend at rest
  arm_out   7    least degrees the arms hang away from the body; it is raised by itself until they clear it
  finger_curl 18 degrees, relaxed                                            energy      1.0  liveliness of idling and gestures
  gesture   "open" | "precise" | "restrained" | "broad"                      gesture_size 1.0
  turn_deg  70   degrees turned in one Turn cycle
  seat_height     metres to the top of the seat (default: just under the knee)
  console_height  metres to the top of the controls (default 0.59 of eye height)
  console_seated  false; true makes Console a seated clip on the same seat as Sit
  aim_hands 2    1 leaves the other arm relaxed
  sole_fix  true makes the vertices of the shoe below the ankle follow the foot bone alone. Without it soles that are
            partly bound to the shin smear and sink. Only skin weights change, never shape.
  hem_fix   0    0 to 1: how closely the front of a coat below the hips follows the thighs. Use 0.9 for any coat;
            legs hidden under the coat then move with it, so they stop coming through. Leave 0 for tight clothing.
  fall_back 0    metres further behind the feet that Fall sits down; raise it when the hips or ankles bend too far
  greeting  false  true also makes Greeting: an open right hand raised beside the shoulder, with a nod
  manner    "plain" how somebody stands and what the hands do meanwhile: a name from MANNERS in retarget.py, which alone uses it
  also      []      clips only this person needs: names from EXTRAS in retarget.py
  bones     {"thigh_L": "LeftUpLeg", ...}  shared name to your name, for skeletons named differently
  fingers   extra finger bones that curl, as {"thumb_L": 0.5}: share of finger_curl. Bones called finger*, fingertip*,
            thumb*, index*, middle*, ring* and little* are found without help. Use a negative share if one curls the wrong way.
  extra     loose chains such as a tail, braid or scarf, root first:
            [{"bones": ["braid_1", "braid_2"], "stiffness": 0.3, "gravity": 1, "limit": 50, "wag": 0, "wag_axis": "z"}]
            stiffness 0 limp to 1 rigid; gravity 0 for a held tail, 1 for hair; limit = degrees a joint may bend;
            wag = degrees of sideways swing, once per loop.
  clips     {"Run": {"bounce": 1.4, "stoop": 10}}  any setting above, for one clip only

BONES   needed: hips, chest, head, and with _L/_R: upper_arm, forearm, hand, thigh, shin, foot.
        used when present: spine, neck, shoulder_, fingers_ or thumb/index/middle/ring/little_01 to _03. Others keep the pose they have in the file.

READING THE REPORT   sink: deepest sole point below the floor. float: gap under a planted foot. slide: drift of a planted
  sole point against the ground at the stated speed. in body: deepest arm point inside the torso (coat folds of a
  centimetre are normal). legs: smallest gap between the lower legs. stretch: longest edge growth of the skin.
  In Fall, sink is the deepest point of the body; a coat hem may
  fold through the floor for a third of a second while sitting (coat_hem_below_floor_cm in the JSON).
  hand roll: turn of the hand about the arm, 0 with the thumb forward on a hanging arm, + palm toward the back.
  The palm side is found from the thumb in the mesh. The saved file is then checked: fingers must curl toward the palm in
  every clip, thumbs are on top in Aim, palms are down on the console and the lap, and face the body when hanging.
  Anything marked CHECK needs a look. These numbers don't judge style: render the clips and watch them.
"""
import json
import math
import os
import struct
import sys

import numpy as np

FPS = 30
DIGITS = ("finger", "thumb", "index", "middle", "ring", "little")            # how the names of finger bones start
CLIPS = ["Idle", "Walk", "Run", "Turn_L", "Turn_R", "Sit", "Stand_Up", "Console", "Talk", "Aim", "Hit", "Fall"]
LOOPS = {"Idle", "Walk", "Run", "Turn_L", "Turn_R", "Console", "Talk", "Aim"}
DEFAULTS = dict(stride=1.0, cadence=1.0, run_stride=1.0, run_cadence=1.0, bounce=1.0, sway=1.0, hip_turn=1.0, arm_swing=1.0,
                stoop=0.0, head_pitch=0.0, lean=0.0, crouch=0.0, stance_width=1.0, toe_out=6.0, toe_off=48.0, heel_strike=18.0,
                foot_lift=1.0, elbow=14.0, arm_out=7.0, finger_curl=18.0, energy=1.0, gesture="open", gesture_size=1.0,
                turn_deg=70.0, seat_height=None, console_height=None, console_seated=False, aim_hands=2, sole_fix=True,
                hem_fix=0.0, greeting=False, fall_back=0.0, manner="plain", also=[], bones={}, fingers={}, extra=[], clips={})
LIMITS = dict(knee=(-2, 155), elbow=(-2, 150), ankle=(-35, 60), hip=(-40, 130), wrist=(0, 80), neck=(0, 65), hand_roll=(-100, 110))
C = np.array([[1., 0, 0], [0, 0, -1], [0, 1, 0]])            # glTF (Y up) to the working frame (Z up, facing -Y)
SIDE = {"L": 1.0, "R": -1.0}


# ================================================================ small maths, all of it on whole clips at once
def rot(axis, deg):
    a = np.radians(np.atleast_1d(np.asarray(deg, float)))
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a)[:, None, None] * K + (1 - np.cos(a))[:, None, None] * (K @ K)


rx, ry, rz = (lambda d: rot((1, 0, 0), d)), (lambda d: rot((0, 1, 0), d)), (lambda d: rot((0, 0, 1), d))
T = lambda m: np.swapaxes(m, -1, -2)
act = lambda m, v: np.einsum("...ij,...j->...i", m, v)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
euler = lambda yaw, pitch, roll: rz(yaw) @ rx(pitch) @ ry(roll)


def vec(x, y, z):
    return np.stack(np.broadcast_arrays(*(np.atleast_1d(np.asarray(c, float)) for c in (x, y, z))), -1)


def frame(along, side):
    """Right-handed frame whose first column is `along` and second is the part of `side` square to it."""
    a = unit(along)
    s = unit(side - a * np.sum(side * a, -1, keepdims=True))
    return np.stack([a, s, np.cross(a, s)], -1)


def to_quat(m):
    m = np.asarray(m)
    w = np.sqrt(np.maximum(0, 1 + m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2])) / 2
    x = np.sqrt(np.maximum(0, 1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2])) / 2
    y = np.sqrt(np.maximum(0, 1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2])) / 2
    z = np.sqrt(np.maximum(0, 1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2])) / 2
    cand = np.stack([
        np.stack([4 * w * w, m[..., 2, 1] - m[..., 1, 2], m[..., 0, 2] - m[..., 2, 0], m[..., 1, 0] - m[..., 0, 1]], -1),
        np.stack([m[..., 2, 1] - m[..., 1, 2], 4 * x * x, m[..., 0, 1] + m[..., 1, 0], m[..., 0, 2] + m[..., 2, 0]], -1),
        np.stack([m[..., 0, 2] - m[..., 2, 0], m[..., 0, 1] + m[..., 1, 0], 4 * y * y, m[..., 1, 2] + m[..., 2, 1]], -1),
        np.stack([m[..., 1, 0] - m[..., 0, 1], m[..., 0, 2] + m[..., 2, 0], m[..., 1, 2] + m[..., 2, 1], 4 * z * z], -1)], -2)
    best = np.argmax(np.stack([w, x, y, z], -1), -1)
    return unit(np.take_along_axis(cand, best[..., None, None], -2)[..., 0, :])          # w, x, y, z


def from_quat(q):
    w, x, y, z = np.moveaxis(unit(np.asarray(q, float)), -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1),
                     np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1),
                     np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)], -2)


def slerp(a, b, w):
    """Blend rotation matrices a to b by w (0 to 1 per frame)."""
    qa, qb = np.broadcast_arrays(to_quat(a), to_quat(b))
    d = np.sum(qa * qb, -1, keepdims=True)
    qb, d = np.where(d < 0, -qb, qb), np.clip(np.abs(d), 0, 1)
    th, w = np.arccos(d), np.asarray(w, float).reshape(-1, 1)
    s = np.sin(th)
    with np.errstate(divide="ignore", invalid="ignore"):
        ka, kb = np.where(s < 1e-5, 1 - w, np.sin((1 - w) * th) / s), np.where(s < 1e-5, w, np.sin(w * th) / s)
    return from_quat(ka * qa + kb * qb)


def smooth(t, a=0.0, b=1.0):
    u = np.clip((np.asarray(t, float) - a) / (b - a), 0, 1)
    return u * u * u * (u * (6 * u - 15) + 10)


def curve(keys, t, loop=False):
    """Smooth curve through (time, value) keys that never overshoots a key. value may be a tuple."""
    x = np.array([k[0] for k in keys], float)
    y = np.array([np.atleast_1d(k[1]) for k in keys], float)
    t = np.asarray(t, float)
    if loop:
        t = t % 1.0
        if x[-1] < 1:
            x, y = np.append(x, x[0] + 1), np.vstack([y, y[:1]])
        x = np.concatenate([x[-3:-1] - 1, x, x[1:3] + 1])
        y = np.concatenate([y[-3:-1], y, y[1:3]])
    h, d = np.diff(x)[:, None], np.diff(y, axis=0) / np.diff(x)[:, None]
    m = np.zeros_like(y)
    if len(x) > 2:
        w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        with np.errstate(divide="ignore", invalid="ignore"):
            mid = (w1 + w2) / (w1 / d[:-1] + w2 / d[1:])
        m[1:-1] = np.where(d[:-1] * d[1:] > 0, mid, 0)
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(x) - 2)
    u = np.clip((t - x[i]) / (x[i + 1] - x[i]), 0, 1)[:, None]
    hh = h[i]
    out = ((1 + 2 * u) * (1 - u) ** 2 * y[i] + u * (1 - u) ** 2 * hh * m[i] + u * u * (3 - 2 * u) * y[i + 1] + u * u * (u - 1) * hh * m[i + 1])
    return out[:, 0] if out.shape[1] == 1 else out


# ================================================================ the .glb file
TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Glb:
    def __init__(self, path):
        with open(path, "rb") as f:
            raw = f.read()
        n = struct.unpack_from("<I", raw, 12)[0]
        self.j = json.loads(raw[20:20 + n])
        at = 20 + n
        self.bin = bytearray(raw[at + 8:at + 8 + struct.unpack_from("<I", raw, at)[0]])

    def array(self, i):
        """A strided, writable view of one accessor."""
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        dt, w = np.dtype(TYPES[a["componentType"]]), WIDTH[a["type"]]
        return np.ndarray((a["count"], w), dt, self.bin, v.get("byteOffset", 0) + a.get("byteOffset", 0),
                          (v.get("byteStride") or dt.itemsize * w, dt.itemsize))

    def floats(self, i):
        a, arr = self.j["accessors"][i], self.array(i)
        return arr / np.iinfo(arr.dtype).max if a.get("normalized") else arr.astype(float)

    def add(self, arr, kind):
        arr = np.asarray(arr, np.float32)
        self.bin += b"\0" * (-len(self.bin) % 4)
        self.j["bufferViews"].append(dict(buffer=0, byteOffset=len(self.bin), byteLength=arr.nbytes))
        flat = arr.reshape(len(arr), -1)
        self.j["accessors"].append(dict(bufferView=len(self.j["bufferViews"]) - 1, componentType=5126, count=len(arr), type=kind,
                                        min=[float(v) for v in flat.min(0)], max=[float(v) for v in flat.max(0)]))
        self.bin += arr.tobytes()
        return len(self.j["accessors"]) - 1

    def save(self, path):
        self.bin += b"\0" * (-len(self.bin) % 4)
        self.j["buffers"][0]["byteLength"] = len(self.bin)
        text = json.dumps(self.j, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(self.bin)))
            f.write(struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(self.bin), b"BIN\0") + self.bin)


# ================================================================ measuring the character
class Rig:
    def __init__(self, glb, s):
        self.glb, j = glb, glb.j
        nodes = j["nodes"]
        up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
        alias = {v: k for k, v in s["bones"].items()}
        best = max(range(len(j["skins"])), key=lambda k: len(j["skins"][k]["joints"]))
        self.ids = j["skins"][best]["joints"]                 # node of each joint
        self.names = [alias.get(nodes[i]["name"], nodes[i]["name"]) for i in self.ids]
        self.at = {n: k for k, n in enumerate(self.names)}
        need = ["hips", "chest", "head"] + [f"{b}_{t}" for b in ("upper_arm", "forearm", "hand", "thigh", "shin", "foot") for t in "LR"]
        gone = [n for n in need if n not in self.at]
        if gone:
            raise SystemExit(f"movement: no bone called {gone}. Map them with \"bones\". This file has: {self.names}")
        ibm = glb.floats(j["skins"][best]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        world = np.linalg.inv(ibm)
        self.R = C @ np.stack([w[:3, :3] / np.linalg.norm(w[:3, :3], axis=0) for w in world])    # rest rotation, Z up
        self.P = (C @ world[:, :3, 3].T).T                                                       # rest position
        k_of = {n: k for k, n in enumerate(self.ids)}
        self.parent = []
        for n in self.ids:
            n = up.get(n)
            while n is not None and n not in k_of:
                n = up.get(n)
            self.parent.append(-1 if n is None else k_of[n])
        self.order = sorted(range(len(self.ids)), key=self._depth)
        self.default = {}                                    # rotation already in the file for bones left alone
        self.base = {}                                       # parent frame of root joints
        for k, n in enumerate(self.ids):
            q = nodes[n].get("rotation", [0, 0, 0, 1])
            local = from_quat([q[3], *q[:3]])
            p = self.parent[k]
            if p < 0:
                M = np.eye(4)
                M[:3, :3], M[:3, 3] = local, nodes[n].get("translation", [0, 0, 0])
                self.base[k] = world[k] @ np.linalg.inv(M)
            else:
                self.default[self.names[k]] = self.R[p] @ local @ self.R[k].T
        self._mesh(nodes, k_of)
        if self.V[self.main("foot_L")][:, 1].mean() > self.p("foot_L")[1]:
            raise SystemExit("movement: the character must face -Y in Blender (+Z in glTF)")
        self._proportions()

    def _depth(self, k):
        d = 0
        while self.parent[k] >= 0:
            k, d = self.parent[k], d + 1
        return d

    p = lambda self, name: self.P[self.at[name]]

    def _mesh(self, nodes, k_of):
        """Every skinned vertex at rest, with its joints and weights."""
        V, J, W, E, self.sources, base, seen, loose = [], [], [], [], [], 0, set(), []
        for n in nodes:
            if "mesh" not in n or "skin" not in n or n["mesh"] in seen:
                continue
            seen.add(n["mesh"])
            joints = np.array([k_of[i] for i in self.glb.j["skins"][n["skin"]]["joints"]])
            for prim in self.glb.j["meshes"][n["mesh"]]["primitives"]:
                a = prim["attributes"]
                if "WEIGHTS_1" in a:
                    raise SystemExit("movement: more than four bones per vertex. Limit it to four.")
                v = self.glb.floats(a["POSITION"]) @ C.T
                V.append(v), J.append(joints[self.glb.array(a["JOINTS_0"]).astype(int)]), W.append(self.glb.floats(a["WEIGHTS_0"]))
                loose.append(np.full(len(v), "trouser" in self.glb.j.get("materials", [{}])[prim.get("material", 0)].get("name", "").lower()))
                self.sources.append((a["JOINTS_0"], a["WEIGHTS_0"], joints, len(v)))
                tri = self.glb.array(prim["indices"]).astype(int).reshape(-1, 3)
                E.append(np.concatenate([tri[:, :2], tri[:, 1:]]) + base)
                base += len(v)
        self.V, self.J, self.W, self.E = np.concatenate(V), np.concatenate(J), np.concatenate(W), np.concatenate(E)
        self.loose = np.concatenate(loose)                    # trouser legs hang over the shoe and don't move with it
        self.W /= np.maximum(self.W.sum(1, keepdims=True), 1e-9)

    def weight(self, *names):
        return sum((self.W * (self.J == self.at[n])).sum(1) for n in names if n in self.at)

    def main(self, *names):
        return self.weight(*names) > .5

    def fix_weights(self, sole, hem):
        """Moves weight between bones already on a vertex: shin to foot in the shoe, hips to thigh in a coat hem."""
        J, W = self.J, self.W.copy()
        if sole:
            for t in "LR":
                foot, shin, h = self.at[f"foot_{t}"], self.at[f"shin_{t}"], self.p(f"foot_{t}")[2]
                share = 1 - smooth(self.V[:, 2], .55 * h, 1.05 * h)
                f_slot = np.where(J == foot, W, -1).argmax(1)
                has = (J == foot).any(1)
                empty = ~has & (W.min(1) <= 0)                                 # give an unused slot to the foot
                slot = np.where(has, f_slot, W.argmin(1))
                go = ~self.loose & (has | empty) & (share > 0) & ((J == shin) & (W > 0)).any(1)
                J[go, slot[go]] = foot
                take = np.where(J == shin, W, 0) * (share * go)[:, None]
                W -= take
                W[np.arange(len(W)), slot] += take.sum(1)
        if hem:
            top = self.p("thigh_L")[2]
            z = top / .94
            front = .35 + .65 * smooth(-self.V[:, 1], -.02 * z, .06 * z)      # knees push the front of a coat, not its back
            body, limb = (sum(np.where(J == self.at[n], W, 0).sum(1) for n in part if n in self.at) for part in (("hips", "spine", "chest"), ("thigh_L", "thigh_R", "shin_L", "shin_R")))
            coat = (body > .01) & (limb > .01) & (body + limb > .98) & (self.V[:, 2] < top)
            under = (limb > .98) & (body < .001) & (self.V[:, 2] < top + .1 * z)
            pull = hem * smooth(top - self.V[:, 2], -.01 * z, .10 * z) * front
            legs = (J == self.at["thigh_L"]) | (J == self.at["thigh_R"])
            now = np.where(legs, W, 0).sum(1)
            take = np.where(~legs, W, 0) * (pull * (now > 0) * (self.weight("hips", "spine", "chest") > 0))[:, None]
            W += np.where(legs, W, 0) / np.maximum(now, 1e-9)[:, None] * take.sum(1)[:, None] - take
            if coat.sum() > 20 and under.any():                                # legs move with the coat that hides them
                low = np.percentile(self.V[coat][:, 2], 2)
                share = hem * smooth(self.V[:, 2], low + .005 * z, low + .07 * z)
                full = np.zeros((len(W), len(self.names)))
                np.add.at(full, (np.arange(len(W))[:, None], J), W)
                cv, cw = self.V[coat], full[coat]
                for i in np.array_split(np.where(under & (share > 0))[0], 20):
                    if len(i):
                        near = ((self.V[i][:, None] - cv[None]) ** 2).sum(-1).argmin(1)
                        full[i] = full[i] * (1 - share[i])[:, None] + cw[near] * share[i][:, None]
                        J[i] = np.argsort(-full[i], 1)[:, :4]
                        W[i] = np.take_along_axis(full[i], J[i], 1)
                        W[i] /= W[i].sum(1, keepdims=True)
        self.W, at = W, 0
        for ji, wi, joints, n in self.sources:                                 # write back into the file, in place
            back = np.full(len(self.names), 0)
            back[joints] = np.arange(len(joints))
            self.glb.array(ji)[:] = back[J[at:at + n]]
            arr, part = self.glb.array(wi), W[at:at + n]
            arr[:] = part if arr.dtype == np.float32 else np.round(part * np.iinfo(arr.dtype).max)
            at += n

    def _proportions(self):
        P = self.p
        self.L1, self.L2 = np.linalg.norm(P("shin_L") - P("thigh_L")), np.linalg.norm(P("foot_L") - P("shin_L"))
        self.A1, self.A2 = np.linalg.norm(P("forearm_L") - P("upper_arm_L")), np.linalg.norm(P("hand_L") - P("forearm_L"))
        self.leg, self.arm = self.L1 + self.L2, self.A1 + self.A2
        self.hip_h, self.height = P("thigh_L")[2], self.V[:, 2].max()
        self.size = self.hip_h / .94                                          # 1.0 for the human officer
        self.eye = P("head")[2] + .45 * (self.V[self.main("head")][:, 2].max() - P("head")[2])
        self.dir, self.along, self.palm, self.thumb, self.tips = {}, {}, {}, {}, {}   # dir: along the arm, along: along the hand
        for t, s in SIDE.items():
            d = self.dir[t] = unit(P(f"hand_{t}") - P(f"upper_arm_{t}"))
            whole = f"middle_01_{t}" in self.at and f"thumb_03_{t}" in self.at       # whole fingers say themselves where the hand points
            a = self.along[t] = unit(P(f"middle_01_{t}") - P(f"hand_{t}")) if whole else d
            self.thumb[t], self.tips[t] = [np.where(self.weight(f"{f}_03_{t}") > .6)[0] for f in ("thumb", "middle")] if whole else self._hand(t, d)
            th = self.V[self.thumb[t]].mean(0) - P(f"hand_{t}")
            if whole:
                th = P(f"index_01_{t}") - P(f"little_01_{t}")
            th = unit(th - a * (th @ a))
            if th[1] < -.85:                                                  # straight ahead, give or take the modelling
                th = np.array([0, -1., 0])
            self.palm[t] = s * unit(np.cross(a, th))                          # a left hand's palm is fingers x thumb, a right one's the opposite
        v = self.V[self.main("thigh_L")]
        knee, hip = P("shin_L"), P("thigh_L")
        band = v[(v[:, 2] > knee[2] + .1 * self.L1) & (v[:, 2] < knee[2] + .45 * self.L1)]
        self.thigh_r = np.percentile(np.abs(band[:, 1] - knee[1]), 95) if len(band) else .08 * self.size
        legs = self.V[self.weight("thigh_L", "shin_L") > .6]
        self.thigh_front = []                    # how far the leg and its cloth reach forward of the bone, from hip (0) to knee (1)
        for k in np.linspace(0, 1, 11):
            c = hip + (knee - hip) * k
            near = legs[(np.abs(legs[:, 2] - c[2]) < .03 * self.size) & (np.abs(legs[:, 0] - c[0]) < .05 * self.size)]
            self.thigh_front.append(max(self.thigh_r, np.percentile(c[1] - near[:, 1], 97)) if len(near) else self.thigh_r)
        self.trunk = self.weight("hips", "spine", "chest") > .3
        self.armpart = np.where((self.weight(*[n for n in self.names if n.startswith(("forearm", "hand", *DIGITS))]) > .7))[0][::3]

    def _hand(self, t, d):
        """Thumb tip and fingertip vertices, found in the mesh: the thumb is what sticks out furthest beside the palm."""
        idx = np.where(self.weight(*[n for n in self.names if n.startswith(("hand", *DIGITS)) and n.endswith("_" + t)]) > .6)[0]
        v = self.V[idx] - self.p(f"hand_{t}")
        a = v @ d
        side = v - a[:, None] * d
        wide = np.where((a > .25 * a.max()) & (a < .7 * a.max()), np.linalg.norm(side, axis=1), 0)
        top = np.argsort(-wide)[:max(4, len(idx) // 60)]
        way = unit(side[wide.argmax()])
        if (side[top] @ way).min() < .5 * wide.max():                         # nothing stands out: both edges are as wide
            raise SystemExit(f"movement: cannot tell where the thumb of hand_{t} is")
        return idx[top], idx[a > .9 * a.max()]

    def hands_apart(self, pose):
        """Smallest distance between points of the two hands, in metres."""
        a, b = (pose.skin(np.where(self.weight(*[n for n in self.names if n.startswith(("hand", *DIGITS)) and n.endswith("_" + t)]) > .6)[0][::2])[::3] for t in "LR")
        best = 9.0
        for u, v in zip(a, b):
            if (np.maximum(u.min(0), v.min(0)) - np.minimum(u.max(0), v.max(0))).max() < .01:
                best = min(best, np.sqrt(((u[:, None] - v[None]) ** 2).sum(-1).min()))
        return best

    def hem(self):
        """Loose cloth hanging below the hips: shells of the mesh that no lower leg or arm belongs to."""
        if not hasattr(self, "_hem"):
            _, same = np.unique(np.round(self.V, 4), axis=0, return_inverse=True)
            same = same.ravel()
            a, b, shell = same[self.E[:, 0]], same[self.E[:, 1]], np.arange(same.max() + 1)
            for _ in range(400):                                              # neighbours agree on the lowest number
                old, low = shell.copy(), np.minimum(shell[a], shell[b])
                np.minimum.at(shell, a, low)
                np.minimum.at(shell, b, low)
                shell = shell[shell]
                if (shell == old).all():
                    break
            shell = shell[same]
            limb = self.weight(*(f"{n}_{t}" for n in ("shin", "foot", "forearm", "hand") for t in "LR")) > .5
            self._hem = ~np.isin(shell, np.unique(shell[limb])) & (self.V[:, 2] < self.hip_h - .10 * self.size)
        return self._hem

    # ---- rolling contact of each shoe
    def soles(self):
        self.sole, self.roll, self.inner = {}, {}, {}
        th = np.arange(-100, 130.01, .5)
        for t, s in SIDE.items():
            a = self.p(f"foot_{t}")
            keep = (self.weight(f"foot_{t}") > .97)
            low = keep & (self.V[:, 2] < a[2] * 1.05)
            if low.sum() < 8:
                raise SystemExit("movement: found no sole under the foot bones. Leave sole_fix on.")
            self.sole[t] = np.where(low)[0]
            v = self.V[np.where(keep)[0]] - a
            y = np.outer(np.cos(np.radians(th)), v[:, 1]) - np.outer(np.sin(np.radians(th)), v[:, 2])
            z = np.outer(np.sin(np.radians(th)), v[:, 1]) + np.outer(np.cos(np.radians(th)), v[:, 2])
            ay, mid = np.zeros(len(th)), int(np.argmin(np.abs(th)))
            for step in (1, -1):                              # roll without slipping: the touching point stays put
                i = mid
                while 0 <= i + step < len(th):
                    c = z[i + step].argmin()
                    ay[i + step] = ay[i] + y[i, c] - y[i + step, c]
                    i += step
            self.roll[t] = (th, ay, -z.min(1))
            low_leg = self.V[self.weight(f"foot_{t}", f"shin_{t}") > .9]
            self.inner[t] = np.max((a[0] - low_leg[:, 0]) * s)

    # ---- how far the torso reaches in every direction, at every height
    def torso(self):
        lo, hi = self.p("hips")[2] - .30 * self.size, self.p("upper_arm_L")[2] - .06 * self.size
        keep = self.trunk & (self.weight("upper_arm_L", "upper_arm_R", "forearm_L", "forearm_R", "head") < .02) & (self.V[:, 2] > lo) & (self.V[:, 2] < hi)
        v = self.V[keep]
        self.tz = np.arange(lo, hi, .025 * self.size)
        self.prof, self.cy = np.zeros((len(self.tz), 36)), np.zeros(len(self.tz))
        for i, z in enumerate(self.tz):
            b = v[np.abs(v[:, 2] - z) < .03 * self.size]
            if len(b) < 6:
                self.cy[i] = self.cy[i - 1] if i else 0
                continue
            self.cy[i] = (b[:, 1].min() + b[:, 1].max()) / 2
            r, a = np.hypot(b[:, 0], b[:, 1] - self.cy[i]), np.degrees(np.arctan2(b[:, 1] - self.cy[i], b[:, 0]))
            order = np.argsort(a)
            far = np.array([r[np.abs((a - c + 180) % 360 - 180) < 9].max(initial=0) for c in range(-175, 185, 10)])
            self.prof[i] = np.where(far > 0, far, np.interp(np.arange(-175, 185, 10), a[order], r[order], period=360))

    def inside(self, pose, idx):
        """How deep points of the mesh sit inside the torso: frames x points, metres, negative outside."""
        q, best = pose.skin(idx), None
        cuts = [("hips", -9, self.p("spine" if "spine" in self.at else "chest")[2])]
        if "spine" in self.at:
            cuts.append(("spine", self.p("spine")[2], self.p("chest")[2]))
        cuts.append(("chest", self.p("chest")[2], 9))
        for b, lo, hi in cuts:
            D, p = pose.world(b)
            v = act(T(D)[:, None], q - p[:, None]) + self.p(b)
            i = np.clip(np.round((v[..., 2] - self.tz[0]) / (self.tz[1] - self.tz[0])).astype(int), 0, len(self.tz) - 1)
            ok = (v[..., 2] >= max(lo, self.tz[0])) & (v[..., 2] < min(hi, self.tz[-1]))
            dy = v[..., 1] - self.cy[i]
            k = (np.degrees(np.arctan2(dy, v[..., 0])) + 180) / 10 - .5
            k0, u = np.floor(k).astype(int), k - np.floor(k)
            reach = self.prof[i, k0 % 36] * (1 - u) + self.prof[i, (k0 + 1) % 36] * u
            deep = np.where(ok, reach - np.hypot(v[..., 0], dy), -9)
            best = deep if best is None else np.maximum(best, deep)
        return best


# ================================================================ a pose for every frame of a clip
def swing(a, b):
    """The smallest turn that takes direction a to direction b."""
    v = np.cross(a, b)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + a @ b)


class Pose:
    """Q[bone]: rotation from rest inside its parent, in world axes, one matrix a frame. root: hips position."""

    def __init__(self, rig, F):
        self.rig, self.F, self.Q = rig, F, {}
        self.root = np.tile(rig.p("hips"), (F, 1))

    def q(self, name):
        if name in self.Q:
            return self.Q[name]
        return np.broadcast_to(self.rig.default.get(name, np.eye(3)), (self.F, 3, 3))

    def world(self, name):
        r, k = self.rig, self.rig.at[name]
        pk = r.parent[k]
        if name == "hips" or pk < 0:
            return self.q(name), (self.root if name == "hips" else np.tile(r.P[k], (self.F, 1)))
        D, p = self.world(r.names[pk])
        return D @ self.q(name), p + act(D, r.P[k] - r.P[pk])

    def above(self, name):
        pk = self.rig.parent[self.rig.at[name]]
        return self.world(self.rig.names[pk])[0] if pk >= 0 else np.broadcast_to(np.eye(3), (self.F, 3, 3))

    def aim(self, name, D):                                   # give a bone a world rotation
        if name in self.rig.at:
            self.Q[name] = T(self.above(name)) @ np.broadcast_to(D, (self.F, 3, 3))

    def turn(self, name, q):                                  # rotate a bone inside its parent
        if name in self.rig.at:
            self.Q[name] = np.broadcast_to(q, (self.F, 3, 3)) @ np.eye(3)

    def all(self):
        r, D, p = self.rig, [None] * len(self.rig.names), [None] * len(self.rig.names)
        for k in r.order:
            pk, n = r.parent[k], r.names[k]
            if n == "hips" or pk < 0:
                D[k], p[k] = self.q(n), self.root if n == "hips" else np.tile(r.P[k], (self.F, 1))
            else:
                D[k], p[k] = D[pk] @ self.q(n), p[pk] + act(D[pk], r.P[k] - r.P[pk])
        return np.stack(D, 1), np.stack(p, 1)

    def skin(self, idx):
        r = self.rig
        D, p = self.all()
        out = np.zeros((self.F, len(idx), 3))
        for c in range(4):
            j = r.J[idx, c]
            out += r.W[idx, c][None, :, None] * (np.einsum("fvij,vj->fvi", D[:, j], r.V[idx] - r.P[j]) + p[:, j])
        return out

    # ---- body parts
    def spine(self, hips, chest, head):
        """Each is (yaw, pitch, roll) in the world; bones between share the difference."""
        hips, chest, head = (np.stack(np.broadcast_arrays(*(np.broadcast_to(np.asarray(c, float), (self.F,)) for c in e))) for e in (hips, chest, head))
        self.Q["hips"] = euler(*hips)
        self.aim("spine", euler(*(.55 * hips + .45 * chest)))
        self.aim("chest", euler(*chest))
        self.aim("neck", euler(*(.55 * chest + .45 * head)))
        self.aim("head", euler(*head))
        self.pitch = chest[1]

    def two_bone(self, up, low, end, target, pole, flex_max):
        """Turns two bones so the third reaches target, bending toward pole. Returns the rest-to-posed rotations."""
        r = self.rig
        t0, s0 = r.p(low) - r.p(up), r.p(end) - r.p(low)
        a, b = np.linalg.norm(t0), np.linalg.norm(s0)
        start = self.world(up)[1]
        gap = target - start
        least = math.sqrt(a * a + b * b + 2 * a * b * math.cos(math.radians(flex_max)))
        full = np.linalg.norm(gap, axis=-1)
        L = np.clip(full, least, (a + b) * .9995)
        self.short = np.maximum(getattr(self, "short", 0), np.maximum(full - L, 0))
        line = unit(gap)
        hinge = unit(np.cross(np.broadcast_to(pole, line.shape), line))
        out = np.cross(line, hinge)
        co = np.clip((a * a + L * L - b * b) / (2 * a * L), -1, 1)[:, None]
        t1 = line * co + out * np.sqrt(1 - co * co)
        s1 = unit(line * L[:, None] - t1 * a)
        return hinge, t0, s0, t1, s1

    def leg(self, t, ankle, D_foot, knee_yaw):
        pole = act(rz(knee_yaw), np.array([0, -1., .8]))                      # knees point forward, or up when lying
        h, t0, s0, t1, s1 = self.two_bone(f"thigh_{t}", f"shin_{t}", f"foot_{t}", ankle, pole, 152)
        X = np.array([1., 0, 0])
        self.aim(f"thigh_{t}", frame(t1, h) @ T(frame(t0, X)))
        self.aim(f"shin_{t}", frame(s1, h) @ T(frame(s0, X)))
        self.aim(f"foot_{t}", D_foot)

    def foot(self, t, x, y, yaw=0.0, pitch=0.0, lift=0.0, knee=None):
        """Sets a shoe down with its ankle over (x, y) when flat; pitch rolls it over its own sole, + lifts the heel."""
        th, ay, az = self.rig.roll[t]
        pitch, yaw = np.broadcast_to(np.asarray(pitch, float), (self.F,)), np.broadcast_to(np.asarray(yaw, float), (self.F,))
        off = act(rz(yaw), vec(0, np.interp(pitch, th, ay), 0))
        self.leg(t, vec(x, y, np.interp(pitch, th, az) + lift) + off, rz(yaw) @ rx(pitch), yaw if knee is None else knee)

    def hang(self, t, forward, out, bend, inward=12.0, wrist=0.0):
        """Relaxed arm: degrees swung forward, held away from the body, bent at the elbow."""
        r, s = self.rig, SIDE[t]
        upper, fore = unit(r.p(f"forearm_{t}") - r.p(f"upper_arm_{t}")), unit(r.p(f"hand_{t}") - r.p(f"forearm_{t}"))
        bent = upper @ fore < .97                              # an arm made with a bent elbow is straightened first
        d = upper if bent else r.dir[t]
        rest = math.degrees(math.atan2(d[0] * s, -d[2]))
        upright = .85 * self.pitch                             # arms hang from gravity, not from a stooped back
        self.turn(f"upper_arm_{t}", rx(-np.asarray(forward, float) - upright) @ ry(s * (rest - np.asarray(out, float))) @ rot(d, s * np.asarray(inward, float)))
        h = np.cross([0, 1., 0], d)
        self.turn(f"forearm_{t}", rot(h, bend) @ (swing(fore, upper) if bent else np.eye(3)))
        self.turn(f"hand_{t}", rot(h, wrist) @ (swing(r.along[t], fore) if bent else np.eye(3)))

    def reach(self, t, wrist, point, palm, elbow, sleeve=.6):
        """Arm that puts the wrist at a place, fingers along `point`, palm facing `palm`, elbow toward `elbow`."""
        r = self.rig
        d, back = r.dir[t], np.array([0, 1., 0])
        h, t0, s0, t1, s1 = self.two_bone(f"upper_arm_{t}", f"forearm_{t}", f"hand_{t}", wrist, unit(np.asarray(elbow, float)), 148)
        h0 = np.cross(back, d)
        fore = frame(s1, h) @ T(frame(s0, h0))
        hand = frame(np.broadcast_to(point, s1.shape), np.broadcast_to(palm, s1.shape)) @ T(frame(r.along[t], r.palm[t]))
        q = to_quat(T(fore) @ hand)                            # share the wrist's roll with the sleeve
        q = np.where(q[:, :1] < 0, -q, q)
        roll = np.degrees(2 * np.arctan2(q[:, 1:] @ d, q[:, 0]))
        roll = (roll + 180) % 360 - 180
        twist = np.stack([rot(d, a)[0] for a in roll * sleeve])
        self.aim(f"upper_arm_{t}", frame(t1, h) @ T(frame(t0, h0)))
        self.aim(f"forearm_{t}", fore @ twist)
        self.aim(f"hand_{t}", hand)

    def curl(self, t, deg, s):
        r, ax = self.rig, np.cross(self.rig.along[t], self.rig.palm[t])
        shares = {f"fingers_{t}": 1.0}
        for n in r.names:
            if n.endswith(f"_{t}") and n not in shares and n.startswith(DIGITS):
                f, k = n.split("_")[0], n.split("_")[1]
                if k in ("01", "02", "03"):                                   # whole fingers: the little one curls most, as in a resting hand
                    shares[n] = {"thumb": (.15, .30, .45), "index": (.70, .95, .60), "middle": (.85, 1.05, .65), "ring": (.95, 1.12, .70)}.get(f, (1.05, 1.15, .72))[int(k) - 1]
                else:
                    shares[n] = .45 if f == "thumb" else 1.0
        shares.update({k: v for k, v in s["fingers"].items() if k.endswith(f"_{t}")})
        for n, k in shares.items():
            if n.startswith("thumb_0") and f"thumb_03_{t}" in r.at:           # the thumb folds across the palm
                along = unit(r.p(f"thumb_03_{t}") - r.p(f"thumb_01_{t}"))
                self.turn(n, rot(unit(np.cross(along, unit(r.palm[t] - .8 * unit(r.p(f"index_01_{t}") - r.p(f"little_01_{t}"))))), np.asarray(deg, float) * k))
                continue
            close = np.eye(3)
            if "_01_" in n and f"middle_01_{t}" in r.at:                      # fingers draw together as they curl
                f = unit(r.p(n.replace("_01_", "_02_")) - r.p(n))
                side = np.cross(r.palm[t], r.along[t])
                fan = np.degrees(np.arctan2(f @ side, f @ r.along[t]))
                close = rot(r.palm[t], -fan * np.clip(.35 + np.asarray(deg, float) / 90, 0, 1))
            self.turn(n, rot(ax, np.asarray(deg, float) * k) @ close)

    def mix(self, other, w, names):
        """Blend named bones toward another pose, w from 0 to 1 a frame."""
        for n in names:
            if n in self.rig.at:
                self.Q[n] = slerp(self.q(n), other.q(n), np.broadcast_to(w, (self.F,)))

    def copy(self):
        o = Pose(self.rig, self.F)
        o.Q, o.root, o.pitch = dict(self.Q), self.root.copy(), getattr(self, "pitch", 0)
        return o


ARM = lambda t, n=None: [f"shoulder_{t}", f"upper_arm_{t}", f"forearm_{t}", f"hand_{t}"] + [b for b in (n or []) if b.startswith(DIGITS) and b.endswith(f"_{t}")]


# ================================================================ the clips
class Mover:
    def __init__(self, rig, s):
        self.r, self.base = rig, s
        self.s = s
        r = rig
        self.hip_off = r.p("hips") - (r.p("thigh_L") + r.p("thigh_R")) / 2
        half = abs(r.p("foot_L")[0]) * s["stance_width"]
        self.half = max(half, max(r.inner.values()) + .012 * r.size)          # shoes never touch
        self.y0 = r.p("foot_L")[1]
        self.arm_out = s["arm_out"]
        for _ in range(16):                                                   # hang the arms clear of coat and hips
            p = self.stand(1)
            if r.inside(p, r.armpart).max() < -.006 * r.size:
                break
            self.arm_out += 2
        self.seat = s["seat_height"] or .90 * (r.p("shin_L")[2] - r.p("foot_L")[2]) + .55 * r.p("foot_L")[2]
        self.console = s["console_height"] or .59 * r.eye

    # ---- standing
    def trunk(self, p, hips=(0, 0, 0), chest=(0, 0, 0), head=(0, 0, 0)):
        s = self.s
        p.spine((hips[0], hips[1] + .15 * s["stoop"], hips[2]), (chest[0], chest[1] + s["stoop"], chest[2]),
                (head[0], head[1] + s["head_pitch"] + .12 * s["stoop"], head[2]))

    def stand_z(self):
        return self.r.hip_h - (.006 + self.s["crouch"]) * self.r.leg + self.hip_off[2]

    def feet_down(self, p, spread=0.0):
        for t, s in SIDE.items():
            p.foot(t, s * self.half * (1 + spread), self.y0, s * self.s["toe_out"])

    def arms_down(self, p, extra=0.0):
        for t in "LR":
            p.hang(t, 2, self.arm_out + extra, self.s["elbow"])
            p.curl(t, self.s["finger_curl"], self.s)

    def stand(self, F):
        p = Pose(self.r, F)
        self.trunk(p)
        p.root = np.tile([0, self.hip_off[1] + self.y0 * .3, self.stand_z()], (F, 1))
        self.feet_down(p)
        self.arms_down(p)
        return p

    def Idle(self):
        F, e = 121, self.s["energy"]
        u = np.arange(F) / (F - 1)
        a = 2 * math.pi * u
        breath, shift = (1 - np.cos(2 * a)) / 2, np.sin(a) + .25 * np.sin(2 * a)
        look = curve([(0, 0), (.12, 0), (.24, 9), (.42, 8), (.55, -2), (.66, -9), (.84, -7), (.95, 0)], u, True) * e
        p = Pose(self.r, F)
        w = .014 * self.r.size * self.s["sway"] * e
        self.trunk(p, (0, 0, -1.2 * shift * e), (.12 * look, -1.1 * breath * e, .9 * shift * e), (look, -.2 * breath, .4 * shift * e))
        p.root = vec(w * shift, self.hip_off[1] + self.y0 * .3, self.stand_z() - .004 * self.r.size * shift ** 2)
        self.feet_down(p)
        for t, s in SIDE.items():
            p.turn(f"shoulder_{t}", ry(-s * 1.8 * breath * e))
            p.hang(t, 2 + 1.5 * np.sin(a) * s * e, self.arm_out + 1.2 * breath * e, self.s["elbow"] + 2 * breath * e)
            p.curl(t, self.s["finger_curl"] + 4 * np.sin(a + s) * e, self.s)
        return p, {}

    # ---- walking, running
    def under(self, p, need, bob, rise=.993):
        """Highest hips that let both legs reach their feet in every frame, following the bob."""
        r, top = self.r, np.full(p.F, 9.0)
        p.root = np.zeros((p.F, 3)) + need["xy"]
        for t in "LR":
            j = p.world(f"thigh_{t}")[1]
            g = need[t] - j
            top = np.minimum(top, need[t][:, 2] + np.sqrt(np.maximum((r.leg * rise) ** 2 - g[:, 0] ** 2 - g[:, 1] ** 2, 0)) - j[:, 2])
        z = min((top - bob).min(), self.stand_z() + .01 * r.size)
        p.root[:, 2] = z + bob
        return z

    def gait(self, run):
        r, s = self.r, self.s
        k = "run_" if run else ""
        stride = (2.45 if run else 1.36) * r.hip_h * s[k + "stride"]
        cadence = (166 if run else 112) * math.sqrt(.94 / r.hip_h) * s[k + "cadence"]
        N = 2 * max(6, round(60 * FPS / cadence))
        duty = .36 if run else .62
        ph = np.arange(N + 1) / N
        c = lambda at, n=1: np.cos(2 * math.pi * n * (ph - at))
        he, to = s["heel_strike"], s["toe_off"]
        if run:
            keys = [(0, -.25 * he), (.06, 0), (.12, 0), (.24, .46 * to), (duty, 1.1 * to), (.50, 1.9 * to), (.66, 1.35 * to), (.84, 8), (.95, -.4 * he)]
        else:
            keys = [(0, -he), (.045, -.55 * he), (.10, 0), (.33, 0), (.48, .34 * to), (duty, to), (.70, .92 * to), (.82, .15 * to), (.93, -.95 * he)]
        lean = (9 if run else 2.5) + s["lean"]
        ht, sw, en = s["hip_turn"], s["sway"], s["arm_swing"]
        bob = -(.030 if run else .017) * r.size * s["bounce"] * c(.17 if run else .055, 2)
        width = self.half if s["stance_width"] > 1.05 else max(self.half * (.72 if run else .84), max(r.inner.values()) + .010 * r.size)
        p = Pose(r, N + 1)
        yaw, drop = (8 if run else 6) * ht, (4 if run else 3.6) * ht
        self.trunk(p, (-yaw * c(0), .5 * lean + 2, -drop * c(.2)), ((9 if run else 6) * ht * c(.02), lean, .45 * drop * c(.2)),
                   (.8 * c(.02), .35 * lean - (3 if run else 1), 0))
        hip_xy = vec((.010 if run else .019) * r.size * sw * c(.30 if not run else .18), self.hip_off[1] + self.y0 * .3, 0)

        def steps(mid):
            """Both feet, with the hips passing over the planted foot at phase `mid`."""
            feet, need = {}, {"xy": hip_xy}
            for t, sd in SIDE.items():
                f = (ph + (0 if t == "L" else .5)) % 1.0
                u = np.clip((f - duty) / (1 - duty), 0, 1)
                a, b, m = stride * (duty - mid), -stride * mid, stride * (1 - duty)
                swing = (1 + 2 * u) * (1 - u) ** 2 * a + u * (1 - u) ** 2 * m + u * u * (3 - 2 * u) * b + u * u * (u - 1) * m
                y = self.y0 + np.where(f < duty, stride * (f - mid), swing)
                pitch = curve(keys, f, True)
                bump = u ** 2 * (1 - u) ** (2.6 if run else 2) / (.0356 if run else .0625)
                lift = np.where(f < duty, 0, bump * (.21 if run else .022) * r.size * s["foot_lift"])
                toe = sd * s["toe_out"] * (.5 if run else .9)
                x = sd * (width + .012 * r.size * np.sin(math.pi * u) ** 2)   # swing foot clears the standing leg
                feet[t] = (x, y, toe, pitch, lift, sd * s["toe_out"] * .5)
                th, ay, az = r.roll[t]
                need[t] = vec(x, y, np.interp(pitch, th, az) + lift) + act(rz(np.full(N + 1, toe)), vec(0, np.interp(pitch, th, ay), 0))
            return feet, need

        best = -9                                                             # share the reach between front and back leg
        for part in np.arange(.24, .48, .02):
            now = steps(duty * part)
            if self.under(p, now[1], bob) > best + 1e-4:
                best, (feet, need) = self.under(p, now[1], bob), now
        self.under(p, need, bob)
        for t in "LR":
            p.foot(t, *feet[t])
        for t, sd in SIDE.items():
            at = .5 if t == "L" else 0.0                                      # each arm goes with the other leg
            swing = c(at + .02)
            p.turn(f"shoulder_{t}", rz(sd * (4 if run else 2) * en * swing))
            if run:
                p.hang(t, -6 + 36 * en * swing, self.arm_out + self.more + 5, 88 + 12 * en * swing, max(24 - 2 * self.more, 2))      # fists pass beside the hips, not through them
            else:
                p.hang(t, -5 + 21 * en * swing, self.arm_out + self.more, self.s["elbow"] + 1 + 8 * en * (1 + c(at + .06)), 14)
            p.curl(t, (62 if run else self.s["finger_curl"] + 6), s)
        contact = {t: [round(float(q), 3) for q in ((0 if t == "L" else .5), ((0 if t == "L" else .5) + duty) % 1)] for t in "LR"}
        return p, dict(speed_mps=round(stride / (N / FPS), 4), stride_m=round(stride, 4), steps_per_min=round(120 * FPS / N, 1), foot_contact=contact, duty=duty)

    def Walk(self):
        return self.gait(False)

    def Run(self):
        return self.gait(True)

    def turning(self, way):
        r, s = self.r, self.s
        N, duty = 2 * round(17 * math.sqrt(r.hip_h / .94) / s["cadence"]), .62
        ph = np.arange(N + 1) / N
        c = lambda at, n=1: np.cos(2 * math.pi * n * (ph - at))
        deg = s["turn_deg"]
        p = Pose(r, N + 1)
        self.trunk(p, (way * 3, 0, -2 * s["hip_turn"] * c(.3)), (way * 8, 1, 1.2 * c(.3)), (way * 16, 0, 0))
        feet, need = {}, {"xy": vec(.022 * r.size * s["sway"] * c(.31), self.hip_off[1] + self.y0 * .3, 0)}
        for t, sd in SIDE.items():
            f = (ph + (0 if t == "L" else .5)) % 1.0
            u = np.clip((f - duty) / (1 - duty), 0, 1)
            a, b, m = deg * duty / 2, -deg * duty / 2, deg * (1 - duty)
            ang = -way * np.where(f < duty, deg * (f - duty / 2),
                                  (1 + 2 * u) * (1 - u) ** 2 * a + u * (1 - u) ** 2 * m + u * u * (3 - 2 * u) * b + u * u * (u - 1) * m)
            pos = act(rz(ang), np.array([sd * self.half * 1.12, self.y0, 0]))
            pitch = curve([(0, -4), (.07, 0), (.46, 0), (duty, 16), (.72, 14), (.9, -4)], f, True)
            lift = np.where(f < duty, 0, 16 * u ** 2 * (1 - u) ** 2 * .035 * r.size * s["foot_lift"])
            toe = ang + sd * s["toe_out"]
            feet[t] = (pos[:, 0], pos[:, 1], toe, pitch, lift, .75 * toe)
            th, ay, az = r.roll[t]
            need[t] = pos + vec(0, 0, np.interp(pitch, th, az) + lift) + act(rz(toe), vec(0, np.interp(pitch, th, ay), 0))
        self.under(p, need, -.006 * r.size * s["bounce"] * c(.06, 2))
        for t, sd in SIDE.items():
            p.foot(t, *feet[t])
            swing = c(.5 if t == "L" else 0)
            p.hang(t, 2 + 6 * s["arm_swing"] * swing + way * sd * -4, self.arm_out + self.more + 2, s["elbow"] + 5 + 3 * swing)
            p.curl(t, s["finger_curl"], s)
        return p, dict(turn_deg_per_s=round(way * deg / (N / FPS), 3), turn_direction="left (counter-clockwise from above)" if way > 0 else "right (clockwise from above)", duty=duty)

    def Turn_L(self):
        return self.turning(1)

    def Turn_R(self):
        return self.turning(-1)

    # ---- sitting
    def seated_hips(self):
        r = self.r
        knee_y = self.y0 - .10 * r.L2                                         # shins lean back a little, feet flat
        z = self.seat + 1.12 * r.thigh_r + self.hip_off[2]
        knee_z = r.p("foot_L")[2] + r.L2 * .99
        drop = z - self.hip_off[2] - knee_z
        return np.array([0, knee_y + math.sqrt(max(r.L1 ** 2 - drop ** 2, .01)) + self.hip_off[1], z])

    def sunk(self, p, t):
        """How far the hand of a seated pose reaches below the top of the legs under it, metres."""
        r = self.r
        hand = r.weight(*[n for n in r.names if n.endswith(f"_{t}") and n.startswith(("hand", *DIGITS))]) > .7
        legs = r.weight("thigh_L", "thigh_R", "shin_L", "shin_R") > .5
        h, g = p.skin(np.where(hand)[0])[0], p.skin(np.where(legs)[0])[0]
        near = np.hypot(h[:, None, 0] - g[None, :, 0], h[:, None, 1] - g[None, :, 1]) < .012 * r.size
        top = np.where(near, g[None, :, 2], -9).max(1)
        return float(np.percentile(top - h[:, 2], 99))

    def lap(self, p, part, lift=None):
        """Hands resting on the thighs of the pose as it stands; part 0 is at the hip, 1 at the knee."""
        r = self.r
        for t, sd in SIDE.items():
            hip, knee = p.world(f"thigh_{t}")[1], p.world(f"shin_{t}")[1]
            along = unit(knee - hip)
            at = hip + along * r.L1 * np.reshape(part, (-1, 1))
            up = unit(np.cross(np.cross(along, [0, 0, 1.]), along))
            hand = np.linalg.norm(r.p(f"fingers_{t}") - r.p(f"hand_{t}")) if f"fingers_{t}" in r.at else .08 * r.size
            thick = np.reshape(np.interp(np.ravel(part), np.linspace(0, 1, 11), r.thigh_front), (-1, 1))
            wrist = at + up * (np.minimum(thick, 1.6 * r.thigh_r) + .030 * r.size) + vec(sd * .012 * r.size, 0, 0)
            wrist = wrist + up * (lift or {}).get(t, 0)
            p.reach(t, wrist, along * 1.0 + vec(-sd * .12, 0, -.10 - .1 * hand), -up + vec(-sd * .1, 0, 0), vec(sd * .75, .65, -.35))
            p.curl(t, 13, self.s)

    def sit_down(self, u, back):
        """u: 0 standing to 1 seated, already in time order of sitting down."""
        r, s, F = self.r, self.s, len(u)
        a, b = np.array([0, self.hip_off[1] + self.y0 * .3, self.stand_z()]), self.seated_hips()
        if back:                                                              # rising: lean far forward first, then lift
            lean = curve([(0, 0), (.18, 2), (.42, 30), (.64, 40), (.82, 14), (1, 2)], u)
            kz, ky = curve([(0, 0), (.10, .03), (.36, .47), (.60, .93), (.70, 1), (1, 1)], u), curve([(0, 0), (.12, .06), (.38, .55), (.60, .94), (.72, 1), (1, 1)], u)
        else:
            lean = curve([(0, 0), (.22, 13), (.50, 36), (.68, 33), (.86, 7), (1, 2)], u)
            kz, ky = curve([(0, 0), (.10, .03), (.40, .50), (.62, .94), (.70, 1), (1, 1)], u), curve([(0, 0), (.10, .07), (.36, .60), (.60, .97), (.70, 1), (1, 1)], u)
        p = Pose(r, F)
        self.trunk(p, (0, .62 * lean - 4 * smooth(u, .7, 1), 0), (0, lean, 0), (0, .45 * lean, 0))
        p.root = np.stack([np.zeros(F), a[1] + (b[1] - a[1]) * ky, a[2] + (b[2] - a[2]) * kz], -1)
        self.feet_down(p)
        self.arms_down(p)
        for t in "LR":
            reach_out = np.sin(math.pi * np.clip(u / .72, 0, 1)) ** 2
            p.hang(t, 2 + 24 * reach_out, self.arm_out + 5 * reach_out, s["elbow"] + 22 * reach_out)
        end = Pose(r, 1)                                                      # rest the hands in front of the belly
        self.trunk(end, (0, -2, 0), (0, 2, 0))
        end.root = b[None]
        self.feet_down(end)
        for part in np.arange(.60, 1.01, .05):
            self.lap(end, part)
            if r.inside(end, r.armpart).max() < .003:
                break
        lift = dict(L=0., R=0.)
        for _ in range(3):                                                    # out of the cloth, but touching it
            for t in "LR":
                lift[t] = float(np.clip(lift[t] + self.sunk(end, t) - .002, -.02, .06))
            self.lap(end, part, lift)
        print("hands on the lap: lifted cm", {t: round(100 * v, 1) for t, v in lift.items()}, "still sunk cm", {t: round(100 * self.sunk(end, t), 1) for t in "LR"})
        q = p.copy()
        self.lap(q, part + (.94 - min(part, .94)) * np.clip(lean / 30, 0, 1), lift)  # leaning over, they slide toward the knees
        w = smooth(u, .22, .62) if not back else smooth(u, .28, .60)
        for t in "LR":
            p.mix(q, w, ARM(t, r.names))
        return p, b

    def seat_note(self, b):
        return dict(seat_height_m=round(self.seat, 3), hips_xyz_m=dict(x=0, y_blender=round(float(b[1]), 3), z_blender=round(float(b[2]), 3)),
                    seat_front_edge_y_blender=round(float(b[1] - .62 * self.r.L1), 3), place="seat centre is behind the character's origin, toward +Y in Blender (-Z in glTF)")

    def Sit(self):
        F = round(48 / max(.6, self.s["energy"] ** .3)) + 1
        p, b = self.sit_down(np.arange(F) / (F - 1), False)
        return p, self.seat_note(b)

    def Stand_Up(self):
        F = round(45 / max(.6, self.s["energy"] ** .3)) + 1
        p, b = self.sit_down(1 - np.arange(F) / (F - 1), True)
        return p, self.seat_note(b)

    # ---- hands at work
    def Console(self):
        r, s, F = self.r, self.s, 145
        u, e = np.arange(F) / (F - 1), s["energy"]
        a = 2 * math.pi * u
        sit = s["console_seated"]
        top = min(self.console, self.seat + .36 * r.size) if sit and not s["console_height"] else self.console
        look = curve([(0, 24), (.30, 24), (.40, 4), (.55, 5), (.64, 23), (.9, 24)], u, True) * .8
        side = curve([(0, -5), (.18, 6), (.30, 5), (.42, -8), (.55, 7), (.66, 0), (.82, -6)], u, True)
        p = Pose(r, F)
        shift = np.sin(a)
        lean = 5 + 1.2 * np.sin(2 * a)
        self.trunk(p, (0, (-3 if sit else 2.5), 0 if sit else -1.2 * shift), (.25 * side, lean, .8 * shift), (side, look, 0))
        if sit:
            p.root = np.tile(self.seated_hips(), (F, 1))
        else:
            p.root = vec(.012 * r.size * shift * s["sway"], self.hip_off[1] + self.y0 * .3 + .01 * r.size, self.stand_z() - .004 * r.size)
        self.feet_down(p)
        sh = (p.world("upper_arm_L")[1] + p.world("upper_arm_R")[1]).mean(0) / 2
        want = math.sqrt(r.A1 ** 2 + r.A2 ** 2 + 2 * r.A1 * r.A2 * math.cos(math.radians(68)))
        belly = -(r.cy - r.prof[:, 8:10].mean(1))[np.abs(r.tz - min(top, r.tz[-1])).argmin()] if sit is False else .15 * r.size
        fwd = max(math.sqrt(max(want ** 2 - (sh[2] - top - .06 * r.size) ** 2, 0)), .20 * r.size)
        fwd = max(fwd, belly + .3 * r.A2) if not sit else fwd
        wy = sh[1] - fwd
        w = abs(r.p("upper_arm_L")[0])
        spots = {"L": [(0, (1.00, 0, 0)), (.16, (1.0, 0, 0)), (.23, (1.38, -.05, 0)), (.36, (1.38, -.05, 0)), (.46, (.72, -.02, 0)), (.62, (.72, -.02, 0)), (.72, (1.12, -.08, 0)), (.90, (1.12, -.08, 0))],
                 "R": [(0, (.80, -.06, 0)), (.08, (.80, -.06, 0)), (.17, (1.25, -.02, 0)), (.33, (1.25, -.02, 0)), (.42, (1.0, -.09, 0)), (.50, (1.0, -.09, 0)), (.60, (1.35, -.01, 0)), (.78, (1.35, -.01, 0)), (.88, (.80, -.06, 0))]}
        hands = {t: np.where(r.weight(*[n for n in r.names if n.startswith(("hand", *DIGITS)) and n.endswith("_" + t)]) > .7)[0] for t in "LR"}
        for t, sd in SIDE.items():
            pos = curve(spots[t], u, True)
            speed = np.linalg.norm(np.gradient(pos, axis=0), axis=1)
            travel = np.convolve(np.r_[speed[-5:-1], speed, speed[1:5]], np.ones(9) / 9, "valid") * 60
            tap = np.maximum(np.sin(2 * math.pi * u * 14 + (0 if t == "L" else 1.7)), 0) ** 2 * (1 - smooth(travel, .1, .6))
            height = np.zeros(F)
            for _ in range(3):                                                # rest the fingertips exactly on the controls
                wrist = vec(sd * w * (pos[:, 0] * .92 + .06), wy + pos[:, 1] * r.size, top + .06 * r.size + height)
                p.reach(t, wrist, vec(-sd * .22, -1, -.26), vec(-sd * .10, .10, -1), vec(sd * (.62 + .08 * self.more), .55, -.75))
                p.curl(t, 16 + 9 * tap * e, s)
                low = p.skin(hands[t])[..., 2].min(1)
                height += top + .003 + .022 * r.size * smooth(travel, .05, .8) + .012 * r.size * (1 - tap) - low
        return p, dict(console_height_m=round(float(top), 3), hands_y_blender=round(float(wy - .12 * r.size), 3), seated=bool(sit),
                       place="put the middle of the controls under the fingers, toward -Y in Blender (+Z in glTF)")

    def Talk(self):
        """Keys: time, then for each hand how far it is raised (0 hanging, 1 gesturing) and where, in arm lengths from the
        shoulder: outward, forward, down; and which way the palm faces: inward, up."""
        r, s, F = self.r, self.s, 151
        u, e, g = np.arange(F) / (F - 1), s["energy"], s["gesture_size"]
        style = {
            "open": dict(L=[(0, (0, .05, .50, .62, .9, .2)), (.10, (0, .05, .50, .62, .9, .2)), (.24, (1, .10, .56, .50, .55, .85)), (.36, (1, .30, .60, .48, .15, 1)), (.44, (1, .26, .58, .53, .2, 1)), (.60, (.9, .10, .52, .60, .8, .5)), (.74, (0, .05, .50, .62, .9, .2))],
                         R=[(0, (.0, .02, .50, .60, .9, .2)), (.06, (.0, .02, .50, .60, .9, .2)), (.20, (1, .08, .56, .48, .55, .85)), (.34, (1, .30, .60, .46, .15, 1)), (.42, (1, .25, .58, .52, .2, 1)), (.56, (1, .02, .62, .42, .9, .4)), (.64, (1, .06, .68, .50, .8, .6)), (.72, (1, .02, .62, .42, .9, .4)), (.80, (1, .08, .62, .50, .7, .6)), (.94, (0, .02, .50, .60, .9, .2))]),
            "precise": dict(L=[(0, (1, -.10, .46, .66, .5, .9)), (.5, (1, -.10, .46, .65, .5, .9))],
                            R=[(0, (1, .05, .52, .60, .9, .2)), (.14, (1, .02, .60, .40, 1, 0)), (.20, (1, .02, .62, .48, 1, 0)), (.26, (1, .02, .60, .40, 1, 0)), (.32, (1, .02, .62, .48, 1, 0)), (.48, (1, .16, .62, .44, .9, .2)), (.54, (1, .16, .64, .51, .9, .2)), (.70, (1, .05, .54, .58, .7, .6)), (.86, (1, .05, .52, .60, .9, .2))]),
            "restrained": dict(L=[(0, (1, -.15, .44, .80, .6, -.6)), (.5, (1, -.14, .45, .78, .6, -.6))],
                               R=[(0, (1, -.13, .52, .74, .6, -.6)), (.22, (1, -.13, .52, .74, .6, -.6)), (.34, (1, .02, .58, .62, .6, .6)), (.44, (1, .04, .58, .66, .5, .7)), (.58, (1, -.13, .52, .74, .6, -.6))]),
            "broad": dict(L=[(0, (0, .1, .45, .6, .8, .3)), (.12, (1, .1, .5, .45, .6, .6)), (.26, (1, .62, .50, .22, .3, .9)), (.38, (1, .55, .5, .34, .3, .9)), (.52, (1, .02, .56, .40, 1, .1)), (.66, (1, .05, .5, .55, .8, .4)), (.82, (0, .1, .45, .6, .8, .3))],
                          R=[(0, (0, .1, .45, .6, .8, .3)), (.10, (1, .1, .5, .45, .6, .6)), (.24, (1, .62, .50, .20, .3, .9)), (.36, (1, .55, .5, .32, .3, .9)), (.50, (1, .02, .60, .36, 1, .1)), (.58, (1, .05, .72, .16, .8, .2)), (.66, (1, .05, .62, .38, .8, .2)), (.74, (1, .05, .72, .18, .8, .2)), (.92, (0, .1, .45, .6, .8, .3))]),
        }[s["gesture"]]
        big = {"open": 1, "precise": .6, "restrained": .35, "broad": 1.7}[s["gesture"]] * e
        a = 2 * math.pi * u
        nod = curve([(0, 0), (.07, 3), (.12, 0), (.22, -3), (.34, 2), (.43, 6), (.50, 0), (.58, 5), (.64, 1), (.72, 6), (.80, 0), (.9, 1)], u, True) * min(big, 1.3)
        turn = curve([(0, 0), (.25, 7), (.45, 4), (.62, -7), (.80, -5)], u, True) * big
        shift = np.sin(a - .4) + math.sin(.4)
        p = Pose(r, F)
        self.trunk(p, (0, 0, -1.3 * shift * big), (.45 * turn, 1.5 + .25 * nod, 1.0 * shift * big), (turn, nod, 1.5 * np.sin(a) * big))
        p.root = vec(.014 * r.size * shift * s["sway"] * big, self.hip_off[1] + self.y0 * .3, self.stand_z() - .003 * r.size * shift ** 2)
        self.feet_down(p)
        self.arms_down(p)
        for t, sd in SIDE.items():
            k = curve([(x, np.array(v)) for x, v in style[t]], u, True)
            q = p.copy()
            D, sh = p.world("chest")[0], p.world(f"upper_arm_{t}")[1]
            L = r.arm * (.75 + .25 * g)
            off = vec(sd * (k[:, 1] * g + .012 * self.more), -k[:, 2] - self.belly(sh) - .02 * self.more, -k[:, 3] / (.5 + .5 * g))
            wrist = sh + act(rz(.45 * turn), off * L)
            flat = vec(-sd * k[:, 4], .15, k[:, 5])
            q.reach(t, wrist, vec(-sd * .38, -.90, .25 - .12 * k[:, 3]), flat, vec(sd * .45, .55, -1))
            q.curl(t, 20 + 14 * np.sin(3 * a + sd), s)
            p.mix(q, np.clip(k[:, 0], 0, 1), ARM(t, r.names))
        return p, dict(gesture=s["gesture"])

    def belly(self, shoulder):
        """Extra reach, in arm lengths, for bodies deeper than a person's."""
        r = self.r
        row = np.abs(r.tz - (r.p("chest")[2] - .10 * r.size)).argmin()
        return max(0, (r.prof[row, 8:10].mean() - r.cy[row]) - .125 * r.size) / r.arm

    def Aim(self):
        r, s, F = self.r, self.s, 91
        a = 2 * math.pi * np.arange(F) / (F - 1)
        two = s["aim_hands"] != 1
        p = Pose(r, F)
        breath, drift = np.sin(a), np.sin(2 * a + 1)
        self.trunk(p, (-14, 2, 0), (-7 if two else -20, 5 - .5 * breath, 0), (0, 3, 0))
        p.root = vec(-.004 * r.size, self.hip_off[1] + .01 * r.size, self.stand_z() - .055 * r.leg - .002 * r.size * breath)
        p.foot("L", self.half * 1.25, self.y0 - .15 * r.size, 4)
        p.foot("R", -self.half * 1.30, self.y0 + .15 * r.size, -30)
        self.arms_down(p, 4)
        chest = (p.world("upper_arm_L")[1] + p.world("upper_arm_R")[1]) / 2
        z = .62 * chest[:, 2] + .38 * r.eye * (1 - .055 * r.leg / r.eye) + .0015 * breath
        reach = .90 * r.arm
        x = -.015 * r.size if two else -.55 * abs(r.p("upper_arm_L")[0])
        sh = p.world("upper_arm_R")[1]
        y = sh[:, 1] - np.sqrt(np.maximum(reach ** 2 - (x - sh[:, 0]) ** 2 - (z - sh[:, 2]) ** 2, .01))
        p.turn("shoulder_R", rz(-8) @ ry(-4))
        p.reach("R", vec(x + .001 * drift, y, z), vec(.03, -1, -.02), vec(1, 0, 0), vec(-.75, .1, -.7))
        k = np.linalg.norm(r.V[r.tips["R"]].mean(0) - r.p("hand_R")) / .176       # hand length against the human officer's
        p.curl("R", 82, s)
        if two:                                                               # the left palm meets the right fingertips, its fingers wrap in front
            p.turn("shoulder_L", rz(8) @ ry(4))
            p.reach("L", vec(x + (.086 if "middle_01_L" in r.at else .108) * k + .001 * drift, y - .034 * k, z - .026 * k), vec(0, -1, .02), vec(-1, 0, .10), vec(.75, .1, -.7))
            p.curl("L", 62, s)
        return p, dict(aim_height_m=round(float(z.mean()), 3), two_hands=two, aim_point_xyz_blender=[round(float(v), 3) for v in (x + .029 * k, (y - .072 * k).mean(), z.mean())])

    def Greeting(self):
        """The open right hand rises beside the shoulder, palm forward, with a small nod, and settles again."""
        r, s, F = self.r, self.s, 91
        t = np.arange(F) / FPS
        up = smooth(t, .12, .78) * (1 - smooth(t, 1.95, 2.85))
        lag = smooth(t, .20, .95) * (1 - smooth(t, 1.90, 2.70))
        p = self.stand(F)
        nod = curve([(0, 0), (.9, 0), (1.18, 9), (1.55, 0), (3, 0)], t)
        self.trunk(p, (0, 0, .6 * up), (2.5 * up, 1.0 * up + .3 * nod, 0), (-2.5 * up, nod - 1.5 * up, 2.5 * lag))
        self.feet_down(p)
        self.arms_down(p)
        q = p.copy()
        sh = p.world("upper_arm_R")[1]
        sway = .010 * np.sin(2 * math.pi * 1.1 * (t - .9)) * lag
        wrist = sh + vec(-.36 * r.arm - sway, -.40 * r.arm, .13 * r.arm)
        q.turn("shoulder_R", ry(-3))
        q.reach("R", wrist, vec(-.10 - sway * 3, -.06, 1), vec(.12, -1, -.04), vec(-.55, .35, -1))
        q.curl("R", 6, s)
        p.mix(q, up, ["shoulder_R", "upper_arm_R", "forearm_R"])
        p.mix(q, lag, [n for n in ARM("R", r.names) if n not in ("shoulder_R", "upper_arm_R", "forearm_R")])
        return p, {}

    # ---- taking damage
    def Hit(self):
        r, s, F = self.r, self.s, 31
        t = np.arange(F) / FPS
        end = 1 - smooth(t, .55, 1.0)
        ring = lambda lag, rate, fade: np.where(t > lag, np.sin(np.minimum((t - lag) * rate, 40)) * np.exp(-(t - lag) * fade), 0) * end * s["energy"] ** .5
        jolt, late, head = ring(0, 9, 3.2) * 1.5, ring(.03, 8, 3.0) * 1.5, ring(.045, 11, 3.4) * 1.5
        p = Pose(r, F)
        self.trunk(p, (5 * late, 7 * late, 0), (14 * jolt, -13 * jolt, -4 * jolt), (6 * head, 13 * head - 5 * jolt, 5 * head))
        dip = np.maximum(late, 0) * .5 + .5 * smooth(t, 0, .16) * end
        p.root = vec(-.012 * r.size * late, self.hip_off[1] + self.y0 * .3 + .055 * r.size * late, self.stand_z() - .045 * r.size * dip)
        self.feet_down(p)
        for tag, sd in SIDE.items():
            k = np.maximum(late, -.2)
            p.turn(f"shoulder_{tag}", ry(-sd * 6 * jolt) @ rz(sd * 5 * jolt))
            p.hang(tag, 2 + (16 if tag == "L" else 30) * k, self.arm_out + 14 * np.maximum(late, 0) + self.more * smooth(t, 0, .12) * end, s["elbow"] + (34 if tag == "L" else 52) * np.maximum(late, 0), 16)
            p.curl(tag, s["finger_curl"] + 24 * jolt * (jolt > 0), s)
        return p, {}

    def Fall(self):
        """Knees give way, the body sits down hard behind its feet and rolls onto its back."""
        r, s, F = self.r, self.s, 66
        u = np.arange(F) / FPS
        p = Pose(r, F)
        pitch_h = curve([(0, 0), (.20, 8), (.48, -8), (.64, -26), (.78, -38), (.92, -62), (1.06, -87), (1.18, -90), (2.2, -90)], u)
        pitch_c = curve([(0, 0), (.14, -7), (.36, 14), (.62, 18), (.80, -10), (1.00, -66), (1.14, -89), (1.24, -86), (1.36, -89), (2.2, -89)], u)
        pitch_n = curve([(0, 0), (.12, -14), (.36, 24), (.64, 34), (.84, 8), (1.04, -46), (1.20, -90), (1.31, -80), (1.44, -88), (2.2, -88)], u)
        roll = curve([(0, 0), (.4, 4), (.8, 5), (1.3, 0), (2.2, 0)], u)
        stoop = s["stoop"] * (1 - smooth(u, .6, 1.15))
        tilt = curve([(0, 0), (1.05, 0), (1.45, 16), (2.2, 18)], u)            # the head rolls to one side
        a = np.array([self.hip_off[1] + self.y0 * .3, self.stand_z()])
        y = curve([(0, a[0]), (.18, a[0] + .02 * r.size), (.72, a[0] + .88 * r.L1 + (.08 + s["fall_back"]) * r.size), (1.1, a[0] + .95 * r.L1 + (.10 + s["fall_back"]) * r.size), (2.2, a[0] + .95 * r.L1 + (.10 + s["fall_back"]) * r.size)], u)
        drop = curve([(0, a[1]), (.12, a[1] - .012 * r.size), (.70, .03 * r.size), (.8, -.3), (2.2, -.3)], u)
        hem = r.hem()
        body = np.where((r.weight("hips", "spine", "chest", "thigh_L", "thigh_R") > .9) & (r.V[:, 2] > r.hip_h - .12 * r.size) & ~hem)[0]
        hem = np.where(hem)[0][::2]
        skull = np.where(r.weight("head") > .6)[0][::2]

        def torso(lift):
            hips = euler(0, pitch_h + .15 * stoop, roll)
            p.spine((0, pitch_h + .15 * stoop, roll), (0, pitch_c + stoop, -roll), (0, 0, 0))
            p.Q["hips"] = hips
            nod = pitch_n + lift + .12 * stoop
            p.aim("neck", euler(0, .55 * (pitch_c + stoop) + .45 * nod, 0))
            p.aim("head", rx(nod) @ rz(tilt))
        def legs():
            for t, sd in SIDE.items():
                lag = 0 if t == "L" else .10
                d = smooth(u, .66 + lag, 1.36 + lag)
                yaw = sd * (s["toe_out"] + (26 if t == "L" else 34) * d)
                hip = p.world(f"thigh_{t}")[1]
                far = r.leg * (.994 if t == "L" else .978)
                goal_y = hip[:, 1] - np.sqrt(np.maximum(far ** 2 - (hip[:, 2] - .07 * r.size) ** 2, .01))
                x = sd * (self.half * (1 - d) + (self.half + (.07 if t == "L" else .16) * r.size) * d)
                yy = self.y0 * (1 - d) + goal_y * d
                pitch = curve([(0, 0), (.30, 0), (.58, 9 if t == "L" else 15), (.80 + lag, -6), (1.4 + lag, -54), (2.2, -56)], u)
                p.foot(t, x, yy, yaw, pitch, .028 * r.size * np.sin(math.pi * d) ** 2, yaw * .9)

        torso(0)
        p.root = vec(0, y, np.maximum(drop, .12 * r.size))
        for _ in range(4):                                                    # the seat touches the floor in the pose the legs leave it in
            legs()
            floor = p.root[:, 2] - p.skin(body)[..., 2].min(1)
            if len(hem):                                                      # a hanging coat folds under, then lies flat
                floor += np.maximum(p.root[:, 2] - p.skin(hem)[..., 2].min(1) - floor, 0) * smooth(u, .85, 1.12)
            land = int(np.argmax(floor > drop)) or F - 1
            hop = np.zeros(F)
            hop[land + 1:land + 6] = .012 * r.size * np.sin(math.pi * np.arange(1, 6) / 6)
            p.root[:, 2] = np.maximum(drop, floor + hop)
        legs()
        lift = np.full(F, 0.0)
        for _ in range(40):                                                   # tip the head until it just meets the floor
            low = p.skin(skull)[..., 2].min(1)
            if low.min() > 0:
                break
            lift += np.where(low < 0, 1.5, 0)
            torso(np.convolve(np.pad(lift, 2, "edge"), np.ones(5) / 5, "valid"))
        for t, sd in SIDE.items():
            fling = curve([(0, 0), (.16, .5), (.45, 1), (.8, .9), (1.1, .5), (2.2, .4)], u)
            p.hang(t, 2 + 46 * fling, self.arm_out + (26 + self.more) * fling, s["elbow"] + 40 * fling)
            p.curl(t, s["finger_curl"] + 10 * fling, s)
            q, sh = p.copy(), p.world(f"upper_arm_{t}")[1]
            ang = math.radians(max(38 if t == "L" else 56, self.arm_out + 14) + 2 * self.more)
            thick = {k: r.V[r.main(f"{k}_{t}")] for k in ("hand",)}
            z = .058 * r.size
            low_arm = np.where(r.weight(*[n for n in r.names if n.endswith("_" + t) and n.startswith(("forearm", "hand", *DIGITS, "upper_arm"))]) > .8)[0][::2]
            base = np.full(F, z)
            for _ in range(4):
                flat = np.sqrt(np.maximum((.95 * r.arm) ** 2 - (sh[:, 2] - base) ** 2, .01))
                wrist = vec(sh[:, 0] + sd * flat * math.sin(ang), sh[:, 1] - flat * math.cos(ang), base)
                q.reach(t, wrist, unit(vec(sd * math.sin(ang * .8), -math.cos(ang * .8), -.02)), vec(-sd * .25, 0, -1) if t == "L" else vec(-sd * .3, 0, 1), vec(sd * .9, .3, .25) if t == "L" else vec(-sd * .5, -.8, .2))
                q.curl(t, 24, s)
                p_low = q.skin(low_arm)[..., 2].min(1)
                base = np.maximum(base - np.minimum(p_low, 0) * 1.05, z)
            w = smooth(u, .74 + (.06 if t == "R" else 0), 1.24 + (.08 if t == "R" else 0))
            p.mix(q, w, ARM(t, r.names))
            for _ in range(12):                                               # hold the arm up while it is still falling
                sink = -p.skin(low_arm)[..., 2].min(1)
                if sink.max() < .002:
                    break
                up = np.degrees(np.maximum(sink, 0) / r.arm) * 1.3
                up = np.maximum.reduce([np.r_[up[k:], np.zeros(k)] * f for k, f in ((0, 1), (1, .7), (2, .4))] + [np.r_[np.zeros(k), up[:-k]] * f for k, f in ((1, .7), (2, .4))])
                p.aim(f"upper_arm_{t}", rx(-up) @ p.world(f"upper_arm_{t}")[0])
        every = np.arange(0, len(r.V), 2)                                     # shoes and hems stay above the floor while the legs fold
        lift = np.maximum(-p.skin(every)[..., 2].min(1), 0)
        lift = np.maximum.reduce([lift, np.r_[lift[1:], 0] * .7, np.r_[0, lift[:-1]] * .7])
        p.root[:, 2] += lift
        return p, dict(lands_at_s=round(land / FPS, 2), ends="lying on the back, head toward +Y in Blender (-Z in glTF)")

    # ---- tails, braids, scarves
    def chains(self, p, loop, speed):
        r = self.r
        for ch in self.s["extra"]:
            bones = [b for b in ch["bones"] if b in r.at]
            if len(bones) != len(ch["bones"]):
                print(f"movement: skipped missing bones in extra chain {ch['bones']}")
            if not bones:
                continue
            stiff, grav, limit = ch.get("stiffness", .3), ch.get("gravity", 1.0), ch.get("limit", 50)
            tips = []
            for i, b in enumerate(bones):                                     # a bone's tip is the next joint, or the end of its skin
                v = r.V[r.main(b)]
                if i + 1 < len(bones):
                    tips.append(r.p(bones[i + 1]))
                elif len(v):
                    out = r.p(b) - (r.p(bones[i - 1]) if i else r.P[r.parent[r.at[b]]])
                    tips.append(v[np.argsort((v - r.p(b)) @ unit(out))[-max(3, len(v) // 20):]].mean(0))
                else:
                    tips.append(r.p(b) + (r.p(b) - r.p(bones[i - 1]) if i else np.array([0, .1, 0])))
            sub, n = 8, p.F - 1
            Dp, pp = p.above(bones[0]), p.world(bones[0])[1]
            phase = 2 * math.pi * np.arange(p.F) / max(n, 1)
            rest = [unit(tips[i] - r.p(b)) for i, b in enumerate(bones)]
            size = [np.linalg.norm(tips[i] - r.p(b)) for i, b in enumerate(bones)]
            frames = {b: np.zeros((p.F, 3, 3)) for b in bones}
            tip = vel = None
            wind = np.array([0, speed, 0])
            total = (5 * n if loop else n) * sub
            for k in range(-FPS * sub if not loop else 0, total + 1):         # settle first, then record
                f = (k / sub) % n if loop and k < total else max(k / sub, 0)
                if loop and k == total:
                    f = n
                i0 = min(int(f), n - 1)
                w = f - i0
                base_D, base_p = Dp[i0] if w == 0 else slerp(Dp[i0:i0 + 1], Dp[i0 + 1:i0 + 2], [w])[0], pp[i0] * (1 - w) + pp[i0 + 1] * w
                new, D, at, dt = [], base_D, base_p, 1 / FPS / sub
                for i in range(len(bones)):
                    wag = ch.get("wag", 0) * math.sin(phase[i0] + (phase[1]) * w - i * .7)
                    aim = D @ rot((0, 0, 1) if ch.get("wag_axis", "z") == "z" else (1, 0, 0), wag)[0] @ rest[i]
                    if tip is None or len(tip) <= i:
                        now, v = at + aim * size[i], np.zeros(3)
                    else:
                        K = 40 + 900 * stiff ** 2
                        force = K * (at + aim * size[i] * 1.0 - tip[i]) * (stiff + .05) + np.array([0, 0, -9.8 * grav]) - (4 + 10 * stiff) * (vel[i] - wind * .12)
                        v = vel[i] + force * dt
                        now = tip[i] + v * dt
                    d = unit(now - at)
                    ang = math.degrees(math.acos(np.clip(d @ aim, -1, 1)))
                    if ang > limit:
                        ax = np.cross(aim, d)
                        d = rot(ax, limit)[0] @ aim if np.linalg.norm(ax) > 1e-6 else aim
                    if ch.get("clear", True) and i >= 0:                       # stay outside the back
                        d = self._outside(p, i0, at, d, size[i])
                    now = at + d * size[i]
                    if now[2] < .045 * r.size:
                        now[2] = .045 * r.size
                        d = unit(now - at)
                    v = (now - tip[i]) / dt if tip is not None and len(tip) > i else np.zeros(3)
                    v *= min(1, 6 / max(np.linalg.norm(v), 1e-6))
                    ax, fromv = np.cross(D @ rest[i], d), D @ rest[i]
                    turn = rot(ax, math.degrees(math.atan2(np.linalg.norm(ax), fromv @ d)))[0] if np.linalg.norm(ax) > 1e-7 else np.eye(3)
                    D2 = turn @ D
                    if k >= 0 and k % sub == 0 and (not loop or k >= total - n * sub):
                        frames[bones[i]][(k // sub) - (4 * n if loop else 0)] = D.T @ D2
                    new.append((now, v))
                    D, at = D2, at + D2 @ (tips[i] - r.p(bones[i]))
                tip, vel = [a for a, _ in new], [b for _, b in new]
            for b in bones:
                if loop:                                                      # close what little gap is left
                    q = frames[b]
                    w = smooth(np.arange(p.F), n - max(8, n // 4), n)
                    q = q @ slerp(np.broadcast_to(np.eye(3), q.shape), T(q[-1:]) @ q[:1], w)
                    frames[b] = q
                p.Q[b] = frames[b]

    def _outside(self, p, f, at, d, size):
        r = self.r
        if not hasattr(p, "_chest"):
            p._chest = p.world("chest"), p.world("hips")
        for (D, o), name in zip(p._chest, ("chest", "hips")):
            for _ in range(4):
                q = D[f].T @ (at + d * size - o[f]) + r.p(name)
                if (q[2] < r.p("chest")[2]) == (name == "chest") or not r.tz[0] < q[2] < r.tz[-1] + .05:
                    break
                i = min(int((q[2] - r.tz[0]) / (r.tz[1] - r.tz[0])), len(r.tz) - 1)
                k = int((math.degrees(math.atan2(q[1] - r.cy[i], q[0])) + 180) / 10) % 36
                deep = r.prof[i, k] + .03 * r.size - math.hypot(q[0], q[1] - r.cy[i])
                if deep <= 0:
                    break
                d = unit(d * size + D[f] @ np.array([0, 1., 0]) * deep)
        return d

    def make(self, name):
        self.s = {**self.base, **self.base["clips"].get(name, {})}
        self.more = 0
        best = None
        for _ in range(9):                                                    # open the arms until they clear the body
            p, note = getattr(self, name)()
            if name not in ("Walk", "Run", "Turn_L", "Turn_R", "Talk", "Console", "Hit", "Fall"):
                break
            deep = max(0, self.r.inside(p, self.r.armpart).max() - (.008 if name == "Fall" else .002))
            if name == "Talk":
                deep = max(deep, .003 * self.r.size - self.r.hands_apart(p))
            if best is None or deep < best[0] - .002 or deep <= 0:            # if nothing clears, the least opening that helped
                best = deep, p, note
            if deep <= 0:
                break
            self.more += 2
        if best:
            _, p, note = best
        if self.s["extra"]:
            self.chains(p, name in LOOPS, note.get("speed_mps", 0))
        self.s = self.base
        return p, note


# ================================================================ measuring the finished file
def read_clip(rig, anim, fine=4):
    """Plays a clip from the saved file at 120 samples a second, the way an engine would."""
    g, ch = rig.glb, {}
    for c in anim["channels"]:
        sm = anim["samplers"][c["sampler"]]
        ch[c["target"]["node"], c["target"]["path"]] = g.floats(sm["input"])[:, 0], g.floats(sm["output"])
    end = max(t[-1] for t, _ in ch.values())
    F = int(round(end * FPS)) * fine + 1
    now = np.linspace(0, end, F)
    p = Pose(rig, F)
    for k, n in enumerate(rig.ids):
        if (n, "rotation") in ch:
            t, q = ch[n, "rotation"]
            i = np.clip(np.searchsorted(t, now, side="right") - 1, 0, max(len(t) - 2, 0))
            j = np.minimum(i + 1, len(t) - 1)
            w = np.clip((now - t[i]) / np.maximum(t[j] - t[i], 1e-9), 0, 1)
            m = slerp(from_quat(q[i][:, [3, 0, 1, 2]]), from_quat(q[j][:, [3, 0, 1, 2]]), w)
            up = rig.R[rig.parent[k]] if rig.parent[k] >= 0 else C @ rig.base[k][:3, :3]
            p.Q[rig.names[k]] = up @ m @ rig.R[k].T
        if rig.names[k] == "hips" and (n, "translation") in ch:
            t, v = ch[n, "translation"]
            v = np.stack([np.interp(now, t, v[:, c]) for c in range(3)], -1)
            p.root = (v @ rig.base[k][:3, :3].T + rig.base[k][:3, 3]) @ C.T
    return p, now


def bend(a, b):
    return np.degrees(np.arccos(np.clip(np.sum(unit(a) * unit(b), -1), -1, 1)))


def measure(rig, anim, name, note):
    p, now = read_clip(rig, anim)
    out, P = {}, {b: p.world(b)[1] for b in rig.names}
    N = p.F - 1
    # ---- soles against the floor
    sink = lift = slide = 0
    if name not in ("Fall",):
        for t in "LR":
            v = p.skin(rig.sole[t])
            low = v[..., 2].min(1)
            sink = max(sink, -low.min())
            f = (np.arange(p.F) / N + (0 if t == "L" else .5)) % 1
            planted = f < note["duty"] - .004 if "duty" in note else np.ones(p.F, bool)
            if name in ("Walk", "Run", "Turn_L", "Turn_R") and t == "L":
                planted[-1] = False                                           # the last sample is the first of the next step
            lift = max(lift, low[planted].max())
            g = v.copy()                                                      # as seen from the ground
            g[..., 1] -= note.get("speed_mps", 0) * now[:, None]
            if "turn_deg_per_s" in note:
                g = act(rz(note["turn_deg_per_s"] * now)[:, None], v)
            touch = (v[..., 2] < .0015) & planted[:, None]
            for k in np.where(touch.any(0))[0]:                               # drift of every sole point while it touches
                runs = np.split(np.where(touch[:, k])[0], np.where(np.diff(np.where(touch[:, k])[0]) > 1)[0] + 1)
                for run in runs:
                    if len(run) > 2:
                        slide = max(slide, np.linalg.norm(g[run, k, :2] - g[run[0], k, :2], axis=1).max())
        out["feet_cm"] = dict(sink=round(100 * sink, 2), float=round(100 * lift, 2), slide=round(100 * slide, 2))
    else:
        hem = rig.hem()
        out["floor_cm"] = dict(deepest_point_below_floor=round(-100 * p.skin(np.where(~hem)[0][::2])[..., 2].min(), 2))
        if hem.any():
            out["coat_hem_below_floor_cm"] = round(-100 * p.skin(np.where(hem)[0][::2])[..., 2].min(), 1)
    # ---- joints
    ang = {}
    for t in "LR":
        th, sh = P[f"shin_{t}"] - P[f"thigh_{t}"], P[f"foot_{t}"] - P[f"shin_{t}"]
        Dt, Ds, Df, Dh = (p.world(f"{b}_{t}")[0] if b != "hips" else p.world("hips")[0] for b in ("thigh", "shin", "foot", "hips"))
        pitch = lambda m: np.degrees(np.arctan2(m[:, 2, 1], m[:, 1, 1]))
        h = act(Dt, np.array([1., 0, 0]))
        knee = np.degrees(np.arctan2(np.sum(np.cross(th, sh) * h, -1), np.sum(th * sh, -1)))
        ang.setdefault("knee", []).append(knee)
        ang.setdefault("ankle", []).append(pitch(T(Ds) @ Df))
        fwd = act(T(Dh), unit(th))
        ang.setdefault("hip", []).append(np.degrees(np.arctan2(-fwd[:, 1], -fwd[:, 2])))
        ua, fa = P[f"forearm_{t}"] - P[f"upper_arm_{t}"], P[f"hand_{t}"] - P[f"forearm_{t}"]
        ang.setdefault("elbow", []).append(bend(ua, fa))
        hd = act(p.world(f"hand_{t}")[0], rig.along[t])
        ang.setdefault("wrist", []).append(bend(fa, hd))
    # ---- hands, judged by where the thumb and the fingertips really are, not by what the clips asked for
    hands, roll = {}, []
    for t, sd in SIDE.items():
        d, D = rig.dir[t], p.world(f"hand_{t}")[0]
        w = P[f"hand_{t}"]
        whole = f"middle_01_{t}" in rig.at                                     # the hand's own upper edge, wherever the thumb is folded
        th = act(D, rig.p(f"index_01_{t}") - rig.p(f"little_01_{t}")) if whole else p.skin(rig.thumb[t]).mean(1) - w
        fingers = act(D, rig.along[t])
        th = unit(th - fingers * np.sum(th * fingers, -1, keepdims=True))
        palm = sd * np.cross(fingers, th)
        flat = w + act(D, rig.V[rig.tips[t]].mean(0) - rig.p(f"hand_{t}"))    # where the tips would be on a flat hand
        tips = p.skin(rig.tips[t]).mean(1)
        hands[t] = dict(thumb=th, palm=palm, fingers=fingers, curl=np.sum((tips - (w if whole and name == "Aim" else flat)) * palm, -1))    # a fist brings the tips back over the palm
        for m in (T(p.world(f"upper_arm_{t}")[0]) @ D,):                      # turn of the hand about the arm: 0 is thumb forward
            q = to_quat(m)
            roll.append((np.degrees(2 * np.arctan2(q[:, 1:] @ d, q[:, 0])) * sd + 180) % 360 - 180)
    ang["hand_roll"] = roll
    ang["neck"] = [bend(act(p.world("chest")[0], np.array([0, 0, 1.])), act(p.world("head")[0], np.array([0, 0, 1.])))]
    out["joints_deg"] = {k: [round(float(np.min(v))), round(float(np.max(v)))] for k, v in ang.items()}
    wrong = []
    for t, h in hands.items():
        out.setdefault("hands", {})[t] = dict(thumb_up=[round(float(f(h["thumb"][:, 2])), 2) for f in (np.min, np.max)],
                                              palm_down=[round(float(f(-h["palm"][:, 2])), 2) for f in (np.min, np.max)],
                                              palm_inward=[round(float(f(-SIDE[t] * h["palm"][:, 0])), 2) for f in (np.min, np.max)],
                                              fingertips_toward_palm_cm=[round(100 * float(f(h["curl"])), 1) for f in (np.min, np.max)])
        if h["curl"].min() < -.002 * rig.size:
            wrong.append(f"fingers of {t} bend backwards")
        if name == "Aim" and (t == "R" or note.get("two_hands")) and h["thumb"][:, 2].min() < .7:
            wrong.append(f"thumb of {t} is not on top")
        if name == "Console" and -h["palm"][:, 2].max() < .7:
            wrong.append(f"palm of {t} is not down")
        if (name == "Sit" and -h["palm"][-1, 2] < .5) or (name == "Stand_Up" and -h["palm"][0, 2] < .5):
            wrong.append(f"palm of {t} is not on the lap")
        if name in ("Idle", "Walk", "Turn_L", "Turn_R") and (-SIDE[t] * h["palm"][:, 0]).min() < .3:
            wrong.append(f"palm of {t} does not face the body")
    if name == "Talk" and rig.hands_apart(p) < .0015 * rig.size:
        wrong.append("hands go through each other")
    # ---- body
    deep = rig.inside(p, rig.armpart)
    out["arm_in_body_cm"] = round(100 * max(0, float(deep.max())), 1)
    pts = {}
    for t in "LR":
        k, a = P[f"shin_{t}"], P[f"foot_{t}"]
        w = np.linspace(.15, 1, 8)[None, :, None]
        toe = a + act(p.world(f"foot_{t}")[0], rig.V[rig.sole[t]][rig.V[rig.sole[t]][:, 1].argmin()] - rig.p(f"foot_{t}"))
        pts[t] = np.concatenate([k[:, None] * (1 - w) + a[:, None] * w, a[:, None] * (1 - w) + toe[:, None] * w], 1)
    gap = np.linalg.norm(pts["L"][:, :, None] - pts["R"][:, None], axis=-1).min((1, 2))
    out["leg_gap_cm"] = round(100 * float((gap - 2 * .85 * max(rig.inner.values())).min()), 1)
    some = np.arange(0, p.F, 8)
    q = Pose(rig, len(some))
    q.Q, q.root = {k: v[some] for k, v in p.Q.items()}, p.root[some]
    e = rig.E[::5]
    base = np.linalg.norm(rig.V[e[:, 0]] - rig.V[e[:, 1]], axis=1)
    use = base > .004 * rig.size
    e, base = e[use], base[use]
    worst = max(np.percentile(np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) / base, 99.8) for v in q.skin(np.arange(len(rig.V))))
    out["stretch"] = round(float(worst), 2)
    if name in LOOPS:
        few = np.arange(0, len(rig.V), 23)
        v = p.skin(few)
        step = np.linalg.norm(np.diff(v[::4], axis=0), axis=-1).max(1)
        out["seam_cm"] = round(100 * float(np.linalg.norm(v[0] - v[-1], axis=-1).max()), 3)
        acc = np.linalg.norm(np.diff(np.concatenate([v[::4], v[4:9:4]]), 2, axis=0), axis=-1).max(1)
        out["seam_jerk_ratio"] = round(float(acc[-2:].max() / max(np.max(acc[:-2]), 1e-9)), 2)
        out["seam_jerk_cm"] = round(100 * float(acc[-2:].max()), 3)
        out["fastest_cm_per_frame"] = round(100 * float(step.max()), 1)
    flags = [f"{k} {v}" for k, v in out["joints_deg"].items() if v[0] < LIMITS[k][0] or v[1] > LIMITS[k][1]]
    flags += [f"feet {k} {v} cm" for k, v in out.get("feet_cm", {}).items() if v > 1]
    flags += [f"below floor {v} cm" for v in out.get("floor_cm", {}).values() if v > 1.5]
    flags += [f"arm {out['arm_in_body_cm']} cm inside the body"] * (out["arm_in_body_cm"] > 1.5)
    flags += [f"legs overlap {-out['leg_gap_cm']} cm"] * (out["leg_gap_cm"] < -.5 and name != "Fall")
    flags += ["loop seam"] * (out.get("seam_cm", 0) > .05 or (out.get("seam_jerk_ratio", 0) > 1.5 and out["seam_jerk_cm"] > .25))
    out["check"] = flags + wrong
    return out


# ================================================================ putting it together
def build(source, target, settings=None, only=None):
    if isinstance(settings, str):
        with open(settings, encoding="utf-8") as f:
            settings = json.load(f)
    settings = settings or {}
    wrong = [k for k in [*settings, *(k for c in settings.get("clips", {}).values() for k in c)] if k not in DEFAULTS]
    wrong += [c for c in settings.get("clips", {}) if c not in CLIPS]
    if wrong:
        raise SystemExit(f"movement: unknown settings {wrong}")
    s = {**DEFAULTS, **settings}
    glb = Glb(source)
    j = glb.j
    mark = j["asset"].setdefault("extras", {}).pop("movement", None)
    if mark:                                                                  # our own earlier work goes first
        j["animations"] = [a for a in j["animations"] if a.get("extras", {}).get("made_by") != "movement.py"]
        used = [x for a in j["animations"] for sm in a["samplers"] for x in (sm["input"], sm["output"])]
        if len(j["accessors"]) == mark["accessors"][1] and max(used, default=0) < mark["accessors"][0]:
            del j["accessors"][mark["accessors"][0]:], j["bufferViews"][mark["views"]:], glb.bin[mark["bytes"]:]
    rig = Rig(glb, s)
    fixed = mark["fixed"] if mark else {}
    rig.fix_weights(s["sole_fix"] and not fixed.get("sole"), 0 if fixed.get("hem") else s["hem_fix"])
    fixed = dict(sole=bool(s["sole_fix"] or fixed.get("sole")), hem=fixed.get("hem") or s["hem_fix"])
    rig.soles()
    rig.torso()
    mover = Mover(rig, s)
    names = [c for c in CLIPS + ["Greeting"] * s["greeting"] if not only or c in only]
    anims = j.setdefault("animations", [])
    for a in anims:
        if a["name"] in names:
            a["name"] += "_Original"
    start = (len(j["accessors"]), len(j["bufferViews"]), len(glb.bin))
    info = {}
    for name in names:
        p, note = mover.make(name)
        D, _ = p.all()
        times = {}
        anim = dict(name=name, channels=[], samplers=[], extras=dict(made_by="movement.py", loop=name in LOOPS))

        def channel(node, path, values, kind):
            still = np.abs(values - values[0]).max() < 1e-6
            values = values[[0, -1]] if still else values
            if still not in times:
                times[still] = glb.add((np.array([0, p.F - 1]) if still else np.arange(p.F)) / FPS, "SCALAR")
            anim["samplers"].append(dict(input=times[still], output=glb.add(values, kind), interpolation="LINEAR"))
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
                if pk >= 0:
                    raise SystemExit("movement: hips must be the root bone")
                M = np.linalg.inv(rig.base[k])
                channel(n, "translation", (p.root @ C) @ M[:3, :3].T + M[:3, 3], "VEC3")
        anims.append(anim)
        info[name] = dict(length_s=round((p.F - 1) / FPS, 4), frames=p.F - 1, loops=name in LOOPS, **note)
        if np.max(getattr(p, "short", 0)) > .002 * rig.size:
            print(f"movement: {name}: a limb falls {100 * np.max(p.short):.1f} cm short of its target")
    j["asset"]["extras"]["movement"] = dict(accessors=[start[0], len(j["accessors"])], views=start[1], bytes=start[2], fixed=fixed)
    glb.save(target)

    done = Glb(target)                                                        # measure what was really written
    rig2 = Rig(done, s)
    rig2.soles()
    rig2.torso()
    print(f"\n{os.path.basename(target)}: hips {rig.hip_h:.2f} m, arms hang {mover.arm_out:.0f} deg out, feet {200 * mover.half:.0f} cm apart")
    print(f"{'clip':9} {'sec':>5} {'m/s':>5} | {'sink':>5} {'float':>5} {'slide':>5} cm | {'in body':>7} {'legs':>5} cm | stretch | knee / elbow / ankle / hip / wrist / hand roll, degrees")
    for a in done.j["animations"]:
        if a["name"] in info and a.get("extras", {}).get("made_by") == "movement.py":
            m = measure(rig2, a, a["name"], info[a["name"]])
            info[a["name"]]["measured"] = m
            f, jd = m.get("feet_cm", {}), m["joints_deg"]
            floor = m.get("floor_cm", {}).get("deepest_point_below_floor")
            print(f"{a['name']:9} {info[a['name']]['length_s']:5.2f} {info[a['name']].get('speed_mps', 0):5.2f} | "
                  f"{f.get('sink', floor):5.2f} {f.get('float', 0):5.2f} {f.get('slide', 0):5.2f}    | {m['arm_in_body_cm']:7.1f} {m['leg_gap_cm']:5.1f}    | {m['stretch']:7.2f} | "
                  + "  ".join(f"{jd[k][0]}..{jd[k][1]}" for k in ("knee", "elbow", "ankle", "hip", "wrist", "hand_roll")) + ("   CHECK " + "; ".join(m["check"]) if m["check"] else ""))
    side = os.path.splitext(target)[0] + ".movement.json"
    with open(side, "w", encoding="utf-8") as f:
        json.dump(dict(fps=FPS, forward="+Z in glTF, -Y in Blender", settings=settings, sole_weights_adjusted=fixed["sole"], hem_weights_adjusted=fixed["hem"],
                       other_clips=[a["name"] for a in anims if a["name"] not in info], clips=info), f, indent=1)
    return info


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    only = None
    if "--only" in args:
        i = args.index("--only")
        only = args[i + 1].split(",")
        del args[i:i + 2]
    if len(args) < 2:
        raise SystemExit("usage: python run_blender.py movement.py <in.glb> <out.glb> [settings.json] [--only Walk,Run]")
    build(args[0], args[1], args[2] if len(args) > 2 else None, only)
    print("MOVEMENT OK", args[1])
