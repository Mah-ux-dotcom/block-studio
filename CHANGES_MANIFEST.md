# Change manifest — 2026-12-16

Baseline: `main` at 349a217. Paths are relative to the repository root.

## New
| File | Purpose |
|---|---|
| blender/mpfb_build.py | MPFB2 character build, stage by stage, with per-stage report |
| blender/build_logic.py | bpy-free mappings (age, gender, race, height, targets, asset choice, colours) |
| blender/panel_renderer.py | Manga/manhwa panel layers: Freestyle lines, tone, preview |
| blender/scene_builder.py | Blockout backgrounds: street / room / park, day / dusk / night |
| blender/tests/test_build_logic.py | Python tests for build_logic (one checks target files against MPFB2 if `MPFB_TARGETS_DIR` is set) |
| krita/blocktales_bridge.desktop, krita/blocktales_bridge/*, krita/README.md | Krita companion plugin (untested) |
| src/lib/integrations/actions.ts | Catalogue of every real driver action, with how each was verified |
| src/lib/integrations/drivers.ts | Registers all drivers |
| src/lib/integrations/mediaDrivers.ts | Piper `tts.lines`; FFmpeg `audio.assemble`, `video.assemble`, `pages.assemble` |
| src/lib/integrations/handoffDrivers.ts | Clip Studio `handoff.prepare`; Krita `krita.compose` |
| src/lib/integrations/robloxDriver.ts | Roblox Studio actions + Luau scene generator |
| src/lib/integrations/mcpClient.ts | MCP stdio client, launcher parsing, live MCP connection test |
| src/lib/integrations/proc.ts | Process runner with cancel and timeout |
| src/lib/integrations/drivers.test.ts, testdata/fake-mcp-server.mjs | Driver unit tests; fake MCP server (not Roblox) |
| src/lib/jobs/workspace.ts | Per-job workspace folder helpers |
| src/lib/script.ts | "Speaker: line" script parser for pages |
| src/app/api/jobs/direct/route.ts | Create jobs from explicit actions (no Ollama) |
| src/app/api/characters/builds/route.ts | List a character's builds |
| src/app/api/files/route.ts | Preview job outputs (data folder only) |
| src/app/{audio,roblox,manga,scenes}/page.tsx | Workflow pages |
| src/components/ui.tsx | Shared page helpers |
| CHANGES_MANIFEST.md | This file |

- `blender/hair_strands.py`: strand hair (Blender hair curves) grown from the scalp, rigged to the head bone.
- `blender/set_library.py`: set-dressing kit: procedural materials, furniture, buildings, street props, room shells with windows and doors.
- `blender/set_locations.py`: ten generated locations (street, park, bedroom, living room, kitchen, classroom, office, cafe, shop, hallway).
- `src/lib/orchestrator/director.ts` + `director.test.ts`: one-prompt director.

### Three finished productions (this round)
| File | Purpose |
|---|---|
| blender/roblox_animation.py | Roblox-style animated scene rendered in Blender: R15-style avatars from the specs, acting, camera cuts, PNG frames |
| blender/anim_logic.py | bpy-free: avatar looks, beat/shot plan, talking, mouth, blink |
| blender/page_composer.py | Manga pages / manhwa strip as layered renders, finished PNG, layered PSD, layout.json |
| blender/page_logic.py | bpy-free: page grids (right to left), webtoon strip, head-aware crops, balloon and tail placement |
| blender/psd_writer.py | Layered PSD writer (PackBits) for Clip Studio |
| blender/tests/test_anim_logic.py, test_page_logic.py, test_psd_writer.py | Tests |
| src/lib/integrations/animationPlan.ts (+ test) | Timeline slices, edit decision list, FFmpeg mux graph |
| src/lib/integrations/robloxCutscene.ts (+ test) | Roblox Studio cutscene Luau: set, rigs, actor and camera scripts |
| src/lib/integrations/luau.ts | Safe Luau string literal (shared) |
| krita/blocktales_bridge/pages.py | Krita pages with editable vector balloons and lettering |
| krita/kritarunner_pages.py | Headless entry for kritarunner |

## Modified
| File | Change |
|---|---|
| blender/character_engine.py | Adds `build` mode (delegates to mpfb_build.py); probe also asks MPFB2's AssetService for asset roots |
| src/lib/integrations/blenderDriver.ts | Actions: mpfb.probe, character.build, panels.render, scene.render |
| src/lib/jobs/worker.ts | Per-job workspace, step outputs, action check, step start/finish logs |
| src/lib/orchestrator/planner.ts | Ollama must pick catalogued actions; shared step validation |
| src/lib/types.ts | `action`/`params` on steps, `options` on integrations, `outputs` on jobs |
| src/lib/integrations/catalog.ts | Option fields, Roblox live launcher test, FFmpeg `-version` fix, updated setup steps |
| src/app/api/integrations/route.ts | Saves option fields; runs the live MCP test |
| src/app/api/characters/probe/route.ts | Probe step uses the `mpfb.probe` action |
| src/components/StudioHome.tsx | Page links, option fields, outputs gallery, updated text |
| src/components/CharacterStudio.tsx | Build controls and latest-build gallery |
| package.json | Test scripts include the new tests |
| .gitignore | Ignores data/workspace, data/handoff, data/krita-bridge |
| IMPLEMENTATION_STATUS.md, NEXT_STEPS.md, README.md | Rewritten status, first-run checklist |

- `blender/scene_builder.py`: rewritten around the locations; places built characters, stages them, renders shots and line/tone layers.
- `blender/mpfb_build.py`, `blender/build_logic.py`: fallback clothes, strand hair, procedural eyes.
- `src/lib/integrations/blenderDriver.ts`: `scene.render` takes characters and shots; scene shots and panels share one panel list for pages and handoffs.
- `src/lib/integrations/handoffDrivers.ts`: panels without a line layer are handled.
- `src/app/api/jobs/route.ts`, `src/components/StudioHome.tsx`: the director is the default planner; Ollama is optional.
- `src/lib/characters/characterSpec.ts`: more garments (t-shirt, jeans, sweater, shorts, skirt...), hair length with colour words.

- This round: `blenderDriver.ts` (animation.render, pages.compose; panels carry head positions and lines), `mediaDrivers.ts` (video.assemble cuts rendered clips), `robloxDriver.ts` (roblox.buildCutscene), `handoffDrivers.ts` (Krita pages headless or via the bridge; Clip Studio PSD pages), `actions.ts`, `catalog.ts` (lettering font, kritarunner, font family), `proc.ts` (env), `director.ts` (+ tests: three productions), `scene_builder.py` (head screen positions per shot), `krita/blocktales_bridge/bridge.py` (pages action), `krita/README.md`, docs.

- Comic styles round (2026-12-17). New: `blender/npr_logic.py` (cel shading for manhwa, ink plan for manga, focus lines; numpy, no bpy), `blender/tests/test_npr_logic.py` (6 tests). Modified: `blender/scene_builder.py` (albedo and character-mask passes, comic key/rim light, `style` option, Freestyle line-weight modifiers, bolder comic lines), `blender/page_composer.py` (manga ink plan to black / hatching / dot tone / white at page resolution), `blenderDriver.ts` (passes the mode's style to scene.render; panels carry `style` and the plain `render`), `actions.ts` (verified labels), `IMPLEMENTATION_STATUS.md`, `NEXT_STEPS.md`. Everything else preserved.
- Line art round (2026-12-17). New: `blender/lineart.py` (Blender Line Art ink for comic shots). Modified: `blender/npr_logic.py` (`stroke_widths`, `draw_strokes`, `silhouette`), `blender/scene_builder.py` (comic shots: colour, albedo, mask and Line Art ink; Freestyle kept for plain line art), `blender/roblox_animation.py` (level heads: smaller head turn and nods), tests (+2), docs.
- Reference-video round (2026-12-17). Modified: `blender/hair_strands.py` (dense hair gathered into locks, fringe, `grow_brows_and_lashes`), `blender/build_logic.py` (strand counts, `COMIC_SCULPT`, `COMIC_MACROS`, `sculpt_targets`), `blender/mpfb_build.py` (comic sculpt, brows/lashes stage), `blender/anim_logic.py` (`split_long_beats`, `mood`, `expression`), `blender/roblox_animation.py` (vertical lenses, golden look, smile/brow face, camera occlusion check), `src/lib/integrations/animationPlan.ts` (`wordCaptions`, `toAss`, glow grade), `mediaDrivers.ts` (word captions, glow), `blenderDriver.ts` (sculpt, vertical), `actions.ts` (params), tests (+11), docs.
- Krita + Clip Studio round (2026-12-17). New: `krita/blocktales_bridge/cover.py`, `krita/kritarunner_cover.py` (Roblox cover in Krita). Modified: `krita/blocktales_bridge/pages.py` (finishing pass), `krita/kritarunner_pages.py`, `src/lib/integrations/handoffDrivers.ts` (`krita.cover`, finishing log, Clip Studio open pages + Auto Action), `catalog.ts` (Krita in Roblox mode, Clip Studio options), `actions.ts`, `director.ts` (cover step), tests (+2), docs.
- AI redraw round (2026-12-17). New: `src/lib/integrations/comfyPlan.ts` (prompts, tags, workflow), `comfyClient.ts` (ComfyUI HTTP client), `comfy.test.ts`, `testdata/fake-comfy-server.mjs`, `krita/kritarunner_redraw.py` (layered .kra per panel). Modified: `handoffDrivers.ts` (`krita.redraw`, redrawn panels in the Clip Studio handoff), `blender/page_composer.py` (uses redrawn art), `blenderDriver.ts` (panels record place and time), `director.ts` + route (redraw step when enabled), `catalog.ts` (Krita AI options), `actions.ts`, `package.json` (test list), tests (+7), docs.
- Your-drawings round (2026-12-24). The AI redraw above was **removed**. New: `blender/pose_logic.py`, `blender/mannequin.py`, `krita/kritarunner_drawings.py`, `src/lib/comicPoses.ts`, `src/lib/integrations/drawings.ts`, `src/lib/jobs/waitForUser.ts` (posed mannequin guides, one layered drawing file per panel, the job waits for the artist).
- Alley and painted backgrounds round (2026-12-24). New: `alley` location, inked floor joints / brick patches (`Kit.lines`, `Kit.joints`), `blender/manhwa_paint.py` + tests (webtoon background colouring), `paint_passes` in `scene_builder.py`. Modified: `page_composer.py` (coloured lines), `krita/blocktales_bridge/pages.py` (lighter finishing), job route (says why an approval did not start).
- Story engine round (2026-12-24). New: `src/lib/orchestrator/storyReader.ts` + tests, `blender/art_check.py` + tests, genre looks, water and speed lines in `manhwa_paint.py`. Modified: `director.ts`, jobs route (genre, review, autopilot), `worker.ts` (autopilot), `scene_builder.py` (tilt, framing check, panel check), `blenderDriver.ts` (logs the review), Production desk and Manga page (genre, tension, autopilot).
- Pothole and face round (2026-12-24). New: `blender/face_guide.py`, `src/lib/characters/faceFile.ts`, `/api/characters/face`, tests for both. Modified: `set_library.py` (`pothole` replaces `puddle`: a hole cut through the paving, with water inside), `manhwa_paint.py` (`pooled`: real reflections), `scene_builder.py` (faces, previews), `storyReader.ts` (style words, level opening shot), Characters page.

## Preserved unchanged
Job store, settings store, Ollama client, CharacterSpec parser and tests, probe catalogue, the characters/jobs/status
API routes, layout, styles, Next/Tailwind/TS config, CI workflow.
- Figure round (2026-12-24). New: `blender/anatomy.py`, `blender/figure.py`, `blender/figure_paint.py`, `blender/figure_builder.py`, `/api/characters/figure`, `blender/tests/test_figure_paint.py`. Modified: `face_guide.py` (`features` reads a sketch's proportions), `blenderDriver.ts` and `actions.ts` (`character.figure`), `CharacterStudio.tsx` (Draw the full figure).
