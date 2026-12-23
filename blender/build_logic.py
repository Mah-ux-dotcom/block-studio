"""Pure (bpy-free) decisions for the MPFB2 character build.

Everything here maps a BlockTales CharacterSpec to MPFB2 values or picks assets
by name. It has no Blender dependency so it is unit-tested in CI
(blender/tests/test_build_logic.py).
"""
from __future__ import annotations

QUALITY = {
    # resolution (w, h), Cycles samples, subdivision viewport/render levels
    "draft": {"resolution": (480, 640), "samples": 16, "subdiv": (0, 0)},
    "standard": {"resolution": (768, 1024), "samples": 48, "subdiv": (1, 1)},
    "high": {"resolution": (1080, 1440), "samples": 128, "subdiv": (1, 2)},
    "maximum": {"resolution": (1440, 1920), "samples": 256, "subdiv": (1, 2)},
}

SKIN_TONES_SRGB = {
    "fair": (0.93, 0.80, 0.72), "light": (0.88, 0.72, 0.62), "medium": (0.76, 0.57, 0.45),
    "olive": (0.69, 0.53, 0.38), "dark": (0.45, 0.30, 0.21), "deep": (0.28, 0.18, 0.13),
}
HAIR_COLORS_SRGB = {
    "black": (0.03, 0.03, 0.03), "brown": (0.25, 0.14, 0.07), "blonde": (0.85, 0.70, 0.42),
    "blond": (0.85, 0.70, 0.42), "red": (0.55, 0.12, 0.04), "ginger": (0.72, 0.30, 0.10),
    "white": (0.92, 0.92, 0.90), "silver": (0.75, 0.75, 0.78), "grey": (0.50, 0.50, 0.50),
    "gray": (0.50, 0.50, 0.50), "blue": (0.10, 0.25, 0.70), "pink": (0.90, 0.45, 0.65),
    "purple": (0.40, 0.15, 0.55),
}
CLOTH_COLORS_SRGB = {
    "red": (0.65, 0.07, 0.06), "blue": (0.10, 0.22, 0.60), "black": (0.03, 0.03, 0.03),
    "white": (0.90, 0.90, 0.88), "green": (0.12, 0.40, 0.15), "yellow": (0.90, 0.75, 0.15),
    "brown": (0.35, 0.20, 0.10), "purple": (0.35, 0.12, 0.50), "grey": (0.45, 0.45, 0.45),
    "gray": (0.45, 0.45, 0.45),
}

# Approximate race-macro mixes; MPFB's three race sliders always sum to 1.
RACE_MIX = {
    "East Asian": (0.0, 1.0, 0.0),
    "South Asian": (0.1, 0.45, 0.45),
    "Middle Eastern": (0.1, 0.15, 0.75),
    "African": (1.0, 0.0, 0.0),
    "European": (0.0, 0.0, 1.0),
    "Latino/Hispanic": (0.2, 0.3, 0.5),
}


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_rgba(srgb):
    return (*[srgb_to_linear(x) for x in srgb], 1.0)


def clamp01(x) -> float:
    try:
        return max(0.0, min(1.0, float(x)))
    except (TypeError, ValueError):
        return 0.5


def age_years_to_macro(years) -> float:
    """MakeHuman age slider: 0 -> 1 yr, 0.1875 -> 11, 0.5 -> 25, 1.0 -> 90."""
    try:
        y = float(years)
    except (TypeError, ValueError):
        return 0.5
    y = max(1.0, min(90.0, y))
    if y < 11:
        return (y - 1) / 10 * 0.1875
    if y < 25:
        return 0.1875 + (y - 11) / 14 * 0.3125
    return 0.5 + (y - 25) / 65 * 0.5


def gender_to_macro(gender: str) -> float:
    return {"female": 0.0, "male": 1.0, "androgynous": 0.5}.get(str(gender), 0.5)


def race_mix(race: str):
    """(african, asian, caucasian); unspecified keeps MPFB's neutral 1/3 split."""
    return RACE_MIX.get(str(race), (1 / 3, 1 / 3, 1 / 3))


