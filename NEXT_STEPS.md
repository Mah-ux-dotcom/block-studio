# Next steps — first real run on your Windows PC

Updated: 2026-12-16. You already have Blender, MPFB2 and the MakeHuman assets, so start at 1.

## 1. Update and check (5 min)
```powershell
cd block-studio
git pull            # main
npm install
npm run typecheck
npm run test:unit   # expect 44 pass
npm run test:python # expect 31 pass (needs Python on PATH; the PSD test needs numpy)
npm run build
npm run dev         # open http://127.0.0.1:3000
```

## 2. Studios & integrations tab
- **Blender**: full path to `blender.exe` (e.g. `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe`) → Test connection → enable.
- **FFmpeg**: path to `ffmpeg.exe` from a full build (gyan.dev "full") → Test → enable.
- **Piper**: `piper.exe` path + **Voice model** = a downloaded `.onnx` (keep its `.onnx.json` next to it). Free also for monetised videos: `en_US-john`, `en_US-kristin`, `en_US-norman` (public domain), `en_US-joe` (CC0). **Not** `en_US-ryan` (non-commercial). Optional extra voices for girls/women and boys/men → enable.
- **Clip Studio Paint**: optional exe path (only for launching it) → enable for manga/manhwa.
- **Roblox Studio MCP**: leave `cmd.exe /c %LOCALAPPDATA%\Roblox\mcp.bat`; open Studio with a place, then Test → it must list `execute_luau`.
- **Blender → Lettering font**: a comic font file for balloons, e.g. `C:\Windows\Fonts\comicbd.ttf` or a free lettering font such as Comic Neue (`.ttf`).
- **Krita**: path to `krita.exe` (e.g. `C:\Program Files\Krita (x64)\bin\krita.exe`). Pages are built headless with `kritarunner.exe` from the same folder; if your Krita has no kritarunner, set up the bridge plugin from `krita/README.md` and keep Krita open. Optional: **Lettering font family** (e.g. `Comic Neue`).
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
11. **The three productions.** Production desk, built-in director, quality draft, the Mara and Kai prompt, once per mode:
    - **Roblox**: plan = voices, dialogue track, one Blender animation per scene, the finished cut, one Studio cutscene per scene. Check `final/blender/animation.mp4` (vertical 9:16, warm golden light, cuts about every 2 s, big word-by-word captions, smiles on happy lines; avatars walk in, you hear the Piper voices, not a tone; heads stay level; mouths move with the voices, subtitles in sync, a cut per line), and that `final/roblox/Scene1_hallway.luau` runs in Studio: a model `BlockTales_Scene1_hallway` with the set and the cast, `BlockTalesStart` in ServerScriptService and `BlockTalesPlay_…` in StarterPlayerScripts. Press Play: the scenes play one after another with the same acting and cuts as the video. Record it if you want the Roblox-rendered cut.
    - **Manga**: plan ends with pages.compose, krita.compose and handoff.prepare. Check `final/blender/page-01.png` (right-to-left; black ink outlines from Line Art on characters and set; black hair and clothes solid black, hatched shadows, dot tone, focus lines behind close-ups; balloons pointing at the speakers), open `final/krita/page-01.kra` in Krita (balloons and lettering editable), open `final/clip-studio/page-01.psd` in Clip Studio (five layers).
    - Characters in manga/manhwa jobs are built with the comic sculpt: check the V jaw, long neck, dense hair in locks with a fringe, strand eyebrows and lashes in the portrait render.
    - **Manhwa**: the same with a colour vertical strip: cel-shaded characters (flat colour, warm red-brown shadow, bold outlines) over a soft-focus room.
    - Krita: in `final/krita/page-01.kra` you should see the finishing layers (Glow, Light, Colour grade, Warm balance, Sharpen) between Colour and Lines; toggle them to compare. Roblox: `final/krita/cover.png` / `cover.kra`.
    - Clip Studio automation: record an Auto Action once (IMPORT_GUIDE.md, "Automatic finishing"), give it a shortcut, set *Open pages = yes* and the shortcut in Studios & integrations → Clip Studio Paint, run a manga job, and check that the pages open and the action runs on each.
    - In Blender, open `backgrounds/NN-*/scene.blend`: the `BT_Ink_*` Grease Pencil objects are the Line Art; they should draw in the viewport on your GPU and can be edited or baked.
    - Note render times on your PC: the animation uses EEVEE on your iGPU; if the log says it fell back to Cycles, report that.
