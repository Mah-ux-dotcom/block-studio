# Imported source archive manifest

Archive: `blocktales-studio(1).zip`  
SHA-256: `74024dcbaefa3e0c4e3a9e6b4783a9dc0b7c2ab0673bb76ee748d3f233fad36a`  
Archive entries: 47 (including directory metadata)  
Uncompressed file bytes: 157,173  
Archive project root: `blocktales-studio/`

## Files in the archive

```
next.config.mjs
tailwind.config.ts
README.md
.gitignore
package.json
.env.example
tsconfig.json
postcss.config.mjs
src/components/ProjectContext.tsx
src/components/ListLayout.tsx
src/components/nav.ts
src/components/ui.tsx
src/components/StudioShell.tsx
src/components/useOllamaModel.ts
src/components/pages/Dashboard.tsx
src/components/pages/ScenesPage.tsx
src/components/pages/VideoPage.tsx
src/components/pages/SettingsPage.tsx
src/components/pages/StoryPage.tsx
src/components/pages/ProjectsPage.tsx
src/components/pages/EnvironmentsPage.tsx
src/components/pages/CharactersPage.tsx
src/app/globals.css
src/app/page.tsx
src/app/layout.tsx
src/app/api/ai/route.ts
src/app/api/projects/route.ts
src/app/api/projects/[id]/route.ts
src/app/api/exports/route.ts
src/app/api/exports/[file]/route.ts
src/app/api/status/route.ts
src/app/api/video/route.ts
src/lib/ollama.ts
src/lib/srt.ts
src/lib/sceneParser.ts
src/lib/luaTemplates.ts
src/lib/storage.ts
src/lib/id.ts
src/lib/http.ts
src/lib/defaults.ts
src/lib/ffmpeg.ts
src/lib/download.ts
src/lib/shots.ts
src/lib/zip.ts
src/lib/luaGenerator.ts
src/lib/types.ts
data/.gitkeep
```

## Audit note

This archive contains the Part 1 Roblox filmmaking MVP. It does **not** contain `blender/character_engine.py`, `characterSpec.ts`, MPFB2 integration, a central job queue, Roblox MCP integration, Krita automation, or Piper integration. The original README states that the Next.js UI/API, FFmpeg call, and Roblox Lua had not been verified end-to-end by the archive author.

The file list is a source inventory, not proof that the source files have been committed or executed. Keep this distinction explicit until the source tree import and build checks are complete.
