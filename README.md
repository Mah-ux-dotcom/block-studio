# BlockTales Studio

A private, zero-budget, AI-assisted Roblox filmmaking tool. Write a story, define characters and
environments, break the story into scenes, generate Roblox Lua that plays the scenes in Roblox
Studio, then assemble your recorded footage into a finished video with FFmpeg.

No paid APIs, no accounts, no cloud. Everything runs on your machine.

## Status: MVP (Part 1)

**Not yet run end to end by its author.** The scene parser, Lua generator, SRT builder and ZIP
writer were compiled and exercised with a test script. The Next.js app itself (UI, API routes,
FFmpeg call) and the Roblox Lua were written without being able to run `npm install`, a browser,
FFmpeg, or Roblox Studio. Expect to fix small things on first run. See "First-run checklist".

## Requirements (Windows 11)

- Node.js 20 or newer (https://nodejs.org)
- FFmpeg, a full build with subtitle support, on PATH (e.g. gyan.dev "release full"), or set `FFMPEG_PATH`
- Roblox Studio (free)
- Optional: Ollama (https://ollama.com) with any local model, for story drafts

## Install and run

```powershell
npm install
copy .env.example .env.local     # optional; every value has a default
npm run dev
```

Open http://localhost:3000.

Optional check: `npm run typecheck`.

## First-run checklist

1. Dashboard shows FFmpeg "Found" (and Ollama "Connected" if you use it).
2. Projects: create a project, press Save project, reload the page: it should reopen.
3. Story: paste a short story. Characters: create the names used in it.
4. Scenes: "Break story into scenes", then "Generate Roblox Lua", then "Download ZIP".
5. Follow `SETUP.txt` inside the ZIP to place scripts in Roblox Studio, press Play, record.
6. Video production: add the recording, export 9:16 or 16:9.

## Features

Implemented in the source snapshot:
- Projects: create, rename, save, load, delete, duplicate, export and import (JSON files in `data/projects`).
- Story: title, premise, genre, scene count, script and narration editing, saved with the project.
- Characters: descriptive fields, reusable JSON export/import, Lua export, rename updates scenes.
- Environments: profiles with lighting/atmosphere/asset references, JSON and Lua export.
- Scene breakdown: rule-based conversion of story text into actions, dialogue, camera shots, sound-effect hints and a duration estimate. All of it is editable.
- Camera shots and animation actions are configurable.
- Roblox Lua export: config, runner (server), camera and subtitles (client), one module per scene.
- Video: join clips, add narration and effects audio, burn subtitles, 9:16 or 16:9, resolution and frame rate, H.264 MP4.
- Optional Ollama story drafting (requires a local model; hidden otherwise).

## Roblox behaviour to know

- Characters are R15 rigs. With a Roblox user id the public avatar loads; otherwise a plain rig.
- The app does not generate avatars or assets.
- Environments require the user's own set model in `ServerStorage`; otherwise a flat floor is used.
- Walking uses `Humanoid:MoveTo`. Animation playback requires user-supplied animation ids.
- Camera shot vectors are subject-relative offsets when a subject is set, otherwise world positions.

## Limitations (remaining work)

- Scene breakdown is heuristic; unusual phrasing may need manual edits.
- No Roblox Studio plugin or live link: scripts are copied in manually.
- No persistent job queue or multi-studio orchestrator.
- No MPFB2/Blender character engine in this source archive.
- No Krita automation or Piper TTS integration.
- No integration test suite for the UI and API routes.
- Large uploads are held in memory by the Next.js route; keep clips to a few hundred MB.
- Cloud rendering, accounts, credits, and paid integrations are intentionally not implemented.

## Repository audit and status

The repository also contains:
- [Project brief](PROJECT_BRIEF.md): target system and integration requirements.
- [Source manifest](SOURCE_MANIFEST.md): exact inventory of the uploaded ZIP.
- [Source audit](SOURCE_AUDIT.md): findings and what has/has not been verified.

The archive's MPFB2/CharacterSpec work described separately by the user was **not present** in this ZIP. It must not be treated as imported or tested. The source-tree import is currently partial; do not assume this repository is a complete runnable copy until the remaining files have been added and the baseline build has passed.

Never commit `.env.local`, API keys, local user data, generated renders, or `node_modules`.