def signed_target(value: float, neutral: float = 0.5):
    """Map a 0..1 spec value to ("incr"|"decr", weight) around a neutral point, or None."""
    delta = (clamp01(value) - neutral) * 2
    if abs(delta) < 0.02:
        return None
    return ("incr" if delta > 0 else "decr", round(min(1.0, abs(delta)), 3))


# Detail targets bundled with MPFB2 (verified present in MPFB2 src/mpfb/data/targets).
PROPORTION_TARGETS = {
    "shoulderWidth": ["torso/measure-shoulder-dist-{d}.target.gz"],
    "hipWidth": ["hip/hip-scale-horiz-{d}.target.gz"],
    "legLength": ["legs/l-upperleg-scale-vert-{d}.target.gz", "legs/r-upperleg-scale-vert-{d}.target.gz",
                  "legs/l-lowerleg-scale-vert-{d}.target.gz", "legs/r-lowerleg-scale-vert-{d}.target.gz"],
}


def proportion_target_files(proportions: dict):
    """Return [(relative_target_path, weight)] for non-neutral proportions."""
    out = []
    for key, patterns in PROPORTION_TARGETS.items():
        signed = signed_target((proportions or {}).get(key, 0.5))
        if not signed:
            continue
        direction, weight = signed
        for pattern in patterns:
            out.append((pattern.format(d=direction), weight))
    return out


# Comic sculpt: MPFB detail targets that mould the face and body toward manhwa / manga
# drawing conventions (V-shaped jaw, pointed chin, high cheekbones, long neck, narrow nose,
# sharper eyes; broad shoulders and a V torso on men). All files ship with MPFB2.
_SHARP_FACE = [("chin/chin-prominent-incr", 0.5), ("chin/chin-width-decr", 0.45), ("chin/chin-triangle", 0.35),
               ("chin/chin-height-incr", 0.25), ("head/head-invertedtriangular", 0.45),
               ("head/head-scale-vert-incr", 0.2),
               ("cheek/l-cheek-bones-incr", 0.45), ("cheek/r-cheek-bones-incr", 0.45),
               ("cheek/l-cheek-volume-decr", 0.5), ("cheek/r-cheek-volume-decr", 0.5),
               ("neck/neck-scale-vert-incr", 0.55), ("neck/measure-neck-height-incr", 0.45),
               ("nose/nose-point-width-decr", 0.5), ("nose/nose-scale-horiz-decr", 0.35),
               ("mouth/mouth-scale-horiz-decr", 0.2),
               ("eyes/l-eye-corner2-up", 0.4), ("eyes/r-eye-corner2-up", 0.4)]
COMIC_SCULPT = {
    "male": _SHARP_FACE + [("eyes/l-eye-height2-decr", 0.35), ("eyes/r-eye-height2-decr", 0.35),
                           ("eyebrows/eyebrows-angle-down", 0.4), ("eyebrows/eyebrows-trans-down", 0.3)],
    "female": _SHARP_FACE + [("eyes/l-eye-scale-incr", 0.35), ("eyes/r-eye-scale-incr", 0.35),
                             ("torso/measure-napetowaist-dist-incr", 0.2)],
}
# macro nudges for the same look: a little taller, and never heavier than described
COMIC_MACROS = {"male": {"weight": 0.42, "height_scale": 1.05}, "female": {"weight": 0.38, "height_scale": 1.03}}


def comic_muscle(spec: dict) -> float:
    """Comic bodies are more defined than real ones, but a lean character stays lean: the described
    build is scaled up, not replaced by one muscular template."""
    m = clamp01((spec or {}).get("muscle", 0.45))
    return round(min(1.0, (0.3 if (spec or {}).get("gender") == "female" else 0.38) + 0.66 * m), 3)


# A build is more than one slider: which muscle groups lead, per described strength.
_HEAVY = [("torso/torso-muscle-dorsi-incr", 1.0), ("torso/torso-muscle-pectoral-incr", 0.9), ("arms/measure-upperarm-circ-incr", 0.7), ("neck/measure-neck-circ-incr", 0.45),
          ("arms/l-upperarm-shoulder-muscle-incr", 0.9), ("arms/r-upperarm-shoulder-muscle-incr", 0.9),
          ("arms/l-upperarm-muscle-incr", 1.0), ("arms/r-upperarm-muscle-incr", 1.0),
          ("arms/l-lowerarm-muscle-incr", 0.8), ("arms/r-lowerarm-muscle-incr", 0.8)]


