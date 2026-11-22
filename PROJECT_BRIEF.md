# BlockTales Studio — Project Brief

## Product definition
A private, local-first, $0-budget prompt-to-automation creative production system. It is not an AI content generator. The local AI interprets an instruction, chooses enabled studios, creates a production plan, and drives real applications through supported scripting, automation, file preparation, rendering, and assembly.

Target: Windows 11, 16 GB RAM, integrated graphics. No paid APIs, subscriptions, or cloud dependency. Ollama is optional and local.

## Workspace modes
- **Roblox:** Blender, Roblox Studio, audio, FFmpeg. Scene staging, camera movement, dialogue timing, sound, capture, and video assembly.
- **Manga:** Blender and Clip Studio Paint/Krita, with FFmpeg for layout. Panel/camera planning, line/tone renders, page assembly, and finishing handoff. Roblox Studio must remain disabled.
- **Manhwa:** Manga workflow adapted to vertical canvas/strip output.
- **Custom:** User individually enables studios. Disabled integrations must never be called.

## Integration truth requirements
- **Blender:** Headless Python using bpy; scenes, cameras, lighting, line renders, and common 3D exports.
- **Roblox Studio:** Built-in MCP server and generated Luau. Live deployment is unverified until tested against a real Studio session.
- **Clip Studio Paint:** No public scripting API; prepare files/folders/import guides and optionally launch the app. Never overwrite artwork without approval.
- **Krita:** Investigate and use its Python plugin/API for genuine automation.
- **Audio:** Local Piper TTS plus FFmpeg for dialogue, timing, and mixing.
- **FFmpeg:** Assembly, subtitles, audio mixing, and page layout.

## Core system requirements
Central orchestrator; persistent job queue; one heavy job at a time; progress/logs/cancel/retry; approval checkpoints before long or destructive work; Draft/Standard/High/Maximum quality; integration settings with enable switch, executable path, connection test, and setup instructions.

## MPFB2 character pipeline
Description → persistent CharacterSpec → Blender build. Use MPFB2 macro sliders and detail targets; create rig before assets; add eyes/brows/lashes/teeth/hair/clothing; procedural skin; pose; subdivision; lighting; full-body, three-quarter, portrait, clay, and wireframe renders; export .blend/.glb/.fbx/.obj and stage report.

MPFB2 must be installed/enabled with its MakeHuman system assets pack. The generated character is a parametric base, not a hand-sculpted film portrait.

## Status recorded from the user-supplied brief
The brief reports a previous implementation of `blender/character_engine.py` and `characterSpec.ts`, tested only against fake stand-ins. The reported parser has a known issue: "long red hair" is not recognised as long hair. These files are **not present in the uploaded source ZIP** and therefore are not assumed to exist in this repository yet.

Unverified per the brief: MPFB2 signatures/import path/detail-target names/pose mapping/Blender API calls, Piper, Clip Studio steps, and Roblox MCP deployment.

Not implemented per the brief: character expressions, advanced action poses, Roblox R6/R15 rig support, tattoos/jewellery/armour, character UI/API/job-kind, probe-to-catalog endpoint, integration/manga/audio pages, and orchestrator UI.

## Engineering rules
1. Audit before editing; preserve working code.
2. Never claim success without an actual run; label untested code.
3. No fake controls or pretend integrations.
4. Deliver complete files and exact paths, with new/modified/preserved manifest and first-run verification checklist.
5. Do not commit secrets, local user data, generated media, or dependency/build folders.


## Repository implementation note (2026-11-22)

The uploaded ZIP did not contain the previously described MPFB2 engine or CharacterSpec parser. The repository now contains newly written replacements:
- A rule-based CharacterSpec parser with explicit recognition for “long red hair”, relative revisions, and macro-like height/weight/proportion descriptors. Regression tests are included; current CI results are tracked separately.
- blender/character_engine.py performs Blender/MPFB2 discovery and writes a stage report. It intentionally blocks character creation until the actual installed MPFB2 signatures, target names, rig API and asset APIs have been inspected.
- A narrow Blender adapter can run that probe only. It is not a general character or scene build adapter.

The current implementation also includes a prompt desk, integration catalog/settings, Ollama planning, persistent jobs, a single-heavy-worker lock and whole-plan/per-step approvals. Roblox MCP, Krita, Piper, Clip Studio handoff, general Blender scene creation and MPFB2 character generation still need real adapters and runtime verification. See IMPLEMENTATION_STATUS.md.
