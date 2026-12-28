"""Camera directions for character shots (no bpy, unit-tested). Angles are yaws in degrees, 0 = toward -Y,
as scene_builder uses them: a camera at yaw y sits in direction (sin y, -cos y) from what it films, and a
character with facing f looks along that same direction."""
from __future__ import annotations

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
