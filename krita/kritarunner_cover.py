"""Headless entry for kritarunner:

  kritarunner -s kritarunner_cover -f main <request.json>

request.json: {"frame": "<png>", "title": "...", "output": "<dir>", "width": 1080, "height": 1920,
"fontFamily": "optional"}. Writes <output>/krita-cover-result.json ({ok, cover | error}).
"""
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "blocktales_bridge"))


def main(args):
    with open(args[0], encoding="utf8") as fh:
        req = json.load(fh)
    out = req["output"]
    os.makedirs(out, exist_ok=True)
    try:
        import cover
        kw = {k: req[k] for k in ("width", "height") if req.get(k)}
        if req.get("fontFamily"):
            kw["font_family"] = req["fontFamily"]
        result = {"ok": True, "cover": cover.make_cover(req["frame"], req.get("title", ""), out, **kw)}
    except Exception as exc:
        result = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc), "traceback": traceback.format_exc()[-2000:]}
    with open(os.path.join(out, "krita-cover-result.json"), "w", encoding="utf8") as fh:
        json.dump(result, fh, indent=2)
    print("KRITA_COVER=" + ("ok" if result["ok"] else "failed"))
