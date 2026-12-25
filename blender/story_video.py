"""Render a narrated toy-town story (runs inside Blender).

blender --background --python story_video.py -- <story.json> <out dir>

story.json: {"cast": [{name, skin, top, bottom, hair, hairColour, age, extra}], "pet": {name, fur, collar},
 "lines": [{text, place, time, who, action, mood, prop, pet, glow, memory}],   see story_logic.py
 "cues": [{start, end}], "fps": 24, "width": 540, "height": 960, "samples": 6, "engine": "auto|eevee|cycles",
 "stills": false}
Writes frames/f00000.jpg ... (or stills/line_01.jpg ...), music.wav and story-report.json.
"""
from __future__ import annotations

import json
import math
import random
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

import anim_logic as A  # noqa: E402
import clip_logic as C  # noqa: E402
import roblox_animation as R  # noqa: E402
import scene_builder as SB  # noqa: E402
import story_logic as G  # noqa: E402
import story_sound  # noqa: E402
from story_kit import HAIR, Dog, Look, Parts, Person  # noqa: E402
from story_sets import World, hide  # noqa: E402

SIZES = {"kid": 0.80, "teen": 0.92, "adult": 1.05}
HEAD = 1.46  # head centre of a size 1 avatar, metres


def rgb(value, fallback):
    h = str(value or "").lstrip("#")
    try:
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) if len(h) == 6 else fallback
    except ValueError:
        return fallback


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def cap(colour):
    def make(K, p, c, U):
        m = K.flat(colour, 0.5)
        p.ball(c + Vector((0, 0.05, 0.52)) * U, 0.74 * U, m, (1, 1, 0.72)).box(c + Vector((0, -0.8, 0.5)) * U, (0.95 * U, 0.75 * U, 0.08 * U), m)
    return make


def headphones(K, p, c, U):
    m, pad = K.flat((0.10, 0.11, 0.14), 0.3), K.flat((0.95, 0.25, 0.2), 0.45)
    for k in range(15):
        a = math.radians(-8 + 196 * k / 14)
        p.ball(c + Vector((math.cos(a) * 0.82, 0.02, 0.12 + math.sin(a) * 0.86)) * U, 0.085 * U, m, sub=2)
    for s in (-1, 1):
        p.cyl(c + Vector((s * 0.76, 0.0, 0.0)) * U, 0.3 * U, 0.2 * U, pad, (0, 90, 0)).cyl(c + Vector((s * 0.88, 0.0, 0.0)) * U, 0.22 * U, 0.1 * U, m, (0, 90, 0))


def officer(K, p, c, U):
    m = K.flat((0.10, 0.14, 0.32), 0.5)
    p.cyl(c + Vector((0, 0.02, 0.62)) * U, 0.70 * U, 0.34 * U, m).cyl(c + Vector((0, 0.0, 0.90)) * U, 0.74 * U, 0.26 * U, m, r2=0.92 * U)
    p.box(c + Vector((0, -0.78, 0.50)) * U, (0.95 * U, 0.42 * U, 0.07 * U), K.flat((0.05, 0.05, 0.07), 0.2), (12, 0, 0)).ball(c + Vector((0, -0.80, 0.84)) * U, 0.13 * U, K.flat((1, 0.8, 0.25), 0.2), (1, 0.4, 1.1), 2)


def moustache(K, p, c, U):
    m = K.flat((0.88, 0.88, 0.90), 0.7)
    for s in (-1, 1):
        p.ball(c + Vector((s * 0.16, -0.64, -0.17)) * U, 0.17 * U, m, (1.25, 0.5, 0.62), 3).ball(c + Vector((s * 0.62, 0.15, 0.05)) * U, 0.2 * U, m, (0.5, 1.4, 1.2), 3)


def helmet(K, p, c, U):
    m = K.flat((0.30, 0.36, 0.22), 0.7)
    p.ball(c + Vector((0, 0.04, 0.46)) * U, 0.80 * U, m, (1, 1.02, 0.80)).cyl(c + Vector((0, 0.02, 0.60)) * U, 0.88 * U, 0.09 * U, m)


def glasses(K, p, c, U):
    m = K.flat((0.08, 0.08, 0.1), 0.3)
    for s in (-1, 1):
        for k in range(32):
            a = k * math.tau / 32
            p.ball(c + Vector((s * 0.215 + math.cos(a) * 0.16, -0.64, 0.08 + math.sin(a) * 0.16)) * U, 0.026 * U, m, sub=1)
        p.box(c + Vector((s * 0.62, -0.32, 0.1)) * U, (0.04 * U, 0.66 * U, 0.05 * U), m)
    p.box(c + Vector((0, -0.64, 0.1)) * U, (0.12 * U, 0.04 * U, 0.04 * U), m)


def goggles(K, p, c, U):
    m, g = K.flat((0.35, 0.22, 0.13), 0.6), K.flat((0.95, 0.65, 0.15), 0.1)
    p.box(c + Vector((0, 0.02, 0.58)) * U, (1.36 * U, 1.38 * U, 0.13 * U), m)
    for s in (-1, 1):
        p.cyl(c + Vector((s * 0.27, -0.76, 0.60)) * U, 0.19 * U, 0.2 * U, m, (90, 0, 0)).cyl(c + Vector((s * 0.27, -0.87, 0.60)) * U, 0.15 * U, 0.04 * U, g, (90, 0, 0))


def clown(K, p, c, U):
    p.ball(c + Vector((0, -0.70, -0.06)) * U, 0.13 * U, K.flat((0.95, 0.12, 0.1), 0.25))


EXTRAS = {"helmet": lambda _: helmet, "glasses": lambda _: glasses, "goggles": lambda _: goggles, "clown": lambda _: clown, "bow": lambda _: bow, "cap": lambda shirt: cap(tuple(min(1, x * 0.7 + 0.1) for x in shirt)), "headphones": lambda _: headphones, "officer": lambda _: officer, "moustache": lambda _: moustache}


def bow(K, p, c, U):
    m = K.flat((1.0, 0.45, 0.62), 0.4)
    p.ball(c + Vector((0.22, -0.25, 1.08)) * U, 0.2 * U, m, (1.2, 0.6, 0.9)).ball(c + Vector((-0.12, -0.25, 1.12)) * U, 0.2 * U, m, (1.2, 0.6, 0.9)).ball(c + Vector((0.05, -0.3, 1.08)) * U, 0.1 * U, m)


