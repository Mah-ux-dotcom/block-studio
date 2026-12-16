# Implementation status

Updated: 2026-12-16. "Run" means the code was executed; anything else is labelled.

## How it was tested

In a Linux container: **Blender 5.3.1** (the official `bpy` Python module) with **MPFB2 installed as
a real Blender extension** from the MPFB2 source (Dec 2026), **FFmpeg 6.1**, Node 22. The app was
started and every workflow below was driven through its HTTP API and job queue, approving each
checkpoint. Not available in the container: Windows, the MakeHuman system asset pack, a Piper voice
model, Krita, Roblox Studio, Clip Studio Paint and Ollama (their download hosts are blocked here).

## What works, and how far it was verified

| Area | Status |
|---|---|
| Production desk, modes, quality, queue, approvals, cancel, retry, logs, one-heavy-job lock | Run. Cancel kills the running Blender process and frees the lock. |
| Integrations page: enable, path, Test connection, setup steps, extra fields (Piper voice, Krita bridge, Clip handoff folder) | Run. Roblox's Test connection now starts the MCP server and lists its tools (tested with a fake server). |
| Ollama planner | Code updated to choose only from the action catalogue; validation is unit-tested. **Not run with a real Ollama model.** |
| Explicit plans without Ollama (`/api/jobs/direct`, used by all workflow pages) | Run. |
| CharacterSpec parser + revisions | Run (unit tests). |
| **MPFB2 character build** (`character.build`) | **Run on real Blender + MPFB2:** body, macros (gender/age/muscle/weight/race), height fitted to metres (1.85 m → 1.848 m; 1.65 m → 1.650 m), proportion targets, built-in rig before assets, procedural skin, relaxed/walking pose, subdivision, lighting, five renders (full body, ¾, portrait, clay, wireframe), .blend/.glb/.fbx/.obj exports, per-stage report. Hair/eyes/clothes/MPFB skins were exercised only with **stand-in assets from MPFB2's own test data**; the real MakeHuman pack is untested. **Fallback clothes and hair (run, rendered):** when no installed asset matches a garment or hairstyle, the build shapes one from MPFB's own basemesh geometry (helper-tights split into top/trousers/shoes, helper-skirt for dresses and skirts, scalp cap plus helper-hair shell for medium/long hair), rigged to the body and coloured from the spec. These are simple stand-ins and are labelled as fallbacks in the build report. They are not a replacement for MakeHuman clothes and hair. Tested: jacket+trousers, t-shirt+shorts, dress; short, medium and long hair. |
| MPFB2 probe + asset catalogue | Probe runs on real MPFB2. Catalogue matching tested with a fixture. |
| Manga/Manhwa panels (`panels.render`) | Run: Freestyle line layer (transparent), tone layer, preview per panel; wide/medium/close; eye/low/high angles. |
| Pages (`pages.assemble`) | Run: manga grid pages and a 1080 px manhwa strip. |
| Backgrounds (`scene.render`) | Run: street / room / park, day / dusk / night, multiple angles, .blend saved. These are blockout sets, not finished art. |
| Clip Studio Paint handoff (`handoff.prepare`) | File preparation run (new folder per job, layers, canvas.json, IMPORT_GUIDE.md). Launching the app: **not tested**. CSP has no scripting API. |
| Piper (`tts.lines`) | Driver run with a **stand-in** Piper. Arguments match piper-tts 1.9 and piper.exe. **Real speech not tested.** |
| Dialogue track + subtitles (`audio.assemble`) | Run with real FFmpeg; SRT timing checked. |
| Video assembly (`video.assemble`) | Run with real FFmpeg: recording + dialogue + burned-in subtitles. |
| Roblox Studio (`roblox.listStudios`, `roblox.stageScene`, `roblox.runLuau`) | MCP client run against a **fake** MCP server; Luau generation unit-tested. **Never run in Roblox Studio**; the generated Luau has not been executed by Luau. |
| Krita (`krita.compose`) | App-side exchange tested with a stand-in. The plugin (`krita/blocktales_bridge`) is **untested** (needs Krita). |

## Known limits (not implemented)

- Facial expressions; poses beyond relaxed / walking / A-pose.
- Facial-hair assets: MakeHuman's system pack has none, so a beard is reported as missing.
- Roblox R6/R15 conversion of MPFB characters (export .fbx and use Roblox's avatar importer).
- Recording Roblox animation: manual (OBS / Xbox Game Bar), then `video.assemble`.
- Tattoos, jewellery, armour.
- Tone layers are smooth grey; screentone patterns are applied by hand in Clip Studio / Krita.
- Clothing colour is applied as a multiply tint; patterned textures stay patterned.

## Verification commands

```
npm run typecheck
npm run test:unit      # 27 tests
npm run test:python    # 8 tests (bpy-free)
npm run build
```
