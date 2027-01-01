"""Gets what hangs loose on a person ready for physics in a game, and lets it swing in the clips that are in the file.

    python tools/sway.py <person.glb> [loose=<meters>] [--check]     last of all: after retarget.py and folds.py, and again whenever they ran

Chains of bones called Sway_<what>_<nn> (person.py hangs a tail of hair on them) get their numbers, and the person gets capsules for them to lie on, both in the "extras":
    on each Sway_ bone: stiffness, gravityPower, gravityDir, dragForce and hitRadius, which mean exactly what they mean in the open glTF extension VRMC_springBone 1.0
    on the node of the hips: sway_body, a list of capsules: bone, from, to (meters, in that bone's own axes) and radius
loose= is for a garment that hangs free below the waist, such as a wide sweater or an open cardigan: how far its hem may move away from the clip, in meters ("loose" in the
person's "cut"). Its mesh gets TEXCOORD_1, whose first number says how loose each point is, from 0 (goes with the body) to 1 (may move by max_m), and "cloth" in the extras:
max_m, and inward_m, how far a point may sink towards the body along its normal. Those are the two limits that the cloth parts of engines ask for (Unity: max distance and
surface penetration; Unreal: max distance and backstop), so the cloth needs no capsules to stay outside the body. It is not in the vertex colors because most engines keep only one set.
This script runs the same springs itself and writes their swing into every body clip, so that a game without physics shows it too. A game with physics lets it go on from there,
and drops the clips' channels for those bones. --check changes nothing: it measures how deep the chains go into the body and whether they tremble when the person stands still.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import folds  # noqa: E402
import movement as mv  # noqa: E402
from movement import C, Glb, from_quat, to_quat, unit  # noqa: E402

KIND = {"Tail": dict(stiffness=.7, gravityPower=.9, gravityDir=[0, -1, 0], dragForce=.32, hitRadius=.016)}     # a bunch of hair, 15 to 25 centimeters long
DRIFTS = ("Float", "Push_Off", "Catch_Grip")    # clips without gravity: here only stiffness holds the chain
RATE, TURNS = 60, 4                              # springs a second; how often a loop runs before it is written down


def body(g, rig):
    """Capsules that fill the clothed body: lying ones across the trunk, one along each limb, a ball for the head. Places are Blender's (Z up), in the rest pose."""
    P, J = [], []
    for n in g.j["nodes"]:
        if "mesh" not in n or "skin" not in n:
            continue
        m = g.j["meshes"][n["mesh"]]
        for p in m["primitives"]:
            if g.j["materials"][p["material"]]["name"] in ("Hair", "Strands", "Lashes", "Brows") or "Hands" in m["name"]:
                continue
            a = p["attributes"]
            P.append(g.floats(a["POSITION"]) @ C.T)
            w = g.floats(a["WEIGHTS_0"])
            J.append(np.take_along_axis(g.array(a["JOINTS_0"]).astype(int), w.argmax(1)[:, None], 1)[:, 0])
    P, J = np.concatenate(P), np.concatenate(J)
    names = np.array(rig.names)[J]
    out = []
    trunk = np.isin(names, ["hips", "spine", "chest", "shoulder_L", "shoulder_R"]) & (P[:, 2] > rig.p("thigh_L")[2] - .02)
    top = rig.p("neck")[2]
    low = rig.p("thigh_L")[2]
    for i in range(5):
        z = low + (top - low) * (i + .55) / 5.4
        q = P[trunk & (np.abs(P[:, 2] - z) < (top - low) / 9)]
        if len(q) < 20:
            continue
        mid = (q[np.abs(q[:, 0]) < .05] if (np.abs(q[:, 0]) < .05).sum() > 9 else q)
        front, back = np.percentile(mid[:, 1], 2), np.percentile(mid[:, 1], 98)
        r, half = (back - front) / 2, np.percentile(np.abs(q[:, 0]), 96)
        b = "hips" if z < rig.p("spine")[2] else "spine" if z < rig.p("chest")[2] else "chest"
        x = max(half - r, .005)
        out.append((b, np.array([-x, (front + back) / 2, z]), np.array([x, (front + back) / 2, z]), r))
    for b, e in [(f"{a}_{s}", f"{c}_{s}") for s in "LR" for a, c in (("upper_arm", "forearm"), ("forearm", "hand"), ("thigh", "shin"), ("shin", "foot"))] + [("neck", "head")]:
        a, c = rig.p(b), rig.p(e)
        q = P[names == b]
        if len(q) < 9:
            continue
        d = unit(c - a)
        s = (q - a) @ d
        on = q[(s > .15 * np.linalg.norm(c - a)) & (s < .85 * np.linalg.norm(c - a))]
        off = on - a
        off = off - (off @ d)[:, None] * d
        shift = (np.percentile(off, 95, 0) + np.percentile(off, 5, 0)) / 2        # the middle of the limb, not its bone
        out.append((b, a + shift, c + shift, float(np.median(np.linalg.norm(off - shift, axis=1)))))
    q = P[names == "head"]
    q = q[q[:, 2] > rig.p("head")[2] + .03]
    mid = (np.percentile(q, 98, 0) + np.percentile(q, 2, 0)) / 2
    r = (np.percentile(q[:, 0], 98) - np.percentile(q[:, 0], 2)) / 2
    depth = (np.percentile(q[:, 1], 98) - np.percentile(q[:, 1], 2)) / 2
    d = np.array([0, max(depth - r, .002), 0])
    out.append(("head", mid - d, mid + d, float(r)))
    return out


