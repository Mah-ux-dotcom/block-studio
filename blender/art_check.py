"""Looks at a finished comic background the way an art director would, and corrects it (numpy only).

measure()  what the picture is like: how bright, how contrasty, how busy behind the faces
judge()    what is wrong for this genre, mood and moment, in plain words, with the knob that fixes it
refine()   grade, look, correct, look again, until it passes or stops improving
frame_cost() the same idea for the camera, before anything is rendered
It follows written goals for each genre; it does not generate anything.
"""
from __future__ import annotations

import numpy as np

import manhwa_paint as MP
from npr_logic import blur, luminance, smoothstep

START = {"gamma": 1.0, "contrast": 0.0, "calm": 0.0}
TRIES = 5


def head_zone(shape, heads, grow=2.2):
    """Soft mask (0..1) around the visible heads. heads: [{x, y, r}] as shares of the picture width/height."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    zone = np.zeros((h, w), dtype=np.float32)
    for p in heads:
        r = max(p["r"] * w * grow, 2.0)
        d = np.hypot(xx - p["x"] * w, (yy - p["y"] * h) * 0.85)
        zone = np.maximum(zone, 1 - smoothstep(r * 0.75, r * 1.5, d))
    return zone


def measure(art, ink, zone):
    seen = luminance(art) * (1 - ink * 0.75)
    small = seen[::2, ::2]
    p5, p95 = np.percentile(small, [5, 95])
    out = {"mean": float(small.mean()), "spread": float(p95 - p5), "white": float((small > 0.97).mean()), "black": float((small < 0.04).mean())}
    if zone.max() > 0.5:
        k = max(seen.shape) / 1280
        detail = np.abs(seen - blur(seen, 6 * k))
        behind = zone > 0.5
        out["behind"], out["busy"] = float(seen[behind].mean()), float(detail[behind].mean())
    return out


def judge(m, look, mood):
    """[(problem in words, knob, change)]"""
    goal = MP.goals(look, mood)
    found = []
    off = m["mean"] - goal["mean"]
    if abs(off) > 0.045:
        now, aim = np.clip(m["mean"], 0.02, 0.97), goal["mean"]
        found.append((f"too {'bright' if off > 0 else 'dark'} for {goal['name']} ({m['mean']:.2f}, aiming for {aim:.2f})",
                      "gamma", float(np.clip(np.log(aim) / np.log(now), 0.6, 1.7))))
    if m["spread"] < goal["spread"]:
        found.append((f"too flat ({m['spread']:.2f}, needs {goal['spread']:.2f})", "contrast", 0.2))
    if m["white"] > 0.06:
        found.append((f"{m['white']:.0%} burnt out to white", "gamma", 1.12))
    if m["black"] > goal["black"]:
        found.append((f"{m['black']:.0%} lost in black", "contrast", -0.15))
    if m.get("busy", 0) > goal["busy"]:
        found.append(("the background is busy behind a face", "calm", 0.35))
    return found


def score(m, look, mood):
    goal = MP.goals(look, mood)
    return (abs(m["mean"] - goal["mean"]) * 4 + max(0, goal["spread"] - m["spread"]) * 2 + max(0, m["white"] - 0.06) * 3
            + max(0, m["black"] - goal["black"]) * 2 + max(0, m.get("busy", 0) - goal["busy"]) * 8)


def refine(art, ink, heads, look, mood, focus=(0.5, 0.45)):
    """-> (graded art, ink, report). The best attempt wins, so a correction can never make it worse."""
    zone = head_zone(ink.shape, heads)
    knobs, best, first, fixed = dict(START), None, None, []
    for turn in range(TRIES):
        calm = zone * knobs["calm"]
        soft = art + (blur(art, 5 * max(ink.shape) / 1280) - art) * calm[..., None]
        done = MP.grade(soft, look, mood, focus, knobs["gamma"], knobs["contrast"])
        lines = ink * (1 - 0.55 * calm)
        m = measure(done, lines, zone)
        found = judge(m, look, mood)
        first = first if first is not None else found
        s = score(m, look, mood)
        if best is None or s < best[0] - 1e-4:
            best = (s, done, lines, m, found, turn)
        if not found:
            break
        for words, knob, change in found:
            knobs[knob] = knobs[knob] * change if knob == "gamma" else knobs[knob] + change
        knobs["gamma"] = float(np.clip(knobs["gamma"], 0.35, 3.2))
        knobs["contrast"] = float(np.clip(knobs["contrast"], -0.4, 0.6))
        knobs["calm"] = float(np.clip(knobs["calm"], 0, 0.9))
    _, done, lines, m, left, turn = best
    left = [w for w, _, _ in left]
    fixed = [w for w, k, _ in first if not any(w[:12] == x[:12] for x in left)]
    return done, lines, {"looks": turn + 1, "fixed": fixed, "left": left, "measures": {k: round(v, 3) for k, v in m.items()}}


def refine_ink(plan, look, mood):
    """Manga: the same review for black and white. plan(gamma) -> levels 0 black .. 1 paper; dark genres get
    more solid black, light ones more paper."""
    aim = float(np.clip(0.28 + 0.85 * MP.goals(look, mood)["mean"], 0.35, 0.88))
    gamma, best, first = 1.0, None, None
    for turn in range(TRIES):
        levels = plan(gamma)
        mean = float(levels.mean())
        first = mean if first is None else first
        if best is None or abs(mean - aim) < abs(best[1] - aim):
            best = (levels, mean, turn)
        if abs(mean - aim) < 0.05:
            break
        gamma = float(np.clip(gamma * np.clip(np.log(aim) / np.log(np.clip(mean, 0.05, 0.98)), 0.5, 2.0), 0.3, 4.0))
    levels, mean, turn = best
    name = MP.goals(look, mood)["name"]
    said = f"too {'little' if first > aim else 'much'} black for {name} ({first:.2f} paper, aiming for {aim:.2f})"
    ok = abs(mean - aim) < 0.05
    return levels, {"looks": turn + 1, "fixed": [said] if turn and ok else [], "left": [] if ok else [said], "measures": {"mean": round(mean, 3)}}


def frame_cost(heads, main):
    """How awkward a framing is. heads: [{x, y, r, front}] in shares of the frame; main: indexes that must
    be shown well. -> (cost, reasons)"""
    cost, why = 0.0, []
    for i, p in enumerate(heads):
        if not p["front"]:
            continue
        sides = min(abs(p["x"]), abs(p["x"] - 1))
        if -p["r"] < p["x"] < 1 + p["r"] and sides < p["r"] * 1.15 and 0 < p["y"] < 1:
            cost += 3
            why.append("a head was cut by the edge")
        if i in main:
            if not 0.16 <= p["x"] <= 0.84:
                cost += 2
                why.append("the speaker was too near the edge")
            if p["y"] - p["ry"] < 0.05:
                cost += 2
                why.append("the top of the head was cut")
    for i, a in enumerate(heads):
        for b in heads[i + 1:]:
            if a["front"] and b["front"] and 0 <= a["x"] <= 1 and 0 <= b["x"] <= 1 and abs(a["x"] - b["x"]) < (a["r"] + b["r"]) * 0.9 \
                    and abs(a["y"] - b["y"]) < (a["ry"] + b["ry"]):
                cost += 2.5
                why.append("two heads overlapped")
    return cost, why