12. Optional: Production desk with Ollama running, planner = Ollama: “Render a street at dusk from two angles” → plan uses `scene.render`.

## 3b. AI redraw in Krita (optional, the step that redraws the panels)
1. Krita → Settings → Manage Resources → Open Resource Folder; install the **Krita AI Diffusion** plugin from its releases page (github.com/Acly/krita-ai-diffusion), restart Krita.
2. Open its docker (Settings → Dockers → AI Image Generation) → Configure → Connection → *Local managed server* → install. Pick the backend its installer offers for your graphics (DirectML for AMD/Intel graphics, or CPU), the **SD 1.5** workload, and in the optional models tick the **Line art** control model. It downloads several GB.
3. For the comic look, put these into the server's `models` folder (both on huggingface.co, both used in the test run):
   - `checkpoints/`: **MeinaMix V10 baked VAE** (`Meina/MeinaMix`). It is picked automatically; other SD 1.5 anime models work too. SDXL models need more than 16 GB of memory here.
   - `loras/`: **Hyper-SD15-8steps-CFG-lora.safetensors** (`ByteDance/Hyper-SD`): 8 steps per panel instead of 14 to 32. Used automatically when present.
4. Optional: Krita settings here → *Art direction* picks the drawing style (see docs/ART_DIRECTION.md). Empty uses the default for manga or manhwa.
5. Start the server from the plugin and note its URL (usually http://127.0.0.1:8188).
6. BlockTales → Studios & integrations → Krita: AI redraw = on, AI engine URL = that URL (model fields can stay empty: an anime model and a line-art ControlNet are picked by name).
7. Run a manhwa job (draft). The plan shows "Redraw the panels in Krita's AI engine" before the pages. Check the log for seconds per panel, open `final/krita/panels/panel-01.kra` (three layers) and the finished strip. If it is too far from the render, lower Redraw strength (e.g. 0.45); if it still looks 3D, raise it (0.7).

## 4. Send back
- Any failed stage text from the job logs or `character-stage-report.json`.
- The probe report `data/characters/probes/<job>/character-stage-report.json`.
- Screenshots of a build and a page.

## 5. Development after that
1. Fix whatever step 3 finds (most likely: MakeHuman asset names for hair/clothes matching, skin choice, Piper/Roblox specifics).
2. Better hair/clothing choice using the probe catalogue (names → tags).
3. More acting cues: today's expressions, poses and the words that trigger them are in `src/lib/characters/acting.json` and `src/lib/orchestrator/acting.ts`.
4. Whatever item 11 finds in Roblox Studio (lighting, sharpness of the drawn faces, speed on your PC).
5. Sound in the Studio cutscene: upload `audio/dialogue.wav` to Roblox once and paste the asset id into the `VoiceId` attribute of each `BlockTales_…` model.
6. More acting: emotes chosen from the line (laugh, cheer, point), sitting at tables, walking between places.

## Clothes and hair on your PC

With the MakeHuman asset pack installed, the build uses the hair and clothes assets that match the spec's words (for example `short`, `jacket`, `trousers`). When nothing matches, it no longer substitutes an unrelated asset: it builds a simple procedural garment or hairstyle from MPFB's helper geometry and says so in the stage report. If you see "procedural fallback used" in a report on your PC, check the asset names in the MPFB2 asset catalog panel.