def chains(rig):
    out = {}
    for n in rig.names:
        if n.startswith("Sway_"):
            out.setdefault(n[5:-3], []).append(n)
    return {k: sorted(v) for k, v in out.items()}


def nearest(p, a, b):
    d = b - a
    t = np.clip(((p - a) * d).sum(-1, keepdims=True) / max(d @ d, 1e-12) if d.ndim == 1 else ((p - a) * d).sum(-1, keepdims=True) / np.maximum((d * d).sum(-1, keepdims=True), 1e-12), 0, 1)
    return a + d * t


def places(g, rig, a):
    """Turns and places of all bones in each frame of a clip."""
    t, D = folds.turns(g, rig, a)
    hips = rig.ids[rig.at["hips"]]
    move = np.zeros((len(t), 3))
    for c in a["channels"]:
        if c["target"]["path"] == "translation" and c["target"]["node"] == hips:
            s = a["samplers"][c["sampler"]]
            v, x = g.floats(s["output"]), g.floats(s["input"])[:, 0]
            move = np.stack([np.interp(t, x, v[:, i]) for i in range(3)], 1) - np.array(g.j["nodes"][hips].get("translation", [0, 0, 0]), float)
            move = move @ (C @ rig.base[rig.at["hips"]][:3, :3]).T
    X = np.zeros((len(t), len(rig.names), 3))
    for k in rig.order:
        p = rig.parent[k]
        X[:, k] = rig.P[k] + move if p < 0 else X[:, p] + np.einsum("fij,j->fi", D[:, p], rig.P[k] - rig.P[p])
    return t, D, X


