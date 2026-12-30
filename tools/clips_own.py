"""Motions that some assets need made for them, because nothing on them moved that way yet. Used by clips.py: own(model, kind) adds what is missing."""
import math
import os
import re

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from check_set import load, values


def geometry(m, node):
    """[(corners, triangles)] of a part, one per material, in the part's own space."""
    out = []
    for p in m.j["meshes"][m.nodes[node]["mesh"]]["primitives"]:
        out.append((values(m.j, m.blob, p["attributes"]["POSITION"]).astype(float), values(m.j, m.blob, p["indices"]).reshape(-1, 3).astype(int)))
    return out


def indices(m, F):
    F = np.asarray(F, "<u4").ravel()
    m.blob += b"\0" * (-len(m.blob) % 4)
    m.j["bufferViews"].append(dict(buffer=0, byteOffset=len(m.blob), byteLength=F.nbytes))
    m.blob += F.tobytes()
    m.j["accessors"].append(dict(bufferView=len(m.j["bufferViews"]) - 1, componentType=5125, count=len(F), type="SCALAR"))
    return len(m.j["accessors"]) - 1


def pieces(m, node):
    """The loose pieces a part is made of: per material a piece number for each triangle, and every piece's corner-to-corner box."""
    g = geometry(m, node)
    V = np.concatenate([v for v, _ in g]).round(5) + 0
    u, back = np.unique(V, axis=0, return_inverse=True)
    back, k, F = back.ravel(), 0, []
    for v, f in g:
        F.append(back[f + k])
        k += len(v)
    A = np.concatenate(F)
    n, which = connected_components(coo_matrix((np.ones(len(A) * 2), (np.r_[A[:, 0], A[:, 1]], np.r_[A[:, 1], A[:, 2]])), shape=(len(u),) * 2), directed=False)
    lo, hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
    np.minimum.at(lo, which, u)
    np.maximum.at(hi, which, u)
    return [which[f[:, 0]] for f in F], lo, hi


def take_off(m, node, wanted, name):
    """Makes the wanted loose pieces of a part a part of their own, in the same place. Returns its number."""
    label, _, _ = pieces(m, node)
    mesh, prims = m.j["meshes"][m.nodes[node]["mesh"]], []
    for p, l in zip(list(mesh["primitives"]), label):
        F = values(m.j, m.blob, p["indices"]).reshape(-1, 3).astype(int)
        go = np.isin(l, wanted)
        if go.any():
            prims.append(dict(p, indices=indices(m, F[go])))
            if go.all():
                mesh["primitives"].remove(p)
            else:
                p["indices"] = indices(m, F[~go])
    m.j["meshes"].append(dict(name=name, primitives=prims))
    return add(m, name, m.over.get(node), {"extras": dict(taken_from=m.nodes[node]["name"]), **{k: list(m.nodes[node][k]) for k in ("translation", "rotation", "scale") if k in m.nodes[node]}}, len(m.j["meshes"]) - 1)


def add(m, name, parent, place, mesh=None):
    n = dict(name=name, **place)
    if mesh is not None:
        n["mesh"] = mesh
    m.nodes.append(n)
    i = m.at[name] = len(m.nodes) - 1
    m.nodes[parent].setdefault("children", []).append(i)
    m.over[i] = parent
    m.changed = True
    return i


def into(m, node, parent):
    """Hangs a part under another without moving it. Both hang in the same space and the new parent isn't turned."""
    old = m.over[node]
    m.nodes[old]["children"].remove(node)
    m.nodes[parent].setdefault("children", []).append(node)
    shift = m.rest(parent, "translation") if old == m.over[parent] else 0
    m.nodes[node]["translation"] = [float(x) for x in m.rest(node, "translation") - shift]
    m.over[node] = parent


