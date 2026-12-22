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
    "fair": (0.93, 0.80, 0.72), "light": (0.88, 0.72, 0.62),
    # medium (the default) is the creator's own base skin, #CBA693 (light and shadow: finish_logic)
    "medium": (0.796, 0.651, 0.576), "tan": (0.85, 0.65, 0.55),
    "olive": (0.69, 0.53, 0.38), "dark": (0.45, 0.30, 0.21), "deep": (0.28, 0.18, 0.13),
}
HAIR_COLORS_SRGB = {
    "black": (0.03, 0.03, 0.03), "brown": (0.25, 0.14, 0.07), "blonde": (0.85, 0.70, 0.42),
    "blond": (0.85, 0.70, 0.42), "red": (0.62, 0.13, 0.12), "ginger": (0.80, 0.38, 0.15),
    "white": (0.92, 0.92, 0.90), "silver": (0.75, 0.75, 0.78), "grey": (0.50, 0.50, 0.50),
    "gray": (0.50, 0.50, 0.50), "blue": (0.10, 0.25, 0.70), "pink": (0.90, 0.45, 0.65),
    "purple": (0.40, 0.15, 0.55),
}
CLOTH_COLORS_SRGB = {
    "red": (0.65, 0.07, 0.06), "blue": (0.10, 0.22, 0.60), "black": (0.03, 0.03, 0.03),
    "white": (0.90, 0.90, 0.88), "green": (0.12, 0.40, 0.15), "yellow": (0.90, 0.75, 0.15),
    "brown": (0.35, 0.20, 0.10), "purple": (0.35, 0.12, 0.50), "grey": (0.45, 0.45, 0.45),
    "gray": (0.45, 0.45, 0.45), "orange": (0.85, 0.40, 0.10), "navy": (0.08, 0.12, 0.30),
    "khaki": (0.62, 0.56, 0.40), "beige": (0.80, 0.74, 0.62),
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
def _lr(name, w):
    """The left and right versions of a paired target ("cheek/X-cheek-volume-decr")."""
    return [(name.replace("/X-", "/l-"), w), (name.replace("/X-", "/r-"), w)]


# The drawn manhwa face (TECH_GOALS.md goal 1), from MPFB's own detail targets: no fat on the face
# (no jowls, no double chin), flat cheeks under raised cheekbones, an angular jaw and a prominent
# chin, a brow ridge with low brows over deep, narrow eyes, a straight narrow nose, thin lips.
_SHARP_FACE = [("head/head-fat-decr", 1.0), ("neck/neck-double-decr", 1.0), ("head/head-age-decr", 0.3),
               ("head/head-invertedtriangular", 0.4),
               ("chin/chin-prominent-incr", 0.5), ("chin/chin-width-decr", 0.45), ("chin/chin-triangle", 0.35),
               ("chin/chin-height-incr", 0.2), ("chin/chin-bones-incr", 0.45),
               ("neck/neck-scale-vert-incr", 0.25), ("neck/measure-neck-height-incr", 0.2),
               ("nose/nose-point-width-decr", 0.6), ("nose/nose-scale-horiz-decr", 0.4),
               ("nose/nose-flaring-decr", 0.6), ("nose/nose-nostrils-width-decr", 0.5),
               ("nose/nose-hump-decr", 0.6), ("nose/nose-volume-decr", 0.3), ("nose/nose-scale-vert-incr", 0.2),
               ("mouth/mouth-scale-horiz-decr", 0.3), ("mouth/mouth-lowerlip-volume-decr", 0.4),
               ("mouth/mouth-upperlip-volume-decr", 0.4),
               ("eyebrows/eyebrows-trans-forward", 0.4)] \
    + _lr("cheek/X-cheek-bones-incr", 0.5) + _lr("cheek/X-cheek-volume-decr", 0.55) \
    + _lr("cheek/X-cheek-inner-decr", 0.25) + _lr("eyes/X-eye-corner2-up", 0.55) \
    + _lr("eyes/X-eye-eyefold-angle-up", 0.3) \
    + _lr("eyes/X-eye-bag-decr", 1.0) + _lr("eyes/X-eye-push1-in", 0.3) \
    + _lr("eyes/X-eye-height1-decr", 0.3) + _lr("eyes/X-eye-height3-decr", 0.3)
# Manhwa figures are about 8-8.5 heads tall with long legs (a real adult is ~7.3): a smaller head and
# longer upper and lower legs. The height fit runs before these, so they also make the figure taller.
# (the head's size is not set here: manhwa_body.py sizes it exactly to the heads-tall target)
_TALL_FIGURE = [("legs/l-upperleg-scale-vert-incr", 1.0), ("legs/r-upperleg-scale-vert-incr", 1.0),
                ("legs/l-lowerleg-scale-vert-incr", 1.0), ("legs/r-lowerleg-scale-vert-incr", 1.0)]
COMIC_SCULPT = {
    "male": _SHARP_FACE + _TALL_FIGURE + [("eyes/l-eye-height2-decr", 0.7), ("eyes/r-eye-height2-decr", 0.7),
                           ("eyes/l-eye-eyefold-down", 0.45), ("eyes/r-eye-eyefold-down", 0.45),
                           ("eyebrows/eyebrows-angle-down", 0.5), ("eyebrows/eyebrows-trans-down", 0.9),
                           ("torso/torso-vshape-incr", 0.6),
                           ],
    "female": _SHARP_FACE + _TALL_FIGURE + [("eyes/l-eye-scale-incr", 0.35), ("eyes/r-eye-scale-incr", 0.35),
                             ("torso/measure-napetowaist-dist-incr", 0.2)],
}
# macro nudges for the same look: taller, leaner, more muscular men; slimmer women
# most body fat (MPFB weight macro) per drawn body type: a big man is big with muscle
BODY_WEIGHT_CAP = {"lean": 0.4, "balanced": 0.45, "big": 0.52}
COMIC_MACROS = {"male": {"muscle": 0.78, "weight": 0.42, "height_scale": 1.05},
                "female": {"muscle": 0.55, "weight": 0.38, "height_scale": 1.03}}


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
    replaced = [p for f, ps in TRAIT_REPLACES.items() if face.get(f) in FACE_TRAITS.get(f, {}) for p in ps]
    return [(rel + ".target.gz", round(min(1.0, w * k), 3)) for rel, w in COMIC_SCULPT[gender]
            if w * k > 0.01 and not any(rel.startswith(p) for p in replaced)]


# Face design: named traits (from the description) -> MPFB targets. Both sides of paired targets.
def _both(name, w):
    """A left/right pair of targets from one name with "X-" for the side."""
    return [(name.replace("/X-", "/l-"), w), (name.replace("/X-", "/r-"), w)]


FACE_TRAITS = {
    "jaw": {
        "sharp": [("chin/chin-width-decr", 0.6), ("chin/chin-triangle", 0.55), ("head/head-invertedtriangular", 0.6),
                  ("chin/chin-prominent-incr", 0.45)],
        "square": [("head/head-square", 0.65), ("chin/chin-width-incr", 0.55), ("chin/chin-bones-incr", 0.6),
                   ("chin/chin-prominent-incr", 0.4)],
        "long": [("head/head-oval", 0.55), ("chin/chin-height-incr", 0.55), ("head/head-scale-vert-incr", 0.35),
                 ("chin/chin-width-decr", 0.3)],
        "round": [("head/head-round", 0.6), ("chin/chin-width-incr", 0.25)] + _both("cheek/X-cheek-volume-incr", 0.4),
    },
    "eyes": {
        "narrow": _both("eyes/X-eye-height2-decr", 0.6) + _both("eyes/X-eye-height1-decr", 0.35),
        "sharp": _both("eyes/X-eye-corner2-up", 0.6) + _both("eyes/X-eye-eyefold-angle-up", 0.4)
        + _both("eyes/X-eye-height2-decr", 0.35),
        "droopy": _both("eyes/X-eye-corner2-down", 0.6) + _both("eyes/X-eye-eyefold-down", 0.45),
        "hooded": _both("eyes/X-eye-eyefold-down", 0.6) + _both("eyes/X-eye-eyefold-convex", 0.4)
        + _both("eyes/X-eye-height2-decr", 0.3),
        "round": _both("eyes/X-eye-scale-incr", 0.4) + _both("eyes/X-eye-height2-incr", 0.45),
        "deep": _both("eyes/X-eye-push1-in", 0.5) + [("eyebrows/eyebrows-trans-forward", 0.3)],
    },
    "brows": {  # the line's place on the face; its look (shape, thickness) is drawn as strands
        "angled": [("eyebrows/eyebrows-angle-down", 0.55)],
        "arched": [("eyebrows/eyebrows-angle-up", 0.4), ("eyebrows/eyebrows-trans-up", 0.25)],
        "straight": [("eyebrows/eyebrows-trans-down", 0.3)],
        "low": [("eyebrows/eyebrows-trans-down", 0.55)],
    },
    "nose": {
        "sharp": [("nose/nose-point-width-decr", 0.6), ("nose/nose-greek-incr", 0.35), ("nose/nose-scale-horiz-decr", 0.4)],
        "straight": [("nose/nose-hump-decr", 0.5), ("nose/nose-greek-incr", 0.3)],
        "wide": [("nose/nose-nostrils-width-incr", 0.6), ("nose/nose-scale-horiz-incr", 0.45), ("nose/nose-flaring-incr", 0.4)],
        "hooked": [("nose/nose-hump-incr", 0.6), ("nose/nose-curve-convex", 0.45), ("nose/nose-point-down", 0.3)],
        "small": [("nose/nose-scale-vert-decr", 0.45), ("nose/nose-scale-horiz-decr", 0.4)],
    },
    "lips": {
        "thin": [("mouth/mouth-upperlip-volume-decr", 0.6), ("mouth/mouth-lowerlip-volume-decr", 0.5)],
        "full": [("mouth/mouth-upperlip-volume-incr", 0.55), ("mouth/mouth-lowerlip-volume-incr", 0.6)],
    },
    "cheekbones": {
        "high": _both("cheek/X-cheek-bones-incr", 0.65) + _both("cheek/X-cheek-trans-up", 0.35)
        + _both("cheek/X-cheek-volume-decr", 0.4),
    },
    "neck": {
        "long": [("neck/neck-scale-vert-incr", 0.6), ("neck/measure-neck-height-incr", 0.5)],
        "thick": [("neck/measure-neck-circ-incr", 0.7), ("neck/neck-scale-horiz-incr", 0.55)],
    },
}

# Small differences every face gets from the character's own id, so characters without face words
# still each have a face of their own (all inside the drawn style's range).
FACE_VARIETY = [("chin/chin-width-{d}", 0.35), ("chin/chin-height-{d}", 0.3), ("chin/chin-prominent-{d}", 0.3),
                ("nose/nose-scale-vert-{d}", 0.3), ("nose/nose-point-width-{d}", 0.3), ("nose/nose-hump-{d}", 0.3),
                ("mouth/mouth-scale-horiz-{d}", 0.25), ("mouth/mouth-upperlip-volume-{d}", 0.3),
                ("eyes/X-eye-height2-{d}", 0.3), ("eyes/X-eye-scale-{d}", 0.2), ("cheek/X-cheek-bones-{d}", 0.3),
                ("forehead/forehead-scale-vert-{d}", 0.3), ("head/head-scale-horiz-{d}", 0.2)]


def face_variety(key: str, amount: float = 1.0):
    """[(target, weight)]: a stable, different small offset per character (key: its id or name)."""
    import hashlib
    out = []
    for i, (pattern, w) in enumerate(FACE_VARIETY):
        h = int(hashlib.sha256(f"{key}:{i}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF  # 0..1
        signed = (h - 0.5) * 2
        weight = round(abs(signed) * w * amount, 3)
        if weight < 0.03:
            continue
        name = pattern.format(d="incr" if signed > 0 else "decr")
        if "/X-" in name:
            out += _both(name, weight)
        else:
            out.append((name, weight))
    return out


def face_targets(spec: dict):
    """[(relative target path, weight)] for the face design: spec["face"] traits ({"jaw": "square",
    "eyes": "narrow", ...}) and the per-character variety (spec["faceVariety"], 0..1.5, default 1).
    A named trait replaces the sculpt's default for that feature (see sculpt_targets)."""
    face = (spec or {}).get("face") or {}
    out = []
    for feature, table in FACE_TRAITS.items():
        trait = face.get(feature)
        if trait in table:
            out += table[trait]
    raw = (spec or {}).get("faceVariety")
    amount = max(0.0, min(1.5, float(1.0 if raw is None else raw)))
    key = str((spec or {}).get("id") or (spec or {}).get("name") or "")
    if key and amount > 0:
        out += face_variety(key, amount)
    return [(rel + ".target.gz", w) for rel, w in out]


def merge_targets(pairs):
    """One weight per target (summed, capped at 1), in first-seen order: a target named twice (the
    sculpt and a face trait) is loaded once."""
    total = {}
    for rel, w in pairs:
        total[rel] = min(1.0, total.get(rel, 0.0) + float(w))
    return [(rel, round(w, 3)) for rel, w in total.items()]


# which default sculpt targets a named trait replaces (by target folder and name part)
TRAIT_REPLACES = {"jaw": ("chin/", "head/head-invertedtriangular"), "eyes": ("eyes/",), "brows": ("eyebrows/",),
                  "nose": ("nose/",), "lips": ("mouth/",), "cheekbones": ("cheek/",), "neck": ("neck/",)}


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


# How each mesh of the CC0 MakeHuman hair pack looks; a user's own hair asset can carry the same words in its name.
HAIR_LOOKS = {"fringe": ["fringe", "bangs", "short03"], "slicked": ["slick", "swept", "short04"],
              "strands": ["swept", "slick", "short04"],
              "messy": ["messy", "shaggy", "short02"]}


def hair_preferred(hair: dict):
    """Asset names (or name parts) to try first for the hair's look."""
    return HAIR_LOOKS.get((hair or {}).get("look") or "", [])


# How far (metres, at the top of the head) a hair mesh is pushed out along its normals: manhwa hair has
# more volume than the MakeHuman meshes, swept-up hair most of all.
HAIR_VOLUME = {"strands": 0.018, "slicked": 0.008, "messy": 0.014, "fringe": 0.01}


def hair_volume_offsets(heights, look=None):
    """Per-vertex push for a hair mesh from each vertex's height share (0 at the lowest hair, 1 at the
    top): nothing at the nape and sides, growing toward the crown."""
    top = HAIR_VOLUME.get(look or "", 0.006)
    out = []
    for t in heights:
        t = min(1.0, max(0.0, float(t)))
        out.append(top * (max(0.0, (t - 0.35) / 0.65) ** 1.5))
    return out


def hair_keywords(hair: dict):
    length = (hair or {}).get("length", "short")
    style = (hair or {}).get("style", "straight")
    words = {"long": ["long"], "medium": ["bob", "medium"], "short": ["short"]}.get(length, [])
    words += {"ponytail": ["ponytail"], "braided": ["braid"], "curly": ["afro", "curl"], "wavy": ["wav"],
              "locs": ["dread", "locs"]}.get(style, [])
    return words + hair_preferred(hair)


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

TOP_GARMENTS = {"jacket", "coat", "hoodie", "shirt", "tshirt", "t-shirt", "sweater", "top", "blouse", "suit", "uniform", "jumpsuit"}
BOTTOM_GARMENTS = {"trousers", "pants", "jeans", "shorts", "skirt", "suit", "uniform", "jumpsuit"}
SHORT_SLEEVES = {"tshirt", "t-shirt", "top", "blouse"}


def garment_word(item: str) -> str:
    return str(item).strip().lower().split(" ")[-1] if str(item).strip() else ""


def outfit_plan(items):
    """Turn spec clothing like ["black jacket", "blue trousers"] into a fallback outfit.

    Returns a dict: top/bottom colours, sleeve and leg length, dress flag,
    shoes, and the items this plan could not express.
    """
    plan = {"top": None, "bottom": None, "sleeves": "long", "legs": "long", "dress": None,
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
            if word in SHORT_SLEEVES:
                plan["sleeves"] = "short"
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


# Natural hair colours use the hair shader's melanin model (looks right under any light); dyed colours
# (blue, pink...) and the comic reds use a direct colour: melanin "red" is a realistic auburn that the
# redraw reads as brown, while manhwa red hair is a clear crimson and ginger a bright orange. Grey, silver
# and white also use a direct colour: the melanin model has no grey, and low melanin comes out blond.
HAIR_MELANIN = {
    "black": (1.0, 0.0), "brown": (0.75, 0.1), "blonde": (0.2, 0.15), "blond": (0.2, 0.15),
    # grey, silver and white are not low melanin (that renders as blond): they use a direct neutral colour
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
