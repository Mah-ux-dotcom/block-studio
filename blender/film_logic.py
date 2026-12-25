"""Acting, fight choreography, shots and sound for human animation. No Blender here: unit-tested.

A pose is a dict of tuples in the character's own frame: (left, forward, up).
  pelvis  offset from standing, in rest hip heights (up: 0 = straight legs, -0.1 = knees bent)
  hips    (lean forward, turn left) of the pelvis, degrees
  chest   (lean forward, turn left) of the rib cage, degrees
  head    (nod down, turn left), degrees
  hl, hr  wrists from the middle of the shoulders, in arm lengths
  fl, fr  ankles from the ground point under the body, in leg lengths
  pl, pr  toes down, degrees
  aim     (left hand, right hand, left foot, right foot, target height): 0..1 pulls that limb
          onto the opponent (height 0 = body, 1 = head), so blows land whatever the body sizes
Fighters stand on a line; "x" is the place on it in metres. Each faces the other.
"""
from __future__ import annotations

import math
import random

STYLES = ("anime", "semi", "realistic")
# seconds for: wind-up, strike, freeze on impact, follow-through, recovery; and how far blows push
TIMING = {
    "anime": {"wind": 0.29, "strike": 0.085, "stop": 0.125, "follow": 0.2, "recover": 0.3, "push": 1.9, "pose_fps": 12},
    "semi": {"wind": 0.25, "strike": 0.11, "stop": 0.05, "follow": 0.2, "recover": 0.32, "push": 1.3, "pose_fps": 24},
    "realistic": {"wind": 0.24, "strike": 0.14, "stop": 0.0, "follow": 0.2, "recover": 0.38, "push": 1.0, "pose_fps": 24},
}
GAP = 1.7  # metres between fighters on guard


def pose(**kw):
    base = {"pelvis": (0, 0, -0.01), "hips": (0, 0), "chest": (2, 0), "head": (0, 0),
            "hl": (0.62, 0.08, -0.95), "hr": (-0.62, 0.08, -0.95), "fl": (0.12, 0.0, 0), "fr": (-0.12, 0.0, 0),
            "pl": (0,), "pr": (0,), "aim": (0, 0, 0, 0, 0)}
    base.update(kw)
    return {k: tuple(float(x) for x in v) for k, v in base.items()}


GUARD = pose(pelvis=(0, 0, -0.09), hips=(4, -30), chest=(12, -32), head=(4, 0),
             hl=(0.12, 0.62, 0.02), hr=(-0.22, 0.42, 0.0), fl=(0.13, 0.27, 0), fr=(-0.17, -0.3, 0.03), pr=(18,))
