# BlockTales Studio — Project Brief

## Product definition

A private, local-first creative-production automation workstation. It is **not** an AI image/video generator and must not reduce the product to a Roblox animation-film maker.

The AI is the production coordinator: it interprets the user's creative brief, plans the work, selects enabled applications, prepares assets and scripts, invokes real application automation, tracks jobs, and asks for approval at important checkpoints. The creative applications do the actual work. The user remains the artist/director and can inspect, edit, draw, ink, compose, and approve every deliverable.

The goal is to automate repetitive, time-consuming production steps for:
1. **Manga:** production-ready page and panel preparation, using Blender-generated 3D references and line-art/render passes, then finishing in Clip Studio Paint or Krita.
2. **Manhwa:** the same 3D-to-2D workflow adapted to vertical canvases, long-scroll composition, panel pacing, and export.
3. **Roblox animation films:** 3D characters, props, environments, staging, animation, dialogue/audio, Roblox Studio setup, and final video assembly.
4. **Custom workflows:** user-selected combinations of studios and tools.

Target: Windows 11, 16 GB RAM, integrated graphics. Local-first and $0 by default; no mandatory paid APIs, subscriptions, or cloud dependency. Ollama is the preferred optional local planning model. Third-party services such as ElevenLabs may be enabled explicitly by the user and must be clearly marked as external/credential-dependent rather than silently required.

## Studio context: AJA Studio (from the owner's planning documents, December 2026)

Blockstudio is the production system of **AJA Studio**, an independent creative studio and publisher of its own original stories. The stories come first; Blockstudio exists to make producing them organised and repeatable.

