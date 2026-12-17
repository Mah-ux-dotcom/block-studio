"""Headless entry for kritarunner (no Krita window needed):

  kritarunner -s kritarunner_pages -f main <request.json>

with PYTHONPATH containing this folder. request.json: {"layout": "<layout.json>", "output": "<dir>",
"fontFamily": "optional"}. Writes <output>/krita-result.json ({ok, pages | error}).
"""
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "blocktales_bridge"))


def main(args):
    request_path = args[0] if args else os.environ.get("BLOCKTALES_KRITA_REQUEST", "")
    with open(request_path, encoding="utf8") as fh:
        request = json.load(fh)
    out = request["output"]
    os.makedirs(out, exist_ok=True)
    try:
        import pages  # krita/blocktales_bridge/pages.py
        with open(request["layout"], encoding="utf8") as fh:
            layout = json.load(fh)
        result = {"ok": True, "pages": pages.compose_pages(layout, out, request.get("fontFamily"), request.get("finish", True) is not False)}
    except Exception as exc:  # report to BlockTales instead of crashing kritarunner
        result = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc), "traceback": traceback.format_exc()[-2000:]}
    with open(os.path.join(out, "krita-result.json"), "w", encoding="utf8") as fh:
        json.dump(result, fh, indent=2)
    print("KRITA_PAGES=" + ("ok" if result["ok"] else "failed"))
