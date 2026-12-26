"""An animated face for the blocky characters: eyes that look around and blink, brows, a mouth that speaks.

Everything is a thin sheet on the front of the head, made of strips. A strip runs from left to right and has a lower and an
upper edge, so eyelids can cut off the iris and lips can cut off the teeth by simple arithmetic. Only the points move.
"""
from __future__ import annotations

import math

import bpy  # type: ignore
import numpy as np

from story_lips import blink, drift

# eye opening, lower lid, brow height, inner brow, mouth curve, mouth opening, half mouth width, pupil size, tears
KEYS = ("eye", "low", "brow", "inner", "curve", "open", "wide", "pupil", "tear")
MOODS = {
    "smile": (1.0, 0.10, 0.015, 0.0, 0.075, 0.0, 0.150, 1.0, 0),
    "grin": (0.95, 0.25, 0.035, 0.0, 0.085, 0.080, 0.175, 1.05, 0),
    "look": (0.95, 0.0, 0.0, 0.0, 0.020, 0.0, 0.105, 1.0, 0),
    "laugh": (0.9, 0.88, 0.045, 0.0, 0.085, 0.115, 0.185, 1.0, 0),
    "sleep": (0.0, 0.0, -0.015, 0.0, 0.025, 0.012, 0.075, 1.0, 0),
    "peace": (0.0, 0.0, 0.015, 0.02, 0.060, 0.0, 0.120, 1.0, 0),
    "sad": (0.78, 0.0, 0.0, 0.055, -0.045, 0.0, 0.110, 1.1, 0),
    "worried": (1.0, 0.0, 0.025, 0.055, -0.025, 0.022, 0.080, 0.85, 0),
    "cry": (0.45, 0.22, 0.01, 0.075, -0.060, 0.035, 0.125, 1.1, 1),
    "shock": (1.28, 0.0, 0.070, 0.015, -0.010, 0.095, 0.085, 0.60, 0),
    "angry": (0.72, 0.12, -0.035, -0.080, -0.040, 0.0, 0.125, 0.85, 0),
}
EYE_X, EYE_Z, MOUTH_Z = 0.245, 0.030, -0.335
N = 21
# how one face differs from the next: eye size, eye height, distance between the eyes, brow thickness, brow slant, nose, mouth width, mouth height, freckles
PLAIN = {"eye": 1.0, "tall": 1.0, "gap": 1.0, "brow": 1.0, "slant": 0.0, "nose": 1.0, "mouth": 1.0, "low": 0.0, "freckles": False}


def traits(luck, strong=1.0):
    """A face of its own. luck: random.Random; strong: how far it may be from the plain one."""
    u = lambda a: 1 + strong * luck.uniform(-a, a)
    return {"eye": u(0.10), "tall": u(0.13), "gap": u(0.05), "brow": 1 + strong * luck.uniform(-0.35, 0.75), "slant": strong * luck.uniform(-0.022, 0.022), "nose": 1 + strong * luck.uniform(-0.25, 0.9),
            "mouth": u(0.15), "low": strong * luck.uniform(-0.022, 0.022), "freckles": luck.random() < 0.2}


