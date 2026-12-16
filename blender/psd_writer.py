"""Minimal layered PSD writer (8-bit RGB, PackBits-compressed), numpy only.

Clip Studio Paint opens PSD files with their layers, names, opacity, visibility and the
Normal/Multiply blend modes, so a page arrives there as editable layers. Layers are
cropped to their visible pixels to keep files small.

write_psd(path, width, height, layers, composite)
  layers: bottom -> top, each {"name": str, "rgba": uint8 array (H, W, 4),
          "blend": "norm" | "mul ", "opacity": 0-255, "hidden": bool}
  composite: uint8 array (H, W, 3) or (H, W, 4): the flattened page shown by viewers
"""
from __future__ import annotations

import struct

import numpy as np


def packbits(row: bytes) -> bytes:
    """PackBits (Apple RLE) as used by PSD for one scanline."""
    arr = np.frombuffer(row, dtype=np.uint8)
    n = arr.size
    if n == 0:
        return b""
    starts = np.concatenate(([0], np.flatnonzero(np.diff(arr)) + 1))
    lens = np.diff(np.append(starts, n))
    out = bytearray()
    lit = None

    def flush(a, b):
        while a < b:
            c = min(128, b - a)
            out.append(c - 1)
            out.extend(row[a:a + c])
            a += c

    for s, length in zip(starts.tolist(), lens.tolist()):
        if length >= 3:
            if lit is not None:
                flush(lit, s)
                lit = None
            v = row[s]
            while length > 0:
                c = min(128, length)
                if c < 3:  # leftover too short for a run
                    flush(s, s + c)
                else:
                    out.append((257 - c) & 0xFF)
                    out.append(v)
                s += c
                length -= c
        elif lit is None:
            lit = s
    if lit is not None:
        flush(lit, n)
    return bytes(out)


def unpackbits(data: bytes, size: int) -> bytes:
    """Inverse of packbits (used by the tests)."""
    out, i = bytearray(), 0
    while len(out) < size and i < len(data):
        h = data[i]
        i += 1
        if h < 128:
            out.extend(data[i:i + h + 1])
            i += h + 1
        elif h > 128:
            out.extend(bytes([data[i]]) * (257 - h))
            i += 1
    return bytes(out)


def _rle_channel(plane: np.ndarray) -> bytes:
    """Compression 1: row byte counts, then the rows."""
    rows = [packbits(plane[y].tobytes()) for y in range(plane.shape[0])]
    return struct.pack(">H", 1) + b"".join(struct.pack(">H", len(r)) for r in rows) + b"".join(rows)


def _pascal(name: str) -> bytes:
    raw = name.encode("latin-1", "replace")[:255]
    b = bytes([len(raw)]) + raw
    return b + b"\x00" * ((4 - len(b) % 4) % 4)


def _unicode_name(name: str) -> bytes:
    data = struct.pack(">I", len(name)) + name.encode("utf-16-be")
    if len(data) % 2:
        data += b"\x00"
    return b"8BIMluni" + struct.pack(">I", len(data)) + data


def bbox(rgba: np.ndarray):
    """(top, left, bottom, right) of the non-transparent pixels, or None for an empty layer."""
    alpha = rgba[:, :, 3]
    ys = np.flatnonzero(alpha.any(axis=1))
    if ys.size == 0:
        return None
    xs = np.flatnonzero(alpha.any(axis=0))
    return int(ys[0]), int(xs[0]), int(ys[-1]) + 1, int(xs[-1]) + 1


def write_psd(path, width, height, layers, composite):
    records, channel_data = [], []
    for layer in layers:
        rgba = np.ascontiguousarray(layer["rgba"], dtype=np.uint8)
        if rgba.shape != (height, width, 4):
            raise ValueError(f"Layer {layer['name']} is {rgba.shape}, expected {(height, width, 4)}")
        box = bbox(rgba) or (0, 0, 0, 0)
        top, left, bottom, right = box
        crop = rgba[top:bottom, left:right]
        chans = []
        for cid, idx in ((-1, 3), (0, 0), (1, 1), (2, 2)):
            if crop.size:
                data = _rle_channel(np.ascontiguousarray(crop[:, :, idx]))
            else:
                data = struct.pack(">H", 0)  # empty layer: raw, no pixels
            chans.append((cid, data))
        rec = struct.pack(">iiiiH", top, left, bottom, right, 4)
        for cid, data in chans:
            rec += struct.pack(">hI", cid, len(data))
        flags = 0x02 if layer.get("hidden") else 0x00
        rec += b"8BIM" + layer.get("blend", "norm").encode("ascii") + struct.pack(">BBBB", int(layer.get("opacity", 255)), 0, flags, 0)
        extra = struct.pack(">I", 0) + struct.pack(">I", 0) + _pascal(layer["name"]) + _unicode_name(layer["name"])
        rec += struct.pack(">I", len(extra)) + extra
        records.append(rec)
        channel_data.append(b"".join(d for _, d in chans))
    info = struct.pack(">h", len(layers)) + b"".join(records) + b"".join(channel_data)
    if len(info) % 2:
        info += b"\x00"
    layer_info = struct.pack(">I", len(info)) + info
    lm = layer_info + struct.pack(">I", 0)  # no global layer mask
    comp = np.ascontiguousarray(composite[:, :, :3], dtype=np.uint8)
    rows = [packbits(comp[y, :, c].tobytes()) for c in range(3) for y in range(height)]
    image = struct.pack(">H", 1) + b"".join(struct.pack(">H", len(r)) for r in rows) + b"".join(rows)
    header = b"8BPS" + struct.pack(">H6sHIIHH", 1, b"\x00" * 6, 3, height, width, 8, 3)
    with open(path, "wb") as fh:
        fh.write(header)
        fh.write(struct.pack(">I", 0))  # colour mode data
        fh.write(struct.pack(">I", 0))  # image resources
        fh.write(struct.pack(">I", len(lm)) + lm)
        fh.write(image)
    return path
