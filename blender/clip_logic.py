"""Starter game animations and key reduction for roblox_export.py (no bpy; unit-tested).

Poses are written in the avatar's own axes (it faces -Y, Z up, its left is +X), in degrees:
{bone: (rx, ry, rz)} plus an optional "root" offset of the hips in studs. Helpers name the
directions so signs are only decided once.
"""
from __future__ import annotations

import math

FPS = 30

# R15 joints: child part -> parent part, parents first
R15_PARENTS = {
    "LowerTorso": "HumanoidRootPart", "UpperTorso": "LowerTorso", "Head": "UpperTorso",
    "LeftUpperArm": "UpperTorso", "LeftLowerArm": "LeftUpperArm", "LeftHand": "LeftLowerArm",
    "RightUpperArm": "UpperTorso", "RightLowerArm": "RightUpperArm", "RightHand": "RightLowerArm",
    "LeftUpperLeg": "LowerTorso", "LeftLowerLeg": "LeftUpperLeg", "LeftFoot": "LeftLowerLeg",
    "RightUpperLeg": "LowerTorso", "RightLowerLeg": "RightUpperLeg", "RightFoot": "RightLowerLeg",
}


def limb(side, forward=0.0, out=0.0):
    """Upper arm or leg: swing forward and lift out to the side."""
    return (-forward, -out if side == "Left" else out, 0.0)


def elbow(bend):
    return (-bend, 0.0, 0.0)


def knee(bend):
    return (bend, 0.0, 0.0)


def lean(forward, turn=0.0):
    """Torso or head: lean forward, turn to its left."""
    return (forward, 0.0, turn)


def _s(x):
    return math.sin(2 * math.pi * x)


def _c(x):
    return math.cos(2 * math.pi * x)


def _bump(u, a, b, c, d):
    """0 before a, eased up to 1 at b, held to c, eased back to 0 at d."""
    def e(x):
        x = max(0.0, min(1.0, x))
        return x * x * (3 - 2 * x)
    return e((u - a) / (b - a)) * (1 - e((u - c) / (d - c)))


def _stride(u, thigh, bend, arm, elbows, forward, bob):
    pose = {"root": (0, 0, bob * _c(2 * u)), "UpperTorso": lean(forward, 6 * _s(u)), "Head": lean(-forward * 0.7, -5 * _s(u))}
    for side, ph in (("Left", 0.0), ("Right", 0.5)):
        swing = thigh * _s(u + ph)
        kn = 8 + bend * max(0.0, _c(u + ph))  # bent while the leg travels forward, straighter on the ground
        pose[side + "UpperLeg"] = limb(side, swing)
        pose[side + "LowerLeg"] = knee(kn)
        pose[side + "Foot"] = (0.4 * (swing - kn), 0, 0)
        pose[side + "UpperArm"] = limb(side, -arm * _s(u + ph), 4)
        pose[side + "LowerArm"] = elbow(elbows)
    return pose


def idle(u):
    return {"root": (0, 0, 0.02 * _s(u)), "UpperTorso": lean(1.2 * _s(u)), "Head": lean(-1.0 * _s(u), 4 * _s(u)),
            "LeftUpperArm": limb("Left", 2 * _s(u), 4 + _s(u)), "RightUpperArm": limb("Right", -2 * _s(u), 4 + _s(u)),
            "LeftLowerArm": elbow(8), "RightLowerArm": elbow(8)}


def walk(u):
    return _stride(u, 30, 38, 26, 14, 3, 0.05)


def run(u):
    return _stride(u, 48, 75, 50, 75, 12, 0.12)


def jump(u):
    crouch, up = _bump(u, 0.0, 0.2, 0.2, 0.45), _bump(u, 0.25, 0.6, 2.0, 3.0)
    pose = {"root": (0, 0, -0.45 * crouch), "UpperTorso": lean(18 * crouch - 4 * up), "Head": lean(-10 * crouch)}
    for side, k in (("Left", 1.0), ("Right", 0.45)):
        pose[side + "UpperLeg"] = limb(side, 45 * crouch + 40 * up * k)
        pose[side + "LowerLeg"] = knee(85 * crouch + 55 * up * k)
        pose[side + "Foot"] = (-35 * crouch + 20 * up, 0, 0)
        pose[side + "UpperArm"] = limb(side, -40 * crouch + 150 * up, 12 * up)
        pose[side + "LowerArm"] = elbow(20 + 10 * up)
    return pose


def fall(u):
    pose = {"UpperTorso": lean(6 + 2 * _s(u)), "Head": lean(8)}
    for side, k in (("Left", 1), ("Right", -1)):
        pose[side + "UpperArm"] = limb(side, 10 * k * _s(u), 115 + 10 * _c(u))
        pose[side + "LowerArm"] = elbow(15)
        pose[side + "UpperLeg"] = limb(side, 18 + 10 * k * _s(u), 5)
        pose[side + "LowerLeg"] = knee(35 - 8 * k * _s(u))
    return pose