# name: (reach in metres at contact, limb: aim index, target height, wind-up, contact, power)
ATTACKS = {
    "jab": (0.98, 1.0, 0.5,
            dict(GUARD, hl=(0.18, 0.45, 0.0)),
            dict(GUARD, pelvis=(0, 0.06, -0.1), chest=(14, -52), hl=(0.0, 1.0, 0.1), aim=(1, 0, 0, 0, 1))),
    "cross": (1.02, 1.0, 0.8,
              dict(GUARD, chest=(6, -58), hips=(2, -44), hr=(-0.45, 0.12, -0.05), pelvis=(0, -0.06, -0.12)),
              dict(GUARD, pelvis=(0, 0.12, -0.12), hips=(6, 22), chest=(18, 42), hr=(0.0, 1.0, 0.1), pr=(42,),
                   fr=(-0.15, -0.3, 0.07), aim=(0, 1, 0, 0, 1))),
    "hook": (0.95, 1.0, 0.9,
             dict(GUARD, chest=(8, -62), hips=(2, -46), hr=(-0.85, 0.05, -0.05), pelvis=(0, -0.04, -0.14)),
             dict(GUARD, pelvis=(0, 0.1, -0.12), hips=(4, 28), chest=(12, 58), hr=(0.1, 0.8, 0.12), pr=(45,),
                  fr=(-0.15, -0.28, 0.08), aim=(0, 1, 0, 0, 1))),
    "body_blow": (0.94, 0.0, 0.8,
                  dict(GUARD, chest=(20, -56), hips=(6, -42), hr=(-0.5, 0.05, -0.5), pelvis=(0, -0.04, -0.22)),
                  dict(GUARD, pelvis=(0, 0.12, -0.2), hips=(8, 20), chest=(26, 38), hr=(0.05, 0.9, -0.2), pr=(42,),
                       fr=(-0.15, -0.32, 0.07), aim=(0, 1, 0, 0, 0))),
    "uppercut": (0.76, 1.0, 1.2,
                 dict(GUARD, chest=(26, -50), hips=(8, -38), hr=(-0.35, 0.15, -0.75), pelvis=(0, 0, -0.28)),
                 dict(GUARD, pelvis=(0, 0.1, 0.0), hips=(-4, 26), chest=(-8, 40), hr=(0.0, 0.6, 0.45), pr=(50,),
                      fr=(-0.14, -0.2, 0.1), aim=(0, 1, 0, 0, 1))),
    "front_kick": (1.16, 0.0, 1.1,
                   dict(GUARD, pelvis=(0, -0.02, -0.03), hips=(-6, 0), chest=(4, -6), fr=(-0.08, 0.3, 0.52), pr=(35,)),
                   dict(GUARD, pelvis=(0, 0.1, -0.02), hips=(-20, 6), chest=(-18, 4), fr=(0.0, 0.95, 0.55), pr=(-10,),
                        hl=(0.45, 0.3, -0.15), hr=(-0.5, 0.2, -0.2), aim=(0, 0, 0, 1, 0))),
    "roundhouse": (1.06, 1.0, 1.3,
                   dict(GUARD, pelvis=(0, 0, -0.05), hips=(-4, -20), chest=(4, -46), fr=(-0.5, 0.05, 0.42), pr=(50,)),
                   dict(GUARD, pelvis=(0.0, 0.05, 0.0), hips=(-22, 78), chest=(-26, 46), fr=(0.1, 0.85, 0.95), pr=(55,),
                        hl=(0.4, 0.4, 0.0), hr=(-0.75, -0.3, -0.45), aim=(0, 0, 0, 1, 1))),
}
BLOCK = dict(GUARD, pelvis=(0, -0.06, -0.13), chest=(16, -10), hl=(0.13, 0.46, 0.27), hr=(-0.13, 0.44, 0.27), head=(16, 0))
DODGE = dict(GUARD, pelvis=(0.16, -0.12, -0.24), chest=(-4, -48), hips=(0, -34), head=(8, 10))
HIT_HEAD = dict(GUARD, pelvis=(0, -0.12, -0.1), chest=(-24, 14), hips=(-8, 0), head=(-26, 38),
                hl=(0.6, 0.35, -0.3), hr=(-0.7, 0.1, -0.35))
HIT_BODY = dict(GUARD, pelvis=(0, -0.16, -0.16), chest=(46, -6), hips=(22, 0), head=(20, 0),
                hl=(0.3, 0.5, -0.4), hr=(-0.2, 0.45, -0.45))
AIRBORNE = pose(pelvis=(0, 0, 0.05), hips=(-48, 8), chest=(-62, 14), head=(-20, 10), hl=(0.8, 0.45, 0.2), hr=(-0.8, 0.5, 0.1),
                fl=(0.16, 0.75, 0.42), fr=(-0.16, 0.6, 0.3), pl=(30,), pr=(30,))
DOWN = pose(pelvis=(0, 0, -0.86), hips=(-88, 4), chest=(-86, 6), head=(-72, 24), hl=(0.85, 0.12, -0.42), hr=(-0.95, 0.12, 0.0),
            fl=(0.2, 0.92, 0.02), fr=(-0.14, 0.62, 0.0), pl=(-20,), pr=(-6,))
VICTORY = pose(pelvis=(0, 0, -0.03), hips=(0, -14), chest=(4, -16), head=(6, 0), hl=(0.6, 0.12, -0.92), hr=(-0.62, 0.1, -0.9),
               fl=(0.18, 0.12, 0), fr=(-0.2, -0.12, 0))
RESPONSES = {"block": BLOCK, "dodge": DODGE, "head": HIT_HEAD, "body": HIT_BODY}