def make_props(K, wanted):
    """Small things a character can hold, centred on the origin, front toward -Y."""
    f, out = K.flat, {}
    for n in wanted:
        p = Parts()
        if n == "ball":
            p.ball((0, 0, 0), 0.2, f((0.95, 0.25, 0.2), 0.3)).ball((0, 0, 0), 0.203, f((1, 1, 1), 0.3), (1, 0.28, 1))
        elif n == "gift":
            p.box((0, 0, 0), (0.4, 0.4, 0.34), f((0.85, 0.15, 0.25), 0.4), bevel=0.02).box((0, 0, 0), (0.08, 0.41, 0.35), f((1, 0.85, 0.25), 0.3)).box((0, 0, 0), (0.41, 0.08, 0.35), f((1, 0.85, 0.25), 0.3))
            p.ball((0.07, 0, 0.21), 0.07, f((1, 0.85, 0.25), 0.3), (1.3, 0.7, 0.8), 2).ball((-0.07, 0, 0.21), 0.07, f((1, 0.85, 0.25), 0.3), (1.3, 0.7, 0.8), 2)
        elif n == "letter":
            p.box((0, 0, 0), (0.42, 0.02, 0.28), f((0.98, 0.95, 0.86), 0.8)).ball((0, -0.015, 0), 0.04, f((0.8, 0.1, 0.12), 0.4), (1, 0.4, 1), 2)
            for s in (-1, 1):
                p.box((s * 0.1, -0.012, 0.07), (0.25, 0.006, 0.008), f((0.6, 0.55, 0.45)), (0, s * 33, 0))
        elif n == "phone":
            p.box((0, 0, 0), (0.2, 0.03, 0.36), f((0.08, 0.08, 0.1), 0.2), bevel=0.012).box((0, -0.017, 0), (0.17, 0.004, 0.31), K.glow("Screen", (0.45, 0.8, 1), 1.4))
        elif n == "book":
            p.box((0, 0, 0), (0.34, 0.09, 0.44), f((0.45, 0.2, 0.6), 0.5), bevel=0.01).box((0, -0.05, 0.06), (0.2, 0.01, 0.1), f((1, 0.85, 0.3), 0.4)).box((0.01, 0, -0.005), (0.33, 0.07, 0.45), f((0.97, 0.95, 0.88)))
        elif n == "cake":
            p.cyl((0, 0, -0.03), 0.24, 0.18, f((0.98, 0.72, 0.82), 0.6)).cyl((0, 0, 0.08), 0.245, 0.05, f((1, 0.98, 0.95), 0.6)).cyl((0, 0, -0.14), 0.3, 0.03, f((0.9, 0.9, 0.92), 0.3))
            for k in range(5):
                a = k * 1.257
                p.cyl((0.14 * math.cos(a), 0.14 * math.sin(a), 0.16), 0.014, 0.13, f((0.3, 0.6, 0.95)), seg=8).ball((0.14 * math.cos(a), 0.14 * math.sin(a), 0.245), 0.025, K.glow("Flame", (1, 0.7, 0.2), 4), (0.7, 0.7, 1.3), 1)
        elif n == "key":
            p.cyl((0, 0, 0.12), 0.09, 0.03, f((1, 0.78, 0.2), 0.2), (90, 0, 0)).box((0, 0, -0.08), (0.035, 0.03, 0.28), f((1, 0.78, 0.2), 0.2)).box((0.05, 0, -0.18), (0.08, 0.03, 0.035), f((1, 0.78, 0.2), 0.2)).box((0.05, 0, -0.11), (0.06, 0.03, 0.035), f((1, 0.78, 0.2), 0.2))
        elif n == "spoon":
            p.cyl((0, 0, -0.06), 0.017, 0.3, f((0.85, 0.87, 0.9), 0.2)).ball((0, 0, 0.13), 0.065, f((0.85, 0.87, 0.9), 0.2), (1, 0.4, 1.35), 3)
        elif n == "scissors":
            for s in (-1, 1):
                p.box((s * 0.03, 0, 0.14), (0.045, 0.02, 0.36), f((0.82, 0.85, 0.9), 0.2), (0, s * 12, 0)).cyl((s * 0.09, 0, -0.12), 0.085, 0.035, f((0.9, 0.2, 0.2), 0.4), (90, 0, 0)).cyl((s * 0.09, 0, -0.12), 0.045, 0.04, f((0.15, 0.1, 0.1)), (90, 0, 0))
        elif n == "jaw":
            p.box((0, 0, 0), (0.27, 0.2, 0.09), f((0.44, 0.62, 0.36), 0.7), bevel=0.03)
            for k in range(4):
                p.box((-0.09 + k * 0.06, -0.08, 0.065), (0.04, 0.03, 0.05), f((0.95, 0.92, 0.75), 0.4))
        elif n == "fingers":
            for k in range(3):
                p.cyl((-0.13 + k * 0.13, 0, 0.02 * (k % 2)), 0.035, 0.22, f((0.44, 0.62, 0.36), 0.7)).ball((-0.13 + k * 0.13, 0, 0.11 + 0.02 * (k % 2)), 0.036, f((0.44, 0.62, 0.36), 0.7), sub=2).box((-0.13 + k * 0.13, -0.034, 0.10), (0.035, 0.008, 0.045), f((0.85, 0.85, 0.65)))
        elif n in ("test0", "test100", "test91", "testF", "note", "contract"):
            red, ink = f((0.85, 0.08, 0.08), 0.5), f((0.15, 0.13, 0.2), 0.6)
            p.box((0, 0, 0), (0.42, 0.012, 0.54), f((0.97, 0.95, 0.88), 0.9))
            if n == "note":
                p.text("Ask her\nfor help.", (0, -0.012, 0.02), 0.105, ink)
            elif n == "contract":
                p.text("CONTRACT", (0, -0.012, 0.2), 0.068, ink)
                for k in range(6):
                    p.box((0, -0.008, 0.12 - k * 0.045), (0.32 if k % 3 < 2 else 0.2, 0.004, 0.012), f((0.45, 0.42, 0.4)))
                p.box((-0.02, -0.008, -0.2), (0.24, 0.004, 0.008), ink).ball((0.13, -0.01, -0.19), 0.04, red, (1, 0.3, 1), 2)
            else:
                p.text(n[4:], (0.02, -0.012, 0.1), 0.24 if len(n) < 7 else 0.19, red)
                for k in range(5):
                    p.box((0, -0.008, -0.06 - k * 0.042), (0.32, 0.004, 0.01), f((0.5, 0.55, 0.7)))
        elif n == "lunchbox":
            p.box((0, 0, 0), (0.44, 0.2, 0.3), f((0.90, 0.22, 0.20), 0.35), bevel=0.04).box((0, 0, 0.03), (0.445, 0.205, 0.025), f((0.95, 0.95, 0.92))).box((0, -0.105, 0.03), (0.07, 0.02, 0.09), f((0.75, 0.75, 0.78), 0.2))
            p.box((0, 0, 0.2), (0.2, 0.04, 0.03), f((0.15, 0.15, 0.18))).ball((0, -0.1, -0.07), 0.055, f((1, 0.85, 0.2), 0.4), (1, 0.25, 1), 2)
            for s in (-1, 1):
                p.box((s * 0.09, 0, 0.17), (0.025, 0.04, 0.06), f((0.15, 0.15, 0.18)))
        elif n == "syringe":
            p.cyl((0, 0, 0), 0.05, 0.3, K.glow("Cure", (0.35, 1.0, 0.65), 1.7), (0, 90, 0)).cyl((0.17, 0, 0), 0.052, 0.05, f((0.9, 0.92, 0.95)), (0, 90, 0)).cyl((0.27, 0, 0), 0.006, 0.18, f((0.8, 0.82, 0.86), 0.2), (0, 90, 0), seg=8)
            p.cyl((-0.17, 0, 0), 0.075, 0.025, f((0.9, 0.92, 0.95)), (0, 90, 0)).cyl((-0.24, 0, 0), 0.018, 0.14, f((0.9, 0.92, 0.95)), (0, 90, 0)).cyl((-0.31, 0, 0), 0.05, 0.02, f((0.9, 0.92, 0.95)), (0, 90, 0))
        elif n == "cup":
            p.cyl((0, 0, 0), 0.075, 0.2, f((0.75, 0.85, 0.95), 0.2), r2=0.095).cyl((0, 0, 0.095), 0.085, 0.015, f((0.4, 0.65, 0.95), 0.1))
        elif n == "vials":
            p.box((0, 0, -0.09), (0.52, 0.2, 0.09), f((0.35, 0.4, 0.46), 0.4), bevel=0.01)
            for a in range(6):
                for b in range(2):
                    p.cyl((-0.2 + a * 0.08, -0.045 + b * 0.09, 0.03), 0.028, 0.2, K.glow("Cure", (0.35, 1.0, 0.65), 1.7), seg=10).cyl((-0.2 + a * 0.08, -0.045 + b * 0.09, 0.14), 0.03, 0.035, f((0.95, 0.95, 0.95)), seg=10)
        elif n == "walkie":
            p.box((0, 0, 0), (0.44, 0.16, 0.30), f((0.45, 0.28, 0.17), 0.5), bevel=0.03).cyl((-0.09, -0.085, 0), 0.105, 0.02, f((0.85, 0.75, 0.55), 0.8), (90, 0, 0)).box((0.12, -0.082, 0.06), (0.13, 0.01, 0.06), K.glow("Dial", (1.0, 0.75, 0.3), 2.0)).cyl((0.12, -0.09, -0.06), 0.035, 0.03, f((0.15, 0.12, 0.1)), (90, 0, 0)).cyl((0.17, 0.03, 0.32), 0.008, 0.4, f((0.8, 0.8, 0.84), 0.2), (0, 14, 0), seg=8)
        elif n == "sample":
            p.cyl((0, 0, 0), 0.055, 0.3, K.glow("Blood", (1.0, 0.16, 0.14), 1.5)).cyl((0, 0, 0.17), 0.062, 0.06, f((0.95, 0.95, 0.95))).ball((0, 0, -0.15), 0.055, K.glow("Blood", (1.0, 0.16, 0.14), 1.5), sub=2)
        elif n == "chair":  # stands on the floor: z 0 is the ground
            w = f((0.72, 0.45, 0.22), 0.6)
            p.box((0, 0, 0.42), (0.46, 0.46, 0.06), w, bevel=0.01).box((0, 0.21, 0.78), (0.46, 0.05, 0.34), w, bevel=0.01)
            for a in (-1, 1):
                for b in (-1, 1):
                    p.box((a * 0.19, b * 0.19, 0.2), (0.05, 0.05, 0.4), w)
                p.box((a * 0.19, 0.21, 0.6), (0.05, 0.05, 0.4), w)
        elif n == "desk":
            w, m = f((0.78, 0.52, 0.28), 0.5), f((0.25, 0.27, 0.32), 0.4)
            p.box((0, 0, 0.60), (0.95, 0.5, 0.05), w, bevel=0.012).box((0, 0.02, 0.52), (0.85, 0.42, 0.1), m)
            for a in (-1, 1):
                for b in (-1, 1):
                    p.box((a * 0.41, b * 0.19, 0.25), (0.045, 0.045, 0.5), m)
        elif n == "board":
            p.box((0, 0, 0), (2.5, 0.06, 1.2), f((0.55, 0.36, 0.2), 0.6), bevel=0.02).box((0, -0.02, 0), (2.36, 0.05, 1.06), f((0.10, 0.27, 0.20), 0.9)).text("1/2 + 1/4 = 3/4", (0, -0.052, 0.26), 0.29, f((0.97, 0.97, 0.92), 0.9))
        elif n == "photo":
            p.box((0, 0, 0), (0.36, 0.03, 0.42), f((0.55, 0.35, 0.18), 0.5), bevel=0.01).box((0, -0.018, 0), (0.29, 0.006, 0.35), f((0.65, 0.82, 0.95)))
            for x, c in ((-0.06, (0.9, 0.3, 0.3)), (0.07, (0.3, 0.6, 0.35))):
                p.box((x, -0.023, -0.09), (0.1, 0.006, 0.14), f(c)).ball((x, -0.023, 0.025), 0.045, f((0.95, 0.76, 0.6)), (1, 0.15, 1), 2)
        out[n] = p.build("Prop_" + n)
        out[n].hide_render = True
    return out