def wave(u):
    k = _bump(u, 0.0, 0.2, 0.8, 1.0)
    side = _s(3 * (u - 0.2)) if 0.2 < u < 0.8667 else 0.0
    return {"UpperTorso": lean(0, -5 * k), "Head": lean(0, 6 * k), "RightUpperArm": limb("Right", 0, 145 * k),
            "RightLowerArm": (0, 22 * k * side, 0), "LeftUpperArm": limb("Left", 0, 4)}


def talk(u):
    a, b = 0.5 - 0.5 * _c(u), 0.5 - 0.5 * _c(2 * u)
    return {"UpperTorso": lean(1.5 * _s(u), 3 * _s(u)), "Head": lean(4 * _s(2 * u), 5 * _s(u)),
            "RightUpperArm": limb("Right", 12 + 28 * a, 6), "RightLowerArm": elbow(35 + 45 * a),
            "LeftUpperArm": limb("Left", 6 + 14 * b, 6), "LeftLowerArm": elbow(25 + 35 * b)}


def cheer(u):
    k, hop = _bump(u, 0.0, 0.2, 0.8, 1.0), abs(_s(1.5 * u)) if u < 1 else 0.0
    pose = {"root": (0, 0, 0.35 * hop * k), "UpperTorso": lean(-6 * k), "Head": lean(-10 * k)}
    for side in ("Left", "Right"):
        pose[side + "UpperArm"] = limb(side, 0, (150 + 12 * hop) * k)
        pose[side + "LowerArm"] = (0, (18 if side == "Left" else -18) * k * (1 - hop), 0)
        pose[side + "Foot"] = (22 * hop * k, 0, 0)
    return pose


def punch(u):
    back, hit = _bump(u, 0.0, 0.22, 0.24, 0.42), _bump(u, 0.24, 0.42, 0.55, 1.0)
    return {"UpperTorso": lean(4 * hit, -25 * back + 32 * hit), "Head": lean(0, 20 * back - 26 * hit),
            "RightUpperArm": limb("Right", -35 * back + 88 * hit, 4), "RightLowerArm": elbow(95 * back + 4 * hit),
            "LeftUpperArm": limb("Left", 40 * max(back, hit), 4), "LeftLowerArm": elbow(95 * max(back, hit)),
            "LeftUpperLeg": limb("Left", 14 * hit), "RightUpperLeg": limb("Right", -14 * hit)}


# name: (seconds, loops, Roblox priority, pose(u in 0..1), {marker: seconds})
STARTER_CLIPS = {
    "Idle": (2.4, True, "Idle", idle, {}),
    "Walk": (0.8, True, "Movement", walk, {}),
    "Run": (0.6, True, "Movement", run, {}),
    "Jump": (0.5, False, "Movement", jump, {}),
    "Fall": (0.8, True, "Movement", fall, {}),
    "Wave": (1.8, False, "Action", wave, {}),
    "Talk": (2.4, True, "Action", talk, {}),
    "Cheer": (1.4, False, "Action", cheer, {}),
    "Punch": (0.6, False, "Action", punch, {"Hit": 0.2667}),
}
PRIORITIES = ("Idle", "Movement", "Action", "Core")


def guess_priority(name):
    n = name.lower()
    if "idle" in n:
        return "Idle"
    if any(w in n for w in ("walk", "run", "jump", "fall", "climb", "swim", "sprint")):
        return "Movement"
    return "Action"


# ---------------------------------------------------------------- key reduction
def _pose_error(a, b, m, k):
    """Largest (degrees, studs) error at m if the clip only had a and b, k of the way between."""
    deg = studs = 0.0
    for bone, v in m.items():
        p, q = a[bone], b[bone]
        studs = max(studs, max(abs(p[i] + (q[i] - p[i]) * k - v[i]) for i in range(3)))
        sign = -1.0 if sum(p[i] * q[i] for i in range(3, 7)) < 0 else 1.0
        mix = [p[i] + (sign * q[i] - p[i]) * k for i in range(3, 7)]
        n = math.sqrt(sum(c * c for c in mix)) or 1.0
        # angle from the chord, not acos(dot): acos loses all precision near zero
        s = -1.0 if sum(c * v[3 + i] for i, c in enumerate(mix)) < 0 else 1.0
        chord = math.sqrt(sum((c / n - s * v[3 + i]) ** 2 for i, c in enumerate(mix)))
        deg = max(deg, math.degrees(4 * math.asin(min(1.0, chord / 2))))
    return deg, studs


def reduce_keys(poses, keep=(), max_deg=0.75, max_studs=0.01):
    """Frame indices needed so linear playback stays within tolerance of every sampled frame.
    poses: one {bone: (x, y, z, qx, qy, qz, qw)} per frame. `keep` frames always stay."""
    last = len(poses) - 1
    fixed = sorted({0, last} | {k for k in keep if 0 <= k <= last})
    out = set(fixed)
    stack = list(zip(fixed, fixed[1:]))
    while stack:
        a, b = stack.pop()
        worst, at = 1.0, None
        for m in range(a + 1, b):
            deg, studs = _pose_error(poses[a], poses[b], poses[m], (m - a) / (b - a))
            e = max(deg / max_deg, studs / max_studs)
            if e > worst:
                worst, at = e, m
        if at is not None:
            out.add(at)
            stack += [(a, at), (at, b)]
    return sorted(out)
