"""The shape of Unanimous: one band, closed on itself with a single half turn, so it has one surface and one edge.

A place on the surface is (U, v, h): U is the distance travelled round the loop in radians, 0 to 4 pi, because it takes two trips to
come back to the same side; v is metres across the band from its middle; h is metres above the skin. Plain numpy, no Blender.
"""
import math

import numpy as np

A, B, EGG, SADDLE = 470, 560, .18, 95                 # size of the loop, its egg shape and how far it leans out of its own plane
W0, W1, WC = 74, 205, 3.7                             # half width where narrowest and broadest, and where it is broadest
THICK, PHASE, TWIST = 39, .5, .55
FULL = 4 * math.pi


def _raw(u):
    x = A * np.cos(u) * (1 + EGG * np.sin(u))
    return np.stack([x, SADDLE * np.sin(2 * u + .4), B * np.sin(u)], -1)


def broad(u):
    return (.5 + .5 * np.cos(np.asarray(u) - WC)) ** 1.3


def half_width(u):
    return W0 + (W1 - W0) * broad(u)


def half_thick(u):
    return THICK * (.75 + .5 * broad(u))


_u = np.linspace(0, 2 * np.pi, 7200, endpoint=False)
_c = _raw(_u)
_len = np.linalg.norm(np.roll(_c, -1, 0) - _c, axis=1)
_mass = _len * half_width(_u) * half_thick(_u)
CENTER = (_c * _mass[:, None]).sum(0) / _mass.sum()   # center of mass, moved to the origin
LENGTH = _len.sum()                                   # once round the middle line


def spine(u):
    """Middle line, its direction, the direction across the band and the outward direction of the side U stands on."""
    u = np.asarray(u, float)
    c = _raw(u) - CENTER
    t = _raw(u + 1e-4) - _raw(u - 1e-4)
    t /= np.linalg.norm(t, axis=-1, keepdims=True)
    e = np.zeros_like(t)
    e[..., 1] = 1
    e = e - t * (e * t).sum(-1, keepdims=True)
    e /= np.linalg.norm(e, axis=-1, keepdims=True)
    o = np.cross(t, e)
    h = (u - TWIST * 2 * np.sin(u - WC)) / 2 + PHASE
    w = e * np.cos(h)[..., None] + o * np.sin(h)[..., None]
    return c, t, w, np.cross(t, w)


def profile(q):
    """Height of the skin above the middle surface, from 1 at the center to 0 at the edge."""
    return np.sqrt(np.maximum(1 - np.abs(q) ** 2.8, 0))


def surface(u, v, h=0.0):
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
    c, t, w, n = spine(u)
    q = np.clip(v / half_width(u), -1, 1)
    return c + w * v[..., None] + n * (half_thick(u) * profile(q) + h)[..., None]


def half_speed(u):
    """Metres travelled per radian of U."""
    return float(np.linalg.norm(_raw(np.asarray(u + 1e-3)) - _raw(np.asarray(u - 1e-3)))) / 2e-3


def place(u, v=0.0, h=0.0, yaw=0.0):
    """4 x 4 frame on the skin: X along the flow, Y across, Z out. `yaw` turns it, in degrees."""
    e = .5
    s = half_speed(u)
    x = surface(u + e / s, v) - surface(u - e / s, v)
    z = np.cross(x, surface(u, v + e) - surface(u, v - e))
    z /= np.linalg.norm(z)
    x -= z * (x @ z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    a = math.radians(yaw)
    x, y = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, surface(u, v) + z * h
    return m


if __name__ == "__main__":
    print("length round", round(LENGTH), "center", CENTER.round())
    for u in np.arange(0, 2 * np.pi, .3):
        c, t, w, n = spine(u)
        print(f"u {u:4.1f} at {c.round()} half width {half_width(u):4.0f} thick {2 * half_thick(u):4.0f} normal {n.round(2)} across {w.round(2)}")
    U = np.linspace(0, FULL, 900)
    P = surface(U[:, None], np.linspace(-1, 1, 41) * half_width(U)[:, None])
    print("size", np.ptp(P.reshape(-1, 3), axis=0).round())