def tube(shapes):
    """Round bars: [(material, from, to, radius, radius at the end)] -> {material: (corners, normals, uvs, triangles)}"""
    out = {}
    for mat, a, b, r, e in shapes:
        a, b = np.array(a, float), np.array(b, float)
        z = (b - a) / np.linalg.norm(b - a)
        x = np.cross(z, (0, 1, 0) if abs(z[1]) < .9 else (1, 0, 0))
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        t = np.linspace(0, 2 * math.pi, 21)
        ring = np.cos(t)[:, None] * x + np.sin(t)[:, None] * y
        V, N, U, F, k = [], [], [], [], 0
        V += [a + ring * r, b + ring * e]
        N += [ring, ring]
        U += [np.column_stack([t / 6.283, t * 0]), np.column_stack([t / 6.283, t * 0 + 1])]
        F += [(i, i + 1, i + 22) for i in range(20)] + [(i, i + 22, i + 21) for i in range(20)]
        k = 42
        for c, rr, n in ((a, r, -z), (b, e, z)):
            V.append(np.vstack([c + ring * rr, c]))
            N.append(np.repeat([n], 22, 0))
            U.append(np.vstack([np.column_stack([np.cos(t), np.sin(t)]) * .5 + .5, [.5, .5]]))
            F += [(k + i, k + 21, k + i + 1) if n is not z else (k + i, k + i + 1, k + 21) for i in range(20)]
            k += 22
        V, N, U, F = np.vstack(V), np.vstack(N), np.vstack(U), np.array(F)
        if mat in out:
            o = out[mat]
            out[mat] = np.vstack([o[0], V]), np.vstack([o[1], N]), np.vstack([o[2], U]), np.vstack([o[3], F + len(o[0])])
        else:
            out[mat] = V, N, U, F
    return out


def new_mesh(m, name, shapes):
    prims, mats = [], [x["name"] for x in m.j["materials"]]
    for mat, (V, N, U, F) in tube(shapes).items():
        at = {}
        for key, X, kind in (("POSITION", V, "VEC3"), ("NORMAL", N, "VEC3"), ("TEXCOORD_0", U, "VEC2")):
            at[key] = m.store(X, kind)
        a = m.j["accessors"][at["POSITION"]]
        a["min"], a["max"] = [float(x) for x in np.float32(V).min(0)], [float(x) for x in np.float32(V).max(0)]
        prims.append(dict(attributes=at, indices=indices(m, F), material=mats.index(mat)))
    m.j["meshes"].append(dict(name=name, primitives=prims))
    return len(m.j["meshes"]) - 1


def graft(m, other, name):
    """A part that this model lost, from the model it was made from."""
    if name in m.at:
        return
    n, prims = other.nodes[other.at[name]], []
    mats = [x["name"] for x in m.j["materials"]]
    for p in other.j["meshes"][n["mesh"]]["primitives"]:
        at = {}
        for key, a in p["attributes"].items():
            if key in ("POSITION", "NORMAL", "TEXCOORD_0"):
                V = values(other.j, other.blob, a)
                at[key] = m.store(V, "VEC2" if key == "TEXCOORD_0" else "VEC3")
                if key == "POSITION":
                    m.j["accessors"][at[key]].update(min=[float(x) for x in V.min(0)], max=[float(x) for x in V.max(0)])
        prims.append(dict(attributes=at, indices=indices(m, values(other.j, other.blob, p["indices"])), material=mats.index(other.j["materials"][p["material"]]["name"])))
    m.j["meshes"].append(dict(name=name, primitives=prims))
    m.over = {c: i for i, x in enumerate(m.nodes) for c in x.get("children", [])}
    add(m, name, m.j["scenes"][m.j.get("scene", 0)]["nodes"][0], {k: n[k] for k in ("translation", "rotation", "scale") if k in n}, len(m.j["meshes"]) - 1)


def smooth(n=25):
    s = np.linspace(0, 1, n)
    return s * s * (3 - 2 * s)


