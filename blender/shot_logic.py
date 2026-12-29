"""Camera directions for character shots (no bpy, unit-tested). Angles are yaws in degrees, 0 = toward -Y,
as scene_builder uses them: a camera at yaw y sits in direction (sin y, -cos y) from what it films, and a
character with facing f looks along that same direction."""
from __future__ import annotations

import math

CLOSE_TURN = 25.0  # a close-up sees the face from at most this far off its front: a three-quarter view


def wrap(deg):
    """An angle in (-180, 180]."""
    return (deg + 180.0) % 360.0 - 180.0


def close_up_yaw(facing, toward_camera, turn=CLOSE_TURN):
    """Yaw of the camera for a close-up of a character facing `facing`. It sits in front of the face, turned
    at most `turn` degrees toward the location's open side (`toward_camera`, the yaw of the main camera
    seen from the character), so the face is seen in three-quarter view and the set behind stays the
    open side. The shot's own yaw is left out: added on top, it pushed the camera to the side of the
    head as often as toward the face."""
    d = wrap(toward_camera - facing)
    return wrap(facing + max(-turn, min(turn, d)))


AIM = {"head": 0.93, "face": 0.93, "shoulders": 0.80, "chest": 0.72, "back": 0.66, "waist": 0.60, "hips": 0.52, "knees": 0.28, "feet": 0.04}


def orbit_camera(cam, at, floor, height, facing):
    """An exact camera around a figure, for copying a reference panel:
    cam = {"yaw": degrees around the figure (0 in front, 180 behind, 90 its left side),
           "pitch": degrees looking down (negative: up from below), "distance": metres from the aim point,
           "lens": mm, "aim": a body part (AIM) or a fraction of the figure's height, "roll": degrees (Dutch angle),
           "offset": [right, up] metres to slide the aim point in the frame}.
    Returns (camera position, aim point, lens, roll); facing is the figure's facing (0 = toward -Y)."""
    aim = cam.get("aim", "chest")
    frac = AIM.get(aim, 0.72) if isinstance(aim, str) else float(aim)
    a = math.radians(facing + float(cam.get("yaw", 0)))
    front = (math.sin(a), -math.cos(a))
    pitch = math.radians(float(cam.get("pitch", 0)))
    dist = float(cam.get("distance", 2.0))
    off = cam.get("offset") or [0, 0]
    right = (-front[1], front[0])  # the camera's right as it looks back at the figure
    tx = at[0] - right[0] * float(off[0])
    ty = at[1] - right[1] * float(off[0])
    tz = floor + height * frac + float(off[1])
    pos = (tx + front[0] * dist * math.cos(pitch), ty + front[1] * dist * math.cos(pitch), tz + dist * math.sin(pitch))
    return pos, (tx, ty, tz), float(cam.get("lens", 35)), float(cam.get("roll", 0))
