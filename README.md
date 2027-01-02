# BlockTales Studio

BlockTales Studio is a private, local-first prompt-to-automation creative production system. It is **not** an AI media generator. A local model interprets instructions and proposes production plans; real local creative applications perform the work through supported adapters.

Target machine: Windows 11, 16 GB RAM, integrated graphics. No paid APIs, subscriptions, or cloud dependency. Ollama is optional for local instruction understanding.

## Product direction

The current implementation is being rebuilt around the supplied project brief. The previous Roblox story editor, heuristic scene parser, Luau exporter, and Roblox-only page structure are not the product direction and are not being carried forward.

### Workspace modes
- Roblox: Blender, Roblox Studio MCP, Piper and FFmpeg.
- Manga: Blender, Clip Studio Paint/Krita and FFmpeg. Roblox Studio is excluded.
- Manhwa: Manga workflow adapted to vertical page/strip layouts.
- Custom: individually enabled integrations.

### Current foundation committed

- Next.js local web application shell.
- Prompt desk with workspace mode, quality selection and local Ollama model selection.
- Integration catalog for Blender, Roblox Studio MCP, Clip Studio Paint, Krita, Piper and FFmpeg.
- Per-integration enable switches, executable/launcher paths, setup notes and truthful connection tests.
- Mode filtering so incompatible or disabled studios are excluded from planning.
- Local Ollama prompt-to-plan adapter with strict validation against enabled integrations.
- Persistent JSON production-plan records, an approval step, cancel/retry controls, progress/log display, and a cross-process lock that permits one heavy job at a time.
- Blender driver: MPFB2 probe, MPFB2 character build, manga/manhwa panel layers and background blockouts.
- Drivers for FFmpeg, Piper, Clip Studio Paint handoff, Krita (companion plugin) and Roblox Studio MCP.
- CharacterSpec parser and local character-spec persistence.
- MPFB2 Blender probe script that inspects the installed Blender/MPFB2 environment and scans MakeHuman asset folders without assuming unknown operator signatures.
- Character page: one-click probe queueing and an asset catalog panel that marks each spec requirement available / approximate / missing.

## What runs today

Approved jobs drive real applications through drivers. All of these were run end to end through
the app on Blender 5.3 + MPFB2 and FFmpeg (Linux): MPFB2 character builds with renders and exports,
manga/manhwa panel layers, page and strip layout, background blockouts, dialogue track + subtitles,
video assembly and Clip Studio handoff folders. Piper, Roblox Studio MCP and the Krita plugin are
implemented but were tested only with stand-ins. See IMPLEMENTATION_STATUS.md for the exact
verification of each piece and NEXT_STEPS.md for the first run on Windows.

**OBS Studio and PhotoStage:** OBS records the Roblox Studio cutscene as it plays and shows finished work in a showcase scene; finished manga/manhwa pages become a motion comic (slides for PhotoStage plus a preview video). See IMPLEMENTATION_STATUS.md and NEXT_STEPS.md 3b.
**Manga and manhwa with AI-drawn characters:** with Krita's AI engine on, the characters are drawn where the posed mannequins stand, on a layer of their own in the pages, Krita and Clip Studio (IMPLEMENTATION_STATUS.md, NEXT_STEPS.md 3c).

**Video maker:** type an idea and get a story, a finished vertical video, a cover and a caption: see STORY_VIDEOS.md.

**Game animations:** Blender actions on an R15 rig can be exported as Roblox animations for your own game: see GAME_ANIMATIONS.md.

Pages: Production desk (Ollama plans, integrations, queue), Characters, Roblox story, Audio,
Manga / Manhwa, Backgrounds.

## Setup

Requirements: Node.js 20+, optional Ollama, and the local applications you intend to use.

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open http://127.0.0.1:3000.

Run the local test suite with `npm run test:unit`, the Python tests with `npm run test:python`, and the TypeScript check with `npm run typecheck`. See NEXT_STEPS.md for what to do on your machine next.

Optional local model check: ensure Ollama is running and the selected model is pulled locally (default model name in the prompt desk: `llama3.2`).

## Data and privacy

Settings, character specifications and production jobs are stored locally under `data/` by default. Set `BLOCKTALES_DATA_DIR` to move them elsewhere. Do not commit local data, credentials, generated media, `.env.local`, or `node_modules`.

## Verification status

CI runs typecheck, 81 TypeScript tests, 66 Python tests and the Next.js build. Real Blender 5.3 + MPFB2 and FFmpeg runs were done in a Linux container (see IMPLEMENTATION_STATUS.md). Nothing has been run on Windows yet, nor with the MakeHuman asset pack, a Piper voice, Roblox Studio, Krita, Clip Studio Paint or Ollama: NEXT_STEPS.md is the checklist for that first real run.
