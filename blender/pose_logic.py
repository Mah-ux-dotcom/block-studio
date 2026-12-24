"""Stand-in figures for drawn comics (bpy-free, tested).

In manga / manhwa jobs Blender only builds the place. Nobody is modelled: each character is an
invisible stand-in, an 18 point skeleton (the COCO order that OpenPose ControlNets use) standing on
the character's mark. The camera frames it, and its projected points tell the drawing step
(krita.characters) exactly where the head, hands and feet belong in the panel.
"""
from __future__ import annotations

import math

JOINTS = ("nose", "neck", "r_shoulder", "r_elbow", "r_wrist", "l_shoulder", "l_elbow", "l_wrist",
          "r_hip", "r_knee", "r_ankle", "l_hip", "l_knee", "l_ankle", "r_eye", "l_eye", "r_ear", "l_ear")

# (right, forward, up) as a share of body height, for someone standing relaxed
_BASE = {
    "nose": (0.0, 0.062, 0.925), "neck": (0.0, 0.0, 0.83),
    "r_eye": (0.019, 0.054, 0.943), "l_eye": (-0.019, 0.054, 0.943),
    "r_ear": (0.043, 0.0, 0.934), "l_ear": (-0.043, 0.0, 0.934),
    "r_shoulder": (0.105, 0.0, 0.815), "l_shoulder": (-0.105, 0.0, 0.815),
    "r_elbow": (0.135, -0.01, 0.64), "l_elbow": (-0.135, -0.01, 0.64),
    "r_wrist": (0.14, 0.04, 0.485), "l_wrist": (-0.14, 0.04, 0.485),
    "r_hip": (0.055, 0.0, 0.52), "l_hip": (-0.055, 0.0, 0.52),
    "r_knee": (0.062, 0.015, 0.285), "l_knee": (-0.062, 0.015, 0.285),
    "r_ankle": (0.068, 0.0, 0.045), "l_ankle": (-0.068, 0.0, 0.045),
}
_ARMS = {
    "relaxed": {},
    "talk": {"r_elbow": (0.15, 0.03, 0.65), "r_wrist": (0.18, 0.15, 0.73)},
    "point": {"r_elbow": (0.12, 0.14, 0.77), "r_wrist": (0.09, 0.29, 0.79)},
    "crossed": {"r_elbow": (0.145, 0.05, 0.655), "r_wrist": (-0.06, 0.12, 0.69),
                "l_elbow": (-0.145, 0.05, 0.655), "l_wrist": (0.06, 0.12, 0.67)},
    "pockets": {"r_elbow": (0.17, -0.04, 0.65), "r_wrist": (0.095, 0.03, 0.525),
                "l_elbow": (-0.17, -0.04, 0.65), "l_wrist": (-0.095, 0.03, 0.525)},
}
POSES = tuple(_ARMS)
NECK, MOUTH, HEAD = 0.845, 0.9, 0.94  # heights, as a share of body height


def skeleton(height=1.7, pose="relaxed"):
    """{joint: (right, forward, up)} in metres, feet on the floor at the origin."""
    pts = {**_BASE, **_ARMS.get(pose, {})}
    return {j: tuple(v * height for v in pts[j]) for j in JOINTS}


def place(points, x, y, z, facing):
    """Skeleton points in world space. facing (degrees) uses the stage's rule: 0 looks toward -Y."""
    a = math.radians(facing)
    fwd, right = (math.sin(a), -math.cos(a)), (-math.cos(a), -math.sin(a))
    return {j: (x + r * right[0] + f * fwd[0], y + r * right[1] + f * fwd[1], z + u)
            for j, (r, f, u) in points.items()}


def hidden(facing, x, y, cam_x, cam_y):
    """Face points the camera cannot see from its side: OpenPose leaves those out, and that is what
    turns the drawn head the right way."""
    to_cam = math.degrees(math.atan2(cam_x - x, -(cam_y - y)))
    turn = (to_cam - facing + 180) % 360 - 180  # +: the camera is on the character's left
    out = set()
    if turn > 30:
        out.add("r_ear")
    if turn < -30:
        out.add("l_ear")
    if turn > 75:
        out.add("r_eye")
    if turn < -75:
        out.add("l_eye")
    if abs(turn) > 110:
        out |= {"nose", "r_eye", "l_eye"}
        out -= {"r_ear", "l_ear"}
    return out