def body_targets(spec: dict):
    """[(target, weight)] for the frame of a comic character: shoulders and V-torso grow with the
    described muscle; past 0.6 the back, chest, neck and arms get their own volume."""
    if (spec or {}).get("gender") == "female":
        return []
    m = clamp01((spec or {}).get("muscle", 0.45))
    out = [("torso/measure-shoulder-dist-incr", 0.15 + 0.4 * m), ("torso/torso-vshape-incr", 0.15 + 0.5 * m),
           ("torso/measure-napetowaist-dist-incr", 0.25)]
    heavy = max(0.0, (m - 0.6) / 0.4)
    return out + [(t, w * heavy) for t, w in _HEAVY if heavy > 0]


# Face landmarks (src/lib/characters/faceProfile.ts): trait -> targets when negative / when positive.
def _both(name, w):
    return [(name.format(s="l"), w), (name.format(s="r"), w)]


FACE_TARGETS = {
    "jaw": ([("chin/chin-bones-decr", 0.6), ("chin/chin-width-decr", 0.5), ("head/head-invertedtriangular", 0.35)],
            [("chin/chin-bones-incr", 0.8), ("chin/chin-width-incr", 0.55), ("head/head-square", 0.45)]),
    "chin": ([("chin/chin-prominent-decr", 0.4), ("chin/chin-height-decr", 0.4)],
             [("chin/chin-prominent-incr", 0.6), ("chin/chin-triangle", 0.6), ("chin/chin-height-incr", 0.3)]),
    "faceLength": ([("head/head-scale-vert-decr", 0.4), ("head/head-round", 0.3)],
                   [("head/head-scale-vert-incr", 0.5), ("head/head-rectangular", 0.3)]),
    "cheekbones": (_both("cheek/{s}-cheek-volume-incr", 0.5), _both("cheek/{s}-cheek-bones-incr", 0.8) + _both("cheek/{s}-cheek-volume-decr", 0.8)),
    "eyeTilt": (_both("eyes/{s}-eye-corner2-down", 0.8), _both("eyes/{s}-eye-corner2-up", 0.9)),
    "eyeSize": (_both("eyes/{s}-eye-height2-decr", 0.7), _both("eyes/{s}-eye-scale-incr", 0.55)),
    "eyeSpacing": (_both("eyes/{s}-eye-trans-in", 0.45), _both("eyes/{s}-eye-trans-out", 0.45)),
    "browArch": ([("eyebrows/eyebrows-angle-down", 0.6), ("eyebrows/eyebrows-trans-down", 0.4)],
                 [("eyebrows/eyebrows-angle-up", 0.6), ("eyebrows/eyebrows-trans-up", 0.3)]),
    "noseBridge": ([("nose/nose-curve-concave", 0.6), ("nose/nose-point-up", 0.4)],
                   [("nose/nose-hump-incr", 0.6), ("nose/nose-greek-incr", 0.4), ("nose/nose-scale-depth-incr", 0.4)]),
    "noseLength": ([("nose/nose-scale-vert-decr", 0.6)], [("nose/nose-scale-vert-incr", 0.6)]),
    "noseWidth": ([("nose/nose-scale-horiz-decr", 0.5), ("nose/nose-point-width-decr", 0.5)],
                  [("nose/nose-scale-horiz-incr", 0.55), ("nose/nose-flaring-incr", 0.4)]),
    "lips": ([("mouth/mouth-upperlip-volume-decr", 0.6), ("mouth/mouth-lowerlip-volume-decr", 0.6)],
             [("mouth/mouth-upperlip-volume-incr", 0.6), ("mouth/mouth-lowerlip-volume-incr", 0.7)]),
}
# MakeHuman hair meshes for the short cuts of faceProfile.ts
HAIR_CUT_ASSETS = {"quiff": "short01", "fringe": "short02", "side": "short03", "slick": "short04", "crop": "short04"}