def guns(m, ship, far):
    """Barrels that were part of the hull become parts of their own, with their Muzzle on them, and run out."""
    moves, damaged = {}, m is not ship
    for name in sorted(x for x in ship.at if re.fullmatch(r"Muzzle_\d\d", x)):
        i, spot, up = ship.at[name], np.zeros(3), []
        while i in ship.over:
            spot, i = spot + ship.rest(i, "translation"), ship.over[i]
            up += [ship.nodes[i]["name"], ship.nodes[i].get("extras", {}).get("taken_from")]
        for node in [k for k, n in enumerate(m.nodes) if "mesh" in n and re.sub("_Damaged$", "", n["name"]) in ("Fittings", *up)]:
            at, k = np.zeros(3), node
            while k in m.over:
                at, k = at + m.rest(k, "translation"), m.over[k]
            _, lo, hi = pieces(m, node)
            off = np.linalg.norm(np.maximum(0, np.maximum(lo + at - spot, spot - hi - at)), axis=1)
            own = np.flatnonzero((off < .4) & ((hi - lo)[:, :2].max(1) < 1.1) & ((hi - lo)[:, 2] > .8))
            if not len(own):
                continue
            box = lo[own].min(0) - .05, hi[own].max(0) + .05           # rings and tips that sit on the barrel come along
            own = np.union1d(own, np.flatnonzero((lo[:, :2] > box[0][:2]).all(1) & (hi[:, :2] < box[1][:2]).all(1) & (hi[:, 2] > box[0][2]) & (lo[:, 2] < box[1][2] + 1)))
            ahead = np.sign(spot[2] - (lo[own, 2].min() + hi[own, 2].max()) / 2 - at[2])
            gun = take_off(m, node, own, name.replace("Muzzle", "Gun"))
            if name in m.at:
                if ship.over[ship.at[name]] == m.over.get(gun) or not damaged and m.nodes[m.over[m.at[name]]]["name"] == m.nodes[m.over[gun]]["name"]:
                    into(m, m.at[name], gun)
                elif m.over[m.at[name]] == node:                       # the marker hung on the hull part the barrel came from
                    m.nodes[node]["children"].remove(m.at[name])
                    m.nodes[gun].setdefault("children", []).append(m.at[name])
                    m.over[m.at[name]] = gun
            moves[m.nodes[gun]["name"]] = (0, 0, far * ahead)
            break
    return moves


