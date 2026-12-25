# Next steps — first real run on your Windows PC

Updated: 2026-12-25. You already have Blender, so start at 1. MPFB2 is no longer needed to build characters.

## 1. Update and check (5 min)
```powershell
cd block-studio
git pull            # main
npm install
npm run typecheck
npm run test:unit   # expect 87 pass
npm run test:python # expect 67 pass (needs Python on PATH; tests that need numpy are skipped without it)
npm run build
npm run dev         # open http://127.0.0.1:3000
```

## 2. Studios & integrations tab
- **Blender**: full path to `blender.exe` (e.g. `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe`) → Test connection → enable.
- **FFmpeg**: path to `ffmpeg.exe` from a full build (gyan.dev "full") → Test → enable.
- **Piper**: `piper.exe` path + **Voice model** = a downloaded `.onnx` (keep its `.onnx.json` next to it) → enable.
- **Clip Studio Paint**: optional exe path (only for launching it) → enable for manga/manhwa.
- **Procreate (iPad)**: set **Folder shared with your iPad** to a folder that syncs to the iPad's Files app (e.g. iCloud Drive) → Test folder → enable. Run a manga or manhwa job, then in Procreate: Gallery → Import → the page PSD. Check that the layers, their names and the Multiply lines arrive.
- **Roblox Studio MCP**: leave `cmd.exe /c %LOCALAPPDATA%\Roblox\mcp.bat`; open Studio with a place, then Test → it must list `execute_luau`.
- **Blender → Lettering font**: a comic font file for balloons, e.g. `C:\Windows\Fonts\comicbd.ttf` or a free lettering font such as Comic Neue (`.ttf`).
- **Krita**: path to `krita.exe` (e.g. `C:\Program Files\Krita (x64)\bin\krita.exe`). Pages are built headless with `kritarunner.exe` from the same folder; if your Krita has no kritarunner, set up the bridge plugin from `krita/README.md` and keep Krita open. Optional: **Lettering font family** (e.g. `Comic Neue`).
- **Krita's AI (draws the panels)**: in Krita install the *Krita AI Diffusion* plugin (github.com/Acly/krita-ai-diffusion) and let it install its local server with SD 1.5 and the line-art ControlNet, plus an anime or comic checkpoint. Keep Krita open while a manga/manhwa job runs. It is used automatically; set Krita → AI redraw = `off` to skip it. A graphics card with 6 GB or more is strongly advised: without one, each picture takes minutes.
- Press **Save local settings**.

## 3. First-run checklist (tick each; note anything that fails)
1. (Optional, only for the older MPFB2 builds) Characters → **Queue MPFB2 probe** → Job queue → Approve.
2. Characters → create “A 27 years old woman, 1.68m, long black hair, light skin, red jacket” → **Queue character build** (quality draft) → approve.
   - Renders show eyes, eyebrows, hair and a jacket-like garment; height in report ≈ 1.68 m.
   - `.blend` opens in Blender with the rig; `.fbx` imports.
   - Note every `partial`/`failed` stage message.
3. Describe a face in words (sharp jaw, narrow green eyes, messy silver hair, ripped abs) and build again. The three face views are kept in `data/characters/faces/<id>/`.
4. Manga page → 4 panels → tick pages + Clip Studio handoff → approve. Open the handoff folder and follow IMPORT_GUIDE.md once in Clip Studio.
5. Backgrounds → street / night → approve.
6. Audio page → default script → approve. Listen to `dialogue.wav`; check the `.srt` lines up.
7. Roblox story page with Studio open → approve. In Studio: folder `BlockTales_Scene1`, camera marker, dialogue values.
8. Record 10 s of Studio (Win+Alt+R), then Audio page with that recording path → check `final.mp4`.
9. Production desk, planner = built-in director, mode custom, quality draft. Paste the example from the prompt box (Mara and Kai in the school hallway, then the cafe). Check the plan lists 2 character builds, 2 location shoots, voices and the dialogue track; approve and look at the `shots` outputs.
10. Same prompt in manga mode: the plan adds pages and the Clip Studio handoff; the builds are reused.
11. **The three productions.** Production desk, built-in director, quality draft, the Mara and Kai prompt, once per mode:
    - **Roblox**: plan = voices, dialogue track, one Blender animation per scene, the finished cut, one Studio cutscene per scene. Check `final/blender/animation.mp4` (vertical 9:16, warm golden light, cuts about every 2 s, big word-by-word captions, smiles on happy lines; avatars walk in, you hear the Piper voices, not a tone; heads stay level; mouths move with the voices, subtitles in sync, a cut per line) and that `final/roblox/Scene1_hallway.luau` runs in Studio: folder `BlockTales_Scene1_hallway` with the set and two rigs, `BlockTalesActors_…` in ServerScriptService and `BlockTalesCamera_…` in StarterPlayerScripts. Press Play: they walk in, bubbles appear, the camera cuts. Record it if you want the Roblox-rendered cut.
    - **Manga**: plan ends with pages.compose, krita.compose and handoff.prepare. Check `final/blender/page-01.png` (right-to-left; black ink outlines from Line Art on characters and set; black hair and clothes solid black, hatched shadows, dot tone, focus lines behind close-ups; balloons pointing at the speakers), open `final/krita/page-01.kra` in Krita (balloons and lettering editable), open `final/clip-studio/page-01.psd` in Clip Studio (five layers).
    - Characters in manga/manhwa jobs are built with the comic sculpt: check the V jaw, long neck, dense hair in locks with a fringe, strand eyebrows and lashes in the portrait render.
    - **Manhwa**: the same with a colour vertical strip: cel-shaded characters (flat colour, warm red-brown shadow, bold outlines) over a soft-focus room.
    - Krita: in `final/krita/page-01.kra` you should see the finishing layers (Glow, Light, Colour grade, Warm balance, Sharpen) between Colour and Lines; toggle them to compare. Roblox: `final/krita/cover.png` / `cover.kra`.
    - Clip Studio automation: record an Auto Action once (IMPORT_GUIDE.md, "Automatic finishing"), give it a shortcut, set *Open pages = yes* and the shortcut in Studios & integrations → Clip Studio Paint, run a manga job, and check that the pages open and the action runs on each.
    - In Blender, open `backgrounds/NN-*/scene.blend`: the `BT_Ink_*` Grease Pencil objects are the Line Art; they should draw in the viewport on your GPU and can be edited or baked.
    - Note render times on your PC: the animation uses EEVEE on your iGPU; if the log says it fell back to Cycles, report that.
