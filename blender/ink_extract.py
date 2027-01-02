"""Blender script (or plain Python with numpy, scipy and Pillow): line art from a finished drawing (ink_logic.ink_drawing).
blender -b --python ink_extract.py -- in.png inks.png [paper.png]
inks.png: black ink on transparent; paper.png: the same on white. Prints INK_STATUS=ok / failed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import ink_logic as IL  # noqa: E402


def read(path):
    try:
        from PIL import Image
        return np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0
    except ImportError:  # Blender's Python has no Pillow: load through bpy
        import bpy
        img = bpy.data.images.load(path)
        w, h = img.size
        a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]
        bpy.data.images.remove(img)
        return a


def write(path, arr):
    try:
        from PIL import Image
        Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).save(path)
    except ImportError:
        import bpy
        h, w = arr.shape[:2]
        rgba = arr if arr.shape[2] == 4 else np.dstack([arr, np.ones((h, w), np.float32)])
        img = bpy.data.images.new("ink", w, h, alpha=True)
        img.pixels[:] = rgba[::-1].reshape(-1).tolist()
        img.filepath_raw, img.file_format = path, "PNG"
        img.save()


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    try:
        cov = IL.ink_drawing(read(args[0]))
        write(args[1], IL.ink_layer(cov))
        if len(args) > 2:
            write(args[2], IL.ink_on_paper(cov))
        print("INK_STATUS=ok")
    except Exception as exc:  # noqa: BLE001
        print(f"INK_STATUS=failed {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
