# BlockTales Studio

Private, local-first creative production automation workspace.

## Imported source snapshot

The uploaded archive `blocktales-studio(1).zip` was inspected on 2026-11-22.

- Archive SHA-256: `74024dcbaefa3e0c4e3a9e6b4783a9dc0b7c2ab0673bb76ee748d3f233fad36a`
- 47 ZIP entries (46 files plus directory metadata)
- Project root in archive: `blocktales-studio/`
- Next.js 14.2.15, React 18.3.1, TypeScript 5.5.4
- No MPFB/character engine files are present in this archive.
- This is the Part 1 Roblox filmmaking MVP, not the broader prompt-to-automation system described in the current project brief.

## Current verified scope from source documentation

The source README describes project/story/character/environment editing, heuristic scene breakdown, Roblox Luau export, subtitle generation, and FFmpeg video processing. It explicitly says the application has not been run end-to-end by its author; the UI, API routes, FFmpeg call, and Roblox Lua were not verified in a real environment.

## Important gaps against the current brief

- No MPFB2 engine or CharacterSpec parser is included in this archive.
- No persistent job queue/orchestrator.
- No Roblox Studio MCP connection.
- No Krita automation integration.
- No Piper integration.
- No integration test harness or real-app verification.

These are not represented as implemented.

## Source archive contents

The uploaded ZIP contains the project under `blocktales-studio/`. The source tree is being imported separately; this repository note records the audit baseline and must not be mistaken for a completed source import.

## Safety and local configuration

Do not commit `.env.local`, API keys, local user data, generated renders, or `node_modules`. Use `.env.example` for documented configuration placeholders.
