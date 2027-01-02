"""OpenPose skeletons for the AI character pass (numpy only, no bpy, unit-tested).

The AI draws each character where its mannequin stands. Its pose reaches the model as an OpenPose
picture (the 18-point COCO body of ControlNet v1.1 openpose): coloured limbs and joints on black.
scene_builder projects the mannequin's joints into the shot camera and draws them with `draw`.
"""
from __future__ import annotations

import numpy as np

# COCO-18 order used by OpenPose and its ControlNet
NAMES = ("nose", "neck", "r_shoulder", "r_elbow", "r_wrist", "l_shoulder", "l_elbow", "l_wrist",
         "r_hip", "r_knee", "r_ankle", "l_hip", "l_knee", "l_ankle", "r_eye", "l_eye", "r_ear", "l_ear")
LIMBS = ((1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13),
         (1, 0), (0, 14), (14, 16), (0, 15), (15, 17))
COLOURS = ((255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0),
           (0, 255, 85), (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255),
           (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85))

# mannequin bone heads that are OpenPose joints (the figure's own right is ".R")
BONE_JOINTS = {"r_shoulder": "upper_arm.R", "r_elbow": "forearm.R", "r_wrist": "hand.R",
               "l_shoulder": "upper_arm.L", "l_elbow": "forearm.L", "l_wrist": "hand.L",
               "r_hip": "thigh.R", "r_knee": "shin.R", "r_ankle": "foot.R",
               "l_hip": "thigh.L", "l_knee": "shin.L", "l_ankle": "foot.L"}
# the same joints on the MPFB "game_engine" rig the anatomical mannequins use
MPFB_BONES = {"upper_arm.R": "upperarm_r", "forearm.R": "lowerarm_r", "hand.R": "hand_r",
              "upper_arm.L": "upperarm_l", "forearm.L": "lowerarm_l", "hand.L": "hand_l",
              "thigh.R": "thigh_r", "shin.R": "calf_r", "foot.R": "foot_r",
              "thigh.L": "thigh_l", "shin.L": "calf_l", "foot.L": "foot_l"}


def face_points(height, head_w, head_d, head_h):
    """Nose, eyes and ears in the figure's rest pose (metres; it faces -Y, its left is +x), as mannequin.py
    shapes the head: skull centre at (0, -0.012 h, h - 0.40 head_h)."""
    cx, cy, cz = 0.0, -0.012 * height, height - head_h * 0.40
    return {"nose": (cx, cy - head_d * 0.66, cz - head_h * 0.24),
            "r_eye": (cx - head_w * 0.28, cy - head_d * 0.55, cz - head_h * 0.10),
            "l_eye": (cx + head_w * 0.28, cy - head_d * 0.55, cz - head_h * 0.10),
            "r_ear": (cx - head_w * 0.62, cy, cz - head_h * 0.12),
            "l_ear": (cx + head_w * 0.62, cy, cz - head_h * 0.12),
            "centre": (cx, cy, cz)}


def visible_face(points, centre, camera):
    """Drop eyes and ears on the far side of the head (OpenPose leaves out what it cannot see).
    points: {name: (x, y, z)} in world space, centre: head centre, camera: camera position."""
    c, cam = np.asarray(centre, dtype=float), np.asarray(camera, dtype=float)
    view = cam - c
    view /= max(np.linalg.norm(view), 1e-9)
    out = {}
    for name, p in points.items():
        if name in ("r_eye", "l_eye", "r_ear", "l_ear", "nose"):
            d = np.asarray(p, dtype=float) - c
            d /= max(np.linalg.norm(d), 1e-9)
            limit = 0.05 if "eye" in name or name == "nose" else -0.35  # ears show until well behind
            if float(d @ view) < limit:
                continue
        out[name] = p
    return out


def neck_point(joints):
    """OpenPose's neck: midway between the shoulders."""
    if "r_shoulder" in joints and "l_shoulder" in joints:
        a, b = joints["r_shoulder"], joints["l_shoulder"]
        return tuple((np.asarray(a, dtype=float) + np.asarray(b, dtype=float)) / 2)
    return None


def _disc(canvas, x, y, r, colour, alpha=1.0):
    h, w = canvas.shape[:2]
    x0, x1, y0, y1 = max(int(x - r - 1), 0), min(int(x + r + 2), w), max(int(y - r - 1), 0), min(int(y + r + 2), h)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    m = ((xx - x) ** 2 + (yy - y) ** 2 <= r * r)[..., None] * alpha
    canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - m) + np.asarray(colour, dtype=np.float32) * m


def _bar(canvas, a, b, r, colour, alpha):
    h, w = canvas.shape[:2]
    (xa, ya), (xb, yb) = a, b
    x0, x1 = max(int(min(xa, xb) - r - 1), 0), min(int(max(xa, xb) + r + 2), w)
    y0, y1 = max(int(min(ya, yb) - r - 1), 0), min(int(max(ya, yb) + r + 2), h)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xb - xa, yb - ya
    t = np.clip(((xx - xa) * dx + (yy - ya) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
    d2 = (xx - (xa + t * dx)) ** 2 + (yy - (ya + t * dy)) ** 2
    m = (d2 <= r * r)[..., None] * alpha
    canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - m) + np.asarray(colour, dtype=np.float32) * m


def draw(height, width, people, stick=None):
    """An OpenPose picture (H x W x 3, uint8): for each person, {name: (x, y) in pixels} of the joints it shows.
    Limbs are drawn at 60 % over black and the joints on top, as OpenPose's own renderer does."""
    canvas = np.zeros((height, width, 3), dtype=np.float32)
    stick = stick or max(2.0, 4.0 * max(height, width) / 512)
    for joints in people:
        for k, (i, j) in enumerate(LIMBS):
            a, b = joints.get(NAMES[i]), joints.get(NAMES[j])
            if a is not None and b is not None:
                _bar(canvas, a, b, stick, COLOURS[k], 0.6)
        for k, name in enumerate(NAMES):
            if joints.get(name) is not None:
                _disc(canvas, *joints[name], stick, COLOURS[k])
    return np.clip(canvas, 0, 255).astype(np.uint8)


def in_frame(joints, width, height, margin=0.15):
    """Joints in or just outside the picture: limbs to a joint a little out of frame still show their start."""
    mx, my = width * margin, height * margin
    return {n: p for n, p in joints.items() if -mx <= p[0] <= width + mx and -my <= p[1] <= height + my}


def grow_px(height, shot):
    """How far the AI may paint around a mannequin's outline: hair, clothes and a soft blend into the set."""
    return max(6, int(round(height * {"close": 0.06, "medium": 0.045}.get(shot, 0.03))))

