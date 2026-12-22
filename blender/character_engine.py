"""BlockTales MPFB2 character pipeline probe.

This module deliberately separates discovery from build execution. MPFB2's
Python/Blender operator signatures vary by installed extension version; the
probe inspects the user's installation instead of guessing signatures.
No character build is claimed by probe mode.
"""
from __future__ import annotations
import json
import os
import sys
import traceback
from pathlib import Path

REPORT_VERSION = 2

def _safe(value):
    try:
        return str(value)
    except Exception:
        return "<unprintable>"


# MakeHuman/MPFB2 asset folder names -> catalog category. Layout follows the
# MakeHuman system-assets convention (data/<category>/<asset>/<asset>.<ext>).
# UNVERIFIED against a real MPFB2 install: run the probe and inspect the report.
ASSET_CATEGORIES = {
    "hair": "hair", "eyebrows": "eyebrows", "eyelashes": "eyelashes", "eyes": "eyes",
    "teeth": "teeth", "tongue": "tongue", "clothes": "clothes", "skins": "skins",
    "targets": "targets", "rigs": "rigs", "rig": "rigs", "poses": "poses",
    "expressions": "expressions", "proxymeshes": "proxymeshes",
}
ASSET_EXTENSIONS = (".mhclo", ".mhmat", ".target", ".target.gz", ".ptarget", ".mhskel",
                    ".bvh", ".mhpose", ".mhpxy", ".mpfbskel", ".json")
MAX_ITEMS_PER_CATEGORY = 3000


def _asset_stem(name: str):
    lower = name.lower()
    for ext in ASSET_EXTENSIONS:
        if lower.endswith(ext):
            return name[: -len(ext)]
    return None


def scan_asset_roots(roots):
    """Walk asset roots and group asset files by category.

    Pure filesystem code (no bpy) so it is unit-testable outside Blender.
    Returns {"categories": {cat: [{"name", "path"}]}, "truncated": [cat], "roots": [...]}.
    Rig .json files are only counted under rigs; other .json files are ignored.
    """
    categories = {}
    truncated = set()
    scanned = []
    seen_roots = set()
    for root in roots:
        try:
            root_path = Path(root).resolve()
        except Exception:
            continue
        if not root_path.is_dir() or str(root_path) in seen_roots:
            continue
        seen_roots.add(str(root_path))
        scanned.append(str(root_path))
        for dirpath, _dirnames, filenames in os.walk(root_path):
            rel_parts = [p.lower() for p in Path(dirpath).relative_to(root_path).parts]
            category = next((ASSET_CATEGORIES[p] for p in rel_parts if p in ASSET_CATEGORIES), None)
            if category is None:
                continue
            for filename in filenames:
                stem = _asset_stem(filename)
                if stem is None:
                    continue
                if filename.lower().endswith(".json") and category != "rigs":
                    continue
                items = categories.setdefault(category, [])
                if len(items) >= MAX_ITEMS_PER_CATEGORY:
                    truncated.add(category)
                    continue
                items.append({"name": stem, "path": str(Path(dirpath) / filename)})
    for items in categories.values():
        items.sort(key=lambda x: x["name"].lower())
    return {"roots": scanned, "categories": categories, "truncated": sorted(truncated)}


def _mpfb_location_roots(enabled_modules):
    """Ask MPFB2 itself where its data lives. UNVERIFIED: the services module path
    and method names are from memory of MPFB2 sources; every call is guarded."""
    roots, notes = [], []
    for module_name in enabled_modules:
        try:
            import importlib
            loc = importlib.import_module(module_name + ".services.locationservice")
            service = getattr(loc, "LocationService", None)
            for method in ("get_user_data", "get_mpfb_data", "get_system_data"):
                fn = getattr(service, method, None) if service else None
                if fn is None:
                    notes.append(f"{module_name}: LocationService.{method} not found")
                    continue
                try:
                    roots.append(str(fn()))
                except Exception as exc:
                    notes.append(f"{module_name}: LocationService.{method} failed: {_safe(exc)}")
        except Exception as exc:
            notes.append(f"{module_name}: locationservice import failed: {_safe(exc)}")
    return roots, notes