def swing(rig, names, ends, caps, t, D, X, loop, k):
    """Runs the springs over a clip, and gives each bone's turn against the rest pose and its depth in the capsules, per frame of the clip."""
    up = rig.parent[rig.at[names[0]]]
    rest = np.array([rig.p(n) for n in names] + [ends])
    axis = unit(rest[1:] - rest[:-1])
    long_ = np.linalg.norm(rest[1:] - rest[:-1], axis=1)
    span = max(t[-1], 1e-3)
    n = max(int(round(span * RATE)), 1)
    steps = [(s * span / n) for s in range(n + 1)]

    def at(s):
        i = min(np.searchsorted(t, s, "right") - 1, len(t) - 2) if len(t) > 1 else 0
        if len(t) < 2:
            return D[0], X[0]
        w = np.clip((s - t[i]) / (t[i + 1] - t[i]), 0, 1)
        m = D[i] * (1 - w) + D[i + 1] * w
        u, _, v = np.linalg.svd(m)
        return u @ v, X[i] * (1 - w) + X[i + 1] * w
    poses = [at(s) for s in steps]
    hull = [(rig.at[b], a - rig.p(b), c - rig.p(b), r) for b, a, c, r in caps]
    plan = ([0] * 120 + list(range(n + 1))) if not loop else [*list(range(n)) * TURNS, n]
    now = was = None
    dt = 1 / RATE
    out, deep = {}, {}
    down = C @ np.array(k["gravityDir"], float)
    first = len(plan) - n - 1
    for count, f in enumerate(plan):
        Dn, Xn = poses[f]
        root = Xn[up] + Dn[up] @ (rest[0] - rig.P[up])
        if now is None:
            now = np.array([Xn[up] + Dn[up] @ (q - rig.P[up]) for q in rest])
            was = now.copy()
        new = now.copy()
        new[0] = root
        turn = Dn[up]
        walls = [(Xn[b] + Dn[b] @ a, Xn[b] + Dn[b] @ c, r) for b, a, c, r in hull]
        turns_, far = [], 0
        for i in range(len(names)):
            p = now[i + 1] + (now[i + 1] - was[i + 1]) * (1 - k["dragForce"]) + turn @ axis[i] * k["stiffness"] * dt + down * k["gravityPower"] * dt
            p = new[i] + unit(p - new[i]) * long_[i]
            for _ in range(3):
                for a, c, r in walls:
                    o = p - nearest(p, a, c)
                    d = np.linalg.norm(o)
                    if d < r + k["hitRadius"]:
                        p = p + o / max(d, 1e-9) * (r + k["hitRadius"] - d)
                        p = new[i] + unit(p - new[i]) * long_[i]
            far = max(far, max(r + k["hitRadius"] - np.linalg.norm(p - nearest(p, a, c)) for a, c, r in walls))
            new[i + 1] = p
            turn = mv.swing(turn @ axis[i], unit(p - new[i])) @ turn
            turns_.append(turn)
        was, now = now, new
        if count >= first:
            out[f], deep[f] = (np.array(turns_), now.copy()), far
    where = np.clip(np.round(np.asarray(t) / span * n).astype(int), 0, n)
    Q, tip = np.array([out[i][0] for i in where]), np.array([out[i][1] for i in where])
    if loop:
        Q[-1], tip[-1] = Q[0], tip[0]
    return Q, tip, np.array([deep[i] for i in where])


def loosen(g, rig, far):
    """Marks the part of the upper garment that hangs below the waist."""
    for n in g.j["nodes"]:
        m = g.j["meshes"][n["mesh"]] if "mesh" in n else {}
        if m.get("name") != "Tunic":
            continue
        arms = [k for k, b in enumerate(rig.names) if b.startswith(("upper_arm", "forearm", "hand", "shoulder"))]
        got = []
        for p in m["primitives"]:
            a = p["attributes"]
            P = g.floats(a["POSITION"]) @ C.T
            got.append((p, P, (np.isin(g.array(a["JOINTS_0"]), arms) * g.floats(a["WEIGHTS_0"])).sum(1)))
        trunk = np.concatenate([P[w < .05, 2] for _, P, w in got])
        top, low = rig.p("spine")[2], np.percentile(trunk, .5)
        for p, P, w in got:
            s = np.clip((top - P[:, 2]) / (top - low), 0, 1)
            red = s * s * (3 - 2 * s) * (w < .05)
            p["attributes"]["TEXCOORD_1"] = g.add(np.stack([red, np.zeros_like(red)], 1).astype(np.float32), "VEC2")
        m.setdefault("extras", {})["cloth"] = dict(max_m=far, inward_m=.002)


