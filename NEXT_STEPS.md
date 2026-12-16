# Next steps — first real run on your Windows PC

Updated: 2026-12-16. You already have Blender, MPFB2 and the MakeHuman assets, so start at 1.

## 1. Update and check (5 min)
```powershell
cd block-studio
git pull            # main
npm install
npm run typecheck
npm run test:unit   # expect 27 pass
npm run test:python # expect 8 pass (needs Python on PATH; skip if you don't have it)
npm run build
npm run dev         # open http://127.0.0.1:3000
```

## 2. Studios & integrations tab
- **Blender**: full path to `blender.exe` (e.g. `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe`) → Test connection → enable.
- **FFmpeg**: path to `ffmpeg.exe` from a full build (gyan.dev "full") → Test → enable.
- **Piper**: `piper.exe` path + **Voice model** = a downloaded `.onnx` (keep its `.onnx.json` next to it) → enable.
- **Clip Studio Paint**: optional exe path (only for launching it) → enable for manga/manhwa.
- **Roblox Studio MCP**: leave `cmd.exe /c %LOCALAPPDATA%\Roblox\mcp.bat`; open Studio with a place, then Test → it must list `execute_luau`.
- **Krita** (optional): follow `krita/README.md`, then enable.
- Press **Save local settings**.

## 3. First-run checklist (tick each; note anything that fails)
1. Characters → **Queue MPFB2 probe** → Job queue → Approve. Report shows MPFB2 enabled and non-zero hair/eyes/clothes counts.
2. Characters → create “A 27 years old woman, 1.68m, long black hair, light skin, red jacket” → **Queue character build** (quality draft) → approve.
   - Renders show eyes, eyebrows, hair and a jacket-like garment; height in report ≈ 1.68 m.
   - `.blend` opens in Blender with the rig; `.fbx` imports.
   - Note every `partial`/`failed` stage message.
3. Repeat with skin = `mpfb` (uses a MakeHuman skin texture) and pose = `walking`.
4. Manga page → 4 panels → tick pages + Clip Studio handoff → approve. Open the handoff folder and follow IMPORT_GUIDE.md once in Clip Studio.
5. Backgrounds → street / night → approve.
6. Audio page → default script → approve. Listen to `dialogue.wav`; check the `.srt` lines up.
7. Roblox story page with Studio open → approve. In Studio: folder `BlockTales_Scene1`, camera marker, dialogue values.
8. Record 10 s of Studio (Win+Alt+R), then Audio page with that recording path → check `final.mp4`.
9. Production desk, planner = built-in director, mode custom, quality draft. Paste the example from the prompt box (Mara and Kai in the school hallway, then the cafe). Check the plan lists 2 character builds, 2 location shoots, voices and the dialogue track; approve and look at the `shots` outputs.
10. Same prompt in manga mode: the plan adds pages and the Clip Studio handoff; the builds are reused.
11. Optional: Production desk with Ollama running, planner = Ollama: “Render a street at dusk from two angles” → plan uses `scene.render`.

## 4. Send back
- Any failed stage text from the job logs or `character-stage-report.json`.
- The probe report `data/characters/probes/<job>/character-stage-report.json`.
- Screenshots of a build and a page.

## 5. Development after that
1. Fix whatever step 3 finds (most likely: MakeHuman asset names for hair/clothes matching, skin choice, Piper/Roblox specifics).
2. Better hair/clothing choice using the probe catalogue (names → tags).
3. Facial expressions (MPFB face targets) and more poses.
4. Screentone pass for manga tone layers.
5. Roblox: camera path animation + dialogue playback script inside the place.

## Clothes and hair on your PC

With the MakeHuman asset pack installed, the build uses the hair and clothes assets that match the spec's words (for example `short`, `jacket`, `trousers`). When nothing matches, it no longer substitutes an unrelated asset: it builds a simple procedural garment or hairstyle from MPFB's helper geometry and says so in the stage report. If you see "procedural fallback used" in a report on your PC, check the asset names in the MPFB2 asset catalog panel.