def face_targets(face: dict, strength: float = 1.0):
    """[(target, weight)] for a face profile {"traits": {name: -1..1}}."""
    out = []
    for trait, (neg, pos) in FACE_TARGETS.items():
        v = max(-1.0, min(1.0, float(((face or {}).get("traits") or {}).get(trait, 0) or 0)))
        out += [(t, w * abs(v) * strength) for t, w in (pos if v > 0 else neg) if abs(v) > 0.05]
    return out


def sculpt_targets(spec: dict):
    """[(relative target path, weight)] for spec["sculpt"] ("manhwa"/"manga"; anything else: none).
    spec["sculptStrength"] (0..1.5, default 1) scales every weight."""
    style = str((spec or {}).get("sculpt") or "").lower()
    if style not in ("manhwa", "manga", "comic"):
        return []
    gender = "female" if (spec or {}).get("gender") == "female" else "male"
    raw = (spec or {}).get("sculptStrength")
    k = max(0.0, min(1.5, float(1.0 if raw is None else raw)))
    face = (spec or {}).get("face") or {}
    # with a profile the shared comic face is only a light base; the character's own landmarks lead
    base = [(t, w * 0.5) for t, w in COMIC_SCULPT[gender]] if face.get("traits") else COMIC_SCULPT[gender]
    total = {}
    for rel, w in base + body_targets(spec) + face_targets(face):
        total[rel] = total.get(rel, 0) + w
    for rel in list(total):  # opposite pulls on one landmark cancel instead of both being applied
        other = rel.replace("-incr", "-decr") if rel.endswith("-incr") else None
        if other in total:
            net = total.pop(rel) - total.pop(other)
            total[rel if net >= 0 else other] = abs(net)
    return [(rel + ".target.gz", round(min(1.0, w * k), 3)) for rel, w in total.items() if w * k > 0.01]


def _gender_score(name: str, gender: str) -> int:
    n = name.lower()
    is_female = "female" in n
    is_male = "male" in n and not is_female
    if gender == "female":
        return 1 if is_female else (-1 if is_male else 0)
    if gender == "male":
        return 1 if is_male else (-1 if is_female else 0)
    return 0


def pick_asset(names, keywords, gender: str = "unspecified", preferred=None):
    """Best asset name by keyword hits (+3 each) and gender fit (+1/-1).

    Returns (name, exact) where exact is False when no keyword matched and the
    choice is only a fallback; returns (None, False) for an empty list.
    """
    names = list(names)
    if not names:
        return None, False
    for p in preferred or []:
        if p in names:
            return p, True
    scored = []
    for name in names:
        n = name.lower()
        hits = sum(1 for k in keywords if k and k in n)
        scored.append((hits * 3 + _gender_score(name, gender), hits, name))
    scored.sort(key=lambda x: (-x[0], x[2]))
    best = scored[0]
    return best[2], best[1] > 0


def hair_keywords(hair: dict):
    length = (hair or {}).get("length", "short")
    style = (hair or {}).get("style", "straight")
    words = {"long": ["long"], "medium": ["bob", "medium"], "short": ["short"]}.get(length, [])
    words += {"ponytail": ["ponytail"], "braided": ["braid"], "curly": ["afro", "curl"], "wavy": ["wav"],
              "locs": ["dread", "locs"]}.get(style, [])
    return words


GARMENT_KEYWORDS = {
    "jacket": ["jacket", "coat"], "coat": ["coat", "jacket"], "hoodie": ["hoodie", "sweater"],
    "shirt": ["shirt", "tshirt", "top"], "suit": ["suit"], "dress": ["dress"],
    "trousers": ["trouser", "pants", "jeans"], "pants": ["pants", "trouser", "jeans"],
}


def garment_keywords(item: str):
    garment = str(item).split(" ")[-1]
    return GARMENT_KEYWORDS.get(garment, [garment])


def garment_color(item: str):
    first = str(item).split(" ")[0]
    return CLOTH_COLORS_SRGB.get(first)


def skin_keywords(spec: dict):
    """Keywords for choosing a MakeHuman .mhmat skin (e.g. young_caucasian_female)."""
    age = spec.get("age", 25)
    words = ["young" if age < 35 else ("middleage" if age < 60 else "old")]
    race = spec.get("race", "")
    words.append({"African": "african", "East Asian": "asian", "South Asian": "asian"}.get(race, "caucasian"))
    if spec.get("gender") in ("female", "male"):
        words.append("_" + spec["gender"])
    return words