def ease(kind, u):
    u = min(1.0, max(0.0, u))
    if kind == "in":  # speeds up into the blow
        return u ** 2.2
    if kind == "out":  # fast, then settles
        return 1 - (1 - u) ** 2.6
    if kind == "linear":
        return u
    return u * u * (3 - 2 * u)


def blend(a, b, u):
    return {k: tuple(p + (q - p) * u for p, q in zip(a[k], b[k])) for k in a}


def sample(keys, t):
    """(pose, x, height off the ground) of a track at t. Keys: {t, pose, x, ease, air?}; ease leads INTO the key."""
    if t <= keys[0]["t"]:
        return keys[0]["pose"], keys[0]["x"], 0.0
    for a, b in zip(keys, keys[1:]):
        if t <= b["t"]:
            raw = (t - a["t"]) / max(1e-6, b["t"] - a["t"])
            u = ease(b.get("ease"), raw)
            p = blend(a["pose"], b["pose"], u)
            step = abs(b["x"] - a["x"])
            if step > 0.12 and not b.get("air") and not b.get("slide"):  # lift the feet instead of sliding them
                first, second = ("fl", "fr") if (b["x"] > a["x"]) == (a["x"] < 0) else ("fr", "fl")
                lift = min(0.1, step * 0.16)
                for foot, w0 in ((first, 0.0), (second, 0.45)):
                    k = math.sin(math.pi * min(1, max(0, (raw - w0) / 0.55)))
                    f = p[foot]
                    p[foot] = (f[0], f[1], f[2] + lift * k)
            return p, a["x"] + (b["x"] - a["x"]) * u, b.get("air", 0.0) * 4 * raw * (1 - raw)
    return keys[-1]["pose"], keys[-1]["x"], 0.0