12. Optional: Production desk with Ollama running, planner = Ollama: “Render a street at dusk from two angles” → plan uses `scene.render`.

## 3a. First real test of game animations in Roblox Studio
Not tested in real Studio yet, so do this before building on it (details: GAME_ANIMATIONS.md).
1. Roblox page → Game animations → leave the file empty → queue → approve.
2. Studio, Baseplate → right-click ReplicatedStorage → Insert from File → `BlockTalesAnimations.rbxmx`.
3. Copy `UseForPlayers` into StarterPlayer → StarterCharacterScripts and press Play (R15 avatar): stand, walk, jump.
4. Then try the automatic import: Integrations → Roblox Studio MCP → Test connection, and run the job again with
   *Import into the open Roblox Studio place* ticked. If it fails, copy the job log.

## 3a. Story videos on your PC
1. ★ Story video → *Use the example story* → *Preview the pictures first*. You should get nine pictures.
2. Quality *Draft* → *Make my video*. Listen for the narrator, the music and the rain in the storm.
3. If it stops, send the message shown on the page. The job log says whether Blender used EEVEE (graphics card) or Cycles.

## 3b. AI redraw in Krita (optional, the step that redraws the panels)
1. Krita → Settings → Manage Resources → Open Resource Folder; install the **Krita AI Diffusion** plugin from its releases page (github.com/Acly/krita-ai-diffusion), restart Krita.
2. Open its docker (Settings → Dockers → AI Image Generation) → Configure → Connection → *Local managed server* → install. Pick the backend its installer offers for your graphics (DirectML for AMD/Intel graphics, or CPU), the **SD 1.5** workload, and in the optional models tick the **Line art** control model. It downloads several GB.
3. Optional but recommended for the comic look: put an anime/comic SD 1.5 checkpoint (.safetensors) into the server's `models/checkpoints` folder.
4. Start the server from the plugin and note its URL (usually http://127.0.0.1:8188).
5. BlockTales → Studios & integrations → Krita: AI redraw = on, AI engine URL = that URL (model fields can stay empty: an anime model and a line-art ControlNet are picked by name).
6. Run a manhwa job (draft). The plan shows "Redraw the panels in Krita's AI engine" before the pages. Check the log for seconds per panel, open `final/krita/panels/panel-01.kra` (three layers) and the finished strip. If it is too far from the render, lower Redraw strength (e.g. 0.45); if it still looks 3D, raise it (0.7).

## 4. Send back
- Any failed stage text from the job logs or `character-stage-report.json`.
- The probe report `data/characters/probes/<job>/character-stage-report.json`.
- Screenshots of a build and a page.

## 5. Development after that
1. Fix whatever step 3 finds (most likely: MakeHuman asset names for hair/clothes matching, skin choice, Piper/Roblox specifics).
2. Better hair/clothing choice using the probe catalogue (names → tags).
3. Facial expressions (MPFB face targets) and more poses.
4. Whatever item 11 finds in Roblox Studio (rig creation, animation ids, camera timing).
5. Sound in the Studio cutscene once you upload the Piper lines as Roblox audio (ids into the actor script).
6. More acting: emotes chosen from the line (laugh, cheer, point), sitting at tables, walking between places.

## Clothes and hair on your PC

With the MakeHuman asset pack installed, the build uses the hair and clothes assets that match the spec's words (for example `short`, `jacket`, `trousers`). When nothing matches, it no longer substitutes an unrelated asset: it builds a simple procedural garment or hairstyle from MPFB's helper geometry and says so in the stage report. If you see "procedural fallback used" in a report on your PC, check the asset names in the MPFB2 asset catalog panel.