- **Not a generative-AI product at its core.** Story, acting, composition, pacing, designs and final approval are human decisions. Automation handles set-up, organisation, conversion and repetitive tasks. In manga/manhwa mode, Blender builds the scene (set and characters), renders it and draws its line art. Krita or Clip Studio Paint are for drawing (characters and fights are drawn by the artist over Blender's sketch and line layers), linework, panels, lettering and polish. There is no image AI (the AI redraw was removed on 2026-12-22): colour, line art and shading come from Blender, and every pass stays a separate, editable layer. See ARCHITECTURE.md.
- **Local-first and low-cost:** runs on the creator's own Windows PC, with no paid APIs or subscriptions.
- **Modular modes:** Roblox, manga, manhwa and custom. A failure in one integration must not block the rest of the creative work.
- **Success measure:** Blockstudio reliably helps finish real pages. Each feature is tested on a real project, recording whether it saves time or improves consistency.
- **Slate** (development properties; order may change): The Crew, The Overlap, GEVAN, Kaival & Weift, Kyouya & Ren vs. Magatsu, ORENDA, HORIZON.
  - **Phase 1:** The Overlap's first ten pages, as the proof-of-execution sample.
  - **The Crew:** a grounded crime-syndicate manhwa saga set across Japan, Korea and Italy. It has a mostly adult male cast (five orphans raised by a drug lord; syndicate heads, politicians, generals), suits and street clothes, night cities and interiors, and fights without magic. This makes tall figures, black hair, dark clothing that keeps its form, interiors and clean line art at any distance everyday needs, not edge cases.
- **All changes are generic:** they must work for any character, set, shot or mood, never tuned to one test cast.

## Core creative workflows

### A. Manga / manhwa: Blender → Clip Studio Paint or Krita

The intended workflow is **3D-assisted 2D production**, not AI-generated finished panels.

1. Parse the user's story/panel brief into a structured page or vertical-scroll plan: characters, actions, camera angle, framing, composition, continuity, environment, lighting, and panel order.
2. Create or reuse persistent 3D character, prop, and environment assets in Blender. Character specifications and asset revisions must persist across panels and chapters.
3. Stage each panel as a Blender scene/camera setup. Reuse sets, models, poses, lighting, and camera templates to maintain continuity and speed.
4. Produce useful 2D production outputs, not just beauty renders: clean line-art/contour output where supported, transparent character/prop passes, flat or material-ID passes, shadows, depth, and optional clay/reference renders. Preserve panel dimensions, camera metadata, and consistent naming.
5. Export each panel and its supporting passes in an organized, non-destructive folder structure. Prepare page/canvas templates and import packages for the selected 2D application.
6. Open or hand off the package to Clip Studio Paint or Krita. The artist completes or adjusts line work, inking, anatomy, expressions, clothing folds, effects, screentones, speech bubbles, lettering, panel borders, and final page polish.
7. Validate page dimensions, panel order, resolution, color mode, and export settings; prepare print/web-ready manga pages or vertical manhwa strips.

Automation must support iterative panel changes: revise a pose, camera, expression, prop, or background in 3D and regenerate the affected passes without destroying the artist's 2D finishing work. Never overwrite a finished page or layer without explicit approval.

**Clip Studio Paint:** It has no public general-purpose scripting API. Build a reliable handoff workflow (folder/canvas templates, layered interchange files where supported, naming, import guides, launch/open actions). Do not claim deep native automation that has not been proven. Any UI automation must be explicitly tested and must pause for approval before risky edits.

**Krita:** Prefer its real Python plugin/scripting interface for document creation, layer management, importing rendered passes, templates, and export automation. Validate against an installed real Krita version.

### B. Roblox animation films: Blender ↔ Roblox Studio → audio/video

The workflow must cover actual production, not merely generate a story or Lua snippets.

1. Plan scenes, shots, dialogue, characters, props, environments, timing, and required assets from the brief.
2. Build/revise characters, props, sets, lighting references, and animation source assets in Blender. Support reusable rigs, poses, actions, camera layouts, and exports.
3. Transfer compatible assets to Roblox Studio and create or update the Roblox scene, models, materials, lighting, cameras, and scripts.
4. Use the official Roblox Studio MCP integration where available to inspect connected Studio sessions, execute supported operations and Luau, and validate scene state. Do not assume MCP exposes every Studio feature; test capabilities against a real session and clearly report gaps.
5. Automate character staging and animation through supported Blender and Roblox interfaces. Where a required animation operation is not exposed through MCP, use a tested Studio-side script/plugin or clearly marked manual checkpoint rather than pretending it happened.
6. Add dialogue, voice, sound effects, music supplied/licensed by the user, timing, and subtitles. Capture/render the sequence and assemble the final video with FFmpeg.
7. Keep project files, source assets, animation data, scripts, audio, renders, and final exports organized and reproducible.

### C. Audio and voice integration

- **ElevenLabs is a required planned integration** for voice generation when the user enables it and supplies the necessary account/API credentials. It must support character/dialogue voice selection, generation, file retrieval, and association with scene or panel timing where the API/account permits.
- ElevenLabs is an external service and may incur usage charges or have plan limits. It must never be silently called, treated as a free/local dependency, or block workflows that do not need generated voice.
- Keep an offline/local TTS option such as Piper as an optional alternative, not as a replacement for the requested ElevenLabs integration.
- FFmpeg handles supported audio conversion, trimming, mixing, synchronization, subtitles, and final assembly.

## Workspace modes

- **Roblox:** Blender, Roblox Studio MCP, audio provider(s), FFmpeg. Roblox Studio is enabled; manga finishing applications are optional.
- **Manga:** Blender, Clip Studio Paint and/or Krita, optional audio for reference/dialogue, and export utilities. Roblox Studio must remain disabled unless the user explicitly enables it in Custom mode.
- **Manhwa:** Blender, Clip Studio Paint and/or Krita, vertical page/scroll workflow, optional audio, and export utilities. Roblox Studio must remain disabled unless explicitly enabled in Custom mode.
- **Custom:** User individually enables studios and providers. Disabled integrations must never be called.

## Required integrations and truth requirements

- **Blender:** Headless Python using bpy. Build/reuse scenes, cameras, lighting, rigs, characters, props, environments, poses, line/render passes, and common 3D exports. MPFB2 is one character-generation route, not the entire Blender integration.
- **Roblox Studio:** Official built-in MCP server/stdio connection and supported Luau execution. Provide session discovery, connection testing, capability reporting, and clear failure states. Live deployment is unverified until tested against a real Studio session.
- **Clip Studio Paint:** Non-destructive handoff/import preparation and tested launch/open workflow. No invented public scripting API.
- **Krita:** Real Python plugin/API integration for supported document, layer, import, and export operations.
- **ElevenLabs:** Explicitly enabled external voice/audio provider, credential setup, connection test, generation and retrieval where supported. Never require it for local-only workflows.
- **Piper:** Optional local/offline TTS alternative.
- **FFmpeg:** Audio conversion/mixing/synchronization, subtitles, video assembly, and supported page/preview export operations.

Every integration must have an enable switch, executable/endpoint or credential setup as applicable, connection/capability test, setup instructions, logs, and honest unsupported-feature reporting. Secrets must remain local and must never be committed.

## Core orchestration requirements

Central orchestrator; structured production plans; persistent job queue; one heavy job at a time by default; progress/logs/cancel/retry; whole-plan and per-step approval checkpoints; Draft/Standard/High/Maximum quality; integration settings; resumable work; asset/version tracking; and clear dependency checks.

The planner must choose only enabled integrations compatible with the active workspace mode. A plan must not claim an operation was completed unless its driver returned verifiable success. Unsupported steps must stop, request an alternative, or become explicit user tasks—not fake success.

## MPFB2 character pipeline

Description → persistent CharacterSpec → Blender build. Use MPFB2 macro sliders and verified detail targets; create rig before assets; add eyes/brows/lashes/teeth/hair/clothing; procedural skin; pose; subdivision; lighting; full-body, three-quarter, portrait, clay, and wireframe renders; export .blend/.glb/.fbx/.obj and stage report.

MPFB2 must be installed/enabled with its MakeHuman system assets pack. The generated character is a parametric base, not a hand-sculpted film portrait. Inspect actual installed MPFB2 signatures, target names, rig APIs, and asset APIs before implementing calls; do not guess them.

## Current repository implementation note (2026-11-22)

The uploaded ZIP did not contain the previously described MPFB2 engine or CharacterSpec parser. The repository contains newly written replacements:
- A rule-based CharacterSpec parser with explicit recognition for “long red hair”, relative revisions, and macro-like height/weight/proportion descriptors. Regression tests are included; current CI results are tracked separately.
- blender/character_engine.py performs Blender/MPFB2 discovery and writes a stage report. It intentionally blocks character creation until the actual installed MPFB2 signatures, target names, rig API and asset APIs have been inspected.
- A narrow Blender adapter can run that probe only. It is not a general character, panel, environment, animation, or scene build adapter.
- The current implementation also includes a prompt desk, integration catalog/settings, Ollama planning, persistent jobs, a single-heavy-worker lock and whole-plan/per-step approvals.

The following remain planned/incomplete until real adapters and runtime verification are completed: general Blender character/prop/environment/scene/panel production; actual MPFB2 character generation; Blender line-art/pass export; Roblox Studio MCP and animation automation; Clip Studio Paint handoff; Krita scripting; ElevenLabs; optional Piper; FFmpeg production adapter; manga/manhwa page workflows; and end-to-end cross-application jobs.

## Engineering rules

1. Audit before editing; preserve working code.
2. Never claim success without an actual run; label untested code.
3. No fake controls or pretend integrations.
4. Deliver complete files and exact paths, with new/modified/preserved manifest and first-run verification checklist.
5. Do not commit secrets, local user data, generated media, or dependency/build folders.
6. Keep source assets and artist-finished work safe; prefer versioned outputs and non-destructive updates.