def probe_mpfb():
    try:
        import bpy  # type: ignore
    except Exception as exc:
        return {"ok": False, "stage": "blender_import", "error": f"bpy unavailable: {exc}"}

    operators = []
    for category in dir(bpy.ops):
        try:
            group = getattr(bpy.ops, category)
            for name in dir(group):
                if "mpfb" in name.lower() or "human" in name.lower():
                    try:
                        op = getattr(group, name)
                        rna = op.get_rna_type()
                        props = []
                        for prop in rna.properties:
                            if prop.identifier != "rna_type":
                                props.append({"name": prop.identifier, "type": prop.type, "description": prop.description})
                        operators.append({"category": category, "name": name, "properties": props})
                    except Exception as exc:
                        operators.append({"category": category, "name": name, "inspect_error": _safe(exc)})
        except Exception:
            continue

    addon_modules = []
    try:
        import addon_utils  # type: ignore
        for mod in addon_utils.modules():
            module_name = getattr(mod, "__name__", "")
            if "mpfb" in module_name.lower() or "makehuman" in module_name.lower():
                addon_modules.append(module_name)
    except Exception as exc:
        addon_modules.append("addon_utils inspection failed: " + _safe(exc))

    asset_roots = []
    candidates = [
        Path(os.environ.get("MPFB_USER_DATA", "")) if os.environ.get("MPFB_USER_DATA") else None,
        Path.home() / "Documents" / "makehuman",
        Path.home() / "makehuman",
    ]
    for candidate in candidates:
        if candidate and candidate.exists():
            asset_roots.append(str(candidate.resolve()))

    enabled = []
    try:
        import addon_utils  # type: ignore
        enabled = [m.__name__ for m in addon_utils.modules() if "mpfb" in getattr(m, "__name__", "").lower() and addon_utils.check(m.__name__)[1]]
    except Exception:
        pass

    mpfb_roots, location_notes = _mpfb_location_roots(enabled)
    for module_name in enabled:
        try:
            import importlib
            asset_service = importlib.import_module(module_name + ".services.assetservice").AssetService
            for sub in ("hair", "eyes", "clothes", "skins"):
                for root in asset_service.get_asset_roots(sub):
                    parent = str(Path(root).parent)
                    if parent not in mpfb_roots:
                        mpfb_roots.append(parent)
        except Exception as exc:
            location_notes.append(f"{module_name}: AssetService.get_asset_roots failed: {_safe(exc)}")
    asset_scan = scan_asset_roots(mpfb_roots + asset_roots)
    asset_counts = {k: len(v) for k, v in asset_scan["categories"].items()}

    return {
        "ok": bool(enabled),
        "asset_scan": asset_scan,
        "asset_counts": asset_counts,
        "location_notes": location_notes,
        "stage": "mpfb_probe",
        "blender_version": bpy.app.version_string,
        "mpfb_modules": addon_modules,
        "enabled_modules": enabled,
        "operators": operators,
        "asset_roots": asset_roots,
        "warnings": ([] if enabled else ["No enabled MPFB2 module was detected."])
        + ([] if asset_scan["roots"] else ["No MakeHuman/MPFB2 asset root was found; set MPFB_USER_DATA or verify the asset pack install."])
        + ([] if asset_counts.get("hair") else ["No hair assets found; the MakeHuman system assets pack may not be installed."]),
        "note": "Operator and asset-file discovery only. No character was created and no MPFB2 signature was assumed.",
    }

def run_pipeline(spec: dict, output_dir: str, probe_only: bool = False, options: dict | None = None):
    """probe: discovery only. build: a library character imported as it is when the spec names one
    (spec.base, blender/character_import.py), else an MPFB2 character built from the description."""
    if probe_only:
        report = {"version": REPORT_VERSION, "character_id": spec.get("id"), "stages": [], "status": "probed"}
        probe = probe_mpfb()
        report["stages"].append({"name": "probe", "status": "succeeded" if probe.get("ok") else "failed", "details": probe})
        return report
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    base = spec.get("base")
    if (isinstance(base, dict) and base.get("file")) or (isinstance(base, str) and base):
        # a ready-made character from the library, used as it is (character_import.py)
        import character_import  # noqa: E402
        return character_import.build(spec, output_dir, options or {})
    import mpfb_build  # noqa: E402  (needs bpy; only imported inside Blender)
    return mpfb_build.build(spec, output_dir, options or {})


def main():
    """blender --background --python character_engine.py -- <probe|build> <spec.json|""> <output_dir> [options.json]"""
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = args[0] if args else "probe"
    spec_path = args[1] if len(args) > 1 else ""
    output_dir = args[2] if len(args) > 2 else str(Path.cwd() / "blocktales-character-output")
    options_path = args[3] if len(args) > 3 else ""
    try:
        spec = json.loads(Path(spec_path).read_text(encoding="utf8")) if spec_path else {}
        options = json.loads(Path(options_path).read_text(encoding="utf8")) if options_path else {}
        result = run_pipeline(spec, output_dir, probe_only=(mode != "build"), options=options)
    except Exception as exc:
        result = {"status": "failed", "error": _safe(exc), "traceback": traceback.format_exc()}
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    report_path = Path(output_dir) / "character-stage-report.json"
    try:
        text = json.dumps(result, indent=2)
    except TypeError:  # a Blender object slipped into the report: name where, keep the rest readable
        bad = []

        def plain(o, where="report"):
            if isinstance(o, dict):
                return {k: plain(v, f"{where}.{k}") for k, v in o.items()}
            if isinstance(o, (list, tuple)):
                return [plain(v, f"{where}[{i}]") for i, v in enumerate(o)]
            if o is None or isinstance(o, (str, int, float, bool)):
                return o
            bad.append(where)
            return getattr(o, "name", None) or repr(o)
        result = plain(result)
        result.setdefault("warnings", []).append("report held Blender objects at: " + ", ".join(bad[:10]))
        text = json.dumps(result, indent=2)
    report_path.write_text(text, encoding="utf8")
    print(json.dumps({"status": result.get("status"), "stages": [(s.get("name"), s.get("status")) for s in result.get("stages", [])]}))
    print(f"REPORT_PATH={report_path}")


if __name__ == "__main__":
    main()
