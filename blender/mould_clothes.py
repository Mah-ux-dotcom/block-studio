"""Clothes moulded over the body: each garment is the body's own form, a little larger, softened like cloth
and cut to shape. numpy only, no bpy."""
from __future__ import annotations

import numpy as np

import build_logic as BL
import mould_clay as MC
from mould_person import arm_points, mix, smooth

TOPS = {"t-shirt": (.0045, "short"), "tshirt": (.0045, "short"), "shirt": (.0055, "long"), "blouse": (.0060, "long"), "top": (.0035, "none"), "tank": (.0032, "none"),
        "vest": (.0070, "none"), "sweater": (.0095, "long"), "hoodie": (.0125, "long"), "turtleneck": (.0050, "long"), "uniform": (.0060, "long")}
OPEN = {"jacket": (.0130, .93), "coat": (.0170, .50), "suit": (.0110, .88), "blazer": (.0110, .88), "cardigan": (.0110, .90), "robe": (.0150, .20)}
BOTTOMS = {"trousers": (.0070, .100), "pants": (.0070, .100), "jeans": (.0055, .100), "leggings": (.0025, .100), "shorts": (.0090, .56), "joggers": (.0100, .115)}
SKIRTS = {"skirt": .60, "dress": .52, "gown": .10}
SHOES = {"shoes": .100, "sneakers": .110, "boots": .330}
RGB = {"cream": (.90, .84, .70), "beige": (.78, .68, .52), "navy": (.05, .08, .22), "pink": (.85, .45, .58), "orange": (.85, .38, .08), "gold": (.80, .60, .15),
       "silver": (.70, .72, .76), "crimson": (.52, .03, .07), "teal": (.05, .38, .40), "khaki": (.55, .48, .30), "maroon": (.35, .04, .08), "dark": (.07, .07, .08),
       "olive": (.30, .32, .14), "violet": (.40, .18, .60), "turquoise": (.12, .60, .62)}


def word_of(item):
    w = str(item).lower().split()[-1]
    return {"pant": "pants", "trouser": "trousers", "boot": "boots", "shoe": "shoes", "sneaker": "sneakers", "trainers": "sneakers"}.get(w, w)


def colour_of(item, default):
    for w in str(item).lower().replace("-", " ").split():
        if w in BL.CLOTH_COLORS_SRGB:
            return BL.CLOTH_COLORS_SRGB[w]
        if w in RGB:
            return RGB[w]
    return default


def wardrobe(spec, t):
    """What to make for the spec's clothing. Nobody goes without: trousers always, and a top unless an
    adult man is described as shirtless."""
    plan = {"top": None, "over": None, "bottom": None, "skirt": None, "shoes": None, "unknown": []}
    for item in spec.get("clothing") or []:
        w = word_of(item)
        if w in OPEN:
            plan["over"] = (w, colour_of(item, (.08, .08, .10)))
            if w == "suit":
                plan["bottom"] = ("trousers", plan["over"][1])
        elif w in TOPS:
            plan["top"] = (w, colour_of(item, (.55, .56, .60)))
        elif w in BOTTOMS:
            plan["bottom"] = (w, (.13, .20, .36) if w == "jeans" and "blue" in str(item).lower() else colour_of(item, (.13, .20, .36) if w == "jeans" else (.10, .10, .12)))
        elif w in SKIRTS:
            c = colour_of(item, (.30, .10, .16))
            plan["skirt"] = (w, c)
            if w != "skirt":
                plan["top"] = ("top", c)
        elif w in SHOES:
            plan["shoes"] = (w, colour_of(item, (.05, .045, .045)))
        else:
            plan["unknown"].append(item)
    bare = bool((spec.get("look") or {}).get("shirtless")) and t["female"] < .5 and t["age"] >= 18
    if bare:
        plan["top"] = plan["over"] = None
    elif not plan["top"]:
        dark = plan["over"] and sum(plan["over"][1]) < .9
        plan["top"] = ("t-shirt", (.86, .86, .85) if dark or not plan["over"] else (.07, .07, .08))
    if not plan["bottom"] and not plan["skirt"]:
        plan["bottom"] = ("trousers", (.09, .09, .11))
    if not plan["shoes"]:
        plan["shoes"] = ("shoes", (.05, .045, .045))
    return plan


