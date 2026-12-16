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
| **One-prompt director** (default planner, no AI model) | Run through the app (see the job log in section *How it was tested*). From one paragraph it finds named characters and their looks (reusing saved ones by name), locations and time of day per scene, dialogue and speakers; it plans character builds, a location shoot per scene with wide/close shots on whoever speaks, voices and dialogue track, and in manga/manhwa mode pages and the Clip Studio handoff. Unit-tested parsing. The rules are simple pattern matching, not language understanding: unusual phrasing can be missed, and the plan lists what it decided so you can check it before approving. |
| Ollama planner | Code updated to choose only from the action catalogue; validation is unit-tested. **Not run with a real Ollama model.** |
| Explicit plans without Ollama (`/api/jobs/direct`, used by all workflow pages) | Run. |
| CharacterSpec parser + revisions | Run (unit tests). |
| **MPFB2 character build** (`character.build`) | **Run on real Blender + MPFB2:** body, macros (gender/age/muscle/weight/race), height fitted to metres (1.85 m → 1.848 m; 1.65 m → 1.650 m), proportion targets, built-in rig before assets, procedural skin, relaxed/walking pose, subdivision, lighting, five renders (full body, ¾, portrait, clay, wireframe), .blend/.glb/.fbx/.obj exports, per-stage report. Hair/eyes/clothes/MPFB skins were exercised only with **stand-in assets from MPFB2's own test data**; the real MakeHuman pack is untested. **Fallback clothes and hair (run, rendered):** when no installed asset matches a garment or hairstyle, the build shapes one from MPFB's own basemesh geometry (helper-tights split into top/trousers/shoes, helper-skirt for dresses and skirts, scalp cap plus helper-hair shell for medium/long hair), rigged to the body and coloured from the spec. These are simple stand-ins and are labelled as fallbacks in the build report. They are not a replacement for MakeHuman clothes and hair. Tested: jacket+trousers, t-shirt+shorts, dress; short, medium and long hair. |
| **Strand hair, eyes, fallback clothes** | Run on real Blender + MPFB2. When no MakeHuman hair asset matches, hair is grown as Blender hair curves from the scalp (short / medium / long, straight / wavy / curly), following the head surface, kept off the face, parented to the head bone, with Cycles' hair shader and natural melanin colours. When no eye asset is installed, eyeballs with iris and pupil are placed in MPFB's eye positions. Clothes fall back to garments shaped from MPFB's helper geometry. Hair curves render in Cycles but are not in .glb/.fbx/.obj exports (the mesh hair cap is). Eyebrows and eyelashes still need the MakeHuman assets. |
| MPFB2 probe + asset catalogue | Probe runs on real MPFB2. Catalogue matching tested with a fixture. |
| Manga/Manhwa panels (`panels.render`) | Run: Freestyle line layer (transparent), tone layer, preview per panel; wide/medium/close; eye/low/high angles. |
| Pages (`pages.assemble`) | Run: manga grid pages and a 1080 px manhwa strip. |
| **Locations** (`scene.render`) | Run, all ten rendered: street (shopfronts with glass, doors, awnings and signs; brick or plaster facades; windows with sills; sidewalks, crossing, parked cars, trees, lamps, benches, bins, hydrants), park, bedroom, living room, kitchen, classroom, office, cafe, shop, school hallway. Interiors have furniture and props (beds, sofas, bookshelves with books, desks with monitors, school desks, lockers, counters, fridge, stove, espresso machine, shelves of products). Procedural textures: brick, floorboards, tiles, wood grain, fabric, plaster, concrete, glass. Built characters are placed into the location on clear floor, facing the camera (one character) or each other (two or more), and shot wide/medium/close. In manga/manhwa mode each shot also gets separate line and tone layers that feed pages, Krita and Clip Studio. Made from simple shapes, not detailed models: they read as a styled 3D set, not photoreal. |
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
- Location layouts are fixed per location type (with random variation in buildings and props); there is no free-form layout from text such as "a sofa by the window".
- Characters stand; sitting, holding props and interacting with furniture are not implemented.
- Tone layers are smooth grey; screentone patterns are applied by hand in Clip Studio / Krita.
- Clothing colour is applied as a multiply tint; patterned textures stay patterned.

## Verification commands

```
npm run typecheck
npm run test:unit      # 27 tests
npm run test:python    # 8 tests (bpy-free)
npm run build
```