# ---------------------------------------------------------------- acting
def reach(side, forward, out, across):
    """Upper arm that also swings in across the body, so that the hands meet in front of it."""
    k = 1 if side == "Left" else -1
    return (-forward, k * out, k * across)


def act(action, t, u, i, n, side):
    """(pose, extra heading, height above the ground) of character i of n."""
    idle = C.idle((t / 2.4 + i * 0.37) % 1)
    beat = math.sin(t * 11 + i)
    if action == "talk":
        first = (int(t / 1.7) + i) % n == 0
        return (C.talk((t / 2.2) % 1) if first else idle), 0, 0
    if action == "walk":
        return C.walk((t / 0.8 + i * 0.4) % 1), 0, 0
    if action == "run":
        return C.run((t / 0.54 + i * 0.4) % 1), 0, 0
    if action == "zombie":
        pose = dict(C.walk((t / 1.5 + i * 0.4) % 1))
        sway = math.sin(t * 2.2 + i * 2)
        for k, s in enumerate(("Left", "Right")):
            pose[s + "UpperArm"], pose[s + "LowerArm"] = C.limb(s, 78 + 8 * math.sin(t * 1.9 + k * 2 + i), 3), C.elbow(12)
        return {**pose, "UpperTorso": C.lean(9, 5 * sway), "Head": C.lean(-4 + 4 * sway, 9)}, 0, 0
    if action == "eat":
        k = ease(u / 0.35)
        return {**idle, "Head": C.lean(6 + 5 * math.sin(t * 13) * k), **{s + "UpperArm": reach(s, 55 + 27 * k, -20, -20) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(20 + 30 * k) for s in ("Left", "Right")}}, 0, 0
    if action == "give" or (action == "push" and n == 2):  # two people facing each other, something between them
        k = ease((u - 0.1) / 0.4)
        turn = 62 if i == 0 else -62
        if action == "push" and i == 1:  # the other one shoves it away
            return {**idle, "Head": C.lean(-4, -12 * k), "RightUpperArm": C.limb("Right", 88 * k, 4), "RightLowerArm": C.elbow(30 - 25 * k), "LeftUpperArm": C.limb("Left", 15, 12)}, turn, 0
        if i == 0:
            lift = 78 * k if action == "give" else 78 - 40 * k
            return {**idle, "Head": C.lean(6), "LeftUpperArm": C.limb("Left", lift, 2), "LeftLowerArm": C.elbow(12 if action == "give" else 12 + 60 * k), "RightUpperArm": C.limb("Right", 10, 8)}, turn, 0
        return {**idle, "RightUpperArm": C.limb("Right", 28, 14), "RightLowerArm": C.elbow(30)}, turn, 0
    if action == "push":
        k = ease((u - 0.15) / 0.25)
        return {**idle, "UpperTorso": C.lean(6 * k), "Head": C.lean(-4, 14 * k), **{s + "UpperArm": C.limb(s, 25 + 62 * k, 4) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(95 - 90 * k) for s in ("Left", "Right")}}, 0, 0
    if action == "ring":
        k = max(0.0, math.sin(t * 6.6))
        return {**idle, "UpperTorso": C.lean(4 + 9 * k), "Head": C.lean(-8), **{s + "UpperArm": C.limb(s, 128 - 46 * k, -16) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(20 + 30 * k) for s in ("Left", "Right")}}, 0, 0
    if action == "wave":
        return {**idle, "RightUpperArm": C.limb("Right", 0, 140 * ease(u / 0.12)), "RightLowerArm": (0, 26 * math.sin(t * 9), 0)}, 0, 0
    if action == "cheer":
        return C.cheer(0.2 + 0.6 * ((t / 1.3 + i * 0.3) % 1)), 0, 0
    if action == "jump":
        k = (t / 1.0 + i * 0.3) % 1
        return C.jump(min(1, k * 1.2)), 0, max(0.0, math.sin(math.pi * max(0.0, (k - 0.3) / 0.7))) * 0.55 if k > 0.3 else 0.0
    if action == "laugh":
        return {**idle, "UpperTorso": C.lean(5 + 3 * beat), "Head": C.lean(-8 + 4 * beat), "LeftUpperArm": C.limb("Left", 40, 4), "LeftLowerArm": C.elbow(95)}, 0, 0
    if action in ("sad", "cry"):
        pose = {**idle, "Head": C.lean(17 + 2 * math.sin(t * 1.6), 5), "UpperTorso": C.lean(9)}
        if action == "cry":
            sob = 2.5 * abs(math.sin(t * 5))
            pose["UpperTorso"] = C.lean(10 + sob)
            for s in ("Left", "Right"):
                pose[s + "UpperArm"], pose[s + "LowerArm"] = C.limb(s, 28, 8), C.elbow(55)
        return pose, 0, 0
    if action == "scared":
        shake = 1.5 * math.sin(t * 38)
        return {**idle, "UpperTorso": C.lean(-8, shake), "Head": C.lean(-2, shake), **{s + "UpperArm": C.limb(s, 62, 18) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(70) for s in ("Left", "Right")}}, 0, 0
    if action == "angry":
        return {**idle, "UpperTorso": C.lean(8, 2 * beat), "Head": C.lean(6), **{s + "UpperArm": C.limb(s, -12, 24) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(48) for s in ("Left", "Right")}}, 0, 0
    if action == "point":
        arm = "Right" if side < 0 else "Left"
        if i:
            return idle, 0, 0
        return {**idle, arm + "UpperArm": C.limb(arm, 88 * ease(u / 0.15) + 2 * math.sin(t * 7), 30), arm + "LowerArm": C.elbow(4)}, 0, 0
    if action == "look_up":
        return {**idle, "Head": C.lean(-20, 6 * math.sin(t * 0.8)), "UpperTorso": C.lean(-5)}, 0, 0
    if action in ("kneel", "sleep"):
        pose = {"root": (0, 0, -0.98), "UpperTorso": C.lean(8 + 1.5 * math.sin(t * 2)), "Head": C.lean(8)}
        for s in ("Left", "Right"):
            pose[s + "UpperLeg"], pose[s + "LowerLeg"], pose[s + "Foot"] = C.limb(s, 4), C.knee(88), (30, 0, 0)
            pose[s + "UpperArm"], pose[s + "LowerArm"] = C.limb(s, 52, -8), C.elbow(45)
        return pose, 0, 0
    if action == "hug":
        k = ease(u / 0.3)
        arms = {s + "UpperArm": (-(84 * k), 0, (-34 if s == "Left" else 34) * k) for s in ("Left", "Right")}
        arms.update({s + "LowerArm": (0, 0, (-45 if s == "Left" else 45) * k) for s in ("Left", "Right")})
        return {**idle, **arms, "Head": C.lean(4, 28 * k)}, 0, 0
    if action == "cut":
        return {**idle, "Head": C.lean(8), **{s + "UpperArm": C.limb(s, 58, -7) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(26) for s in ("Left", "Right")}}, 0, 0
    if action == "hold":
        return {**idle, "Head": C.lean(8), **{s + "UpperArm": reach(s, 60, 20, -20) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(20) for s in ("Left", "Right")}}, 0, 0
    if action == "tie" and i == 0:  # both hands at the knot, wiggling it
        k = 5 * math.sin(t * 9)
        return {**idle, "Head": C.lean(-6, 7 * math.sin(t * 4)), **{s + "UpperArm": reach(s, 78 + k, 0, -38) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(22) for s in ("Left", "Right")}}, 0, 0
    if action == "sit":  # at a desk, showing something or leaning on it
        return {**idle, "Head": C.lean(4, 6 * math.sin(t * 1.7)), **{s + "UpperLeg": C.limb(s, 86, 3) for s in ("Left", "Right")}, **{s + "LowerLeg": C.knee(84) for s in ("Left", "Right")},
                **{s + "UpperArm": reach(s, 60, 20, -20) for s in ("Left", "Right")}, **{s + "LowerArm": C.elbow(24) for s in ("Left", "Right")}}, 0, 0.09
    return idle, 0, 0


