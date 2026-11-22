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
- Persistent JSON production-plan records and a visible queue.
- CharacterSpec parser and local character-spec persistence.
- MPFB2 Blender probe script that inspects the installed Blender/MPFB2 environment without assuming unknown operator signatures.

## Important implementation boundary

**Planning is implemented; production execution is not yet enabled.** Jobs are saved in an approval-waiting state. The approval endpoint deliberately refuses execution until real integration drivers and the single-worker executor are implemented and verified. No application is launched by creating a plan.

The MPFB2 script currently performs probe/discovery only. It does not yet create a character. The exact MPFB2 operator signatures, extension import path, target names, rig/asset calls, and Blender API calls must be mapped from a real installation before build operations are enabled.

Clip Studio Paint has no public scripting API: only handoff preparation and optional launch are planned. Krita requires its Python companion plugin. Roblox Studio MCP requires a live server/session test. Piper and FFmpeg require local executables and real output tests.

## Setup

Requirements: Node.js 20+, optional Ollama, and the local applications you intend to use.

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open http://localhost:3000.

Optional local model check: ensure Ollama is running and the selected model is pulled locally (default model name in the prompt desk: `llama3.2`).

## Data and privacy

Settings, character specifications and production jobs are stored locally under `data/` by default. Set `BLOCKTALES_DATA_DIR` to move them elsewhere. Do not commit local data, credentials, generated media, `.env.local`, or `node_modules`.

## Verification status

Repository changes have been committed, but no Windows machine, Blender/MPFB2 installation, Roblox Studio MCP session, Krita, Piper, or FFmpeg runtime has been tested in this environment. Run the first-run checklist after installing dependencies and local tools. Do not treat an executable presence test as proof of a complete studio integration.
