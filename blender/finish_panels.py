"""Split redrawn panels into comic layers (runs inside Blender for its PNG reader and numpy).

  blender --background --python finish_panels.py -- <request.json>

request.json: {"panels": [{"index": 1, "redraw": "<AI redraw png>", "lines": "<Blender lines png|null>",
"out": "<folder>",
"cast": "<all-characters mask png|null>", "linesFull": "<the set's 3D line art>", "albedo": "<flat-colour render>", "tone": "<Blender render png: lime stains the redraw adds are painted out>", "muscleLines": "<drawn anatomy png: alpha lines, red the shadow-casting ones>", "skins": [{"file": "<one character's skin mask png>", "mask": "<their whole mask png>", "tone": [r, g, b]}]}],
"lineWeight": 0.85, "saturation": 1.12}
Each "skins" entry may also carry "hair" (that character's hair mask png) and "hairTone" ([r, g, b]; by default
the hair's colour in Blender's flat-colour render): the hair is recoloured as cel shading in that colour.
With "cast" the background gets fewer, cleaner lines and the characters a bold outline; each "skins" entry
recolours that character's skin in the reference manhwa cel style (lit tone + hard reddish-brown shadow).
Writes per panel, in its folder: ink.png (black lines on transparent), colour.png (clean colour, no lines),
flats.png, shadow.png (tint on transparent, for Multiply), highlight.png (white on transparent, for Screen)
and finished.png (lines over colour). Writes finish-result.json next to the request.
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # type: ignore
import numpy as np

import critic_logic as C  # noqa: E402
import finish_logic as F  # noqa: E402

DEFAULT_PROFILE = Path(__file__).resolve().parent / "critic_profiles" / "manhwa-default.json"


def read_png(path):
    img = bpy.data.images.load(str(path))
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape(h, w, 4)[::-1]


def write_png(path, rgba):
    h, w = rgba.shape[:2]
    if rgba.shape[2] == 3:
        rgba = np.dstack([rgba, np.ones((h, w), np.float32)])
    img = bpy.data.images.new("BT_Finish", w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(rgba[::-1], dtype=np.float32).ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def gray(path, shape):
    """A mask PNG as 0..1 at the panel's size (nearest resampling if Blender rendered another size)."""
    if not path or not Path(path).exists():
        return None
    m = read_png(path)[..., :3].max(-1)
    if m.shape != shape[:2]:
        ys = (np.arange(shape[0]) * m.shape[0] / shape[0]).astype(int)
        xs = (np.arange(shape[1]) * m.shape[1] / shape[1]).astype(int)
        m = m[ys][:, xs]
    return m.astype(np.float32)


def layer(colour, alpha):
    h, w = alpha.shape
    return np.dstack([np.broadcast_to(np.array(colour, np.float32), (h, w, 3)), alpha]).astype(np.float32)