def sew_clothes(person, block, plan):
    """[{name, block, mesh, rgb, kind, hides}] from the inside out."""
    s, Z = person.scale, person.z
    x, y, z = block.points()
    ax = np.abs(x)
    h = block.h
    f = person.t["female"]
    J = person.joints()
    shoulder, elbow, wrist = (np.array(J[n][1]) for n in ("upperarm01.L", "lowerarm01.L", "wrist.L"))
    side = shoulder[0] * .93
    soft = MC.soften(block.F, 1, 2)
    loose = MC.soften(block.F, max(2, round(.010 / h)), 2)
    made = []

    def folds(k):
        """Shallow creases: across the elbows, waist and knees."""
        near = np.exp(-((z - Z(1.10)) / (.10 * s)) ** 2) + np.exp(-((z - elbow[2]) / (.05 * s)) ** 2) * (ax > side) + .8 * np.exp(-((z - Z(.51)) / (.07 * s)) ** 2)
        return k * near * np.sin(z / s * 170 + ax / s * 95 + y / s * 60) * np.sin(z / s * 71 - y / s * 120 + 1.3)

    def sleeve(F, length):
        if length == "long":
            a, d = wrist, MC.unit(wrist - elbow)
            plane = ((ax - a[0]) * d[0] + (y - a[1]) * d[1] + (z - a[2]) * d[2]) + .006 * s
            return np.maximum(F, np.minimum(plane, ax - side))
        k = .52 if length == "short" else .02
        a, d = shoulder + (elbow - shoulder) * k, MC.unit(elbow - shoulder)
        plane = (ax - a[0]) * d[0] + (y - a[1]) * d[1] + (z - a[2]) * d[2]
        if length == "none":  # over the shoulder's edge
            plane = ax - side * (1.04 - .14 * smooth(z, Z(1.38), Z(1.46))) + np.maximum(z - Z(1.50), 0) * .4  # closed under the arm
            return np.maximum(F, plane)
        return np.maximum(F, np.minimum(plane, ax - side))

    def neckline(F, drop, wide):
        """Round opening around the neck: lower in front."""
        ring = np.sqrt((x / wide) ** 2 + ((y - .015 * s) / (wide * 1.05)) ** 2)
        edge = Z(1.556) - drop * smooth(-y, -.03 * s, .05 * s) - (1 - np.minimum(ring, 1)) * .02 * s
        return np.maximum(F, MC.melt((z - edge) * .8, (1.35 - ring) * wide, .012 * s))

    def add(name, F, rgb, kind="cloth", hides=True):
        F = F.astype(np.float32)
        b = block.like(F)
        v, q = MC.skin(b)
        if not len(v):
            return
        v = MC.relax(v, q, 2)
        made.append({"name": name, "block": b, "mesh": (v, q), "rgb": rgb, "kind": kind, "hides": hides})

    def cone_skirt(top, hem, flare, thick):
        """A skirt or coat tail: an oval that widens from the hips to the hem, hollow inside."""
        k = np.clip((top - z) / (top - hem), -.2, 1)
        w, d = (.150 + .02 * f + flare * k) * s, (.112 + flare * .85 * k) * s
        wave = 1 + .035 * np.clip(k, 0, 1) * np.sin(np.arctan2(y, x) * 11)
        q = np.sqrt((x / w) ** 2 + ((y - .012 * s) / d) ** 2) / wave
        return np.maximum(np.maximum((q - 1) * d * .9, z - top), hem - z)

    if plan["bottom"]:
        w, rgb = plan["bottom"]
        t0, hem = BOTTOMS[w]
        base = loose if w not in ("leggings", "jeans") else soft
        F = base - t0 * s - folds(.0016 * s)
        if w in ("trousers", "pants", "joggers", "jeans"):  # cloth hangs from the thigh, it does not follow the calf
            F = F - .005 * s - (.011 if w == "jeans" else .018) * s * smooth(Z(.62) - z, 0, .16 * s) * (1 - .5 * smooth(Z(.24) - z, 0, .12 * s))
        F = np.maximum(np.maximum(F, z - Z(1.052)), Z(hem) - z)
        waistband = np.maximum(F, ax - .27 * s)
        add("BT_Cloth_bottom", waistband, rgb)
    if plan["top"]:
        w, rgb = plan["top"]
        t0, length = TOPS[w]
        base = loose if t0 > .005 else soft
        F = base - t0 * s - folds(.0018 * s)
        tucked = plan["bottom"] and w in ("shirt", "blouse", "top", "tank") or plan["skirt"]
        hem = 1.035 if tucked else .955
        if not tucked and plan["bottom"]:
            F = F - .0045 * s * smooth(Z(1.12) - z, 0, .06 * s)  # hangs over the waistband
            F = np.where((z < Z(1.09)) & (ax < .27 * s), np.minimum(F, waistband - .0065 * s), F)  # never under it
        F = np.maximum(F, np.minimum(Z(hem) - z, .27 * s - ax))
        F = np.maximum(F, np.where(z < Z(hem), ax - .27 * s, -1)) if length != "long" else F
        F = sleeve(F, length)
        if w == "turtleneck":
            F = np.maximum(F, z - Z(1.605))
        else:
            F = neckline(F, (.055 if length == "none" else .032 if w == "shirt" else .022) * s, (.064 if length != "none" else .086) * s)
        if w == "hoodie":  # the hood, folded down behind the neck
            ring = np.sqrt((np.sqrt((x / 1.15) ** 2 + (y - .028 * s) ** 2) - .082 * s) ** 2 + ((z - Z(1.555) - (y - .02 * s) * .30) * .8) ** 2) - .030 * s * (.45 + .55 * smooth(y, -.09 * s, .05 * s))
            F = MC.melt(F, ring, .02 * s)
        add("BT_Cloth_top", F, rgb)
    if plan["skirt"]:
        w, rgb = plan["skirt"]
        F = cone_skirt(Z(1.075), Z(SKIRTS[w]), .10 if w != "gown" else .17, .006 * s)
        over = np.maximum(np.maximum(loose - .006 * s, z - Z(1.075)), np.maximum(Z(.93) - z, ax - .26 * s))
        F = MC.melt(F, over, .02 * s)
        inner = np.maximum(F + .007 * s, z - Z(1.00))
        add("BT_Cloth_skirt", np.maximum(F, -np.minimum(inner, MC.FAR)), rgb, hides=False)
    if plan["shoes"]:
        w, rgb = plan["shoes"]
        # the upper: one closed form over all toes; the sole: its outline, thick at the heel
        foot = J["foot.L"][1]
        toe = J["toe1-1.L"][2]
        L = MC.Clay()
        L.egg((foot[0], .092 * s, .034 * s), (toe[0] + .003 * s, toe[1] - .018 * s, .026 * s), .047 * s, .036 * s, n=(0, 0, 1), k=.02 * s)
        L.cone((foot[0], foot[1] + .004 * s, Z(.10)), (foot[0] + .002 * s, -.020 * s, .050 * s), .040 * s, .036 * s, k=.03 * s)
        tall = SHOES[w] if not plan["bottom"] or plan["bottom"][0] in ("leggings", "shorts") else min(.13, SHOES[w])
        if w == "boots" and tall > .2:
            L.cone((foot[0], foot[1], Z(.09)), (.5 * (foot[0] + J["lowerleg01.L"][1][0]), .022 * s, Z(SHOES[w])), .044 * s, .062 * s, k=.03 * s)
        upper = block.like(np.full_like(block.F, MC.FAR)).press(L).F
        upper = MC.melt(upper, loose - .006 * s, .015 * s)
        F = np.maximum(np.maximum(upper, z - Z(tall)), -.001 - z)
        sole = np.maximum(np.maximum(upper - .0045 * s, z - (.022 if w == "sneakers" else .016) * s), -.005 - z)
        F = np.minimum(F, sole)
        add("BT_Cloth_shoes", np.maximum(np.maximum(F, -.006 - z), ax - .27 * s), rgb, "shoe")
    if plan["over"]:
        w, rgb = plan["over"]
        t0, hem = OPEN[w]
        F = loose - t0 * s - folds(.0030 * s) - .006 * s * np.exp(-((z - Z(1.555)) / (.022 * s)) ** 2)  # collar
        F = np.maximum(F, np.where(ax < .27 * s, Z(max(hem, .90)) - z, -1))
        if hem < .85:
            F = MC.melt(F, cone_skirt(Z(1.06), Z(hem), .085, .008 * s), .03 * s)
        F = sleeve(F, "long")
        F = np.maximum(F, z - Z(1.592))
        shell = np.maximum(F, -(F + .0085 * s))
        # open down the front, wider at the chest like lapels
        gap = (.016 + .050 * smooth(z, Z(1.14), Z(1.48)) + .030 * smooth(Z(1.0) - z, 0, .4 * s)) * s
        if w in ("suit", "blazer"):
            gap = (.004 + .062 * smooth(z, Z(1.20), Z(1.50)) + .03 * smooth(Z(1.06) - z, 0, .15 * s)) * s
        F = np.maximum(shell, np.minimum(gap - ax, -y - .01 * s))
        add("BT_Cloth_over", F, rgb, hides=False)
    return made
