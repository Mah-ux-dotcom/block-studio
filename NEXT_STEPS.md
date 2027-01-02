# Next steps — first real run on your Windows PC

Updated: 2026-12-16. You already have Blender, MPFB2 and the MakeHuman assets, so start at 1.

## 1. Update and check (5 min)
```powershell
cd block-studio
git pull            # main
npm install
npm run typecheck
npm run test:unit   # expect 62 pass
npm run test:python # expect 44 pass (needs Python on PATH; the PSD test needs numpy)
npm run build
npm run dev         # open http://127.0.0.1:3000
```

## 2. Studios & integrations tab
- **Blender**: full path to `blender.exe` (e.g. `C:\Program Files\Blender Foundation\Blender 4.5\blender.exe`) → Test connection → enable.
- **FFmpeg**: path to `ffmpeg.exe` from a full build (gyan.dev "full") → Test → enable.
- **Piper**: `piper.exe` path + **Voice model** = a downloaded `.onnx` (keep its `.onnx.json` next to it) → enable.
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

## 3b. OBS Studio and PhotoStage
1. OBS Studio 28 or later → Tools → WebSocket Server Settings → Enable WebSocket server → Show Connect Info → copy the password.
2. In OBS make a scene that captures the Roblox Studio window (Window Capture) and pick MP4 in Settings → Output → Recording.
3. BlockTales → Studios & integrations → OBS Studio: on, address ws://127.0.0.1:4455, the password, Scene to record Roblox Studio = that scene → Test connection (it shows OBS's version and recording folder).
4. Roblox job with Roblox Studio open: after the cutscene is built, the log says "OBS is recording"; press F5 if it asks you to. The recording is in the job's `recordings/` folder and, with one scene, `video/final.mp4` has the voices and subtitles on it.
5. Showcase scene after each job = yes: OBS switches to "BlockTales showcase" playing the result.
6. PhotoStage: on (executable path optional), then a manga job. Open `data/handoff/photostage/blocktales-…`: watch `slideshow.mp4`, then follow `README-PhotoStage.md` to build the same in PhotoStage and add music or narration.

## 3c. AI drawing of the characters in Krita (the step that draws your characters onto the panels)
With mannequins (the default), Krita's AI engine draws each character where its mannequin stands, in its pose,
and blends it into Blender's set; the characters land on their own layer, **Characters (AI)**, in the pages,
the Krita files and the Clip Studio PSD.
1. Krita → Settings → Manage Resources → Open Resource Folder; install the **Krita AI Diffusion** plugin from its releases page (github.com/Acly/krita-ai-diffusion), restart Krita.
2. Open its docker (Settings → Dockers → AI Image Generation) → Configure → Connection → *Local managed server* → install. Pick the backend its installer offers for your graphics (DirectML for AMD/Intel graphics, or CPU), the **SD 1.5** workload, and in the optional control models tick **Pose** (needed: it makes the drawing follow the mannequin) and **Line art**. It downloads several GB.
3. Recommended: an anime/comic SD 1.5 checkpoint (.safetensors) in the server's `models/checkpoints` folder. Tested here: `AnyLoRA_bakedVae_blessed_fp16.safetensors` (Hugging Face, Lykon/AnyLoRA).
4. Start the server from the plugin and note its URL (usually http://127.0.0.1:8188).
5. BlockTales → Studios & integrations → Krita: AI drawing = on, AI engine URL = that URL. Leave Blender → People = mannequin.
6. Run a manhwa job (draft). The plan shows "Draw the characters over the mannequins in Krita's AI engine". The log gives seconds per panel (here, on a 4-core CPU: 4–6 min per panel). Check:
   - `final/krita/page-01.kra`: layer **Characters (AI)** above Lines, an empty **Touch-ups** above it. Hide Characters (AI) to see the set alone.
   - `final/krita/panels/panel-01.kra`: Blender background, lines, Mannequins (hidden), Characters (AI), Touch-ups: refine a face or hand there with the plugin's Refine on a selection.
   - Hair colour and clothes match each character; the same character looks alike from panel to panel (same seed, same tags; not guaranteed).
7. Then a manga job: the characters come out in grey on the screentone page.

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
