# Source audit — uploaded Part 1 archive

Audit date: 2026-11-22  
Archive: blocktales-studio(1).zip  
SHA-256: 74024dcbaefa3e0c4e3a9e6b4783a9dc0b7c2ab0673bb76ee748d3f233fad36a

## Archive facts

- 47 ZIP entries: 46 files plus the blocktales-studio/ directory entry.
- 157,173 uncompressed file bytes.
- Project root: blocktales-studio/.
- Original framework: Next.js 14.2.15 / React 18.3.1.
- The ZIP contains no MPFB2 engine, CharacterSpec parser, Blender integration folder, or Blender automation script.
- The only environment file is .env.example; no .env.local, tokens, or secret-named files were found.
- No node_modules or package lockfile was included.

## Original application surface

The ZIP was a Roblox filmmaking MVP with Dashboard, Projects, Story, Characters, Environments, Scenes, Video and Settings pages; project CRUD/export APIs; a heuristic scene parser; Roblox Luau templates/generator; and FFmpeg/SRT/ZIP utilities.

The source README explicitly stated that the UI/API, FFmpeg call and Roblox Lua had not been verified end-to-end by its author. The archive had no Roblox MCP server integration, Krita Python automation, Piper TTS integration, persistent queue, approval workflow or multi-studio mode.

## Direction decision

The user explicitly changed the product specification to the prompt-to-automation multi-studio system. The old story/project editor, scene parser, Luau generator/exporter, Roblox-specific character/environment model, old video workflow and related APIs were therefore excluded rather than imported and patched. Only useful application scaffolding and configuration were retained/adapted. See IMPLEMENTATION_STATUS.md for the exact new/preserved/excluded manifest.

## Repository rebuild since the audit

- Replaced the old product UI with a prompt-first production desk and separate CharacterSpec workspace.
- Added workspace modes and an integration catalog for Blender, Roblox Studio MCP, Clip Studio Paint, Krita, Piper and FFmpeg.
- Added locally persisted integration settings and truthful executable/launcher checks.
- Added local Ollama prompt planning, mode/enable filtering and validation of model-selected studios.
- Added persistent JSON job records, whole-plan and per-step approval, retry/cancel, progress/log display, and a cross-process single-heavy-job lock.
- Added a narrow Blender adapter that runs an MPFB2 installation probe only.
- Added a new CharacterSpec parser and regression tests for the reported “long red hair” issue.
- Upgraded Next.js from the archive's 14.2.15 to 15.5.29 in response to current security advisories. This is a deliberate dependency change, not an unchanged archive import.

## Current verification boundary

GitHub Actions previously confirmed that npm installation, TypeScript typecheck and the CharacterSpec regression tests passed on the settings-type-fix commit. That run's Next.js build was still running when inspected. Later commits upgrade Next.js, adapt route params, add mode-policy tests and refine queue behavior; their final CI result must be checked before calling the current HEAD build-verified.

No Windows machine, Blender/MPFB2 installation, Roblox Studio MCP session, Krita automation, Piper synthesis or FFmpeg output has been tested. No general Blender scene/character build or non-Blender integration adapter is claimed.

## Next implementation sequence

1. Confirm the latest CI run passes on the current main commit.
2. Add a real MPFB2 build adapter by using the user's Blender/MPFB2 probe report to map actual operators, macro targets, rig and asset APIs; do not guess signatures.
3. Complete CharacterSpec target mapping, rig-first asset pipeline, stage report and exports; run against real MPFB2.
4. Implement Roblox Studio MCP connection and tool calls, then verify against an open Studio session.
5. Implement Krita's Python companion plugin and actual document operations; implement Clip Studio handoff preparation without pretending it has a scripting API.
6. Add Piper voice/model configuration and FFmpeg audio/video adapters with real local output tests.
7. Complete manga/manhwa production pages and custom workspace controls as the corresponding adapters become real.