def choreograph(seconds, style="anime", seed=7, winner=0, start=0.0, finish=True):
    """Two tracks of keys and the list of blows. Rhythm: feel each other out, trade, then the finisher."""
    tm = TIMING[style]
    rng = random.Random(seed)
    loser = 1 - winner
    xs = [-GAP / 2, GAP / 2]
    sign = [1, -1]  # each fighter's forward direction along the line
    tracks = [[{"t": start, "pose": GUARD, "x": xs[i], "ease": "smooth"}] for i in (0, 1)]
    events = []
    t = start + 0.45
    for i in (0, 1):  # a bounce on guard, not in step
        up = dict(GUARD, pelvis=(0, 0.02 * (1 - 2 * i), -0.055 - 0.02 * i))
        tracks[i].append({"t": start + 0.25 + 0.08 * i, "pose": up, "x": xs[i], "ease": "smooth"})

    def key(i, at, p, x=None, how="smooth", **kw):
        if x is not None:
            xs[i] = x
        tracks[i].append(dict({"t": round(at, 4), "pose": p, "x": xs[i], "ease": how}, **kw))

    def exchange(t, att, name, response, last=False):
        de = 1 - att
        reach, height, power, wind, hit = ATTACKS[name]
        # exaggerate the wind-up: longer when the blow is bigger
        t_wind = t + tm["wind"] * (0.8 + 0.35 * power) * (1.35 if last and style != "realistic" else 1.0)
        t_hit = t_wind + tm["strike"] * (1.0 if power < 1 else 1.25)
        t_stop = t_hit + tm["stop"] * (2.2 if last else 1.0)
        x_hit = xs[de] - sign[att] * reach
        key(att, t, GUARD)
        key(att, t_wind, wind, xs[att] + (x_hit - xs[att]) * 0.35)
        key(att, t_hit, hit, x_hit, "in")
        if t_stop > t_hit:
            key(att, t_stop, hit, x_hit)
        key(de, t, GUARD)
        kind = {"block": "block", "dodge": "miss"}.get(response, "hit")
        ready = t_hit - (0.09 if response == "dodge" else 0.02)
        if response in ("block", "dodge"):
            key(de, t_wind - 0.04, GUARD)
            key(de, ready, RESPONSES[response], xs[de] - sign[de] * (0.22 if response == "dodge" else 0.0), "out")
            if t_stop > ready:
                key(de, t_stop, RESPONSES[response])
            push = 0.16 * tm["push"] * power if response == "block" else 0.0
        else:
            key(de, t_hit, GUARD)
            flinch = blend(GUARD, RESPONSES[response], 0.35)
            if t_stop > t_hit:
                key(de, t_stop, flinch)  # the freeze: contact is already visible
            push = 0.3 * tm["push"] * power
        events.append({"t": round(t_hit, 4), "until": round(t_stop, 4), "kind": kind, "by": att, "on": de, "move": name,
                       "limb": hit["aim"].index(1.0), "power": round(power * (1.6 if last else 1.0), 3), "from": round(t_wind, 4),
                       "last": last})
        t_end = t_stop + tm["follow"]
        if last:
            back = xs[de] - sign[de] * 0.62 * tm["push"]
            air = {"anime": 0.55, "semi": 0.28, "realistic": 0.0}[style]
            t_air = t_stop + (0.42 if air else 0.3)
            key(de, t_air, AIRBORNE if air else dict(HIT_HEAD, pelvis=(0, -0.2, -0.35)), xs[de] + (back - xs[de]) * 0.6, "out", air=air)
            t_down = t_air + (0.24 if air else 0.42)
            key(de, t_down, DOWN, back, "in", slide=True)
            key(de, t_down + 0.35, DOWN, back - sign[de] * (0.35 if style == "anime" else 0.05), "out", slide=True)
            events.append({"t": round(t_down, 4), "until": round(t_down, 4), "kind": "fall", "by": att, "on": de, "move": "fall",
                           "limb": 0, "power": 1.2, "from": round(t_down, 4), "last": False})
            follow = {k: tuple(v) for k, v in hit.items()}
            follow["aim"] = (0, 0, 0, 0, height)
            key(att, t_end, follow, x_hit, "out")
            key(att, t_end + 0.55, VICTORY, x_hit - sign[att] * 0.1)
            return t_down + 0.6
        follow = blend(hit, GUARD, 0.3)
        follow["aim"] = (0, 0, 0, 0, height)
        key(att, t_end, follow, None, "out")
        if response in ("head", "body"):
            key(de, t_end, RESPONSES[response], xs[de] - sign[de] * push, "out")
        else:
            key(de, t_end, blend(RESPONSES[response], GUARD, 0.4), xs[de] - sign[de] * push, "out")
        t_rec = t_end + tm["recover"] * (0.7 if response == "block" else 1.0)
        # back to distance, sharing the ground so the pair stays near the middle
        mid = (xs[0] + xs[1]) / 2 * 0.6
        key(att, t_rec, GUARD, mid - sign[att] * GAP / 2)
        key(de, t_rec, GUARD, mid - sign[de] * GAP / 2)
        return t_rec

    end = start + max(2.6, seconds)
    finisher = 1.9 if finish else 0.0
    att, light = rng.randint(0, 1), ("jab", "cross", "body_blow", "hook")
    heavy = ("front_kick", "roundhouse", "uppercut")
    n, previous = 0, None
    while t + 1.15 + finisher <= end + 0.2:
        pool = [m for m in (light if n % 3 != 2 else heavy) if m != previous]
        move = previous = rng.choice(pool)
        lands = "head" if ATTACKS[move][1] else "body"
        # the winner takes some blows early on and takes over later
        chance = 0.35 if n < 2 else (0.7 if att == winner else 0.2)
        response = lands if rng.random() < chance else ("dodge" if lands == "head" and rng.random() < 0.5 else "block")
        t = exchange(t, att, move, response)
        t += {"anime": 0.12, "semi": 0.18, "realistic": 0.26}[style] * rng.uniform(0.6, 1.3)
        n += 1
        att = att if rng.random() < 0.3 else 1 - att
    if finish:
        t = exchange(t + 0.12, winner, rng.choice(("roundhouse", "uppercut", "cross") if style != "realistic" else ("cross", "hook")),
                     "head", last=True)
        t += 0.7
    for tr in tracks:
        tr.sort(key=lambda k: k["t"])
        tr.append(dict(tr[-1], t=max(t, tr[-1]["t"] + 0.01), ease="smooth"))
    return {"tracks": tracks, "events": events, "end": round(t, 3), "winner": winner, "loser": loser}


