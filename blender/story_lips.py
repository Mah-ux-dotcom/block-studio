"""Mouth movement from a voice recording, and small deterministic movements (no bpy; unit-tested).

Works with any voice: it listens to how loud and how bright the sound is at every frame, not to the words.
"""
from __future__ import annotations

import math
import wave

import numpy as np

from story_logic import quoted


def read_wav(path):
    """(mono float samples, rate) of a 16-bit wav."""
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError("The voice must be a 16-bit wav file.")
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        return x.reshape(-1, w.getnchannels()).mean(1), w.getframerate()


def track(x, rate, fps, frames):
    """Per frame: how open the mouth is (0..1), how wide (-1 round .. 1 wide), and stress (0..1, slower, for gestures)."""
    size = int(rate * 0.046)
    window, freq = np.hanning(size), np.fft.rfftfreq(size, 1 / rate)
    loud, bright, hiss = np.zeros(frames), np.zeros(frames), np.zeros(frames)
    for f in range(frames):
        a = int((f + 0.5) / fps * rate) - size // 2
        piece = x[max(0, a):max(0, a + size)]
        if len(piece) < size:
            piece = np.pad(piece, (max(0, -a), 0))[:size]
            piece = np.pad(piece, (0, size - len(piece)))
        power = np.abs(np.fft.rfft(piece * window)) ** 2
        low, mid, high = (power[(freq >= p) & (freq < q)].sum() for p, q in ((250, 1000), (1000, 3200), (3800, 9000)))
        loud[f] = math.sqrt((low + mid) / size)
        bright[f], hiss[f] = mid / (low + mid + 1e-9), high / (low + mid + high + 1e-9)
    top = np.percentile(loud[loud > loud.max() * 0.05], 90) if loud.max() > 1e-4 else 1.0
    level = np.clip(loud / top, 0, 1.15)
    opened = np.clip((level - 0.06) / 0.8, 0, 1) ** 0.75 * (1 - 0.6 * np.clip((hiss - 0.35) / 0.4, 0, 1))
    voiced = level > 0.08
    middle = np.median(bright[voiced]) if voiced.any() else 0.3
    wide = np.where(voiced, np.clip((bright - middle) / 0.28, -1, 1), 0)
    # the lips lag a little, but close quickly, so that p, b and m are seen
    smooth = opened.copy()
    for f in range(1, frames):
        smooth[f] = smooth[f - 1] + (opened[f] - smooth[f - 1]) * (0.75 if opened[f] > smooth[f - 1] else 0.65)
    kernel = np.hanning(int(fps * 0.5) | 1)
    stress = np.convolve(level, kernel / kernel.sum(), "same")
    return smooth, np.convolve(wide, (0.25, 0.5, 0.25), "same"), np.clip(stress * 1.3, 0, 1)


def pretend(cues, fps, frames):
    """The same three curves without a recording: about five syllables a second while a line is spoken."""
    t = (np.arange(frames) + 0.5) / fps
    opened, wide, stress = np.zeros(frames), np.zeros(frames), np.zeros(frames)
    for c in cues:
        on = (t >= c["start"]) & (t < c["end"])
        k = t[on] - c["start"]
        opened[on] = np.clip(0.5 + 0.55 * np.sin(k * 31) * np.cos(k * 4.3), 0, 1)
        wide[on], stress[on] = np.sin(k * 11), 0.5 + 0.4 * np.sin(k * 5)
    return opened, wide, stress


def speaker(line, narrator):
    """Whose mouth moves in this line, or None. A quote is said by the first person in the picture, the rest by the narrator."""
    who = line["who"]
    if line["action"] == "sleep" or line.get("say") == "none":
        return None
    if line.get("say"):
        return line["say"] if line["say"] in (*who, line.get("host")) else None
    if line.get("host"):
        return line["host"]
    if quoted(line["text"]) and who:
        return who[0]
    return next((n for n in who if narrator and n.partition(":")[0] == narrator), None)


def rnd(*key):
    """A steady random number 0..1 for a key; the same on every machine and in every run."""
    h = 2166136261
    for c in repr(key):
        h = (h ^ ord(c)) * 16777619 & 0xFFFFFFFF
    return ((h ^ h >> 15) * 2246822519 & 0xFFFFFFFF) / 2 ** 32


def blink(t, key):
    """1 = eyes open, 0 = shut. A blink every two to four seconds, sometimes two."""
    slot = math.floor(t / 2.7)
    at = slot * 2.7 + 0.3 + 1.9 * rnd(key, slot)
    out = 1.0
    for start in (at, at + 0.3) if rnd(key, slot, "twice") > 0.75 else (at,):
        k = (t - start) / 0.17
        if 0 <= k <= 1:
            out = min(out, abs(2 * k - 1) ** 1.5)
    return out


def drift(t, key, every=1.1, move=0.16):
    """A value -1..1 that rests, then moves quickly to a new place, the way eyes and heads do."""
    k, slot = t / every + rnd(key), 0
    slot = math.floor(k)
    a, b = (2 * rnd(key, s) - 1 for s in (slot - 1, slot))
    u = min(1.0, (k - slot) * every / move)
    return a + (b - a) * u * u * (3 - 2 * u)
