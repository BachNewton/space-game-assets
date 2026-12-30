"""Clothing helpers shared by the civilians and the field outfit: body sections, limbs and collars."""
import math

from mathutils import Matrix, Vector
from hallin import *

TRUNK, SKIRT = ["hips", "spine", "chest"], ["hips", "spine", "chest", "thigh_L", "thigh_R"]
SQ = 2.3
BODY = [(.70, .250, .195, .004), (.84, .246, .190, .004), (1.00, .236, .182, .004), (1.14, .230, .176, .002), (1.28, .240, .178, 0),
        (1.40, .256, .182, 0), (1.49, .258, .174, .004), (1.555, .220, .149, .010), (1.60, .150, .122, .012), (1.625, .118, .108, .012)]


def shaped(hem, wide, belly=0.0):
    """The body's sections cut off at a hem, wider or slimmer, with a rounder middle if asked."""
    rows = [at_z(BODY, hem)] + [r for r in BODY if r[0] > hem + .03]
    out = []
    for z, rx, ry, y in rows:
        k = 1 + (wide - 1) * min(max((1.60 - z) / .12, 0), 1)
        b = belly * math.exp(-((z - 1.08) / .20) ** 2)
        out.append((z, rx * k + b * .5, ry * k + b, y - b * .6))
    return out


def around(rows, levels, square=SQ, sides=48):
    return [[surf(rows, z, 2 * math.pi * k / sides, g, square) for k in range(sides)] for z, g in levels]


def limbs(fig, sleeve, cuff, leg, boot, trim, skin, girth=1.0, boot_top=.385, rolled=False):
    """Sleeves, hands, trousers and boots, plain and soft."""
    for tag in "LR":
        d, o = side(tag, ARM_DIR), side(tag, SHOULDER)
        arm = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        g = girth
        rows = [(-.085, .045, .040), (-.055, .080 * g, .071 * g), (0, .099 * g, .089 * g), (.07, .097 * g, .089 * g), (.18, .085 * g, .080 * g), (.30, .075 * g, .073 * g), (.37, .074 * g, .071 * g)]
        if rolled:                                    # sleeves turned up to the elbow, forearm bare
            fig.tube(o, d, rows + [(.42, .070 * g, .067 * g)], sleeve, arm, sides=22, per=3)
            fig.tube(o, d, [(.385, .060, .058), (.388, .081 * g, .078 * g), (.41, .084 * g, .081 * g), (.435, .081 * g, .078 * g), (.440, .050, .048)], cuff, [f"upper_arm_{tag}", f"forearm_{tag}"], sides=24, per=2)
            fig.tube(o, d, [(.40, .052, .050), (.47, .052, .049), (.56, .042, .037), (.625, .036, .030)], skin, [f"forearm_{tag}"], sides=16, per=2)
        else:
            fig.tube(o, d, rows + [(.48, .069 * g, .066 * g), (.590, .063, .059)], sleeve, arm, sides=22, per=3)
            fig.tube(o, d, [(.572, .058, .054), (.576, .069, .065), (.60, .071, .067), (.622, .067, .063), (.627, .050, .045)], cuff, [f"forearm_{tag}"], sides=24, per=2)
        bare_hand(fig, tag, skin)
        x = side(tag, HIP).x
        low = [(boot_top - .03, .060, .066, .012), (boot_top + .05, .066, .072, .012)] if boot_top < .30 else []
        fig.stack(low + [(.32, .070, .076, .010), (.45, .077 * g, .084 * g, .002), (.55, .081 * g, .089 * g, -.002), (.68, .092 * g, .102 * g, .002), (.85, .101 * g, .116 * g, .004), (1.0, .085, .110, .004)],
                  leg, [f"thigh_{tag}", f"shin_{tag}"], x=x * 1.05, sides=24)
        top = [r for r in [(0, .062, .155, -.045), (.012, .067, .162, -.045), (.040, .067, .160, -.044), (.072, .064, .140, -.032), (.105, .061, .106, -.008),
                           (.150, .063, .080, .012), (.24, .070, .076, .012), (.34, .079, .084, .008), (.385, .082, .088, .006)] if r[0] <= boot_top]
        fig.stack(top, boot, [f"shin_{tag}", f"foot_{tag}"], x=x * 1.10, sides=24, per=3)
        z, (rx, ry, yc) = top[-1][0], top[-1][1:]
        fig.stack([(z - .014, rx - .006, ry - .006, yc), (z - .010, rx + .009, ry + .009, yc), (z + .012, rx + .012, ry + .012, yc), (z + .034, rx + .007, ry + .007, yc), (z + .038, rx - .012, ry - .012, yc)],
                  trim, [f"shin_{tag}"], x=x * 1.10, sides=24, per=2)


def collar(fig, outer, inner, r=.120, w=.034, z=1.610):
    m = Matrix.Translation((0, .008, z)) @ Matrix.Rotation(math.radians(7), 4, "X")
    fig.ring(m, r, w, outer, ["chest", "neck"], 40, 14, .98)
    fig.ring(m @ Matrix.Translation((0, 0, .012)), .098, .027, inner, ["chest", "neck"], 40, 12, .98)
