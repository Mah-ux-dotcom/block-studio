# Implementation status — prompt-first rebuild

Updated: 2026-12-16

## Product direction

The repository follows the supplied prompt-to-automation specification. The old Roblox story/video editor is not the foundation of this product. Files from that ZIP were retained only where they provide app/runtime scaffolding; old domain features were excluded.

## New implementation files

- src/components/StudioHome.tsx — production desk, workspace modes, quality, prompt input, integrations, queue and logs.
- src/components/CharacterStudio.tsx — CharacterSpec editor and saved-spec browser.
- src/app/characters/page.tsx — character workspace route.
- src/lib/types.ts — new prompt-planning, integration, job and workspace types.
- src/lib/integrations/catalog.ts — integration metadata, mode compatibility and bounded executable/file checks.
- src/lib/integrations/settings.ts — local integration settings persistence.
- src/lib/integrations/blenderDriver.ts — explicit MPFB2 probe driver only.
- src/lib/jobs/store.ts — atomic JSON job persistence.
- src/lib/jobs/driverRegistry.ts — explicit adapter registry.
- src/lib/jobs/worker.ts — single-heavy-job lock, approval, progress, cancellation checks, logs and safe failure for unsupported steps.
- src/lib/orchestrator/planner.ts — Ollama-based plan generation with validation against enabled/mode-compatible studios.
- src/lib/ollama.ts — local Ollama health/model/generation client.
- src/lib/characters/characterSpec.ts — persistent character specification parser; recognizes long red hair and relative revisions.
- src/lib/characters/characterSpec.test.ts — regression tests for long red hair, revisions, and workspace-mode compatibility.
- blender/character_engine.py — Blender/MPFB2 discovery probe (operators, enabled modules, MakeHuman asset-folder scan) and explicit blocked stage report.
- blender/tests/test_asset_scan.py — Python unit tests for the bpy-free asset scanner.
- src/lib/characters/probeCatalog.ts — probe report → asset catalog, and CharacterSpec → asset check (available / approximate / missing).
- src/lib/characters/probeCatalog.test.ts — catalog tests against a hand-written FIXTURE report.
- src/app/api/characters/probe/route.ts — queues a fixed one-step MPFB2 probe job (no Ollama needed; still requires approval).
- src/app/api/characters/catalog/route.ts — latest probe catalog, plus asset check for a given character.
- API routes for integrations, jobs, characters and local status.
- .github/workflows/ci.yml — CI validation for TypeScript, parser tests, Next.js build and Python syntax.

## Preserved/adapted from the ZIP

- Next.js 14 / React 18 project foundation.
- Next.js, TypeScript, Tailwind and PostCSS configuration.
- Tailwind theme and existing global stylesheet.
- Local environment-example concept and gitignore safety rules.
- The root page and shared type file were replaced with the new product's equivalents.
- Package scripts now bind the web server to 127.0.0.1 and include a parser regression test command.

## Excluded from the ZIP

These old features do not serve the prompt-first multi-studio product and were not imported:
- Story/project CRUD editor and old ProjectContext data model.
- Heuristic story-to-scenes parser and old Scenes page.
- Roblox-only Luau templates/generator/export ZIP and Roblox script runner UI.
- Old character profile editor (replaced by CharacterSpec).
- Old environments page and Roblox environment model.
- Old video-only page/API and subtitle/clip workflow.
- Old dashboard/settings navigation and Ollama model hook tied to the previous UI.
- Old project CRUD/export API routes and their project-specific storage/defaults/id helpers.

The original archive inventory remains in SOURCE_MANIFEST.md for traceability; it does not mean excluded files are present in the repository.

## Current functional boundary

- Prompt planning: implemented through local Ollama; requires Ollama running and the selected model downloaded.
- Mode filtering: implemented; disabled/incompatible integrations are not supplied to the planner and are rejected if returned by the model.
- Integration settings: locally persisted; executable tests verify an executable responds, and file tests verify a configured launcher exists. Neither test proves a live studio session.
- CharacterSpec (2026-12-16 fixes): “short hair”/“short legs” no longer change body height; revisions such as “taller”, “a bit shorter”, “older”, “more muscular”, “heavier” adjust the existing spec; a new garment colour replaces the old one; “no glasses / remove the beard / without jacket” removes items.
- Probe catalog: implemented and tested against a fixture report only. The asset-folder layout and MPFB2 LocationService calls are UNVERIFIED until a real probe runs.
- CharacterSpec: implemented as a rule-based parser for gender, age, race descriptors, body proportions, height/weight, skin tone, hair, facial hair and clothing. Tests cover “long red hair”, relative revisions, macro descriptors and workspace mode filtering; CI on main passed on 2026-11-22.
- Job persistence: implemented with atomic JSON writes.
- Queue: plan approval, per-step approval pauses, retry, cancel, progress/log display and a lock file enforcing one heavy worker at a time are implemented.
- Blender: only an explicit MPFB2 installation probe is registered. It invokes Blender headlessly and requires a positive stage report.
- MPFB2 character build: not implemented. Probe discovery must be run on the user's installed Blender/MPFB2 build before mapping macro/target/rig/asset signatures.
- Roblox Studio MCP, Krita, Piper, Clip Studio handoff, general Blender scenes/renders: catalogued but no execution adapters are registered yet. Unsupported work fails safely.
- Approval checkpoints: whole-plan approval and per-step pauses for steps marked by the plan are implemented.
- Retry: creates a fresh approval-waiting job from the original plan; it does not resume a partially completed external application state.

## First-run verification checklist

1. Install Node.js 20+ and run npm install.
2. Run npm run typecheck.
3. Run npm run test:unit (15 tests) and npm run test:python (2 tests).
4. Run npm run build.
5. Start with npm run dev; verify it listens on loopback at 127.0.0.1:3000.
6. Start Ollama locally, pull a model, check /api/status, and create a sample plan.
7. Verify disabled integrations are omitted for Manga/Manhwa/Roblox modes as appropriate.
8. Save integration settings and restart the app; verify they persist under data/settings.json.
9. Create a character with “long red hair”; verify the saved spec has hair.length = long and hair.color = red.
10. Install Blender + MPFB2 + MakeHuman assets, configure Blender path, click “Queue MPFB2 probe” on /characters, approve it on the Production Desk. Inspect data/characters/probes/<job>/character-stage-report.json and the catalog panel (asset counts should be non-zero).
11. Do not attempt full character generation or other studio execution until corresponding adapters are implemented and verified.

## Not verified yet

Verified in a Linux container on 2026-12-16: typecheck, 15 TypeScript tests, 2 Python tests, next build, and an API smoke test (character save → probe job fails honestly with “spawn blender ENOENT” when Blender is absent → catalog endpoint with a fixture report).

Still not verified (nothing below is claimed): Windows app launch, a real Blender/MPFB2 probe, MakeHuman asset-folder layout, Roblox MCP session, Krita automation, Piper synthesis, FFmpeg output.