class Face:
    def __init__(self, K, name, skin, eye, U, centre, lin_mix, zombie=False, cruel=False, looks=None):
        self.looks = {**PLAIN, **(looks or {})}
        self.zombie, self.cruel, self.key = zombie, cruel, name
        self.U, self.centre = U, centre
        f = K.flat
        ink, dark = f((0.07, 0.05, 0.06), 0.5), f((0.30, 0.06, 0.08), 0.6)
        white = f((0.97, 0.95, 0.74) if zombie else (0.98, 0.98, 1.0), 0.25)
        iris = f((0.55, 0.20, 0.10) if zombie else eye, 0.2)
        light = f(tuple(min(1, 0.35 + 0.8 * c) for c in ((0.55, 0.20, 0.10) if zombie else eye)), 0.2)
        spark = K.glow("Spark", (1, 1, 1), 1.0)
        tear = f((0.86, 0.80, 0.66) if zombie else (0.55, 0.82, 1.0), 0.15)
        shade = f(lin_mix(skin, (0.2, 0.28, 0.12) if zombie else (0.35, 0.12, 0.08), 0.45 if zombie else 0.18), 0.6)
        cheek = f(lin_mix(skin, (0.95, 0.35, 0.35), 0.0 if zombie else 0.22), 0.6)
        self.strips, verts, faces, slots = [], 0, [], []
        mats = []

        def strip(key, mat, layer):
            nonlocal verts
            if mat not in mats:
                mats.append(mat)
            self.strips.append((key, verts, layer))
            for i in range(N - 1):
                a = verts + 2 * i
                faces.append((a, a + 2, a + 3, a + 1))
                slots.append(mats.index(mat))
            verts += 2 * N
        for s in "LR":
            strip("cheek" + s, cheek, 0)
            strip("ring" + s, shade, 0)
            strip("white" + s, white, 1)
            strip("iris" + s, iris, 2)
            strip("glow" + s, light, 3)
            strip("pupil" + s, ink, 4)
            strip("spark" + s, spark, 5)
            strip("dot" + s, spark, 5)
            strip("lash" + s, ink, 6)
            strip("under" + s, shade, 6)
            strip("brow" + s, ink, 7)
            strip("tear" + s, tear, 7)
        strip("nose", shade, 1)
        for i in range(8 if self.looks["freckles"] else 0):
            strip(f"spot{i}", f(lin_mix(skin, (0.45, 0.20, 0.10), 0.40), 0.6), 1)
        strip("lips", ink, 1), strip("inside", dark, 2), strip("tongue", f((0.90, 0.32, 0.36), 0.5), 3), strip("teeth", f((0.98, 0.97, 0.90) if not zombie else (0.88, 0.84, 0.60), 0.3), 4)
        self.co = np.zeros((verts, 3), np.float32)
        for _, a, layer in self.strips:
            self.co[a:a + 2 * N, 1] = centre.y - (0.603 + 0.0045 * layer) * U
        me = bpy.data.meshes.new(name + "_Features")
        me.from_pydata(self.co.tolist(), [], faces)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", slots)
        self.obj = bpy.data.objects.new(name + "_Features", me)
        bpy.context.scene.collection.objects.link(self.obj)
        self.obj.visible_shadow = False
        self.last = None

    def _put(self, a, x, low, high):
        high = np.maximum(high, low)
        self.co[a:a + 2 * N:2, 0] = self.co[a + 1:a + 2 * N:2, 0] = self.centre.x + x * self.U
        self.co[a:a + 2 * N:2, 2], self.co[a + 1:a + 2 * N:2, 2] = self.centre.z + low * self.U, self.centre.z + high * self.U

    def show(self, mood, t=0.0, since=9.0, voice=None, look=(0.0, 0.0), alive=True):
        """mood; t: seconds in the film; since: seconds since the picture began; voice: (open, wide, stress) while speaking."""
        v = dict(zip(KEYS, MOODS.get(mood, MOODS["look"])))
        if alive and since < 0.45:  # the face arrives in its mood with a little overshoot
            k = min(1.0, since / 0.22)
            k = k * k * (3 - 2 * k) + 0.14 * math.sin(math.pi * min(1, since / 0.45))
            rest = dict(zip(KEYS, MOODS["look"]))
            if mood not in ("sleep", "peace"):
                v = {q: rest[q] + (v[q] - rest[q]) * (0.35 + 0.65 * k) for q in KEYS}
        gx, gz = look
        if alive:
            gx, gz = gx + 0.036 * drift(t, self.key + "x"), gz + 0.018 * drift(t, self.key + "z", 1.7)
            v["eye"] *= blink(t, self.key)
            v["brow"] += 0.010 * drift(t, self.key + "b", 1.9, 0.3)
            v["curve"] += 0.008 * drift(t, self.key + "m", 1.4, 0.3)
        if voice:
            opened, wide, stress = voice
            v["open"] = max(v["open"] * 0.35, 0.004 + 0.118 * opened)
            v["wide"] = 0.62 * v["wide"] + 0.38 * 0.135 + 0.036 * wide - 0.018 * opened * (wide < 0)
            v["curve"] *= 1 - 0.45 * opened
            v["brow"] += 0.040 * max(0.0, stress - 0.45)
        now = tuple(round(float(x), 4) for x in (*v.values(), gx, gz, t if v["tear"] else 0))
        if now == self.last:
            return
        self.last = now
        e = np.linspace(-1, 1, N)
        e = np.sin(e * math.pi / 2)  # closer together at the ends, where the curves are steep
        dome = np.sqrt(np.clip(1 - e * e, 0, 1))
        z = {k: (a, None) for k, a, _ in self.strips}

        def put(key, x, low, high):
            self._put(z[key][0], np.asarray(x) * np.ones(N), np.asarray(low) * np.ones(N), np.asarray(high) * np.ones(N))

        for s, side in (("L", -1), ("R", 1)):
            big = 1.0 if not self.zombie else 1.05 if side < 0 else 0.78
            cx, cz, rx, rz = side * EYE_X * self.looks["gap"], EYE_Z, 0.150 * big * self.looks["eye"], 0.192 * big * self.looks["tall"]
            lid = v["eye"] * (1.0 if not self.zombie or side < 0 else 0.55)
            x = cx + rx * e
            floor = cz - rz * 0.92 * dome
            ceil = cz + rz * min(lid, 1.0) * 1.0 * dome - rz * 0.92 * dome * (1 - min(lid, 1.0)) + max(0.0, lid - 1) * rz * dome
            floor = floor + (ceil - floor) * v["low"] * 0.8
            if self.cruel:  # slanted lids
                ceil = np.maximum(floor, ceil - 0.05 * (1 - side * -e) * dome)
            put("white" + s, x, floor, ceil)

            def disc(key, dx, dz, r, tall=1.0):
                put(key, x0 := cx + dx + r * e, np.maximum(np.interp(x0, x, floor), cz + dz - r * tall * dome), np.maximum(np.interp(x0, x, floor), np.minimum(np.interp(x0, x, ceil), cz + dz + r * tall * dome)))
            r = (0.112 if not self.zombie else 0.030) * big * (0.75 + 0.25 * v["pupil"])
            disc("iris" + s, gx, gz, r, 1.25)
            disc("glow" + s, gx, gz - 0.048 * big, r * 0.68, 0.9)
            disc("pupil" + s, gx, gz, r * 0.58 * v["pupil"], 1.25)
            if self.zombie:
                put("spark" + s, cx, cz, cz), put("dot" + s, cx, cz, cz)
            else:
                disc("spark" + s, gx - 0.038, gz + 0.060, 0.036 * big, 1.15)
                disc("dot" + s, gx + 0.044, gz - 0.060, 0.018 * big)
            wing, thick = 1.08, self.looks["brow"]
            put("lash" + s, cx + rx * wing * e, np.interp(x, x, ceil) - 0.006, ceil + 0.026 + 0.012 * (side * e + 1) / 2)
            put("under" + s, cx + rx * 0.7 * e, floor[N // 2] - 0.004 + 0.25 * rz * (1 - dome), floor[N // 2] + 0.006 + 0.25 * rz * (1 - dome))
            tilt = (v["inner"] + self.looks["slant"]) * (-side * e + 1) / 2 - 0.012 * np.abs(e) ** 2
            base = cz + rz + 0.070 + v["brow"] + (0.02 if self.zombie and side < 0 else 0)
            put("brow" + s, cx + side * 0.008 + rx * 1.02 * e, base + tilt - 0.021 * thick * (0.5 + 0.5 * dome), base + tilt + 0.021 * thick * (0.5 + 0.5 * dome))
            put("ring" + s, cx + rx * 1.28 * e, cz - rz * (1.22 if self.zombie else 0) * dome, cz + rz * (1.22 if self.zombie else 0) * dome)
            put("cheek" + s, side * 0.40 + 0.075 * e, -0.225 - 0.042 * dome, -0.225 + 0.042 * dome)
            if v["tear"] > 0.3:
                run = (t * 0.9 + (0.45 if side > 0 else 0)) % 1  # one drop after another over a wet line
                tx, top = cx + 0.045 * side + 0.024 * e, floor[N // 2] + 0.02
                drop = top - 0.10 - 0.20 * run
                put("tear" + s, tx, drop - 0.035 * dome, np.maximum(drop + 0.035 * dome, np.where(np.abs(e) < 0.55, top, drop)))
            else:
                put("tear" + s, cx, cz, cz)
        nose = self.looks["nose"]
        put("nose", 0.028 * nose * e, -0.165 - 0.012 * nose * dome, -0.165 + 0.010 * dome)
        for i in range(8 if self.looks["freckles"] else 0):
            x0, z0 = (-1 if i % 2 else 1) * (0.13 + 0.055 * (i // 2) + 0.012 * (i % 3)), -0.185 - 0.028 * (i * 5 % 3)
            put(f"spot{i}", x0 + 0.011 * e, z0 - 0.011 * dome, z0 + 0.011 * dome)
        w, o, c = 1.28 * self.looks["mouth"] * v["wide"], 1.30 * v["open"], 1.15 * v["curve"]
        x = w * e
        mid = MOUTH_Z + self.looks["low"] + c * (e * e - 0.5) * 1.3 + (0.03 * e if self.zombie or self.cruel else 0)
        top, low = mid + o * 0.42 * dome, mid - o * 1.0 * dome
        put("lips", (w + 0.012) * e, low - 0.0165 * (0.35 + 0.65 * dome), top + 0.0165 * (0.35 + 0.65 * dome))
        put("inside", x * 0.985, low, top)
        put("tongue", x * 0.72, np.interp(x * 0.72, x, low), np.minimum(np.interp(x * 0.72, x, top), np.interp(x * 0.72, x, low) + 0.45 * o * dome))
        bite = np.minimum(0.044, 0.45 * o) * (1.0 if not self.zombie else np.where(np.arange(N) // 3 % 2 == 0, 1.5, 0.15))
        put("teeth", x * 0.88, np.maximum(np.interp(x * 0.88, x, low), np.interp(x * 0.88, x, top) - bite), np.interp(x * 0.88, x, top))
        me = self.obj.data
        me.vertices.foreach_set("co", self.co.ravel())
        me.update()
