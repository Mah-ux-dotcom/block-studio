"""Saves time on pictures where only the characters move: the scenery is rendered once, very cleanly, and afterwards only the part
of the picture where something moves. The camera stands still for this, and its slow push-in is done on the finished picture."""
from __future__ import annotations

import math

import bpy  # type: ignore
import numpy as np
from bpy_extras.object_utils import world_to_camera_view  # type: ignore
from mathutils import Vector  # type: ignore

ZOOM = 0.085  # the push-in over one shot
EDGE = 10  # pixels over which the moving part fades into the scenery


def box(objects, scene, cam):
    """(x0, x1, y0, y1) in 0..1 of the picture that these objects cover, or None when one is too close to tell."""
    graph = bpy.context.evaluated_depsgraph_get()
    xs, ys = [], []
    for o in objects:
        if o.hide_render or o.type != "MESH":
            continue
        e = o.evaluated_get(graph)
        for c in e.bound_box:
            p = world_to_camera_view(scene, cam, e.matrix_world @ Vector(c))
            if p.z < 0.1:
                return None
            xs.append(p.x), ys.append(p.y)
    return (min(xs), max(xs), min(ys), max(ys)) if xs else None


def pixels(path):
    im = bpy.data.images.load(str(path))
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[..., :3]


def save(a, path, quality=95):
    h, w, _ = a.shape
    im = bpy.data.images.new("out", w, h)
    full = np.ones((h, w, 4), np.float32)
    full[..., :3] = a
    im.pixels.foreach_set(full.ravel())
    im.filepath_raw, im.file_format = str(path), "JPEG"
    im.save(filepath=str(path), quality=quality)
    bpy.data.images.remove(im)


def weights(n, zoom, centre):
    """Matrix that enlarges a line of n pixels by zoom around centre (0..1); sharp cubic interpolation."""
    at = (np.arange(n) + 0.5 - centre * n) / zoom + centre * n - 0.5
    d = np.abs(at[:, None] - np.arange(n)[None])
    w = np.where(d < 1, 1.5 * d ** 3 - 2.5 * d ** 2 + 1, np.where(d < 2, -0.5 * d ** 3 + 2.5 * d ** 2 - 4 * d + 2, 0))
    return (w / w.sum(1, keepdims=True)).astype(np.float32)


def push_in(a, zoom, x, y):
    if zoom < 1.0005:
        return a
    h, w, _ = a.shape
    a = np.tensordot(weights(h, zoom, y), a, (1, 0))
    return np.clip(np.einsum("ij,hjc->hic", weights(w, zoom, x), a, optimize=True), 0, 1)


class Plate:
    """One shot with a still camera."""

    def __init__(self, scene, moving, pose, length, folder, clean, usual):
        """moving(): the objects that move; pose(u): set the scene. clean / usual: samples of the scenery and of the moving part."""
        self.scene, self.folder, self.usual, self.ok = scene, folder, usual, False
        r = scene.render
        self.size = r.resolution_x, r.resolution_y
        found = []
        for k in range(21):
            pose(k / 20)
            b = box(moving(), scene, scene.camera)
            if b is None:
                return
            found.append(b)
        x0, x1, y0, y1 = (f(b[i] for b in found) for i, f in enumerate((min, max, min, max)))
        # room for soft shadows and for the feathered edge
        x0, x1, y0, y1 = max(0, x0 - 0.05), min(1, x1 + 0.05), max(0, y0 - 0.05), min(1, y1 + 0.025)
        if x1 <= x0 or y1 <= y0 or (x1 - x0) * (y1 - y0) > 0.80:
            return
        w, h = self.size
        self.px = [math.floor(x0 * w), math.ceil(x1 * w), math.floor(y0 * h), math.ceil(y1 * h)]
        self.focus = (x0 + x1) / 2, min(0.9, (y0 + 2 * y1) / 3)
        pose(0.5)
        scene.cycles.samples = clean
        r.filepath = str(folder / "plate.jpg")
        bpy.ops.render.render(write_still=True)
        scene.cycles.samples = usual
        self.back, self.ok = pixels(r.filepath), True
        n = self.px
        mask = np.ones((n[3] - n[2], n[1] - n[0], 1), np.float32)
        ramp = (np.arange(EDGE) + 0.5) / EDGE
        if n[0] > 0:
            mask[:, :EDGE] *= ramp[None, :, None]
        if n[1] < w:
            mask[:, -EDGE:] *= ramp[None, ::-1, None]
        if n[2] > 0:
            mask[:EDGE] *= ramp[:, None, None]
        if n[3] < h:
            mask[-EDGE:] *= ramp[::-1, None, None]
        self.mask = mask

    def shoot(self, u, target):
        """Render the moving part of the current pose and save the whole picture."""
        r, (w, h), n = self.scene.render, self.size, self.px
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (n[0] + 0.01) / w, (n[1] + 0.01) / w, (n[2] + 0.01) / h, (n[3] + 0.01) / h
        r.filepath = str(self.folder / "part.jpg")
        bpy.ops.render.render(write_still=True)
        r.use_border = r.use_crop_to_border = False
        part = pixels(r.filepath)
        if part.shape != (n[3] - n[2], n[1] - n[0], 3):
            raise RuntimeError(f"Partial render has size {part.shape}, expected {self.px}")
        a = self.back.copy()
        a[n[2]:n[3], n[0]:n[1]] = a[n[2]:n[3], n[0]:n[1]] * (1 - self.mask) + part * self.mask
        save(push_in(a, 1 + ZOOM * u, *self.focus), target)