def flutter(g, rig, a):
    """A simple cloth on top of one clip: how far it goes from the clip, how much it stretches, and how far it gets towards the body. Returns None without loose cloth."""
    for i, n in enumerate(g.j["nodes"]):
        m = g.j["meshes"][n["mesh"]] if "mesh" in n else {}
        if "cloth" in m.get("extras", {}):
            break
    else:
        return None
    k = m["extras"]["cloth"]
    V, J, W, R, F, moves, at = [], [], [], [], [], [], 0
    for p in m["primitives"]:
        q = p["attributes"]
        V.append(g.floats(q["POSITION"]) @ C.T)
        J.append(g.array(q["JOINTS_0"]).astype(int))
        W.append(g.floats(q["WEIGHTS_0"]))
        R.append(g.floats(q["TEXCOORD_1"])[:, 0])
        F.append(g.array(p["indices"]).ravel().astype(int).reshape(-1, 3) + at)
        moves.append([folds.read(g, t["POSITION"]) @ C.T for t in p.get("targets", [])])
        at += len(V[-1])
    V, J, W, R, F = map(np.concatenate, (V, J, W, R, F))
    moves = [np.concatenate(q) for q in zip(*moves)]
    _, first, same = np.unique(np.round(V, 5), axis=0, return_index=True, return_inverse=True)
    F = same.ravel()[F]
    V, J, W, R, moves = V[first], J[first], W[first], R[first], [q[first] for q in moves]
    F = F[(R[F] > 0).any(1)]                     # only what can move, and its rim
    used = np.unique(F)
    new = np.full(len(V), -1)
    new[used] = np.arange(len(used))
    F, V, J, W, R, moves = new[F], V[used], J[used], W[used], R[used], [q[used] for q in moves]
    E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
    E = E[E[:, 0] != E[:, 1]]
    count = np.maximum(np.bincount(E.ravel(), minlength=len(V)), 1)[:, None]
    t, D, X = places(g, rig, a)
    w = np.zeros((len(t), len(moves)))
    for c in a["channels"]:
        if c["target"].get("node") == i and c["target"]["path"] == "weights":
            s = a["samplers"][c["sampler"]]
            y = g.floats(s["output"]).reshape(-1, len(moves))
            w = np.stack([np.interp(t, g.floats(s["input"])[:, 0], y[:, j]) for j in range(len(moves))], 1)
    steps = np.arange(0, t[-1], 1 / RATE)
    now = None
    gone = thin = deep = 0.0
    for lap in range(2):
        for s in steps if now is not None else np.r_[np.zeros(40), steps]:
            f = np.searchsorted(t, s)
            b = min(f, len(t) - 1)
            o = max(b - 1, 0)
            u = np.clip((s - t[o]) / max(t[b] - t[o], 1e-6), 0, 1) if b != o else 0
            pose = []
            for z in (o, b):
                q = V + sum((moves[j] * w[z, j] for j in range(len(moves)) if w[z, j] > 1e-3), np.zeros_like(V))
                pose.append((W[:, :, None] * (np.einsum("vkij,vkj->vki", D[z][J], q[:, None] - rig.P[J]) + X[z][J])).sum(1))
            goal = pose[0] * (1 - u) + pose[1] * u
            N = folds.normals(goal, F)
            if now is None:
                now, was = goal.copy(), goal.copy()
            free = R[:, None] > 0
            new_ = np.where(free, now + (now - was) * .92 + np.array([0, 0, -9.81]) / RATE ** 2, goal)
            long_ = np.linalg.norm(goal[E[:, 0]] - goal[E[:, 1]], axis=1)
            for _ in range(12):
                d = new_[E[:, 1]] - new_[E[:, 0]]
                l = np.linalg.norm(d, axis=1)
                h = (d * ((l - long_) / np.maximum(l, 1e-9) * .5)[:, None])
                add = np.stack([np.bincount(E[:, 0], h[:, j], len(V)) - np.bincount(E[:, 1], h[:, j], len(V)) for j in range(3)], 1)
                new_ = np.where(free, new_ + add / count * 1.6, goal)
                off = new_ - goal
                into = (off * N).sum(1, keepdims=True)
                off = off + N * np.maximum(0, -k["inward_m"] - into)
                l = np.linalg.norm(off, axis=1, keepdims=True)
                new_ = goal + off * np.minimum(1, R[:, None] * k["max_m"] / np.maximum(l, 1e-9))
            was, now = now, new_
            off = now - goal
            gone, deep = max(gone, np.linalg.norm(off, axis=1).max()), max(deep, -(off * N).sum(1).min())
            l = np.linalg.norm(now[E[:, 1]] - now[E[:, 0]], axis=1)
            thin = max(thin, np.percentile(np.abs(l - long_), 99.5))
    return gone * 1000, deep * 1000, thin * 1000, np.linalg.norm(now - was, axis=1).max() * RATE * 1000