# ------------------------------------------------ procedural fallback outfits
# When no installed MakeHuman asset matches a garment or hairstyle, the build
# shapes one from MPFB's own helper geometry (helper-tights / helper-skirt /
# helper-hair vertex groups on the basemesh) instead of using a wrong asset.
SHOE_COLOR_SRGB = (0.05, 0.045, 0.04)
DEFAULT_TOP_SRGB = (0.80, 0.80, 0.78)
DEFAULT_BOTTOM_SRGB = (0.12, 0.12, 0.14)

TOP_GARMENTS = {"jacket", "coat", "hoodie", "shirt", "tshirt", "t-shirt", "sweater", "top", "blouse", "suit"}
BOTTOM_GARMENTS = {"trousers", "pants", "jeans", "shorts", "skirt", "suit"}
SHORT_SLEEVES = {"tshirt", "t-shirt", "top", "blouse"}


def garment_word(item: str) -> str:
    return str(item).strip().lower().split(" ")[-1] if str(item).strip() else ""


def outfit_plan(items):
    """Turn spec clothing like ["black jacket", "blue trousers"] into a fallback outfit.

    Returns a dict: top/bottom colours, sleeve and leg length, dress flag,
    shoes, and the items this plan could not express.
    """
    plan = {"top": None, "bottom": None, "sleeves": "long", "legs": "long", "dress": None, "collar": False, "fit": 0.0,
            "shoes": SHOE_COLOR_SRGB, "unsupported": []}
    for item in items or []:
        word = garment_word(item)
        color = garment_color(item)
        if word == "dress":
            plan["dress"] = color or DEFAULT_TOP_SRGB
            plan["top"] = plan["top"] or plan["dress"]
            continue
        handled = False
        if word in TOP_GARMENTS:
            plan["top"] = color or DEFAULT_TOP_SRGB
            if "tank" in str(item).lower() or "sleeveless" in str(item).lower():
                plan["sleeves"] = "none"
            elif word in SHORT_SLEEVES:
                plan["sleeves"] = "short"
            plan["collar"] = word in {"jacket", "coat", "hoodie", "sweater"}  # shirts are worn open at the neck
            # how far the cloth stands off the body (metres): a coat hides more of it than a shirt
            plan["fit"] = 0.0 if plan["sleeves"] == "none" else {"jacket": 0.016, "coat": 0.02, "hoodie": 0.02, "suit": 0.013, "sweater": 0.012}.get(word, 0.008)
            handled = True
        if word in BOTTOM_GARMENTS:
            if word == "skirt":
                plan["dress"] = color or DEFAULT_BOTTOM_SRGB
            else:
                plan["bottom"] = color or DEFAULT_BOTTOM_SRGB
                if word == "shorts":
                    plan["legs"] = "short"
            handled = True
        if not handled:
            plan["unsupported"].append(item)
    if plan["top"] or plan["dress"]:
        plan["bottom"] = plan["bottom"] or (None if plan["dress"] else DEFAULT_BOTTOM_SRGB)
    return plan


def bone_region(bone: str, plan: dict):
    """Which outfit region a vertex belongs to, from its dominant bone; None = remove."""
    b = bone or ""
    if b.startswith(("foot", "toe")):
        return "shoes"
    if b.startswith(("upperleg", "pelvis")) or b == "spine05":
        return "bottom" if plan.get("bottom") else None
    if b.startswith("lowerleg"):
        return "bottom" if plan.get("bottom") and plan.get("legs") == "long" else None
    if b.startswith(("lowerarm", "wrist")):
        return "top" if plan.get("top") and plan.get("sleeves") == "long" else None
    if plan.get("sleeves") == "none" and b.startswith(("shoulder", "upperarm")):
        return None
    if b.startswith(("spine", "breast", "clavicle", "shoulder", "upperarm")):
        return "top" if plan.get("top") else None
    return None  # neck, head, anything else


def hair_keep_from(length: str) -> float:
    """Fraction of the head height (base of skull -> crown) below which the hair shell is cut.

    Negative values reach down the neck/back for longer hair.
    """
    return {"short": 0.42, "medium": 0.0, "long": -9.0}.get(length or "short", 0.42)


