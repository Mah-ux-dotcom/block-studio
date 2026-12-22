"""Head landmarks on an MPFB body (pure numpy, bpy-free): the eyes, the chin and a local head frame,
used to measure proportions (proportion_logic) and to size the head (manhwa_body). Nothing here moves
the mesh: the face and body shapes come from MPFB's own artist-made targets or from a ready-made
character (character_import.py).
Frame: z up, the face looks along `forward` (MPFB: -y).
"""
from __future__ import annotations

import numpy as np


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, np.float64) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Frame:
    """Head landmarks and a local frame: a (to the head's left/right), f (forward), z (up)."""

    def __init__(self, eye_l, eye_r, chin, pivot, neck, forward=(0.0, -1.0, 0.0)):
        self.eye_l, self.eye_r = np.asarray(eye_l, float), np.asarray(eye_r, float)
        self.eyes = (self.eye_l + self.eye_r) / 2
        self.chin, self.pivot, self.neck = np.asarray(chin, float), np.asarray(pivot, float), np.asarray(neck, float)
        f = np.asarray(forward, float)
        f[2] = 0
        self.f = f / np.linalg.norm(f)
        self.z = np.array([0.0, 0.0, 1.0])
        self.a = np.cross(self.f, self.z)
        self.size = float(self.eyes[2] - self.chin[2])  # eye line to chin: the face's measure
        self.centre = np.array([self.eyes[0], self.eyes[1], 0.0])

    def local(self, V):
        d = np.asarray(V, float) - self.centre
        return d @ self.a, d @ self.f, np.asarray(V, float)[:, 2]

    def world(self, da, df, dz):
        return np.outer(da, self.a) + np.outer(df, self.f) + np.outer(dz, self.z)


def find_chin(V, face_w, fr):
    """The chin: the lowest face-skin point near the middle, in front (the jaw joint only roughly
    marks it); the face size is re-measured from it."""
    a, f, z = fr.local(V)
    chin_f = fr.local(fr.chin[None])[1][0]
    cand = (np.asarray(face_w) > 0.5) & (np.abs(a) < 0.08 * fr.size) & (f > chin_f - 0.15 * fr.size)
    if cand.any():
        fr.chin = np.asarray(V)[cand][np.argmin(np.asarray(V)[cand][:, 2])]
        fr.size = float(fr.eyes[2] - fr.chin[2])
    return fr
