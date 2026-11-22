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

REPORT_VERSION = 1

def _safe(value):
    try:
        return str(value)
    except Exception:
        return "<unprintable>"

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

    return {
        "ok": bool(enabled),
        "stage": "mpfb_probe",
        "blender_version": bpy.app.version_string,
        "mpfb_modules": addon_modules,
        "enabled_modules": enabled,
        "operators": operators,
        "asset_roots": asset_roots,
        "warnings": ([] if enabled else ["No enabled MPFB2 module was detected."]) + ([] if asset_roots else ["No MakeHuman asset root was found in the common locations checked; verify the asset pack path manually."]),
        "note": "Operator and asset discovery only. No character was created and no MPFB2 signature was assumed.",
    }

def run_pipeline(spec: dict, output_dir: str, probe_only: bool = False):
    """Return an explicit stage report. Build stages remain blocked pending signature mapping."""
    report = {"version": REPORT_VERSION, "character_id": spec.get("id"), "stages": [], "status": "blocked"}
    probe = probe_mpfb()
    report["stages"].append({"name": "probe", "status": "succeeded" if probe.get("ok") else "failed", "details": probe})
    if probe_only:
        report["status"] = "probed"
        return report
    if not probe.get("ok"):
        report["stages"].append({"name": "macro_body_and_face", "status": "blocked", "reason": "MPFB2 was not discovered in this Blender installation."})
        return report
    report["stages"].append({
        "name": "macro_body_and_face",
        "status": "blocked",
        "reason": "MPFB2 operator signatures and target names must be mapped from this installation's probe before build execution. No guessed operator was called.",
    })
    report["stages"].append({"name": "rig_before_assets", "status": "not_run", "reason": "Blocked by the unverified MPFB2 build adapter."})
    report["stages"].append({"name": "assets_skin_pose_render_export", "status": "not_run", "reason": "Blocked by the unverified MPFB2 build adapter."})
    report["status"] = "blocked"
    return report

def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = args[0] if args else "probe"
    spec_path = args[1] if len(args) > 1 else ""
    output_dir = args[2] if len(args) > 2 else str(Path.cwd() / "blocktales-character-output")
    try:
        spec = json.loads(Path(spec_path).read_text(encoding="utf8")) if spec_path else {}
        result = run_pipeline(spec, output_dir, probe_only=(mode == "probe"))
    except Exception as exc:
        result = {"status": "failed", "error": _safe(exc), "traceback": traceback.format_exc()}
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    report_path = Path(output_dir) / "character-stage-report.json"
    report_path.write_text(json.dumps(result, indent=2), encoding="utf8")
    print(json.dumps(result, indent=2))
    print(f"REPORT_PATH={report_path}")

if __name__ == "__main__":
    main()
