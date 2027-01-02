"""The movements of the player's own arms, as the player sees them: made for one camera that stands still at the eyes.

    python tools/first_person_clips.py <person.glb> <out.glb> [species=human] [only=Press,Aim]        first_person.py calls this

The person keeps the skeleton of our people, so a clip here has the name of the clip that everybody else sees, and both can run side by side. What differs: the eyes stay where they
are, and the arms come up to where a player sees them. Distances below are in meters from the eyes (right, ahead, up) for a person of 1.75 m, and scaled to each body.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import movement as mv  # noqa: E402
import retarget as rt  # noqa: E402
from movement import ARM, FPS, SIDE, curve, smooth, vec  # noqa: E402
from retarget import LOOPS as BODY_LOOPS, act, cross, euler, flow, loopy, rx, rz, unit  # noqa: E402

CLIPS = ["Idle", "Walk", "Run", "Press", "Pull", "Console", "Pick_Up", "Take", "Give", "Hold", "Scan", "Steer", "Steer_Left", "Steer_Right", "Steer_Up", "Steer_Down", "Steer_Faster", "Steer_Slower", "Climb",
         "Ready", "Aim", "Shoot", "Draw", "Put_Away", "Guard", "Strike_Light", "Strike_Heavy", "Block", "Grab",
         "Melee_Guard", "Melee_Light", "Melee_Heavy", "Melee_Block", "Melee_Draw", "Melee_Put_Away"]
LOOPS = {"Idle", "Walk", "Run", "Console", "Hold", "Scan", "Steer", "Climb", "Ready", "Aim", "Guard", "Melee_Guard"}
FINGERS = [f"{f}_0{n}" for f in ("thumb", "index", "middle", "ring", "little") for n in (1, 2, 3)]
STICK, LEVERS = (.315, .05, -.475), (-.52, -.008, -.535)                      # the shuttle's controls, from the eyes of a pilot in Seat_01


class Eyes(rt.Body):
    """Body, with the camera at the eyes."""

    def __init__(self, *a):
        super().__init__(*a)
        r = self.r
        self.eye = np.array(self.still.world("head")[1][0]) + np.array([0, -.09 * r.size, r.eye - r.p("head")[2]])
        self.width = abs(r.p("upper_arm_L")[0]) / .165

    def make(self, name):
        p, note = getattr(self, name)()
        note = {k: v for k, v in note.items() if k in ("at_s", "strikes_at_s", "fires_at_s", "press_xyz_m", "hand_takes_it_at_s", "hand_lets_go_at_s")}
        if name in LOOPS:
            loopy(p)
        return p, note

    # ---- places before the eyes
    def at(self, q):
        q = np.asarray(q, float)
        return self.eye + np.stack([-q[..., 0], -q[..., 1], q[..., 2]], -1) * self.r.size

    def toward(self, q):
        q = np.asarray(q, float)
        return np.stack([-q[..., 0], -q[..., 1], q[..., 2]], -1)

    def calm(self, F, life=1.0):
        """A standing person whose chest breathes."""
        p = self.stand(F)
        u = 2 * math.pi * np.arange(F) / max(F - 1, 1)
        p.Q["chest"] = p.q("chest") @ rx(.5 * life * np.sin(u * max(1, round((F - 1) / FPS / 4))))
        self.arms_down(p)
        return p

    def breath(self, F, size=.003):
        """A small drift that hands held up always have: (right, ahead, up) in meters."""
        u, n = 2 * math.pi * np.arange(F) / (F - 1), max(1, round((F - 1) / FPS / 4))
        return np.stack([.7 * np.sin(u + .6), .5 * np.sin(u * (n + 1) + 1), np.sin(u * n)], -1) * size

    def hand(self, p, t, at, up, ahead=None, elbow=None, curl=74, which=None):
        """The fist at a place before the eyes. up: where the thumb end of what it holds points, ahead: where the fingers point."""
        s = 1 if t == "R" else -1
        el = self.toward(elbow if elbow is not None else (s * .55, -.25, -1))
        self.grasp(p, t, self.at(at), self.toward(up), None if ahead is None else self.toward(ahead), el, curl)

    def flat(self, p, t, at, point, palm, curl=18, elbow=None):
        """An open hand, its knuckles at a place."""
        s = 1 if t == "R" else -1
        el = self.toward(elbow if elbow is not None else (s * .55, -.25, -1))
        f = unit(np.broadcast_to(self.toward(point), (p.F, 3)))
        self.reach(p, t, self.at(at) - f * .09 * self.r.size, f, self.toward(palm), el)
        p.curl(t, curl, self.s)

    def keys(self, F, *keys):
        return flow([(k[0] * (F - 1), tuple(np.ravel(k[1]))) for k in keys], np.arange(F))

    def between(self, p, q, w, side="R"):
        p.mix(q, np.broadcast_to(w, (p.F,)), ARM(side, self.r.names))

    def level(self, p, lift=(0, 0, 0)):
        """Any body clip, moved so that its eyes stay at the camera. lift: what the arms come up by, so that the player sees them."""
        D, h = p.world("head")
        now = h + act(D, np.array([0, -.09 * self.r.size, self.r.eye - self.r.p("head")[2]]))
        p.root = p.root + self.eye - now + self.toward(np.array(lift)) * self.r.size
        return p

    def finger(self, p, t="R", press=0.0):
        """The index finger stretched out, the others folded."""
        ax = cross(self.r.along[t], self.r.palm[t])
        p.curl(t, 52, self.s)
        for n, g in (("index_01_", 10), ("index_02_", 8), ("index_03_", 5)):
            p.turn(n + t, rt.rot(ax, g + press))

    # ---- nothing in the hands
    def Idle(self):
        p = self.calm(241)
        return p, {}

    def moving(self, name, up, bend):
        """The arms of the body's own clip, seen from a chest that stays nearly still."""
        src, _ = getattr(super(), name)()
        p = self.stand(src.F)
        u = 2 * math.pi * np.arange(src.F) / (src.F - 1)
        p.Q["chest"] = p.q("chest") @ rz(3 * np.sin(u))
        for t in "LR":
            for n in ARM(t, self.r.names):
                p.Q[n] = src.q(n)
            D = p.world(f"upper_arm_{t}")[0]
            p.aim(f"upper_arm_{t}", rx(up) @ D)
            p.aim(f"forearm_{t}", rx(bend) @ p.world(f"forearm_{t}")[0])
        return p, {}

    def Walk(self):
        return self.moving("Walk", 0, 0)

    def Run(self):
        p, _ = self.moving("Run", 0, 0)
        u = 2 * math.pi * np.arange(p.F) / (p.F - 1)
        src, _ = super().Run()
        phase = np.argmax(-src.world("hand_R")[1][:, 1]) / (p.F - 1) * 2 * math.pi
        for t, s in (("R", 1), ("L", -1)):
            go = s * np.cos(u - phase)                                        # 1: this fist is in front
            at = np.stack([s * (.20 - .05 * go), .24 + .17 * go, -.34 + .09 * go], -1)
            self.hand(p, t, at, np.stack([-s * .25 + 0 * go, .55 - .30 * go, 1 + 0 * go], -1), np.stack([-s * .25 + 0 * go, 1 + 0 * go, .15 + .25 * go], -1), (s * .5, -1, -.45), 58)
        return p, {}

    def Press(self):
        """The index finger touches what the player looks at, 0.55 m ahead."""
        F, k = 37, 14
        p, t = self.calm(F), np.arange(F)
        q = p.copy()
        push = np.exp(-((t - k) / 2.6) ** 2)
        w = np.minimum(smooth(t, 0, k - 2), 1 - smooth(t, k + 4, F - 1))
        pad = np.where(self.r.weight("index_03_R") > .9)[0]
        want = self.at((.03, .55, -.05))
        spot = self.at(np.stack([.05 + .10 * (1 - w), .37 + .025 * push - .17 * (1 - w), -.115 - .20 * (1 - w)], -1))
        for _ in range(4):
            self.reach(q, "R", spot, self.toward((-.16, 1, .16)), self.toward((-.35, .1, -1)), self.toward((.6, -.2, -1)))
            self.finger(q, "R")
            tip = q.skin(pad)[k]
            tip = tip[tip[:, 1].argmin()]
            spot = spot + (want - tip) * (1, 1, 1)
        self.between(p, q, smooth(t, 0, 6) * (1 - smooth(t, F - 9, F - 1)))
        return p, dict(at_s=round(k / FPS, 2), press_xyz_m=[round(float(v), 3) for v in want])

    def Pull(self):
        """A lever or a handle: the hand closes round it, pulls, and lets go."""
        F = 61
        p, t = self.calm(F), np.arange(F) / (F - 1)
        q = p.copy()
        K = self.keys(F, (0, (.20, .25, -.42, 20)), (.26, (.10, .50, -.12, 16)), (.38, (.10, .51, -.12, 72)), (.66, (.11, .34, -.17, 74)), (.76, (.11, .34, -.17, 60)), (1, (.20, .25, -.44, 20)))
        self.hand(q, "R", K[:, :3], (-1, 0, .06), np.stack([0 * t, 1 + 0 * t, .30 - .35 * smooth(t, .3, .66)], -1), (.7, -.3, -1), K[:, 3])
        self.between(p, q, smooth(t, 0, .18) * (1 - smooth(t, .82, 1)))
        return p, dict(at_s=round(.38 * (F - 1) / FPS, 2))

    def Console(self):
        """Both hands at work on a panel or a pad before the player."""
        F = 181
        p, u = self.calm(F), np.arange(F) / (F - 1)
        spots = {"L": [(0, (-.15, .42, 0)), (.14, (-.15, .42, 0)), (.22, (-.21, .46, 0)), (.38, (-.20, .46, 0)), (.47, (-.10, .43, 0)), (.66, (-.11, .43, 0)), (.76, (-.17, .47, 0)), (.92, (-.17, .47, 0))],
                 "R": [(0, (.12, .44, 0)), (.09, (.12, .44, 0)), (.18, (.19, .47, 0)), (.30, (.19, .47, 0)), (.40, (.14, .42, 0)), (.55, (.13, .42, 0)), (.63, (.21, .45, 0)), (.80, (.20, .45, 0))]}
        for t, s in (("R", 1), ("L", -1)):
            k = curve(spots[t], u, True)
            fast = np.linalg.norm(np.gradient(k, axis=0), axis=1)
            move = np.convolve(np.r_[fast[-5:-1], fast, fast[1:5]], np.ones(9) / 9, "valid") * 60
            tap = np.maximum(np.sin(2 * math.pi * u * 13 + (0 if s > 0 else 1.7)), 0) ** 3 * (1 - smooth(move, .1, .6))
            at = k + np.stack([0 * u, 0 * u, -.235 + .020 * smooth(move, .1, .8) - .006 * tap], -1)
            self.flat(p, t, at, (-s * .22, 1, -.22), (-s * .12, -.15, -1), 30)
            ax = cross(self.r.along[t], self.r.palm[t])
            p.turn(f"index_01_{t}", rt.rot(ax, 16 + 11 * tap))
            p.turn(f"index_02_{t}", rt.rot(ax, 16 + 5 * tap))
            p.turn(f"index_03_{t}", rt.rot(ax, 8))
        return p, {}

    def Pick_Up(self):
        """Down to something at the edge of view, and up with it into Hold."""
        F = 46
        p, t = self.calm(F), np.arange(F) / (F - 1)
        q = p.copy()
        K = self.keys(F, (0, (.20, .20, -.45, 20)), (.36, (.06, .52, -.34, 14)), (.50, (.06, .53, -.36, 62)), (1, (.17, .40, -.20, 62)))
        w = smooth(t, .48, 1)[:, None]
        self.hand(q, "R", K[:, :3], unit(np.array([-.9, .25, .1]) * (1 - w) + np.array([-.30, .12, 1]) * w), unit(np.array([.15, .5, -1.]) * (1 - w) + np.array([-.30, 1, .05]) * w), (.7, -.35, -.9), K[:, 3])
        self.between(p, q, smooth(t, 0, .2))
        return p, dict(at_s=round(.5 * (F - 1) / FPS, 2), ends="the first pose of Hold")

    def Take(self):
        """An open hand held out for what somebody gives, which then comes to Hold."""
        F = 61
        p, t = self.calm(F), np.arange(F) / (F - 1)
        q = p.copy()
        K = self.keys(F, (0, (.20, .22, -.44, 24)), (.30, (.08, .50, -.20, 16)), (.48, (.08, .505, -.20, 20)), (.58, (.08, .50, -.20, 62)), (1, (.17, .40, -.20, 62)))
        w = smooth(t, .56, 1)[:, None]
        self.hand(q, "R", K[:, :3], unit(np.array([.75, .2, .55]) * (1 - w) + np.array([-.30, .12, 1]) * w), unit(np.array([-.35, 1, -.05]) * (1 - w) + np.array([-.30, 1, .05]) * w), (.5, -.35, -1), K[:, 3])
        self.between(p, q, smooth(t, 0, .2))
        return p, dict(at_s=round(.55 * (F - 1) / FPS, 2), ends="the first pose of Hold")

    def Give(self):
        """From Hold: held out to somebody, let go, and the hand comes back empty."""
        F = 61
        p, t = self.calm(F), np.arange(F) / (F - 1)
        q = p.copy()
        K = self.keys(F, (0, (.17, .40, -.20, 62)), (.34, (.06, .54, -.17, 62)), (.50, (.06, .545, -.17, 60)), (.60, (.06, .54, -.175, 18)), (1, (.20, .22, -.46, 22)))
        w = smooth(t, 0, .34)[:, None]
        self.hand(q, "R", K[:, :3], unit(np.array([-.30, .12, 1]) * (1 - w) + np.array([.35, .30, 1.]) * w), unit(np.array([-.30, 1, .05]) * (1 - w) + np.array([-.15, 1, -.1]) * w), (.6, -.35, -1), K[:, 3])
        self.between(p, q, 1 - smooth(t, .80, 1))
        return p, dict(at_s=round(.58 * (F - 1) / FPS, 2))

    def Hold(self):
        """A thing in the right hand, where the player can look at it: a clamp, a lamp, a cup."""
        F = 241
        p = self.calm(F)
        b = self.breath(F)
        self.hand(p, "R", np.array([.17, .40, -.20]) + b, (-.30, .12, 1), np.stack([-.30 + 2 * b[:, 0], 1 + 0 * b[:, 0], .05 + 3 * b[:, 2]], -1), (.7, -.35, -.9), 62)
        return p, {}

    def Scan(self):
        """The science tool before the eyes, its screen readable, swept slowly."""
        F = 241
        p, u = self.calm(F), np.arange(F) / (F - 1)
        sweep = curve([(0, 0), (.22, -1), (.34, -1), (.62, 1), (.78, 1)], u, True)
        b = self.breath(F, .0025)
        g = self.held["scanner"]
        at = np.array([.075, .40, -.165]) + np.stack([.045 * sweep, -.010 * np.abs(sweep), .006 * np.sin(4 * math.pi * u)], -1) + b
        turn = rz(-9 * sweep)
        if g["shaft"] == "level":                                             # a slate on the upturned palm
            self.hand(p, "R", at, (1, 0, .1), (-.15, 1, .1), (.6, -.3, -1))
        else:
            up, ahead = ((0, 1, .05), (-1, 0, 0)) if g["shaft"] == "ahead" else ((-.08, -.16, 1), (-.10, 1, .10))
            self.hand(p, "R", at, act(turn, np.array(up, float)), act(turn, np.array(ahead, float)), (.6, -.3, -1))
        return p, {}

    def Grab(self):
        """The left hand takes hold of somebody at arm's length, and pulls."""
        F = 37
        p, _ = self.Guard()
        p = rt.Pose(self.r, F)
        g, _ = self.Guard()
        p.Q, p.root = {n: np.repeat(m[:1], F, 0) for n, m in g.Q.items()}, np.repeat(g.root[:1], F, 0)
        t, q = np.arange(F) / (F - 1), p.copy()
        K = self.keys(F, (0, (-.16, .34, -.16, 40)), (.26, (-.06, .56, -.12, 8)), (.38, (-.06, .575, -.12, 78)), (.68, (-.12, .33, -.20, 82)), (1, (-.16, .34, -.18, 50)))
        self.hand(q, "L", K[:, :3], (.55, .05, 1), (.12, 1, .12), (-.6, -.3, -1), K[:, 3])
        self.between(p, q, np.minimum(smooth(t, 0, .2), 1 - smooth(t, .8, 1)), "L")
        return p, dict(at_s=round(.36 * (F - 1) / FPS, 2))

    # ---- fists
    def fists(self, F):
        p, b = self.calm(F), self.breath(F, .005)
        u = 2 * math.pi * np.arange(F) / (F - 1)
        sway = np.stack([.010 * np.sin(u), .006 * np.sin(2 * u + 1), .006 * np.sin(2 * u)], -1) + b
        return p, {"R": np.array([.155, .33, -.185]) + sway, "L": np.array([-.125, .43, -.150]) + sway[::-1] * (1, -1, 1)}

    def fist(self, p, t, at, roll=0.0, aim=(0, 1, .25), curl=82):
        """roll: 0 with the thumb up, 1 with the back of the hand up."""
        s = 1 if t == "R" else -1
        roll = np.broadcast_to(np.asarray(roll, float), (p.F,))
        up = np.stack([-s * np.sin(roll * 1.45), .22 * np.cos(roll), np.cos(roll * 1.45)], -1)
        self.hand(p, t, at, up, np.broadcast_to(np.array(aim, float), (p.F, 3)) + np.array([-s * .22, 0, 0]), (s * (.75), -.35, -.9), curl)

    def Guard(self):
        p, K = self.fists(181)
        for t in "LR":
            self.fist(p, t, K[t], .35)
        return p, {}

    def punch(self, F, hit, right, left, note="strikes_at_s"):
        """right, left: keys of (time, place, roll)."""
        p = self.calm(F)
        g, K = self.fists(3)
        for t, ks in (("R", right), ("L", left)):
            home = (*K[t][0], .35)
            k = self.keys(F, (0, home), *[(a, (*b, c)) for a, b, c in ks], (1, home))
            self.fist(p, t, k[:, :3], k[:, 3])
        return p, {note: round(hit * (F - 1) / FPS, 2)}

    def Strike_Light(self):
        """A straight left, quickly back."""
        return self.punch(25, .36, [(.36, (.165, .30, -.17), .35)], [(.12, (-.13, .40, -.155), .4), (.36, (-.015, .655, -.055), 1.0), (.48, (-.02, .63, -.06), 1.0)])

    def Strike_Heavy(self):
        """A right with the whole body behind it."""
        return self.punch(40, .44, [(.22, (.235, .22, -.19), .2), (.44, (.01, .68, -.055), 1.0), (.55, (-.02, .655, -.07), 1.0)], [(.44, (-.15, .28, -.13), .2), (.60, (-.15, .29, -.13), .2)])

    def Block(self):
        """Both forearms up before the face, which stays visible between them."""
        p = self.calm(31)
        t = np.arange(31) / 30
        _, K = self.fists(3)
        for s, h in ((1, "R"), (-1, "L")):
            home = (*K[h][0], .35)
            k = self.keys(31, (0, home), (.28, (s * .085, .30, -.015, .05)), (.62, (s * .09, .285, -.02, .05)), (1, home))
            self.fist(p, h, k[:, :3], k[:, 3], (0, .35, 1))
        return p, dict(at_s=.28)

    # ---- weapons
    def gun_view(self, F, at, aim=(0, 1, 0), lean=0.0):
        """The long-range weapon at a place before the eyes. at: its handle. aim: where the muzzle points. lean: degrees that it tips to the left."""
        p, g = self.calm(F), self.held["gun"]
        at = np.broadcast_to(np.asarray(at, float), (F, 3))
        f = unit(np.broadcast_to(self.toward(aim), (F, 3)))
        side = unit(cross(np.array([0, 0, 1.]), f))                            # the weapon's left
        up = cross(f, side)
        a = np.radians(np.broadcast_to(lean, (F,)))[:, None]
        side, up = side * np.cos(a) - up * np.sin(a), up * np.cos(a) + side * np.sin(a)
        W = np.stack([side, up, f], -1)
        fist, spot = W @ g["mark"], self.at(at)
        self.grasp(p, "R", spot, fist[..., 1], fist[..., 2], self.toward((.75, -.25, -1)))
        if g["hands"] == 2:
            x, y, z = g["off"]
            off = spot + side * x + up * y + f * min(z, .30 * self.r.size + .02)
            if g["fore"]:
                self.grasp(p, "L", off, fist[..., 1], None, self.toward((-.6, -.1, -1)), 74)
            else:
                self.grasp(p, "L", off - up * .02, f, None, self.toward((-.6, -.1, -1)), 48)
        return p

    def sights(self):
        """Where the handle is when the eye looks along the sights, or just over them."""
        g = self.held["gun"]
        return np.array([.0, .30 if g["hands"] == 2 else .46, -(g["sight"] + .022) / self.r.size])

    low = (np.array([.145, .245, -.255]), (-.10, 1, .03), 4)                 # handle, aim and tilt of a weapon that is carried ready

    def Ready(self):
        """The weapon carried at the ready, low and to the right, so that the view stays free."""
        F = 241
        b = self.breath(F, .004)
        at, aim, lean = self.low
        return self.gun_view(F, at + b, np.array(aim) + np.stack([0 * b[:, 0], 0 * b[:, 0], 2 * b[:, 2]], -1), lean), {}

    def Aim(self):
        F = 181
        b = self.breath(F, .0015)
        return self.gun_view(F, self.sights() + b, np.array([0, 1., 0]) + b * (1, 0, 1)), {}

    def Shoot(self):
        F = 20
        t = np.arange(F) / FPS
        k = np.where(t > .05, np.exp(-(t - .05) * 11) * np.minimum((t - .05) * 30, 1), 0) / .77
        k[-1] = 0
        return self.gun_view(F, self.sights() + np.stack([.001 * k, -.024 * k, .007 * k], -1), np.stack([0 * k, 1 + 0 * k, .050 * k], -1)), dict(fires_at_s=.05)

    def Draw(self):
        """The weapon comes up from the right, into Ready."""
        F = 37
        t = np.arange(F) / (F - 1)
        at, aim, lean = self.low
        K = self.keys(F, (0, (.26, -.02, -.52, .9, .1, .9)), (.55, (.17, .24, -.24, -.25, 1, .22)), (1, (*at, *aim)))
        p = self.gun_view(F, K[:, :3], K[:, 3:], lean + 12 * np.sin(math.pi * t))
        q = self.calm(F)
        self.between(p, q, 1 - smooth(t, 0, .22))
        self.between(p, q, 1 - smooth(t, .30, .72), "L")
        return p, dict(hand_takes_it_at_s=round(.12 * (F - 1) / FPS, 2), ends="the first pose of Ready")

    def Put_Away(self):
        return self.backward(*self.Draw(), "hand_takes_it_at_s", "hand_lets_go_at_s")

    # a weapon that strikes: keys are (time, main hand, where the weapon points)
    club = ((.17, .36, -.235), (-.30, .32, 1))

    def swing(self, F, keys, b=None):
        p = self.calm(F)
        two, m = self.held["melee"]["hands"] == 2, self.held["melee"]
        home = (*self.club[0], *unit(np.array(self.club[1], float)))
        K = self.keys(F, (0, home), *[(a, (*c, *unit(np.array(d, float)))) for a, c, d in keys], (1, home)) if keys else np.repeat(np.array(home)[None], F, 0)
        at, U = K[:, :3] + (0 if b is None else b), unit(K[:, 3:] + (0 if b is None else 2.5 * b))
        if m["shaft"] == "fingers" and not two:
            self.hand(p, "R", at, (0, -.4, 1), U, (.75, -.35, -.8))
        else:
            self.hand(p, "R", at, U, None, (.75, -.35, -.8))
        if two:
            d = np.clip(m["off"], -.30, .26 * self.r.size)
            self.hand(p, "L", at + U * d / self.r.size, U, None, (-.8, -.2, -.6))
        else:                                                                 # the free hand keeps somebody off
            c = np.array([-.17, .36, -.215]) + (0 if b is None else b[::-1])
            self.flat(p, "L", np.broadcast_to(c, (F, 3)), (.35, .75, .75), (.25, 1, -.55), 30)
        return p

    def Melee_Guard(self):
        b = self.breath(181, .005)
        return self.swing(181, [], b), {}

    def Melee_Light(self):
        """A quick cut from the right to the left."""
        F = 31
        return self.swing(F, [(.22, (.25, .30, -.12), (.55, -.45, 1)), (.42, (.05, .52, -.17), (-.35, 1, .25)), (.56, (-.14, .44, -.25), (-1, .55, -.05)), (.74, (-.02, .38, -.25), (-.9, .4, .5))]), dict(strikes_at_s=round(.42 * (F - 1) / FPS, 2))

    def Melee_Heavy(self):
        """Raised over the right shoulder and down."""
        F = 46
        return self.swing(F, [(.34, (.19, .24, .03), (.15, -.9, .75)), (.52, (.06, .50, -.12), (-.10, 1, .30)), (.63, (.00, .47, -.30), (-.15, .95, -.50)), (.80, (.08, .40, -.29), (-.35, .6, .6))]), dict(strikes_at_s=round(.52 * (F - 1) / FPS, 2))

    def Melee_Block(self):
        """The weapon across the view, high, its tip to the left."""
        F = 37
        return self.swing(F, [(.26, (.20, .38, -.015), (-1, .12, .28)), (.60, (.20, .37, -.02), (-1, .12, .28))]), dict(at_s=round(.26 * (F - 1) / FPS, 2))

    def Melee_Draw(self):
        F = 31
        t = np.arange(F) / (F - 1)
        p = self.swing(F, [(.35, (-.02, .25, -.38), (-.5, .9, -.2))])
        q = self.calm(F)
        self.between(p, q, 1 - smooth(t, 0, .32))
        self.between(p, q, 1 - smooth(t, .35, .85), "L")
        return p, dict(hand_takes_it_at_s=round(.15 * (F - 1) / FPS, 2), ends="the first pose of Melee_Guard")

    def Melee_Put_Away(self):
        return self.backward(*self.Melee_Draw(), "hand_takes_it_at_s", "hand_lets_go_at_s")

    # ---- on a ladder: rungs 0.30 m apart, 0.42 m before the eyes
    def Climb(self):
        src, note = super().Climb()
        return self.level(src), {}

    # ---- in a pilot's seat: put the person ON Seat_01, as for Seated
    def seated(self, F):
        p = self.calm(F)
        s, _ = super().Seated()
        for n in s.Q:
            p.Q[n] = np.repeat(s.q(n)[:1], F, 0)
        p.root = np.repeat(s.root[:1], F, 0)
        D, h = p.world("head")
        self.sits = (h + act(D, np.array([0, -.09 * self.r.size, self.r.eye - self.r.p("head")[2]])))[0]
        return p

    def steer(self, F, stick=(0, 0), lever=0.0, b=0.0):
        """stick: degrees to the right and ahead, lever: meters ahead. The controls stand where the shuttle has them, whatever the size of the pilot."""
        p = self.seated(F)
        world = lambda q: np.array([0, 0, 1.29]) + np.array([0, -.08, 0]) + self.toward(np.asarray(q, float))
        right, ahead = np.broadcast_to(stick[0], (F,)), np.broadcast_to(stick[1], (F,))
        U = np.stack([np.sin(np.radians(right)), np.sin(np.radians(ahead)) + .04, np.cos(np.radians(right))], -1)
        pivot = np.array(STICK) - (0, 0, .12)
        self.grasp(p, "R", world(pivot + unit(U) * .12) + b, self.toward(U), self.toward((-.25, 1, 0)), self.toward((.7, -.5, -1)), 68)
        at = np.array(LEVERS) + np.stack([0 * right, np.broadcast_to(lever, (F,)), 0 * right], -1)
        f = self.toward((.10, 1, -.25))
        self.reach(p, "L", world(at) + self.toward((0, -.075, .050)) * self.r.size, np.broadcast_to(f, (F, 3)), self.toward((.05, -.1, -1)), self.toward((-.7, -.5, -1)))
        p.curl("L", 46, self.s)
        return p

    def Steer(self):
        F = 241
        u = 2 * math.pi * np.arange(F) / (F - 1)
        return self.steer(F, (.8 * np.sin(u) + .5 * np.sin(3 * u), .7 * np.sin(2 * u + 1) - .7 * math.sin(1)), .003 * np.sin(u)), {}

    def way_to(self, stick, lever=0.0):
        """Half a second from rest to the end of the way: a game goes to the moment that fits how far the player steers."""
        w = smooth(np.arange(16), 0, 15)
        return self.steer(16, (stick[0] * w, stick[1] * w), lever * w), {}

    def Steer_Left(self):
        return self.way_to((-14, 0))

    def Steer_Right(self):
        return self.way_to((14, 0))

    def Steer_Up(self):
        return self.way_to((0, -14))

    def Steer_Down(self):
        return self.way_to((0, 14))

    def Steer_Faster(self):
        return self.way_to((0, 0), .07)

    def Steer_Slower(self):
        return self.way_to((0, 0), -.07)