# ---------------------------------------------------------------- everyday acting
def walk(phase, run=False):
    """One stride per 1.0 of phase. The planted foot moves back at body speed (see STRIDE)."""
    reach, lift, bend = (0.62, 0.34, -0.09) if run else (0.36, 0.1, -0.03)
    duty = 0.36 if run else 0.6

    def foot(u):
        u %= 1.0
        if u < duty:  # planted
            k = u / duty
            return reach * (0.5 - k), 0.0, (0 if k < 0.6 else (k - 0.6) / 0.4 * (45 if run else 28))
        k = (u - duty) / (1 - duty)
        return reach * (-0.5 + ease("smooth", k)), lift * math.sin(math.pi * k), (45 if run else 28) * (1 - k) - 10 * k

    s = math.sin(2 * math.pi * phase + (0.6 if run else 0.35))
    (yl, zl, pl), (yr, zr, pr) = foot(phase), foot(phase + 0.5)
    swing = 0.62 if run else 0.34
    drop, fore = (-0.42, 0.18) if run else (-0.93, 0.08)
    bob = (0.035 if run else 0.012) * math.cos(4 * math.pi * phase)
    return pose(pelvis=(0, 0, bend + bob), hips=(10 if run else 2, 7 * s), chest=(16 if run else 3, -9 * s),
                hl=(0.5, fore - swing * s, drop + 0.08 * abs(s)), hr=(-0.5, fore + swing * s, drop + 0.08 * abs(s)),
                fl=(0.07, yl, zl), fr=(-0.07, yr, zr), pl=(pl,), pr=(pr,))


def stride(run=False):
    """Leg lengths travelled per 1.0 of phase, so planted feet do not slide."""
    return 0.62 / 0.36 if run else 0.36 / 0.6


def idle(t, seed=0):
    b = math.sin(2 * math.pi * (t / 3.6) + seed)
    sway = math.sin(2 * math.pi * t / 5.3 + seed * 2)
    return pose(pelvis=(0.012 * sway, 0, -0.012), hips=(0, 3 * sway), chest=(2 - 1.2 * b, 2 * sway), head=(-1 + b, 4 * sway),
                hl=(0.6, 0.1, -0.94 + 0.008 * b), hr=(-0.6, 0.1, -0.94 + 0.008 * b), fl=(0.13, 0.05, 0), fr=(-0.14, -0.05, 0))


def talk(t, seed=0):
    """Idle plus hand gestures and nods while speaking."""
    p = idle(t, seed)
    beat = 0.5 + 0.5 * math.sin(2 * math.pi * t / 1.25 + seed)
    amount = ease("smooth", beat)
    p["hr"] = (-0.42, 0.25 + 0.4 * amount, -0.68 + 0.3 * amount)
    if int(t / 2.5 + seed) % 2:
        p["hl"] = (0.42, 0.22 + 0.35 * amount, -0.72 + 0.28 * amount)
    p["head"] = (4 * math.sin(2 * math.pi * t / 0.9), p["head"][1])
    return p


# ---------------------------------------------------------------- shots
def plan_shots(total, fight_start, events, lines, style, seed=7):
    """Cuts: [{from, to, shot, subject, side}]. Fights cut on the wind-up, never during a blow."""
    rng = random.Random(seed + 11)
    cuts = [(0.0, "wide", None)]
    for ln in lines:
        cuts.append((ln["start"], "talk", ln["who"]))
    if lines and fight_start is None:
        cuts.append((max(ln["end"] for ln in lines) + 0.3, "wide", None))
    if fight_start is not None:
        cuts.append((fight_start, "fight", None))
        kinds, last_t = ["low", "fight", "over", "fight"], fight_start
        blows = [e for e in events if e["kind"] != "fall"]
        for n, e in enumerate(blows):
            wait = 0.7 if e["last"] else (1.0 if style == "anime" else 1.7)
            if e["from"] - 0.12 - last_t < wait:
                continue
            kind = "close" if e["last"] and style != "realistic" else kinds[rng.randrange(len(kinds))]
            if cuts[-1][1] == kind:
                kind = "low" if kind != "low" else "fight"
            last_t = e["from"] - 0.12
            cuts.append((last_t, kind, e["by"]))
        for e in events:
            if e["last"]:
                cuts.append((e["until"] + 0.12, "fight", None))
            if e["kind"] == "fall":
                cuts.append((e["t"] + 0.55, "winner", e["by"]))
    cuts = sorted(c for c in cuts if c[0] < total - 0.2)
    out = []
    for i, (at, kind, who) in enumerate(cuts):
        end = cuts[i + 1][0] if i + 1 < len(cuts) else total
        if end - at > 0.05:
            out.append({"from": round(at, 3), "to": round(end, 3), "shot": kind, "subject": who, "side": rng.choice((-1, 1))})
    return out


