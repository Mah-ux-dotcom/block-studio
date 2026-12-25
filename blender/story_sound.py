"""Original background music and effects for a story video, synthesised with numpy (which Blender ships).

The chords follow the mood of each line; rain, thunder, chimes and whooshes follow the pictures.
"""
from __future__ import annotations

import wave

import numpy as np

from story_logic import INDOOR, tone

SR = 44100
CHORDS = {
    "warm": ((57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)),
    "sad": ((53, 57, 60), (55, 59, 62), (57, 60, 64), (52, 55, 59)),
    "tense": ((57, 60, 64), (53, 56, 60), (50, 53, 57), (52, 56, 59)),
}


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def piano(m, d=2.8):
    t = np.arange(int(d * SR)) / SR
    return sum(a * np.sin(2 * np.pi * hz(m) * k * t) * np.exp(-t * (1.3 + 0.9 * k)) for k, a in ((1, 1), (2, 0.45), (3, 0.2), (4, 0.1))) * np.minimum(1, t / 0.006)


def pad(notes, d):
    t = np.arange(int((d + 1.5) * SR)) / SR
    e = np.clip(t / 1.2, 0, 1) * np.clip((d + 1.5 - t) / 1.5, 0, 1)
    return e * sum(np.sin(2 * np.pi * hz(m) * (1 + c) * t + p) for m in notes for c, p in ((-0.0018, 0), (0.0021, 1))) / len(notes) / 2


def bell(d=5.0, base=196.0):
    """A church bell: partials that are not quite in tune, the high ones dying first."""
    t = np.arange(int(d * SR)) / SR
    return sum(a * np.sin(2 * np.pi * base * k * t) * np.exp(-t * r) for k, a, r in ((0.5, 0.5, 0.5), (1, 1, 0.8), (1.19, 0.7, 1.0), (1.5, 0.4, 1.4), (2.0, 0.6, 1.7), (2.74, 0.35, 2.6), (4.1, 0.25, 4.5), (5.4, 0.18, 7))) * np.minimum(1, t / 0.003) / 3


def groan(d, pitch, r):
    """A throaty moan: a buzzing tone that sags, through two mouth resonances."""
    n = int(d * SR)
    t = np.arange(n) / SR
    f = pitch * (1 + 0.16 * np.sin(np.pi * t / d) - 0.10 * t / d) * (1 + 0.02 * np.sin(2 * np.pi * 5.5 * t)) * (1 + np.interp(t, np.arange(0, d + 0.1, 0.05), 0.03 * r.standard_normal(len(np.arange(0, d + 0.1, 0.05)))))
    buzz = 2 * (np.cumsum(f) / SR % 1) - 1 + 0.25 * r.standard_normal(n)
    spec, q = np.fft.rfft(buzz), np.fft.rfftfreq(n, 1 / SR)
    x = np.fft.irfft(spec * (np.exp(-((q - 420) / 160) ** 2) + 0.45 * np.exp(-((q - 950) / 220) ** 2) + 0.35 * np.exp(-((q - 130) / 90) ** 2)), n)
    return x / np.abs(x).max() * np.sin(np.pi * t / d) ** 0.7


def compose(lines, shots, total, seed=4, music=True):
    """Stereo float array (2, samples), peak below 1. music=False leaves only the sound effects."""
    r = np.random.default_rng(seed)
    n = int(total * SR)
    buf = np.zeros((2, n + SR * 8))

    def add(x, at, pan=0.0, gain=1.0):
        i = int(at * SR)
        if 0 <= i < n:
            for c, g in enumerate((np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2))):
                buf[c, i:i + len(x)] += (x * g * gain)[:buf.shape[1] - i]

    def noise(d, lo, hi):
        k = int(d * SR)
        spec, q = np.fft.rfft(r.standard_normal(k)), np.fft.rfftfreq(k, 1 / SR)
        x = np.fft.irfft(spec / (1 + (lo / np.maximum(q, 1)) ** 4) / (1 + (q / hi) ** 4), k)
        return x / np.abs(x).max()

    def line_at(t):
        return lines[next((s["line"] for s in reversed(shots) if s["start"] <= t), 0)]

    beat, t, bar = 0.62, 0.0, 0
    while music and t < total - 1.5:
        mood = tone(line_at(t))
        chord = CHORDS[mood][bar % 4]
        length = beat * 4
        add(pad((chord[0] - 12, *chord), length), t, 0, 0.13 if mood == "tense" else 0.10)
        pattern = (0, 2, 1, 2) if mood == "tense" else (0, 1, 2, 1, 2, 1, 0, 2)
        for k, p in enumerate(pattern):
            at = t + k * length / len(pattern)
            if at < total - 2:
                add(piano(chord[p] + (24 if mood == "sad" and k % 4 == 0 else 12)), at, (-0.3, 0.3)[k % 2], 0.09)
        add(piano(chord[0] - 12, 3.5), t, 0, 0.12)
        if mood == "tense":
            x = np.arange(int(0.35 * SR)) / SR
            for k in range(4):
                add(np.sin(2 * np.pi * 52 * x) * np.exp(-x * 14), t + k * beat, 0, 0.2)
        t += length
        bar += 1
    for k, s in enumerate(shots):
        line, before = lines[s["line"]], lines[shots[k - 1]["line"]] if k else None
        if line["time"] == "storm":
            d = s["end"] - s["start"] + 0.3
            e = np.arange(int(d * SR)) / SR
            add(noise(d, 700, 7000) * np.clip(e / 0.15, 0, 1) * np.clip((d - e) / 0.3, 0, 1), s["start"], 0, 0.07 if line["place"] in INDOOR else 0.14)
            if before is None or before["time"] != "storm" or k % 3 == 0:
                x = np.arange(int(2.6 * SR)) / SR
                add(noise(2.6, 25, 170) * np.exp(-x * 1.5) * np.minimum(1, x / 0.03), s["start"] + 0.75, 0, 0.5)
        kind, _, count = line.get("sound", "").partition(":")
        if kind and s["part"] == 0:
            for i in range(int(count or 1)):
                if kind == "bell":
                    add(bell(), s["start"] + 0.05 + i * 0.95, 0.1, 0.30)
                elif kind == "groan":
                    add(groan(1.5 + 0.5 * r.random(), r.uniform(75, 125), r), s["start"] + 0.1 + i * 0.45, r.uniform(-0.7, 0.7), 0.20)
                elif kind == "snip":
                    for z in (0.0, 0.09):
                        add(noise(0.05, 2500, 9000) * np.exp(-np.arange(int(0.05 * SR)) / SR * 70), s["start"] + 0.35 + z, 0, 0.35)
        if line["glow"] and s["part"] == 0:
            for i, m in enumerate((76, 83, 88, 95)):
                add(piano(m, 3), s["start"] + 0.2 + i * 0.08, (-0.5, 0.5)[i % 2], 0.12)
        if before and (before["place"], before["time"], before["memory"]) != (line["place"], line["time"], line["memory"]):
            x = np.arange(int(0.5 * SR)) / SR
            add(noise(0.5, 300, 2500) * np.sin(np.pi * x / 0.5) ** 2, max(0, s["start"] - 0.25), 0, 0.10)
    out = buf[:, :n] * np.clip((total - np.arange(n) / SR) / 2.2, 0, 1)
    return np.tanh(out * 1.6)


def write(path, lines, shots, total, music=True):
    x = compose(lines, shots, total, music=music)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((x.T * 32767).astype("<i2").tobytes())