def make(source, target, species="human", only=None):
    """Writes target: the person with these clips and no others, and the marker Eyes where the camera belongs."""
    import json
    keep = rt.Body, rt.CLIPS, rt.EXTRAS, rt.LOOPS
    made = []

    def body(*a):
        made.append(Eyes(*a))
        return made[0]
    settings = json.load(open(os.path.splitext(source)[0] + ".movement.json", encoding="utf-8"))["settings"] if os.path.exists(os.path.splitext(source)[0] + ".movement.json") else {}
    try:
        g = mv.Glb(source)
        g.j["animations"] = []
        g.save(target)
        rt.Body, rt.CLIPS, rt.EXTRAS, rt.LOOPS = body, CLIPS, [], LOOPS
        rt.build(target, target, species, settings, only)
    finally:
        rt.Body, rt.CLIPS, rt.EXTRAS, rt.LOOPS = keep
    g, b = mv.Glb(target), made[0]
    # glTF: x to their left, y up, z ahead
    def mark(name, at):
        n = dict(name=name, translation=[float(at[0]), float(at[2]), float(-at[1])])
        g.j["nodes"] = [*g.j["nodes"], n]
        g.j["scenes"][0]["nodes"].append(len(g.j["nodes"]) - 1)
    mark("Eyes", b.eye)
    if hasattr(b, "sits"):
        mark("Eyes_Seated", b.sits)
    g.save(target)
    print({t: round(v * 1000, 1) for t, v in b.slip.items()}, "mm: how far a hand missed its place at most")
    return b


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if "=" not in a]
    opt = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
    make(args[0], args[1], opt.get("species", "human"), opt["only"].split(",") if "only" in opt else None)