def shake(events, t, style):
    """Camera shake (x, y) in metres after blows."""
    k = {"anime": 0.05, "semi": 0.022, "realistic": 0.008}[style]
    x = y = 0.0
    for n, e in enumerate(events):
        dt = t - e["t"]
        if e["kind"] == "miss" or not 0 <= dt < 0.45:
            continue
        a = k * e["power"] * math.exp(-dt * 9)
        x += a * math.sin(dt * 85 + n)
        y += a * math.cos(dt * 97 + n * 2)
    return x, y


# ---------------------------------------------------------------- sound
def sound(events, total, style, path, seed=7):
    """Original whooshes, hits, blocks and falls, synthesised with numpy. Returns True when there was any."""
    if not events:
        return False
    import wave

    import numpy as np
    sr = 44100
    r = np.random.default_rng(seed)
    buf = np.zeros(int((total + 1.5) * sr))

    def noise(sec, low, high):
        spec = np.fft.rfft(r.standard_normal(int(sec * sr)))
        f = np.fft.rfftfreq(int(sec * sr), 1 / sr)
        spec[(f < low) | (f > high)] = 0
        x = np.fft.irfft(spec, int(sec * sr))
        return x / (np.abs(x).max() + 1e-9)

    def add(x, at, gain):
        i = max(0, int(at * sr))
        m = min(len(x), len(buf) - i)
        if m > 0:
            buf[i:i + m] += x[:m] * gain

    big = {"anime": 1.0, "semi": 0.8, "realistic": 0.6}[style]
    for e in events:
        p = min(1.6, e["power"])
        if e["kind"] != "fall":
            w = noise(0.24, 350, 2600)
            add(w * np.sin(np.linspace(0, np.pi, len(w))) ** 2, e["t"] - 0.19, 0.22 * p)
        if e["kind"] == "miss":
            continue
        t = np.arange(int(0.5 * sr)) / sr
        base = {"hit": 78, "block": 135, "fall": 55}[e["kind"]]
        thump = np.sin(2 * np.pi * (base * t + 28 * (1 - np.exp(-t * 32)) / 32 * 6)) * np.exp(-t * (13 if e["kind"] != "fall" else 9))
        crack = noise(0.12, 900 if e["kind"] == "hit" else 300, 6500 if e["kind"] == "hit" else 2200)
        add(thump, e["t"], 0.6 * p * big)
        add(crack * np.exp(-np.arange(len(crack)) / sr * 45), e["t"], 0.45 * p * big)
    buf = np.tanh(buf[:int(total * sr)] * 1.1)
    peak = np.abs(buf).max()
    data = (buf / max(1.0, peak) * 0.85 * 32767).astype("<i2")
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(sr)
        fh.writeframes(data.tobytes())
    return True


# ---------------------------------------------------------------- limbs
def two_bone(root, target, a, b, pole):
    """Middle joint of a two-bone limb (elbow, knee) bending toward pole, and the reachable end point."""
    d = [t - r for t, r in zip(target, root)]
    dist = math.sqrt(sum(x * x for x in d)) or 1e-6
    u = [x / dist for x in d]
    reach = min(max(dist, abs(a - b) + 1e-3), (a + b) * 0.999)
    along = (a * a - b * b + reach * reach) / (2 * reach)
    out = math.sqrt(max(0.0, a * a - along * along))
    dot = sum(p * x for p, x in zip(pole, u))
    side = [p - dot * x for p, x in zip(pole, u)]
    n = math.sqrt(sum(x * x for x in side))
    if n < 1e-6:
        side, n = [u[1], -u[0], 0.0], math.hypot(u[0], u[1]) or 1.0
    mid = tuple(r + along * x + out * s / n for r, x, s in zip(root, u, side))
    return mid, tuple(r + reach * x for r, x in zip(root, u))
