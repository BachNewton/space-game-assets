"""Adds the hand-made clips to the humanoid bodies, then the twelve shared ones. Plain Python with numpy, no Blender.

    python clips.py [tender_crew likewise_eva ...]
Reads raw/<name>.glb, writes <name>.glb and <name>.movement.json.

Greeting, Docked (loop, the Tender in its alcove), Seated (loop; continues from the end of Sit), Work and EVA_Work (kneeling with Fitall, loops), EVA_Float,
EVA_Walk (loops), EVA_Reach, Visor_Close, and for the
Tender's face Blink, Face_Glad, Face_Worried, Voice_Open (silent at the start, loudest at the end: set its time from the
loudness of the voice) and Voice_Talk (a loop of made-up speech). Face and visor clips move only their own bones, and no body clip touches
those bones, so a game can play them over anything.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import movement as mv
from movement import FPS, SIDE, Pose, act, curve, rx, ry, rz, smooth, vec

HEAD = ("Mouth_Talk", "Blink")                                                        # the Likewise head brings these with it
VOICE = [f"voice_{i}" for i in range(1, 6)]
ALONE = ("visor", "brow", "eye_L", "eye_R", *VOICE)                                   # bones that only their own clips move
TENDER = dict(energy=.95, stride=.94, cadence=1.04, bounce=1.15, sway=1.1, hip_turn=.8, arm_swing=.9, elbow=20, toe_off=34, heel_strike=12, toe_out=5,
              finger_curl=20, gesture="open", seat_height=.44, arm_out=14)
LIKEWISE = dict(energy=.85, stride=1.0, cadence=.97, bounce=.8, sway=.8, hip_turn=.9, arm_swing=.85, elbow=16, stoop=-1, gesture="restrained", gesture_size=1.0,
                finger_curl=16, seat_height=.45)
SET = {"tender_crew": TENDER, "tender_eva": {**TENDER, "arm_out": 15}, "likewise_crew": {**LIKEWISE, "hem_fix": 1.0},
       "likewise_civilian": {**LIKEWISE, "hem_fix": 1.0, "gesture": "open", "energy": .95}, "likewise_eva": {**LIKEWISE, "arm_out": 16}}


def write(glb, rig, name, p, loop, only=None):
    """Stores a pose sequence as a clip. Bones in ALONE are left out unless `only` names them."""
    D, _ = p.all()
    j = glb.j
    t = glb.add(np.arange(p.F) / FPS, "SCALAR")
    anim = dict(name=name, channels=[], samplers=[], extras=dict(loop=loop))

    def channel(n, path, values, kind):
        anim["samplers"].append(dict(input=t, output=glb.add(values, kind), interpolation="LINEAR"))
        anim["channels"].append(dict(sampler=len(anim["samplers"]) - 1, target=dict(node=n, path=path)))
    for k, n in enumerate(rig.ids):
        b, pk = rig.names[k], rig.parent[k]
        if (b not in only) if only else (b in ALONE):
            continue
        up = D[:, pk] @ rig.R[pk] if pk >= 0 else np.broadcast_to(mv.C @ rig.base[k][:3, :3], (p.F, 3, 3))
        q = mv.to_quat(mv.T(up) @ D[:, k] @ rig.R[k])
        if loop:
            q[-1] = q[0]
        flip = np.cumprod(np.r_[1, np.where(np.sum(q[1:] * q[:-1], -1) < 0, -1, 1)])
        channel(n, "rotation", (q * flip[:, None])[:, [1, 2, 3, 0]], "VEC4")
        if b == "hips":
            M = np.linalg.inv(rig.base[k])
            channel(n, "translation", (p.root @ mv.C) @ M[:3, :3].T + M[:3, 3], "VEC3")
    if getattr(p, "scale", None):
        for b, s in p.scale.items():                                          # s: size along the world's up, 1 = as modelled
            k = rig.at[b]
            v = np.ones((p.F, 3))
            v[:, np.abs(rig.R[k][2]).argmax()] = s
            channel(rig.ids[k], "scale", v, "VEC3")
    j.setdefault("animations", []).append(anim)


def tile(p, frame, F):
    q = Pose(p.rig, F)
    q.Q = {k: np.tile(v[frame], (F, 1, 1)) for k, v in p.Q.items()}
    q.root = np.tile(p.root[frame], (F, 1))
    q.pitch = 0
    return q


def put(p, name, q):
    p.Q[name] = np.broadcast_to(q, (p.F, 3, 3)) @ p.q(name)


def seated(m):
    F = 151
    m.more = 0
    p = tile(m.Sit()[0], -1, F)
    a = 2 * math.pi * np.arange(F) / (F - 1)
    look = curve([(0, 0), (.2, 9), (.38, 8), (.55, -7), (.8, -6), (.95, 0)], a / (2 * math.pi), True)
    arms = {t: p.world(f"hand_{t}") for t in "LR"}
    put(p, "head", rz(look) @ rx(1.2 * np.sin(a)))
    put(p, "spine", rx(-.5 * (1 - np.cos(2 * a)) / 2))
    put(p, "chest", rx(-.4 * (1 - np.cos(2 * a)) / 2))
    return p


def docked(m):
    """Standing in the alcove: arms close, head a little down, hardly moving."""
    F = 151
    m.more = 0
    p = tile(m.Idle()[0], 0, F)
    b = (1 - np.cos(4 * math.pi * np.arange(F) / (F - 1))) / 2
    m.trunk(p, (0, 0, 0), (0, -.5 * b, 0), (0, 9 - 1.5 * b, 0))
    for t in "LR":
        p.hang(t, 5, 2.5, 13)
        p.curl(t, 24, m.s)
    return p


def greet_tender(m):
    """A hand held up open beside the head, tipped side to side, with the whole head leaning into it."""
    r, F = m.r, 91
    u = np.arange(F) / (F - 1)
    m.more = 0
    p = tile(m.Idle()[0], 0, F)
    w = smooth(u, .02, .22) * (1 - smooth(u, .76, .98))
    put(p, "chest", ry(2.5 * w))
    q = p.copy()
    sh = p.world("upper_arm_R")[1]
    wag = np.sin(2 * math.pi * 2.5 * np.clip((u - .22) / .54, 0, 1)) * w
    tip = np.radians(16 * wag)
    q.reach("R", sh + vec(-.17 - .02 * wag, -.17, .135 + .0 * u), vec(-np.sin(tip) - .05, -.10, np.cos(tip)), vec(0, -1, -.05), vec(-.8, .2, -1))
    q.curl("R", 4, m.s)
    for n in mv.ARM("R", r.names):
        p.Q[n] = mv.slerp(p.q(n), q.q(n), w)
    put(p, "head", ry(9 * w) @ rx(-3 * w))
    return p


def greet_likewise(m):
    """The showing of wrists: forearms opened to the sides with the palms up, so the light can be seen, and a small bow."""
    r, F = m.r, 106
    u = np.arange(F) / (F - 1)
    m.more = 0
    p = tile(m.Idle()[0], 0, F)
    w = smooth(u, .02, .30) * (1 - smooth(u, .74, .98))
    bow = smooth(u, .22, .42) * (1 - smooth(u, .58, .80))
    put(p, "chest", rx(5 * bow))
    put(p, "neck", rx(5 * bow))
    put(p, "head", rx(8 * bow))
    q = p.copy()
    for t, s in SIDE.items():
        sh = p.world(f"upper_arm_{t}")[1]
        q.reach(t, sh + vec(s * .165, -.215, -.265), vec(s * .80, -.75, .10), vec(-s * .05, -.55, 1), vec(s * .10, .5, -1))
        q.curl(t, 7, m.s)
        for n in mv.ARM(t, r.names):
            p.Q[n] = mv.slerp(p.q(n), q.q(n), w)
    return p


def turns(p, table):
    for b, seq in table.items():
        q = np.eye(3)[None]
        for f, deg in seq:
            q = f(deg) @ q
        p.turn(b, q)


def float_pose(m, s, c):
    """Neutral body in free fall: knees and elbows softly bent, everything drifting a little."""
    F = len(s)
    p = Pose(m.r, F)
    p.root = np.tile(m.r.p("hips"), (F, 1)) + vec(0, 0, .012 * s)
    turns(p, {"thigh_L": [(rx, -26 + 3 * c), (rz, 5)], "thigh_R": [(rx, -13 - 3 * s), (rz, -5)], "shin_L": [(rx, 42 - 4 * s)], "shin_R": [(rx, 31 + 4 * c)],
              "foot_L": [(rx, 14)], "foot_R": [(rx, 14)], "chest": [(rx, 3 + s)], "head": [(rx, -4), (rz, 5 * s)]})
    p.pitch = 0
    p.hang("L", 24 + 4 * c, 27 + 3 * s, 38 + 4 * s)
    p.hang("R", 18 - 4 * s, 29 + 3 * c, 44 + 4 * c)
    for t in "LR":
        p.curl(t, 24 + 4 * s, m.s)
    return p


def eva_float(m):
    a = 2 * math.pi * np.arange(151) / 150
    return float_pose(m, np.sin(a), np.cos(a))


def eva_reach(m):
    """The right hand goes out, closes on a hold, pulls a little and lets go."""
    F = 76
    u = np.arange(F) / (F - 1)
    p = float_pose(m, np.zeros(F), np.ones(F))
    w = smooth(u, 0, .36) * (1 - smooth(u, .70, 1))
    pull = smooth(u, .46, .58) * (1 - smooth(u, .60, .74))
    put(p, "chest", rz(9 * w))
    q = p.copy()
    sh = p.world("upper_arm_R")[1]
    q.reach("R", sh + vec(.02, -(.86 - .12 * pull) * m.r.arm, .28 * m.r.arm), vec(0, -1, .25), vec(0, .25, -1), vec(-.8, .1, -.8))
    q.curl("R", 6 + 62 * smooth(u, .36, .46) * (1 - smooth(u, .62, .70)), m.s)
    for n in mv.ARM("R", m.r.names):
        p.Q[n] = mv.slerp(p.q(n), q.q(n), w)
    return p


def kneel(m):
    """On one knee, driving a fastener in the deck or hull in front, the other hand on the raised knee. Made for Fitall."""
    r, F = m.r, 121
    u = np.arange(F) / (F - 1)
    k = r.size
    turn = np.sin(2 * math.pi * 3 * u) * (smooth(u, .04, .12) * (1 - smooth(u, .72, .80)))
    look = smooth(u, .74, .82) * (1 - smooth(u, .92, .99))
    p = Pose(r, F)
    z = r.L1 + .048 * k
    m.trunk(p, (0, 25, 0), (20, 74 - 4 * look, 0), (4 + 4 * look, 62 - 44 * look, 0))
    p.root = vec(-.01 * k + 0 * u, .04 * k, z + m.hip_off[2])
    p.foot("L", m.half * 1.25, -r.L1 * .92, 6)
    foot = r.V[r.main("foot_R")] - r.p("foot_R")                              # the rear foot stands on its toes
    ankle = vec(-m.half * 1.1, r.L2 * .93 + .04 * k, .002 - (foot @ rx(72)[0].T)[:, 2].min())
    hinge, t0, s0, t1, s1 = p.two_bone("thigh_R", "shin_R", "foot_R", ankle, np.array([-.12, -1, -.9]), 152)     # knee to the deck
    for b, now, rest in (("thigh_R", t1, t0), ("shin_R", s1, s0)):
        p.aim(b, mv.frame(now, hinge) @ mv.T(mv.frame(rest, np.array([1., 0, 0]))))
    p.aim("foot_R", rx(72))
    p.short = 0
    d = mv.unit(vec(.02, -.10, -.99))
    spot = vec(-.10 * k, -.44 * k, -.012)
    hand = np.linalg.norm(r.p("fingers_R") - r.p("hand_R"))
    side = np.radians(20 * turn)
    p.reach("R", spot - d * (.92 * hand + .158) + vec(-.038 * k, 0, 0), d, vec(np.cos(side), np.sin(side), 0), vec(-.9, .5, .1))
    p.curl("R", 82, m.s)
    if np.max(p.short) > .004:
        print("kneel: the working arm is short by", round(float(np.max(p.short)), 3))
    knee, hip = p.world("shin_L")[1], p.world("thigh_L")[1]
    p.reach("L", knee + vec(.060 * k, .035 * k, r.thigh_r + .022 * k), vec(-.25, -1, -.12), vec(-.1, 0, -1), vec(.8, .5, -.2))
    p.curl("L", 22, m.s)
    return p


SPEED = {}


def eva_walk(m):
    """Magnetic boots: one sole always flat on the hull, the other peeled off heel first and set down flat."""
    r, N, duty = m.r, 48, .64
    ph = np.arange(N + 1) / N
    stride = .92 * r.hip_h
    SPEED["EVA_Walk"] = dict(length_s=N / FPS, loops=True, speed_mps=round(stride / (N / FPS), 3), stride_m=round(stride, 3), duty=duty)
    p = Pose(r, N + 1)
    c = np.cos(2 * math.pi * ph)
    m.trunk(p, (-3 * c, 4, 0), (3 * c, 7, 0), (0, 1, 0))
    p.root = vec(-.022 * r.size * np.sin(2 * math.pi * (ph - .07)) * -1, m.hip_off[1] + m.y0 * .3 - .015, m.stand_z() - .060 * r.leg - .006 * np.cos(4 * math.pi * ph))
    for t, sd in SIDE.items():
        f = (ph + (0 if t == "L" else .5)) % 1
        go = np.clip((f - duty) / (1 - duty), 0, 1)
        y = m.y0 + stride * np.where(f < duty, f - duty / 2, duty / 2 - duty * smooth(go, .12, .92))
        pitch = curve([(0, 0), (duty - .09, 0), (duty + .05, 26), (.80, 18), (.90, -6), (.97, 0), (1, 0)], f, True)
        lift = np.where(f < duty, 0, .055 * r.size * np.sin(math.pi * go) ** 2)
        p.foot(t, sd * m.half * 1.08, y, sd * 4, np.maximum(pitch, -6), lift)
        swing = np.cos(2 * math.pi * (ph - (.5 if t == "L" else 0)))
        p.hang(t, 8 + 9 * swing, m.arm_out + 12, 34 + 4 * swing)
        p.curl(t, 26, m.s)
    return p


def face(m, F, brow=None, eyes=None):
    p = Pose(m.r, F)
    p.scale = {}
    if brow is not None:
        p.turn("brow", brow)
    if eyes is not None:
        p.scale = {"eye_L": eyes, "eye_R": eyes}
    return p


def extras(name, source, target):
    s = {**mv.DEFAULTS, **SET[name]}
    work = mv.Rig(mv.Glb(source), s)                                          # a copy to measure and pose on
    work.fix_weights(s["sole_fix"], s["hem_fix"])
    work.soles(), work.torso()
    m = mv.Mover(work, s)
    glb = mv.Glb(source)
    glb.j["animations"] = [a for a in glb.j.get("animations", []) if a["name"] in HEAD]
    put_in = lambda n, p, loop=False, only=None: write(glb, work, n, p, loop, only)
    tender = name.startswith("tender")
    put_in("Greeting", greet_tender(m) if tender else greet_likewise(m))
    put_in("Seated", seated(m), True)
    if name == "tender_crew":
        put_in("Docked", docked(m), True)
    if tender:
        put_in("Work" if name == "tender_crew" else "EVA_Work", kneel(m), True)
    if name.endswith("eva"):
        put_in("EVA_Float", eva_float(m), True)
        put_in("EVA_Walk", eva_walk(m), True)
        put_in("EVA_Reach", eva_reach(m))
        if "visor" in work.at:
            u = np.arange(25) / 24
            put_in("Visor_Close", face(m, 25, None), False, ["visor"])
            glb.j["animations"].pop()
            p = Pose(work, 25)
            p.turn("visor", rx(VISOR * smooth(u)))
            put_in("Visor_Close", p, False, ["visor"])
    if tender:
        u = np.arange(13) / 12
        put_in("Blink", face(m, 13, None, 1 - .92 * np.sin(math.pi * u) ** 2), False, ["none"])
        t, tall = np.arange(121) / 120, (1.8, 3.4, 4.4, 3.4, 1.8)
        p = face(m, 16)
        p.scale = {b: 1 + (k - 1) * np.arange(16) / 15 for b, k in zip(VOICE, tall)}
        put_in("Voice_Open", p, False, ["none"])
        p = face(m, 121)                                                      # syllables of uneven length, with two breaths
        syll = np.clip(np.sin(2 * math.pi * 9 * t + 1.3 * np.sin(2 * math.pi * 2 * t)), 0, 1) ** .7
        phrase = np.interp(t, [0, .03, .40, .45, .52, .57, .92, .97, 1], [0, 1, 1, 0, 0, 1, 1, 0, 0])
        p.scale = {b: 1 + (k - 1) * phrase * syll * (.62 + .38 * np.sin(2 * math.pi * (5 + i) * t + i * 1.9)) for i, (b, k) in enumerate(zip(VOICE, tall))}
        put_in("Voice_Talk", p, True, ["none"])
        w = smooth(np.arange(16) / 15)
        put_in("Face_Glad", face(m, 16, rx(-9 * w), 1 - .28 * w), False, ["brow"])
        put_in("Face_Worried", face(m, 16, ry(7 * w) @ rx(5 * w), 1 + .12 * w), False, ["brow"])
    glb.save(target)


VISOR = 112


def keep_apart(path):
    glb = mv.Glb(path)
    ids = {n["name"]: i for i, n in enumerate(glb.j["nodes"]) if n.get("name") in ALONE}
    own = ("Visor_Close", "Blink", "Face_Glad", "Face_Worried", "Voice_Open", "Voice_Talk")
    for a in glb.j["animations"]:
        if a["name"] not in own:
            a["channels"] = [c for c in a["channels"] if c["target"]["node"] not in ids.values()]
    glb.save(path)


if __name__ == "__main__":
    for name in sys.argv[1:] or SET:
        src, dst = os.path.join(HERE, "raw", name + ".glb"), os.path.join(HERE, name + ".glb")
        extras(name, src, dst)
        mv.build(dst, dst, SET[name])
        keep_apart(dst)
        if name.endswith("eva"):
            path = dst[:-4] + ".movement.json"
            info = json.load(open(path, encoding="utf-8"))
            info["eva_walk"] = SPEED["EVA_Walk"]
            json.dump(info, open(path, "w", encoding="utf-8"), indent=1)