def finish(panel, opts):
    out = Path(panel["out"])
    out.mkdir(parents=True, exist_ok=True)
    rgb = read_png(panel["redraw"])[..., :3]
    contour = None
    if panel.get("lines") and Path(panel["lines"]).exists():
        bl = read_png(panel["lines"])
        if bl.shape[:2] == rgb.shape[:2]:
            contour = bl[..., 3]
    cast = gray(panel.get("cast"), rgb.shape)
    scene_lines = None
    if panel.get("linesFull") and Path(panel["linesFull"]).exists():
        fl = read_png(panel["linesFull"])
        if fl.shape[:2] == rgb.shape[:2]:
            scene_lines = fl[..., 3]
    hair_lines = None
    if panel.get("hairLines") and Path(panel["hairLines"]).exists():
        hl = read_png(panel["hairLines"])
        if hl.shape[:2] == rgb.shape[:2]:
            hair_lines = hl[..., 3]
    skin_all = None
    for sk in panel.get("skins") or []:
        m = gray(sk.get("file"), rgb.shape)
        if m is not None:
            skin_all = m if skin_all is None else np.maximum(skin_all, m)
    weight, detail = F.shot_ink(panel.get("shot"), float(opts.get("lineWeight", 0.85)))
    ink = F.ink(rgb, contour, weight=weight, cast=cast, scene_lines=scene_lines, cast_detail=detail,
                hair_lines=hair_lines, skin=skin_all, trust_lines=bool(opts.get("inkFromBlender", True)))
    # drawn anatomy from the 3D body (muscle_lines.py): inked on the characters whatever the painting did
    muscle, casters = None, None
    if panel.get("muscleLines") and Path(panel["muscleLines"]).exists():
        ml = read_png(panel["muscleLines"])
        if ml.shape[:2] == rgb.shape[:2]:
            muscle, casters = ml[..., 3], ml[..., 0] * ml[..., 3]
            inside = np.clip(F.gauss(np.clip(cast, 0, 1), 2.0) * 2.0, 0, 1) if cast is not None else 1.0
            ink = np.maximum(ink, muscle * inside)
    colour = F.clean_colour(rgb, saturation=float(opts.get("saturation", 1.12)))
    colour = F.clean_background(colour, cast)
    albedo = None
    if panel.get("albedo") and Path(panel["albedo"]).exists():
        albedo = read_png(panel["albedo"])[..., :3]
        if albedo.shape != rgb.shape:
            albedo = None
    colour = F.restore_colour(colour, albedo, cast, skin_all)
    colour = F.lift_blacks(colour, cast, floor=float(opts.get("blackLift", 0.13)))
    stained = 0.0
    if panel.get("tone") and Path(panel["tone"]).exists():
        ref = read_png(panel["tone"])[..., :3]
        if ref.shape == rgb.shape:
            st = F.stains(rgb, ref, cast)
            stained = float((st > 0.5).mean())
            if stained > 0:
                colour = F.fill(colour, st)
    skin_px = 0.0
    # Blender's light pass (the tone render): where light and shadow fall on the 3D form
    light_pass = None
    if opts.get("lightFromBlender", True) and panel.get("tone") and Path(panel["tone"]).exists():
        light_pass = read_png(panel["tone"])[..., :3]
        if light_pass.shape != rgb.shape:
            light_pass = None
    for sk in panel.get("skins") or []:
        m = gray(sk.get("file"), rgb.shape)
        if m is not None and sk.get("tone"):
            colour, wgt = F.skin_cel(colour, m, sk["tone"], body=gray(sk.get("mask"), rgb.shape), light=light_pass,
                                     detail=0.12 if light_pass is not None else 0.08)
            skin_px += float((wgt > 0.5).mean())
    # cel shadow planes along the muscle separations, on the side of the light
    muscle_px = 0.0
    if casters is not None and skin_all is not None and opts.get("muscleShade", True):
        colour, wedge = F.muscle_shade(colour, casters, skin_all, F.light_direction(light_pass, cast))
        muscle_px = float((wedge > 0.5).mean())
    hair_px = 0.0
    for sk in panel.get("skins") or []:
        hm = gray(sk.get("hair"), rgb.shape)
        if hm is None:
            continue
        tone = sk.get("hairTone") or F.hair_tone(albedo, hm)
        if tone:
            colour, wgt = F.hair_cel(colour, hm, tone, body=gray(sk.get("mask"), rgb.shape), skin=skin_all)
            hair_px += float((wgt > 0.5).mean())
    # drawn hair: the 3D hair gives the shape only; inside it the hair is drawn (flow, clumps, gloss,
    # strands) from the head's position and the scene's light
    drawn = 0
    drawn_area = None
    if opts.get("drawnHair", True):
        light_img = read_png(panel["tone"])[..., :3] if panel.get("tone") and Path(panel["tone"]).exists() else None
        h, w = rgb.shape[:2]
        for i, sk in enumerate(panel.get("skins") or []):
            hm = gray(sk.get("hair"), rgb.shape)
            head, mouth = sk.get("head"), sk.get("mouth")
            if hm is None or not head or not mouth:
                continue
            tone_c = sk.get("hairTone") or F.hair_tone(albedo, hm)
            if not tone_c:
                continue
            region = hm
            sm = gray(sk.get("file"), rgb.shape)
            if sm is not None:
                region = hm * (1 - np.clip(F.gauss(sm, 2.0) * 3, 0, 1))
            body = gray(sk.get("mask"), rgb.shape)
            colour, lines = F.hair_draw(colour, region, tone_c, (head[1] * h, head[0] * w), (mouth[1] * h, mouth[0] * w),
                                        light_dir=F.light_direction(light_img, body), seed=int(panel["index"]) * 31 + i,
                                        skin=sm, look=sk.get("look"))
            ink = np.maximum(ink, lines)
            drawn += 1
            drawn_area = region if drawn_area is None else np.maximum(drawn_area, region)
    # art rules from the target manhwa: spotted blacks on dark designs, volume on figures, depth on the set
    solid_px = 0.0
    if opts.get("artRules", True):
        light = None
        if panel.get("tone") and Path(panel["tone"]).exists():
            light = read_png(panel["tone"])[..., :3]
        keep = skin_all if drawn_area is None else (drawn_area if skin_all is None else np.maximum(skin_all, drawn_area))
        colour, solid = F.spot_blacks(colour, albedo, cast, light=light, skin=keep)
        solid_px = float((solid > 0.5).mean())
        colour = F.form_shading(colour, cast, skin_all)
        colour = F.set_depth(colour, cast)
    # the critic: values pulled toward the target references' range (skin kept exact), then the
    # finished panel is scored against them with plain-language notes for the artist
    prof = opts.get("_profile")
    tone = {"applied": False}
    if prof and opts.get("toneFix", True):
        colour, tone = C.tone_fix(colour, prof, keep=skin_all)
    cel = F.cel(rgb)
    files = {
        "ink": out / "ink.png", "colour": out / "colour.png", "flats": out / "flats.png",
        "shadow": out / "shadow.png", "highlight": out / "highlight.png", "finished": out / "finished.png",
    }
    write_png(files["ink"], layer((0.0, 0.0, 0.0), ink))
    write_png(files["colour"], colour)
    write_png(files["flats"], cel["flats"])
    write_png(files["shadow"], layer(cel["shadowTint"], cel["shadow"]))
    write_png(files["highlight"], layer((1.0, 1.0, 1.0), cel["highlight"]))
    # seeds for Krita's Colorize Mask (the flats are filled by Krita's own tool, see krita/flats.py)
    flat_colours = []
    if albedo is not None and cast is not None and (scene_lines is not None or contour is not None):
        seed_map, flat_colours = F.flat_seeds(albedo, cast, scene_lines if scene_lines is not None else contour)
        if flat_colours:
            files["flatSeeds"] = out / "flat-seeds.png"
            g = seed_map.astype(np.float32) / 255.0
            write_png(files["flatSeeds"], np.dstack([g, g, g, np.ones_like(g)]))
    final = F.composite(colour, ink)
    write_png(files["finished"], final)
    verdict = C.judge(C.stats(final[..., :3]), prof, panel.get("shot")) if prof else None
    return {"index": panel["index"], **{k: str(v) for k, v in files.items()},
            "inkCoverage": round(float((ink > 0.5).mean()), 4), "skinCoverage": round(skin_px, 4),
            "hairCoverage": round(hair_px, 4), "flatColours": flat_colours,
            "stains": round(stained, 4), "muscleShade": round(muscle_px, 4), "tone": tone, "solidBlacks": round(solid_px, 4), "drawnHair": drawn,
            **({"score": verdict["score"], "notes": verdict["notes"]} if verdict else {})}


def main():
    req_path = Path(sys.argv[sys.argv.index("--") + 1])
    req = json.loads(req_path.read_text(encoding="utf8"))
    req["_profile"] = C.load_profile(req.get("criticProfile") or DEFAULT_PROFILE)
    try:
        result = {"ok": True, "panels": [finish(p, req) for p in req["panels"]]}
    except Exception as exc:
        result = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()[-3000:]}
    (req_path.parent / "finish-result.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print("FINISH_STATUS=" + ("ok" if result["ok"] else "failed"))


if __name__ == "__main__":
    main()