# ------------------------------------------------ strand hair
# Parameters for procedural hair strands grown from the scalp (Blender hair curves).
# length in metres; gravity is how fast strands bend down; lift is how far they
# rise off the scalp before following it; flow pulls strands toward the back.
# locks: guide strands the others gather around; clump: how strongly (0..1, toward the tips)
HAIR_STRANDS = {
    "short": {"count": 30000, "points": 7, "length": (0.04, 0.075), "gravity": 0.45, "lift": 0.05, "flow": 1.0,
              "layer": (0.003, 0.014), "locks": 140, "clump": 0.8, "root_radius": 0.0007},
    "medium": {"count": 32000, "points": 12, "length": (0.13, 0.20), "gravity": 1.0, "lift": 0.05, "flow": 0.8,
               "layer": (0.004, 0.022), "locks": 150, "clump": 0.75, "root_radius": 0.0007},
    "long": {"count": 34000, "points": 18, "length": (0.32, 0.45), "gravity": 1.3, "lift": 0.05, "flow": 0.7,
             "layer": (0.004, 0.026), "locks": 160, "clump": 0.7, "root_radius": 0.00065},
}
QUALITY_STRAND_SCALE = {"draft": 0.6, "standard": 0.85, "high": 1.0, "maximum": 1.3}


def strand_params(hair: dict, quality: str = "standard") -> dict:
    """Strand settings for a hair spec; curly/wavy add curl, quality scales the strand count."""
    hair = hair or {}
    base = dict(HAIR_STRANDS.get(hair.get("length", "short"), HAIR_STRANDS["short"]))
    base["count"] = int(base["count"] * QUALITY_STRAND_SCALE.get(quality, 0.7))
    style = hair.get("style", "straight")
    base["curl"] = {"curly": 0.012, "wavy": 0.006, "locs": 0.0}.get(style, 0.0)
    base["curl_turns"] = {"curly": 5.0, "wavy": 2.0}.get(style, 0.0)
    if style == "curly":
        base["layer"] = (base["layer"][0], base["layer"][1] + 0.03)  # curly hair stands off the head
    return base


# Natural hair colours use the hair shader's melanin model (looks right under any light);
# dyed colours (blue, pink...) fall back to a direct colour.
HAIR_MELANIN = {
    "black": (1.0, 0.0), "brown": (0.75, 0.1), "blonde": (0.2, 0.15), "blond": (0.2, 0.15),
    "red": (0.62, 1.0), "ginger": (0.5, 0.9), "white": (0.0, 0.0), "silver": (0.05, 0.0),
    "grey": (0.15, 0.0), "gray": (0.15, 0.0),
}


def hair_melanin(color_name):
    """(melanin, redness) for a natural hair colour name, or None for dyed colours."""
    return HAIR_MELANIN.get(str(color_name or "").lower())


def hair_bsdf_color(srgb):
    """Principled Hair BSDF works in linear colour; darken a little because strands add up."""
    r, g, b, _ = linear_rgba(srgb)
    return (r * 0.8, g * 0.8, b * 0.8)


EYE_COLORS_SRGB = {
    "brown": (0.32, 0.18, 0.08), "dark brown": (0.18, 0.1, 0.05), "blue": (0.25, 0.45, 0.7),
    "green": (0.25, 0.45, 0.25), "grey": (0.45, 0.5, 0.55), "gray": (0.45, 0.5, 0.55),
    "hazel": (0.45, 0.33, 0.15), "amber": (0.65, 0.42, 0.1), "black": (0.06, 0.04, 0.03),
}


def eye_color(spec: dict):
    """Iris colour from spec["eyeColor"] or words like "blue eyes" in the description/details."""
    import re
    wanted = str((spec or {}).get("eyeColor") or "").lower()
    if wanted not in EYE_COLORS_SRGB:
        text = " ".join([str((spec or {}).get("description", ""))] + [str(d) for d in (spec or {}).get("details", []) or []]).lower()
        m = re.search(r"\b(dark brown|brown|blue|green|grey|gray|hazel|amber|black)[ -]eyed?s?\b", text)
        wanted = m.group(1) if m else "brown"
    return EYE_COLORS_SRGB[wanted]