def main(path, check, far=0.0):
    g = Glb(path)
    rig = mv.Rig(g, dict(mv.DEFAULTS))
    all_ = chains(rig)
    if far:
        loosen(g, rig, far)
    hangs = any("cloth" in m.get("extras", {}) for m in g.j["meshes"])
    if not all_ and not hangs:
        print("SWAY", os.path.basename(path), "nothing hangs loose")
        return
    caps = body(g, rig)
    hips = g.j["nodes"][rig.ids[rig.at["hips"]]]
    own = lambda b, q: [round(float(x), 4) for x in rig.R[rig.at[b]].T @ (q - rig.p(b))]
    hips.setdefault("extras", {})["sway_body"] = [{"bone": g.j["nodes"][rig.ids[rig.at[b]]]["name"], "from": own(b, a), "to": own(b, c), "radius": round(float(r), 4)} for b, a, c, r in caps]
    tips = {}
    for what, names in all_.items():
        k = KIND[what]
        for n in names:
            g.j["nodes"][rig.ids[rig.at[n]]].setdefault("extras", {}).update(k)
        a, b = rig.p(names[-2]), rig.p(names[-1])
        tips[what] = b + (b - a)
    from clips import LOOPS
    worst = {}
    for a in g.j["animations"]:
        if not any(c["target"].get("node") == rig.ids[rig.at["hips"]] for c in a["channels"]):
            continue
        ours = {rig.ids[rig.at[n]] for v in all_.values() for n in v}
        a["channels"] = [c for c in a["channels"] if c["target"].get("node") not in ours]
        t, D, X = places(g, rig, a)
        when = g.add(np.asarray(t, np.float32), "SCALAR")
        for what, names in all_.items():
            Q, tip, deep = swing(rig, names, tips[what], caps, t, D, X, bool(LOOPS.match(a["name"])), {**KIND[what], **({"gravityPower": 0} if a["name"] in DRIFTS else {})})
            k0 = rig.at[names[0]]
            above = D[:, rig.parent[k0]]
            for i, n in enumerate(names):
                k = rig.at[n]
                p = rig.parent[k]
                local = rig.R[p].T @ np.einsum("fji,fjk->fik", above, Q[:, i]) @ rig.R[k]       # as its parent bone sees it
                above = Q[:, i]
                q = to_quat(local)[:, [1, 2, 3, 0]]
                for f in range(1, len(q)):
                    if q[f] @ q[f - 1] < 0:
                        q[f] = -q[f]
                a["samplers"].append(dict(input=when, output=g.add(q.astype(np.float32), "VEC4"), interpolation="LINEAR"))
                a["channels"].append(dict(sampler=len(a["samplers"]) - 1, target=dict(node=rig.ids[k], path="rotation")))
            head = rig.at["head"]
            seen = np.einsum("fji,fkj->fki", D[:, head], tip - X[:, head][:, None])
            worst[a["name"]] = (deep.max() * 1000, np.linalg.norm(np.ptp(seen[:, -1], axis=0)) * 1000)
            print(f"{a['name']:13} {what}: {max(0, deep.max() * 1000):5.1f} mm into a capsule, its end swings {worst[a['name']][1]:5.0f} mm")
            if a["name"] == "Idle":              # somebody who stands like a statue: two seconds to settle, then it has to be still
                still = swing(rig, names, tips[what], caps, np.arange(61) / 60, np.repeat(D[:1], 61, 0), np.repeat(X[:1], 61, 0), False, KIND[what])[1]
                print(f"{'at rest':13} {what}: its end moves {np.ptp(still[:, -1], axis=0).max() * 1000:.2f} mm in a second")
        if check and a["name"] in ("Idle", "Walk", "Run", "Turn_L", "Sit", "Crouch"):
            f = flutter(g, rig, a)
            if f:
                print(f"{a['name']:13} cloth: up to {f[0]:.0f} mm away from the clip, {f[1]:.1f} mm towards the body, edges {f[2]:.1f} mm longer or shorter, {f[3]:.0f} mm a second at the end")
        used = sorted({c["sampler"] for c in a["channels"]})
        a["samplers"] = [a["samplers"][i] for i in used]
        for c in a["channels"]:
            c["sampler"] = used.index(c["sampler"])
    print("SWAY", os.path.basename(path), {k: len(v) for k, v in all_.items()}, "bones,", len(caps), "capsules")
    if check:
        return
    from retarget import tidy
    g.bin = tidy(g.j, g.bin)
    g.save(path)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for p in sys.argv[1:]:
        if not p.startswith(("--", "loose=")):
            main(p, "--check" in sys.argv, next((float(a[6:]) for a in sys.argv if a.startswith("loose=")), 0.0))
