# Source audit — uploaded Part 1 archive

Date: 2026-11-22  
Archive: `blocktales-studio(1).zip`  
SHA-256: `74024dcbaefa3e0c4e3a9e6b4783a9dc0b7c2ab0673bb76ee748d3f233fad36a`

## Archive inspection

- 47 ZIP entries; 46 files plus the `blocktales-studio/` directory entry.
- 157,173 uncompressed file bytes.
- Project root is `blocktales-studio/`.
- Node.js 22.16.0, npm 10.9.2, globally available TypeScript 5.8.3 in the audit environment.
- No MPFB2 engine, CharacterSpec parser, Blender integration folder, or Blender automation script exists in this ZIP.
- The only environment file is `.env.example`; no `.env.local`, token, or secret-named files were found.
- No `node_modules` or package lockfile is included.

## Existing application surface

- Next.js 14.2.15 / React 18.3.1.
- Pages/components: Dashboard, Projects, Story, Characters, Environments, Scenes, Video, Settings.
- API routes: AI proxy, projects CRUD, export listing/download, system status, video processing.
- Libraries: local Ollama client, FFmpeg wrapper, SRT builder, heuristic scene parser, Roblox Luau templates/generator, JSON storage, ZIP writer, and shared types/defaults.

## Findings relevant to the new brief

- The current Characters page edits descriptive character profiles and exports JSON/Luau. It does not build 3D characters.
- `src/lib/sceneParser.ts` is a rule-based parser. It uses fixed regular expressions and leaves parsed actions editable; it is not an AI orchestrator.
- `src/lib/ollama.ts` uses `OLLAMA_URL` with a local default of `http://127.0.0.1:11434`.
- The source README explicitly states that the Next.js UI/API, FFmpeg call, and Roblox Lua were not run end-to-end by the archive author.
- No Roblox MCP server integration, Krita Python automation, Piper TTS integration, persistent queue, approval workflow, or multi-studio mode exists in this source snapshot.

## Verification performed in this audit

- ZIP structure and source files were inspected.
- Runtime versions and package scripts were inspected.
- Secret-like file scan found only `.env.example`.
- A dependency installation attempt using `npm install --ignore-scripts --no-audit --no-fund --package-lock=false` did not complete within the 120-second audit window. No successful dependency installation, typecheck, Next.js build, Blender run, MPFB2 run, Roblox Studio run, Krita run, Piper run, or FFmpeg render is claimed.

## Next implementation sequence

1. Import the complete source tree into the repository without changing its contents; retain the original README and environment example.
2. Establish a reproducible dependency install and baseline typecheck/build; fix only confirmed blockers.
3. Implement and test the CharacterSpec parser separately, including the reported long-hair regression.
4. Add the Blender/MPFB2 engine with probe mode and stage reports; validate against a real installed MPFB2 environment before calling it verified.
5. Add API/job-kind/UI wiring and the long-running job queue with approvals/cancel/retry.
6. Implement integrations incrementally, with per-integration enable switches and truthful connection tests.