def own(m, kind, ship, tools):
    push, turn, mul, spin = tools
    m.over = {c: i for i, n in enumerate(m.nodes) for c in n.get("children", [])}
    f = os.path.basename(m.path)[:-4].replace("_damaged", "")
    lack = lambda c: c not in m.names()
    if kind in ("ship", "damaged ship") and lack("Weapons_Deploy"):
        if f in ("long_winter", "oathkeepers_anvil"):
            if ship is not m:
                ship.over = {c: i for i, n in enumerate(ship.nodes) for c in n.get("children", [])}
            moves = guns(m, ship, 1.2 if f == "long_winter" else 1.6)
            if moves:
                push(m, "Weapons_Deploy", moves)
        elif f == "unanimous":                                         # every lance and tube rises out of its socket
            push(m, "Weapons_Deploy", {n: spin(m.rest(m.at[n], "rotation"), (0, 3.2 if "Lance" in n else 4, 0)) for n in sorted(m.at) if re.fullmatch(r"(StillLance|ReminderTube)_\d\d", n)})
        elif f == "standing_order":                                    # every turret swings outward, in strict order
            out, rows = {}, sorted(n for n in m.at if re.match(r"(Compliance|Light)Lance_", n))
            for i, n in enumerate(rows):
                side = (1 if "Port" in n else -1) * (1 if "Upper" in n else -1) * math.radians(30 if "Compliance" in n else 40)
                t = np.append(0, i // 4 * .2 + np.linspace(0, 1.4, 25))
                r = m.rest(m.at[n], "rotation")
                out[m.at[n], "rotation"] = t, np.array([mul(r, turn((0, 1, 0), a * side)) for a in np.append(0, smooth())]), "LINEAR"
            if out:
                m.write("Weapons_Deploy", out)
    if f == "returning_place" and lack("Berth_01_Service_Extend"):     # two mended supply booms hang under each berth's arm and swing down to the ship
        dark, hull, gold, red = "Structural dark", "Hull linen", "Gold weld and sealant", "Terracotta coating"
        for b, way in (("01", -1), ("02", 1)):
            moves = {}
            for k, x in ((1, 1.7), (2, -1.7)):
                l = way * 1.0
                boom = new_mesh(m, f"Berth_{b}_Service_{k}", [
                    (dark, (-.7, 0, 0), (.7, 0, 0), .55, .55), (hull, (0, 0, 0), (0, 0, l * 11.6), .36, .28), (gold, (0, 0, l * 5.6), (0, 0, l * 6.1), .43, .43),
                    (red, (0, 0, l * 11.4), (0, 0, l * 12.5), .55, .55), (dark, (0, 0, l * 12.4), (0, 0, l * 13.2), .4, .32)])
                foot = new_mesh(m, f"Berth_{b}_ServiceMount_{k}", [(dark, (0, 0, 0), (-.5 * np.sign(x), 1.4, 0), .32, .5)])
                spot = [x, 2.9, -way * 121.0]
                add(m, f"Berth_{b}_ServiceMount_{k}", m.at[f"Berth_{b}"], dict(translation=spot), foot)
                n = add(m, f"Berth_{b}_Service_{k}", m.at[f"Berth_{b}"], dict(translation=spot), boom)
                t = np.append(0, (k - 1) * .4 + np.linspace(0, 2.6, 25))
                moves[n, "rotation"] = t, np.array([turn((1, 0, 0), a * math.radians(82) * -way * -1) for a in np.append(0, smooth())]), "LINEAR"
            m.write(f"Berth_{b}_Service_Extend", moves)
    if f == "quiet_word" and lack("Reload"):                           # the stock sleeve is the cell: back, out, home, and the barrel seats itself
        s = np.sin(np.linspace(0, math.pi, 31)) ** 2
        n, b = m.at["QuietWord_StockSleeve"], m.at["QuietWord_Barrel"]
        t = np.linspace(0, 1.4, 31)
        m.write("Reload", {(n, "translation"): (t, m.rest(n, "translation") + s[:, None] * (0, 0, -.07), "LINEAR"),
                           (b, "translation"): (np.linspace(.9, 1.7, 31), m.rest(b, "translation") + s[:, None] * (0, 0, -.02), "LINEAR")})
    if f == "shock_baton" and lack("Deploy"):                          # the last contact ring and the prongs run out on a rod
        body = m.at["Baton_Body"]
        _, lo, hi = pieces(m, body)
        head = take_off(m, body, np.flatnonzero(lo[:, 1] > .355), "Baton_Head")
        rod = new_mesh(m, "Baton_Rod", [("Bare metal", (0, .27, 0), (0, .405, 0), .0085, .0085)])
        add(m, "Baton_Rod", head, {}, rod)
        into(m, m.at["Tip"], head)
        push(m, "Deploy", {"Baton_Head": (0, .12, 0)}, .35)
    if f == "tender_eva" and lack("Visor_Close"):                      # Tenders shade their lamps instead of closing a visor
        out, t = {}, np.linspace(0, .8, 13)
        for e in ("eye_L", "eye_R"):
            out[m.at[e], "scale"] = t, m.rest(m.at[e], "scale") * np.column_stack([np.ones(13), np.ones(13), np.ones(13)]) * (1 - .45 * smooth(13))[:, None], "LINEAR"
        m.write("Visor_Close", out)


def flat_borrow(m, ship, mul, inv, spin):
    """Clips for a damaged ship whose parts were flattened: every part <name>_Damaged follows the undamaged ship's part of that name."""
    over = {c: i for i, n in enumerate(ship.nodes) for c in n.get("children", [])}
    from clips import sample
    pairs = {i: ship.at[n["name"][:-8]] for i, n in enumerate(m.nodes) if "mesh" in n and n["name"].endswith("_Damaged") and n["name"][:-8] in ship.at}
    for name in ship.names():
        if name in m.names():
            continue
        tr, out = ship.tracks(name), {}
        for here, there in pairs.items():
            line, i = [there], there
            while i in over:
                i = over[i]
                line.append(i)
            mine = {k: v for k, v in tr.items() if k[0] in line}
            if not mine:
                continue
            t = np.unique(np.concatenate([v[0] for v in mine.values()]).round(4))

            def world(moving):
                P, Q, G = np.zeros((len(t), 3)), np.tile([0., 0, 0, 1], (len(t), 1)), np.ones((len(t), 3))
                for i in line:                                         # from the part up to the root
                    p, q, g = (sample(*mine[i, k][:2], t, k == "rotation") if moving and (i, k) in mine else np.repeat(ship.rest(i, k)[None], len(t), 0) for k in ("translation", "rotation", "scale"))
                    P, Q, G = p + spin(q, P * g), mul(q, Q), G * g if i == there else G
                return P, Q, G
            (p, q, g), (p0, q0, g0) = world(True), world(False)
            r, s = mul(q, inv(q0)), g / np.where(np.abs(g0) < 1e-9, 1, g0)
            out[here, "translation"] = t, p - spin(r, s * p0), "LINEAR"
            out[here, "rotation"] = t, r, "LINEAR"
            if np.ptp(s) > 1e-4 or abs(s - 1).max() > 1e-4:
                out[here, "scale"] = t, s, "LINEAR"
        if out:
            m.write(name, out)
