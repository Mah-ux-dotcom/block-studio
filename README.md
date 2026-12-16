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
- A real Blender adapter for an explicit MPFB2 installation probe; it runs Blender headlessly and checks the generated stage report.
- CharacterSpec parser and local character-spec persistence.
- MPFB2 Blender probe script that inspects the installed Blender/MPFB2 environment and scans MakeHuman asset folders without assuming unknown operator signatures.
- Character page: one-click probe queueing and an asset catalog panel that marks each spec requirement available / approximate / missing.

## Important implementation boundary

**Planning and queue infrastructure are implemented; general production execution is still incomplete.** Plans are saved awaiting approval. Approval starts the persistent single-worker runner. The only registered driver is a narrow Blender MPFB2 installation probe; it does not build characters or scenes. Unsupported steps fail safely without launching an external application. Roblox MCP, Krita, Piper, Clip Studio handoff automation, and general Blender scene/character drivers are not yet registered.

The MPFB2 script currently performs probe/discovery only. It does not yet create a character. The CharacterSpec parser includes regression tests for the reported “long red hair” case, but those tests have not yet been run in this environment. The exact MPFB2 operator signatures, extension import path, target names, rig/asset calls, and Blender API calls must be mapped from a real installation before build operations are enabled.

Clip Studio Paint has no public scripting API: only handoff preparation and optional launch are planned. Krita requires its Python companion plugin. Roblox Studio MCP requires a live server/session test. Piper and FFmpeg require local executables and real output tests.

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

Repository changes have been committed. A GitHub Actions workflow now attempts typecheck, CharacterSpec regression tests, Next.js build, and Python syntax validation on pushes; its first run has not yet been verified here. No Windows machine, Blender/MPFB2 installation, Roblox Studio MCP session, Krita, Piper, or FFmpeg runtime has been tested in this environment. Run the first-run checklist after installing dependencies and local tools. Do not treat an executable presence test as proof of a complete studio integration.