SPEED = {"walk": 1.3, "run": 4.2, "zombie": 0.75}  # metres per second
STRIDE = 2.27  # metres a runner covers in one full cycle of the running pose
DOG_SPEED, DOG_STRIDE = 6.6, 1.9


def path(action, place_name, place, length, u, share=1.0):
    """How far along the place's axis they are; they come toward the camera (falling values)."""
    distance = min(SPEED.get(action, 0.0) * length, place.travel if place_name not in G.INDOOR else min(1.1, place.travel)) * share
    # rooms have furniture behind the mark, so there they only walk forward from it
    return -distance * u if place_name in G.INDOOR else distance * (0.5 - u)


class Film:
    def __init__(self, cfg):
        SB.reset()
        self.story = G.clean(cfg)
        self.lines = self.story["lines"]
        self.K = Look()
        star = next((c for c in self.story["cast"] if c.get("portrait")), None)
        self.world = World(self.K, sorted({x["place"] for x in self.lines}), int(cfg.get("seed", 11)),
                           star and {"skin": rgb(star.get("skin"), (0.9, 0.7, 0.55)), "hair": rgb(star.get("hairColour"), (0.2, 0.1, 0.1)), "top": rgb(star.get("top"), (0.9, 0.4, 0.5))})
        if any(x["crowd"] == "people" for x in self.lines):
            self.world.make_people(234)
        self.people = {}
        used = {n for x in self.lines for n in (*x["who"], *x["behind"])}
        if any(x["crowd"] is True for x in self.lines):
            self.world.make_horde(26)
        for i, c in enumerate(self.story["cast"]):
            if c["name"] not in used:
                continue
            shirt = rgb(c.get("top"), (0.2, 0.5, 0.85))
            trousers, skin, variant = rgb(c.get("bottom"), (0.2, 0.3, 0.55)), rgb(c.get("skin"), (0.95, 0.76, 0.6)), c.get("variant")
            worn = "headphones" if variant == "headphones" else c.get("extra")
            extra = EXTRAS[worn](shirt) if worn in EXTRAS else None
            hair = c.get("hair") if c.get("hair") in HAIR else "short"
            if variant == "muddy":
                trousers = tuple(x * 0.75 + 0.06 for x in trousers)
            if variant == "zombie":
                skin = tuple(a * 0.28 + b * 0.72 for a, b in zip(skin, (0.44, 0.66, 0.34)))
                shirt, trousers = (tuple(x * 0.62 + 0.05 for x in q) for q in (shirt, trousers))
            if variant == "suit":
                shirt, trousers = (0.10, 0.11, 0.16), (0.10, 0.11, 0.16)
            shoes = (0.30, 0.19, 0.10) if variant in ("zombie", "muddy") else (0.95, 0.95, 0.95)
            self.people[c["name"]] = Person(self.K, f"P{i}", skin, shirt, trousers,
                                            hair, rgb(c.get("hairColour"), (0.2, 0.12, 0.07)), SIZES.get(c.get("age"), 0.92), shoes=shoes, extra=extra, zombie=variant == "zombie")
            who = self.people[c["name"]]
            if variant in ("grey", "bitten"):  # a bandage over the bite, a little red showing
                U = A.STUD
                at = (Vector(A.JOINTS["LeftLowerArm"]) + Vector(A.PARTS["LeftLowerArm"][2])) * U
                q = Parts()
                q.box(at, (1.08 * U, 1.08 * U, 0.42 * U), self.K.flat((0.96, 0.94, 0.88), 0.9), bevel=0.01).ball(at + Vector((0, -0.53 * U, 0)), 0.17 * U, self.K.flat((0.75, 0.08, 0.08), 0.8), (1.3, 0.25, 0.8), 2)
                who.add(q.build(f"Bandage{i}"), "LeftLowerArm")
            if variant == "grey":  # the bite is spreading: ashen hands
                for o in who.parts:
                    if "Hand" in o.name:
                        o.data.materials.clear(), o.data.materials.append(self.K.flat((0.45, 0.48, 0.46), 0.9, "noise", 14, 0.35))
            if variant == "suit" or c.get("tie"):
                U, q = A.STUD * 1.0, Parts()
                chest = -0.5 * U - 0.006
                top = (A.JOINTS["Head"][2] - 0.1) * U
                q.box((0, chest, top - 0.28 * U), (0.95 * U, 0.012, 0.5 * U), self.K.flat((0.95, 0.95, 0.95))).box((0, chest - 0.012, top - 0.14 * U), (0.24 * U, 0.03, 0.2 * U), self.K.flat((0.8, 0.12, 0.12), 0.4)).box((0, chest - 0.012, top - 0.75 * U), (0.28 * U, 0.02, 1.0 * U), self.K.flat((0.8, 0.12, 0.12), 0.4))
                who.add(q.build(f"Tie{i}"), "UpperTorso")
            if variant == "muddy":
                r, U = random.Random(2), A.STUD
                for s in (-1, 1):
                    q = Parts()
                    for _ in range(11):
                        z = r.uniform(0.02, 0.34)
                        q.ball((s * 0.5 * U + r.uniform(-0.12, 0.12), -0.5 * U - 0.005, z), r.uniform(0.022, 0.055) * (1.2 - 2 * z), self.K.flat((0.24, 0.14, 0.07), 0.6), (1.2, 0.35, 1), 2)
                    self.people[c["name"]].add(q.build(f"Mud{i}{s}"), ("Left" if s < 0 else "Right") + "LowerLeg")
        self.dog = None
        if self.story["pet"] and any(x["pet"] for x in self.lines):
            fur = rgb(self.story["pet"].get("fur"), (0.93, 0.70, 0.40))
            self.dog = Dog(self.K, fur, tuple(x * 0.62 for x in fur), rgb(self.story["pet"].get("collar"), (0.15, 0.45, 0.95)))
        self.props = make_props(self.K, sorted({x["prop"] for x in self.lines if x["prop"]}))
        sitting = max((len(x["who"]) for x in self.lines if x["action"] == "sit"), default=0)
        self.seats, self.desks = ([make_props(self.K, {n})[n] for _ in range(sitting)] for n in ("chair", "desk"))

    def hide_cast(self, line):
        for n, x in self.people.items():
            if line["action"] == "place" or n not in line["who"] and n not in line["behind"]:
                x.show(False)
        if self.dog and not (line["pet"] and line["action"] != "place"):
            self.dog.show(False)
        for o in (*self.seats, *self.desks):
            hide(o, True)
        for n, o in self.props.items():
            if n != line["prop"]:
                hide(o, True)

    def frame(self, shot, t, length):
        """Set the whole scene for one moment, t seconds into the shot."""
        line = self.lines[shot["line"]]
        u = min(1.0, t / max(length, 0.1))
        self.hide_cast(line)
        place = self.world.use(line["place"], line["time"], line["action"] != "place")
        self.world.ring(line["action"], t, u)
        if line["place"] == "wall":
            self.world.crowd([(x, y - (1.6 * u if line["view"] else 0), z, turn) for x, y, z, turn in self.world.field()], t, 1.0 if line["view"] else ease((u - 0.25) / 0.6))
        elif line["crowd"] == "people":
            r = random.Random(5)  # they fill the whole street
            self.world.crowd([(*place.world(-6.6 + 0.92 * (k % 9) + r.uniform(-0.25, 0.25), -11 + 1.05 * (k // 9) + r.uniform(-0.3, 0.3)), r.uniform(-14, 14)) for k in range(234)], t, 0.75, self.world.folk)
        elif line["crowd"]:
            r = random.Random(5)
            self.world.crowd([(*place.world(-5.2 + 6.2 * r.random(), 1.6 + k * 0.42 + 0.5 * (0.5 - u)), 0) for k in range(26)], t, 0.9)
        elif self.world.horde:
            self.world.crowd([], t, 0)
        if self.world.folk and line["crowd"] != "people":
            self.world.crowd([], t, 0, self.world.folk)
        for o in self.world.reels:
            o.rotation_euler = (0, t * 1.9, 0)
        if line["place"] == "portraits":
            self.world.reveal(0 if line["action"] != "place" else ease(u / 0.4) if line["view"] == 0 else 1)
        for o in self.world.cures:  # one single dose until the last dawn
            hide(o, line["place"] != "lab" or line["time"] != "sunset")
        for o in self.world.doorway:
            hide(o, line["place"] != "home" or line["action"] != "run")
        for o in self.world.bars:
            hide(o, line["place"] != "ward" or shot["framing"] != "wide")
        self.world.drive(t if line["drive"] else -1)
        if line["action"] == "place":
            a, b, at, lens = place.views[(line["view"] + shot["part"]) % len(place.views)]
            pos = Vector(a).lerp(Vector(b), u)
            self.world.look(pos, at, lens)
            if line["glow"]:
                self.world.glow(pos.lerp(Vector(at), 0.75), u)
        elif line["action"] == "sleep" and line["place"] == "bedroom" and line["who"]:
            self.asleep(line, t, u)
        elif line["action"] == "run" and place.travel >= 6 and (line["who"] or line["pet"]):
            if line["place"] == "tower":  # they run to it, not away from it
                place = self.world.places["to_tower"]
            self.chase(line, shot, place, t, u, length)
        elif line["action"] == "run" and line["place"] == "home" and (line["who"] or line["pet"]):
            self.burst_out(line, place, t, length)
        else:
            self.scene(line, shot, place, t, u, length)
        self.world.weather(line["place"], line["time"], t)
        bpy.context.scene.view_settings.gamma = 1.18 if line["time"] in ("storm", "night") and line["place"] in ("woods", "park") else 1.0

    def asleep(self, line, t, u):
        w, p = self.world, self.people[line["who"][0]]
        p.at(0.72, 1.9, 0.94, 0).pose({}, LeftUpperArm=C.limb("Left", 0, 4), Head=C.lean(28)).face("peace")
        p.rig.rotation_euler = (math.radians(-90), 0, math.radians(-90))
        w.look(Vector((0.35, 0.75, 2.15)).lerp(Vector((0.15, 0.6, 2.2)), u), (1.78, 1.86, 1.0), 40)
        dark = line["time"] in ("night", "storm", "fog")
        w.key.location, w.key.data.color, w.key.data.energy = (-1.9, 0.0, 2.1), (0.42, 0.6, 1.0) if dark else (1, 0.9, 0.75), 460 if dark else 150
        hide(w.key, False)
        if line["glow"]:
            w.glow(Vector((2.2, 2.6, 1.9)), u, power=0.12)
        if line["pet"] and self.dog:
            self.dog.at(1.0, 2.3, 0.98 + 0.008 * math.sin(t * 2.4), -40).run(0, 0)

    def camera(self, line, shot, place, side, along, u, off_scale=1.0, closer=1.0, stand=None):
        """Where the camera stands (worked out in the place's local frame): position, aim, lens, centre, head height."""
        action, cast = line["action"], [self.people[n] for n in line["who"]]
        n = len(cast)
        road = -2.9 if action == "run" and line["place"] == "town" else 0.0
        gap = 0.5 if action == "hug" else 1.25 if action in ("cheer", "scared", "angry", "jump") else 1.12
        tall = max([p.size for p in cast], default=0.0) * HEAD
        beside = line["pet"] and cast and not (action in ("hug", "hold") and n == 1)
        head = tall * (0.62 if action in ("kneel", "sleep") else 1.0) if cast else 0.62
        framing = "medium" if action == "hug" and shot["framing"] == "side" else shot["framing"]
        lens, back, z, aim, off = {
            "close": (42, 2.7, head + 0.16, head * 0.97, 0.55), "medium": (35, 3.7, head * 0.96, head * 0.78, 0.7), "wide": (28, 4.9, head * 0.9 + 0.6, head * 0.75, 1.2),
            "low": (28, 3.1, 0.5, head * 0.86, 0.6), "side": (36, 3.2, head + 0.05, head * 0.85, 2.2),
            "feet": (46, 1.6, 0.34, 0.10, 0.45), "item": (42, 2.7, head + 0.16, head * 0.97, 0.55)}[framing]
        if not cast:
            back, z, aim = back * 0.62, 0.55, 0.42
        width = 1.2 + (0.25 if action == "zombie" else 0) + (n - 1) * gap + (0.9 if beside else 0) + (0.4 if action in ("cheer", "point", "wave") else 0)
        scene = bpy.context.scene.render
        shape = min(1.0, scene.resolution_x / scene.resolution_y)
        if framing == "feet":
            width = 1.0
        back = max(back, width * lens / (36 * shape) * 1.08)
        if back > place.reach:  # a small room: use a wider lens instead of backing through the wall
            lens, back = max(18, lens * place.reach / back), place.reach
        lens, back = max(18, lens * closer), back * closer
        back *= 1.03 - 0.08 * u
        centre = (0.4 if beside else 0) + road
        y = (along if stand is None else stand) - back
        if line["place"] in G.INDOOR:  # never back out through the wall
            y = max(y, -place.reach * 1.02)
        pos = place.world(centre + side * off * off_scale * min(1, back / 3), y, z)
        return pos, place.world(centre, along, aim), lens, centre, head

    def burst_out(self, line, place, t, length):
        """Out of the open front door and across the porch; the dog first and fastest, the others after it."""
        w, spots, fast = self.world, [], DOG_SPEED * 0.72

        def ground(x):
            return 0.42 if x > 6.9 else 0.28 if x > 6.6 else 0.14 if x > 3.2 else 0.03
        if line["pet"] and self.dog:
            y = 2.0 - fast * t
            at = place.world(0.25 * math.sin(t * 2.4), y)
            self.dog.root.scale = (1, 1, 1)
            self.dog.at(at.x, at.y, ground(at.x), place.turn).gallop(fast * t / DOG_STRIDE)
            spots.append((y, 0.45))
        for i, n in enumerate(line["who"]):
            y = 2.0 + (2.6 if line["pet"] else 0) + 1.2 * i - SPEED["run"] * t
            p, at = self.people[n], place.world(-0.1 + 0.3 * i, y)
            p.at(at.x, at.y, ground(at.x), place.turn).pose(C.run((SPEED["run"] * t / STRIDE + 0.31 * i) % 1)).face(line["mood"] if line["mood"] != "look" else "worried")
            p.show(y < 2.1)  # still inside
            spots.append((y, 1.0))
        y, tall = spots[0]
        follow = max(y, -3.4)
        w.look(place.world(1.35, -5.6 + 0.25 * t, 0.62), place.world(0.0, follow, tall + 0.25 * max(0, min(1, (follow + 1) / 3))), 30)
        w.face_light(line["place"], line["time"], 0.9, max(y, -2.5) - 2.4, 2.2)

    def blocker(self):
        """blocked(a, b, stop): is scenery between a and the point `stop` metres before b?"""
        graph, scene = bpy.context.evaluated_depsgraph_get(), bpy.context.scene
        solid = {o.name for o in self.world.sets[self.world.shown[0]] if o.type == "MESH" and not o.hide_render and not o.name.startswith("Bars")}

        def blocked(a, b, stop):
            way = Vector(b) - Vector(a)
            far, way, at = way.length - stop, way.normalized(), Vector(a)
            start = at.copy()
            for _ in range(12):
                left = far - (at - start).length
                if left <= 0:
                    return False
                hit, where, _n, _i, o, _m = scene.ray_cast(graph, at, way, distance=left)
                if not hit:
                    return False
                if o.name in solid:
                    return True
                at = where + way * 0.002
            return False

        return blocked

    def runners(self, line, place, t, length, view="pass"):
        """Everybody's own speed: {key: (x, y)} in the place's frame at time t. The first name leads, a dog outruns people,
        and whoever chases starts behind and loses a little ground."""
        road = -2.9 if line["place"] == "town" else 0.0
        start = min(4.5, SPEED["run"] * length / 2)
        if view == "pass" and not line["pet"]:
            start -= min(3.0, 0.3 * SPEED["run"] * length)  # do not begin too far away
        out = {}
        for i, n in enumerate(line["who"]):
            out[n] = (road + ((0.0,), (-0.55, 0.65), (-0.1, 1.0, -1.15))[len(line["who"]) - 1][i], start + 1.25 * i - SPEED["run"] * (1 - 0.09 * i) * t)
        for i, n in enumerate(line["behind"]):
            lurch = 0.18 * math.sin(t * 5.2 + i)
            out[n] = (road + ((0.05, -1.0, 1.2) if len(line["who"]) != 2 else (-1.45, 1.6, 0.05))[i], start + 1.25 * max(0, len(line["who"]) - 1) + 2.3 + 0.9 * i - SPEED["run"] * 0.84 * t + lurch)
        if line["pet"]:
            out["*pet"] = (road + (0.55 if line["who"] else 0.0) + 0.12 * math.sin(t * 3), start - ({"pass": 1.5, "ahead": 9.0, "after": 3.0}[view] if line["who"] else 0) - DOG_SPEED * t)
        return out

    def chase(self, line, shot, place, t, u, length):
        """A run filmed like one: they rush past a camera standing by the way, then it runs ahead of the last one, then it
        looks after them. Speeds, strides and gaps differ from runner to runner."""
        w, who = self.world, line["who"]
        views = ("pass", "ahead", "after") if line["pet"] and who else ("pass", "after") if not who else ("ahead", "after") if line["place"] == "tower" else ("ahead", "pass", "after")
        view = views[shot["part"] % len(views)]
        now = self.runners(line, place, t, length, view)
        people = [*who, *line["behind"]]
        for i, n in enumerate(people):
            p = self.people[n]
            x, y = now[n]
            gone = now[n][1] - self.runners(line, place, 0, length)[n][1]
            if p.zombie:
                pose, _, _ = act("zombie", t * 2.6, u, i, 9, 1)
                pose = {**pose, "UpperTorso": C.lean(20, 7 * math.sin(t * 5.2)), "Head": C.lean(-10, 10)}
            else:
                pose = dict(C.run((-gone / (STRIDE * (0.86 + 0.14 * p.size / SIZES["kid"])) + 0.31 * i) % 1))
                if line["behind"] and i == len(who) - 1 and 0.35 < u < 0.7:  # a look over the shoulder
                    pose["Head"] = C.lean(0, 48 * math.sin(math.pi * (u - 0.35) / 0.35))
            p.at(*place.world(x, y), place.turn).pose(pose).face(line["mood"] if line["mood"] != "look" else "worried")
        if line["pet"] and self.dog:
            x, y = now["*pet"]
            self.dog.root.scale = (1, 1, 1)
            self.dog.at(*place.world(x, y), place.turn).gallop(DOG_SPEED * t / DOG_STRIDE)
        if "view" not in shot:
            shot["view"] = self.chase_view(line, shot, place, view, length)
        pos, aim, lens = self.chase_camera(line, place, view, t, length, *shot["view"])
        shake = 0.035 if view != "pass" else 0.012
        pos = pos + Vector((shake * math.sin(t * 13), 0, shake * abs(math.sin(t * 11.6))))
        w.look(pos, aim, lens)
        focus = now[who[-1]] if who else now["*pet"]
        toward = 2.6 if view == "after" else -2.4
        w.face_light(line["place"], line["time"], focus[0] - shot["view"][0] * 1.2, focus[1] + toward, 2.4)

    def chase_camera(self, line, place, view, t, length, side, off):
        now, end = self.runners(line, place, t, length, view), self.runners(line, place, length, length, view)
        last = line["who"][-1] if line["who"] else "*pet"
        lead = "*pet" if line["pet"] else line["who"][0]
        tall = self.people[last].size * HEAD if line["who"] else 0.5
        x, y = now[last]
        road = now[line["who"][0]][0] if line["who"] else now["*pet"][0]
        if view == "pass":  # stands low beside the way; the leader shoots past, the last one ends right in front of it
            spot = place.world(road + side * 1.75 * off, end[last][1] - (2.9 if line["who"] else -1.2), 0.62)
            near = max(now[lead][1], end[last][1] - (0.4 if line["who"] else -2.6))  # stop following the leader once it is past
            k = (0.6 if line["pet"] else 0.3) if line["who"] else 1.0
            away = y - end[last][1]
            return spot, place.world(road, near * k + y * (1 - k), tall * 0.62), 26 if line["pet"] else min(44, 26 + 2.4 * away)
        if view == "ahead":  # runs backwards in front of the last one, who slowly gains on it
            if line["behind"] and len(line["who"]) == 2:  # the side from which the pursuer shows
                side = -1
            gap = 3.5 + 0.55 * max(0, len(line["who"]) - 1) - 0.5 * t / max(length, 0.1)
            front = min(now[n][1] for n in line["who"])
            return place.world(road + side * 0.75 * off, front - gap, tall * 0.86), place.world(road + 0.25, y, tall * 0.70), 29
        # behind them, watching the leader get away
        middle = (x + now[lead][0]) / 2
        if line["behind"]:  # over the shoulder of whoever is after them
            y = max(now[n][1] for n in line["behind"]) - 0.6
        if line["place"] == "tower":  # keep the clock in the picture
            if line["behind"] and len(line["who"]) == 2:  # the pursuer runs at the edge, the two stay in sight
                return place.world(middle - 0.35, y + 4.9, 1.15), place.world(middle - 0.25, y - 6, 2.3), 24
            return place.world(middle - side * 1.1 * off, y + 3.6, 1.1), place.world(middle * 0.5, y - 6, 2.3), 24
        return place.world(middle - side * 0.7 * off, y + 3.3, tall * 1.3), place.world(middle, min(now[lead][1], y - 2.0), tall * 0.45), 27

    def chase_view(self, line, shot, place, view, length):
        """The side and offset with the clearest sight of everybody."""
        blocked, best = self.blocker(), None
        for off in (1.0, 0.6, 0.2):
            for side in (shot["side"], -shot["side"]):
                bad = 0
                for u in (0.0, 0.25, 0.5, 0.75, 1.0):
                    pos, aim, _ = self.chase_camera(line, place, view, u * length, length, side, off)
                    for x, y in self.runners(line, place, u * length, length, view).values():
                        target = place.world(x, y, 0.8)
                        if (target - pos).dot(aim - pos) > 0:  # only what the camera is looking at
                            bad += blocked(pos, target, 0.5)
                    bad += blocked(pos, pos + (aim - pos).normalized() * 1.2, 0)
                if best is None or bad < best[0]:
                    best = (bad, (side, off))
                if not bad:
                    return best[1]
        return best[1]

    def clear_view(self, line, shot, place, length):
        """Try the camera path before filming: other side, less sideways, closer, a shorter walk, until nothing is in the way."""
        if "view" in shot:
            return shot["view"]
        scene, blocked = bpy.context.scene, self.blocker()
        cast = [self.people[n] for n in line["who"]]
        moving = SPEED.get(line["action"], 0.0)
        road = -2.9 if line["action"] == "run" and line["place"] == "town" else 0.0
        first, best = place.side or shot["side"], None
        for travel in ((1.0, 0.6, 0.3, 0.1) if moving else (1.0,)):
            for closer in (1.0, 0.85, 0.7, 0.55):
                for off in (1.0, 0.5, 0.1):
                    for side in (first, -first):
                        bad = 0
                        for u in (0.0, 0.5, 1.0):
                            along = path(line["action"], line["place"], place, length, u, travel)
                            stand = 0.3 * along + 0.7 * path(line["action"], line["place"], place, length, 1.0, travel)
                            pos, aim, lens, _c, _h = self.camera(line, shot, place, side, along, u, off, closer, stand)
                            gap = 0.5 if line["action"] == "hug" else 1.15
                            for i, p in enumerate(cast):
                                x = (i - (len(cast) - 1) / 2) * gap + road
                                for dx, z in ((0, 0.92), (0, 0.55), (-0.45, 0.6), (0.45, 0.6)):
                                    bad += blocked(pos, place.world(x + dx * p.size, along, z * p.size * HEAD), 0.45)
                            if line["pet"]:
                                x = (len(cast) - 1) / 2 * gap + 0.78 + road if cast else road
                                for z in (0.4, 0.65):
                                    bad += blocked(pos, place.world(x, along, z), 0.45)
                            # nothing right in front of the lens either
                            ahead = (aim - pos).normalized()
                            right = ahead.cross(Vector((0, 0, 1))).normalized()
                            up = right.cross(ahead)
                            for sx, sy in ((0, 0.9), (-0.9, 0.9), (0.9, 0.9), (-0.9, 0), (0.9, 0)):
                                shape = scene.render.resolution_x / scene.render.resolution_y
                                w, h = (18 / lens * min(1, shape), 18 / lens / max(1, shape))
                                bad += blocked(pos, pos + (ahead + right * sx * w + up * sy * h).normalized() * 1.1, 0)
                        if best is None or bad < best[0]:
                            best = (bad, (side, off, closer, travel))
                        if not bad:
                            shot["view"] = best[1]
                            return best[1]
        shot["view"] = best[1]
        return best[1]

    def scene(self, line, shot, place, t, u, length):
        w, action = self.world, line["action"]
        side, off_scale, closer, less_travel = self.clear_view(line, shot, place, length)
        cast = [self.people[n] for n in line["who"]]
        n = len(cast)
        speed = SPEED.get(action, 0.0)
        along = path(action, line["place"], place, length, u, less_travel)
        # the camera gives way only a little, so they really come closer instead of walking on the spot
        stand = 0.3 * along + 0.7 * path(action, line["place"], place, length, 1.0, less_travel)
        road = -2.9 if action == "run" and line["place"] == "town" else 0.0
        gap = 0.5 if action == "hug" else 1.25 if action in ("cheer", "scared", "angry", "jump") else 1.12
        alone_with_dog = action == "hug" and n == 1 and line["pet"]
        for i, p in enumerate(cast):
            x = (i - (n - 1) / 2) * gap
            acting = "kneel" if alone_with_dog else action
            pose, turn, up = act(acting, t, u, i, n, side)
            if n > 1 and action in ("talk", "hug", "angry", "laugh"):
                turn += (90 if action == "hug" else 38) * (1 if x < 0 else -1 if x > 0 else 0)
            elif action not in SPEED and not (n == 2 and action in ("give", "push")):
                turn += side * 9 - x * 6
            at = place.world(x + road, along, up)
            p.at(*at, place.turn + turn).pose(pose).face("peace" if action == "sleep" else line["mood"] if i == 0 or line["mood"] not in ("laugh",) else "laugh")
        for i, name in enumerate(line["behind"]):  # somebody chasing or following them
            p = self.people[name]
            pose, turn, up = act("zombie" if p.zombie else action, t * 1.8, u, i + n, 9, side)
            p.at(*place.world(road + 0.75 + i * 1.1, along + 2.3 + 0.8 * (1 - u) + i * 0.6, up), place.turn).pose(pose).face("angry")
        carried = action == "hold" and n == 1 and line["pet"]  # in their arms
        if carried and self.dog:
            s = cast[0].size
            at = place.world(0.09 * side * s, along - 0.60 * s, 0.98 * s - 0.33 + 0.012 * math.sin(t * 2))
            self.dog.at(*at, place.turn + side * 9 - 72).run(0, 0)
            self.dog.root.scale = (0.8,) * 3
            for leg, k in (("fl", 1), ("fr", 1), ("bl", -1), ("br", -1)):
                self.dog.items[leg].rotation_euler = (math.radians(-38 * k), 0, 0)
            self.dog.items["head"].rotation_euler = (0, 0, math.radians(38 + 6 * math.sin(t * 2.2)))
            self.dog.items["tail"].rotation_euler.z = 0.55 * math.sin(t * 15)
        if line["pet"] and self.dog and not carried:
            self.dog.root.scale = (1, 1, 1)
            x, y, turn = ((n - 1) / 2 * gap + 0.78, 0.1, -12) if cast else (0, 0, 18)
            if alone_with_dog:
                x, y, turn = -0.04, -0.5, 95
            at = place.world(x + road, along + y)
            self.dog.at(*at, place.turn + turn).run(t * (2.4 if action == "run" else 1.7), 48 if action == "run" else 30 if action == "walk" else 0)
            if not speed:
                self.dog.items["tail"].rotation_euler.z = 0.55 * math.sin(t * 15)
        if line["prop"] and cast:
            o, p = self.props[line["prop"]], cast[0]
            x = -(n - 1) / 2 * gap + road
            if action == "cut":
                x += 0.44
            front = action in ("hold", "cut", "sit")
            if front and action != "cut":
                x += 0.09 * side * p.size
            held = action in ("hold", "cut", "walk", "stand", "talk", "look_up", "sad", "cry")
            o.location = place.world(x + (0 if front else side * 0.42), along - (0.64 if front else 0.5) * p.size, (1.06 if front else 0.88 if held else 0.75) * p.size + (0.02 if action == "sit" else 0) + 0.015 * math.sin(t * 2))
            o.rotation_euler = (math.radians(-12), 0, math.radians(place.turn + side * 9))
            if action == "eat":
                o.location = place.world(-(n - 1) / 2 * gap, along - 0.62 * p.size, (1.08 + 0.30 * ease(u / 0.35)) * p.size)  # to the mouth, then going in bites
                o.scale = (1 - 0.65 * ease((u - 0.4) / 0.5),) * 3
            else:
                o.scale = (1, 1, 1)
            if line["prop"] == "chair":  # dragged up beside them
                o.location, o.rotation_euler = place.world(-side * (0.75 + 0.9 * (1 - ease(u / 0.6))), along - 0.35, 0), (0, 0, math.radians(place.turn - side * 25))
            elif line["prop"] == "board":
                o.location, o.rotation_euler = place.world(0, along + 0.75, 2.02), (0, 0, math.radians(place.turn))
            elif line["place"] == "portraits" and action == "push":  # slides over the desk
                o.location, o.rotation_euler = place.world(0, -0.42 - 0.34 * ease((u - 0.15) / 0.25), 0.775), (math.radians(-78), 0, math.radians(place.turn))
            elif n == 2 and action in ("give", "push"):
                k = ease((u - 0.1) / 0.4)
                between = -0.12 + 0.24 * k if action == "give" else 0.10 - 0.42 * k
                o.location = place.world(between, along - 0.36, (0.75 + 0.17 * k if action == "give" else 0.92 + 0.1 * k) * p.size)
                o.rotation_euler = (0, math.radians(0 if action == "give" else -35 * k), math.radians(place.turn))
            if line["drop"] and u > 0.55:  # it slips out of the hand
                fall = 4.9 * ((u - 0.55) * length) ** 2
                o.rotation_euler.y = min(1.6, 5 * fall)
                o.location.z = max(place.mark[2] + 0.05, o.location.z - fall)
            hide(o, False)
        if action == "sit":  # a school chair and desk for everybody
            for i, p in enumerate(cast):
                x = (i - (n - 1) / 2) * gap
                self.seats[i].location, self.desks[i].location = place.world(x, along + 0.02, 0), place.world(x, along - 0.62, 0)
                self.seats[i].scale = (1, 1, 0.92)
                for o in (self.seats[i], self.desks[i]):
                    o.rotation_euler = (0, 0, math.radians(place.turn))
                    hide(o, False)
        pos, aim, lens, centre, head = self.camera(line, shot, place, side, along, u, off_scale, closer, stand)
        if shot["framing"] == "item":  # fill the picture with what they hold, or with their hands
            aim = self.props[line["prop"]].location.copy() if line["prop"] else place.world(-(n - 1) / 2 * gap + road, along - 0.4, 1.12 * cast[0].size)
            pos, lens = place.world(-(n - 1) / 2 * gap + road + side * 0.12, along - (2.35 - 0.15 * u), aim.z - place.mark[2] + 0.2), 46
        w.look(pos, aim, lens)
        w.face_light(line["place"], line["time"], centre - side * 1.3, along - 2.5, head + 1.3)
        if line["glow"]:
            w.glow(place.world(centre, along + 0.9, head * 0.95), u, power=0.3 if line["place"] in G.INDOOR else 1.0)


# ---------------------------------------------------------------- render
def setup(cfg, engine):
    scene = bpy.context.scene
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(cfg["width"]), int(cfg["height"]), 100
    r.fps = int(cfg["fps"])
    scene.view_settings.view_transform, scene.view_settings.look = "Standard", "None"
    r.image_settings.file_format, r.image_settings.quality = "JPEG", 95
    engine = R.choose_engine(scene, engine, "draft")
    if engine == "CYCLES":
        cy = scene.cycles
        cy.device, cy.samples, cy.use_denoising, cy.use_adaptive_sampling = "CPU", int(cfg.get("samples", 6)), True, False
        cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 2, 1, 1, 0, 12
        cy.caustics_reflective = cy.caustics_refractive = False
        cy.sample_clamp_indirect = 3
        for k in ("denoising_quality", "denoising_prefilter"):
            if hasattr(cy, k):
                setattr(cy, k, "FAST")
        r.use_persistent_data = True
    return engine


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    cfg, out = json.loads(Path(args[0]).read_text(encoding="utf8")), Path(args[1])
    report = {"status": "running", "errors": [], "warnings": []}
    try:
        film = Film(cfg)
        engine = setup(cfg, cfg.get("engine", "auto"))
        shots = G.plan_shots(film.lines, cfg["cues"])
        fps = int(cfg["fps"])
        ranges = G.frame_ranges(shots, fps)
        if cfg.get("stills"):
            folder = out / "stills"
            todo = []
            for s, (a, b) in zip(shots, ranges):
                if s["part"] == 0:
                    todo.append((s, (b - a) / fps * 0.45, (b - a) / fps, folder / f"line_{s['line'] + 1:02d}.jpg"))
        else:
            folder = out / "frames"
            todo = [(s, (f - a) / fps, (b - a) / fps, folder / f"f{f:05d}.jpg") for s, (a, b) in zip(shots, ranges) for f in range(a, b)]
        if cfg.get("redo"):  # render just these line numbers again; frame names stay the same
            todo = [x for x in todo if x[0]["line"] + 1 in cfg["redo"]]
        only = cfg.get("only")  # testing: render every n-th item
        todo = todo[::int(only)] if only else todo
        folder.mkdir(parents=True, exist_ok=True)
        for k, (shot, t, length, target) in enumerate(todo):
            film.frame(shot, t, length)
            bpy.context.scene.render.filepath = str(target)
            bpy.ops.render.render(write_still=True)
            (out / "progress.json").write_text(json.dumps({"done": k + 1, "total": len(todo)}))
        total = ranges[-1][1] / fps
        if not cfg.get("stills"):
            story_sound.write(out / "music.wav", film.lines, shots, total, cfg.get("music", True))
        report.update({"status": "succeeded", "engine": engine, "fps": fps, "frames": len(todo), "duration": total, "files": [str(x[3]) for x in todo] if cfg.get("stills") else [],
                       "memories": [[s["start"], s["end"]] for s in shots if film.lines[s["line"]]["memory"]], "music": None if cfg.get("stills") else str(out / "music.wav")})
    except Exception as exc:
        traceback.print_exc()
        report.update({"status": "failed", "errors": [f"{type(exc).__name__}: {exc}"]})
    (out / "story-report.json").write_text(json.dumps(report, indent=1), encoding="utf8")


if __name__ == "__main__":
    main()
