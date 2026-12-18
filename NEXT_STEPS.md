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

## 3b. AI redraw in Krita (optional, the step that redraws the panels)
1. Krita → Settings → Manage Resources → Open Resource Folder; install the **Krita AI Diffusion** plugin from its releases page (github.com/Acly/krita-ai-diffusion), restart Krita.
2. Open its docker (Settings → Dockers → AI Image Generation) → Configure → Connection → *Local managed server* → install. Pick the backend its installer offers for your graphics (DirectML for AMD/Intel graphics, or CPU), the **SD 1.5** workload, and in the optional models tick the **Line art** control model. It downloads several GB.
3. Optional but recommended for the comic look: put an anime/comic SD 1.5 checkpoint (.safetensors) into the server's `models/checkpoints` folder.
4. Start the server from the plugin and note its URL (usually http://127.0.0.1:8188).
5. BlockTales → Studios & integrations → Krita: AI redraw = on, AI engine URL = that URL (model fields can stay empty: an anime model and a line-art ControlNet are picked by name).
6. Run a manhwa job (draft). The plan shows "Redraw the panels in Krita's AI engine" before the pages. Check the log for seconds per panel, open `final/krita/panels/panel-01.kra` (three layers) and the finished strip. If it is too far from the render, lower Redraw strength (e.g. 0.45); if it still looks 3D, raise it (0.7).
7. Panels with two characters say "regional prompts for … and …" in the log: each character's hair and clothes are prompted only inside their own outline. Check that hair colours stay on the right person. If your machine is slow, set *Prompt each character in their own area* = off (faster, but colours can swap again).
8. Skin: characters default to the reference tan (`medium`). Write "fair skin", "olive skin", "dark skin" or "deep skin" in a character's description for another tone. The finishing pass paints each tone with the hard reddish-brown cel shadow. Rebuild characters made before this change (Characters → Build) so their 3D skin matches too.
9. Download `vae-ft-mse-840000-ema-pruned.safetensors` (Hugging Face, stabilityai/sd-vae-ft-mse-original) into the server's `models/vae` folder. The log line "Redrawing … + vae-ft-mse…" confirms it is used; without it white clothes can get lime-green blotches.
10. Wide shots log "N small face(s) … redrawn close up". If a job stops (app closed, PC restarted), open Production queue: the job says *Interrupted*; press **Resume from step N**.
11. Wide shots stay sharp: the set's arches, tiles and trim keep their lines in the finished panel (not a blurred photo). Standing characters' hands hang relaxed, fingers together, thumb along the index finger. Resuming from step 1 still gives the story's panel count (no duplicates).
12. Characters built in manhwa/manga mode are about 8 heads tall with long legs (rebuild older characters to get this). In a wide shot each figure keeps a firm outline and its arm/torso/leg lines; faces far away stay simple. Black clothing shows its folds and shadow shapes instead of a flat black.
13. Close-ups show inked hair strand lines; backgrounds keep the set's clean lines (arches, columns, furniture edges). Run the same job again from the redraw step: the log says "unchanged since an earlier redraw, reused at once" for every panel and the run takes a couple of minutes.

## 3c. Imported backgrounds (sets)
1. Download a scene: a furnished room or building from **Sketchfab** (filter "Downloadable"; many are CC-BY, credit the author), **BlenderKit** (save the scene as a .blend), **Poly Haven** (free CC0 models), CGTrader, or anywhere else. Formats: .blend, .glb/.gltf, .fbx, .obj, .usd, .dae, or a .zip of one.
2. Backgrounds page → *Import a downloaded background*: paste the file path (or the Sketchfab / Poly Haven page link; Sketchfab needs your API token in Studios & integrations → Blender), a name you will use in prompts (e.g. "Mara's apartment") and other words for it ("apartment, flat"). Queue, approve in the Job queue.
3. Check the preview on the Backgrounds page. If the camera spot is odd, the scale wrong (furniture giant or tiny) or it is detected as outdoors, send the preview and the `set.json` from `data/sets/<id>/`; scale and indoor/outdoor can be forced in the import.
4. Prompt with the name: "Mara and Kai talk in Mara's apartment at night. Close-up of Mara smiling. ..." The plan's notes say "Scene: imported set ...". Big scenes (hundreds of thousands of triangles) make the line art and renders slower.

## 3d. Writing prompts the director follows
- Shots: "Wide shot of them both.", "Close-up of Mara.", "Medium shot on Kai." A sentence with a shot word and no speech becomes its own panel, in that place in the story.
- Angles: "from above" / "high angle" / "bird's-eye", "from below" / "low angle".
- Faces: "Kai says angrily", "Mara smiles", "she blushes", "in tears", "shocked", "nervously". The mood goes to the AI redraw as expression tags.
- Dialogue: `Mara: "..."`, `Kai says "..."`, `Kai says quietly "..."`, `"..." asks Kai`; also mutters, sighs, snaps, laughs, calls.
- Places: a built-in location word (cafe, classroom, street...) or the name of an imported set. "That evening / at night / at dusk" sets the time.
The plan lists every direction it read; check it before approving.

## 3e. Writing a whole episode as a script (manhwa, manga or Roblox)
For anything longer than a few panels, write a script; the director recognises it by its headings. One panel or line per line:
```
EPISODE 1: The Release
CAST: Jake - a tall man with short black hair, black suit, white shirt
CAST: Jay - a tall slim man with short black hair, grey suit

SCENE: street outside the prison, dawn          (or INT. OFFICE - NIGHT / EXT. STREET - DAY)
PANEL 1: Wide shot. The gate opens and Jake walks out.
PANEL 2: Close-up of Jake from below, smirking.
JAKE: Took you long enough.
JAY (coldly): "Get in the car."
CAPTION: Tokyo. Three years later.
SFX: CLANG
```
- **CAST** lines describe new characters, or update saved ones. Saved characters only need their name.
- **SCENE** starts a new place. Use a place word (office, street, cafe...) or an imported background's name. Time words (night, dusk, dawn) set the light.
- **PANEL** (also `P3:` or `3.`) describes one panel. Its shot, angle, mood and who it's on come from the same words as in prose ("close-up of Jake", "from below", "smirking"). A wide shot that names several people frames them all.
- **NAME: line**. Write the name in capitals, or use a saved character's name. A mood goes in brackets: `JAY (coldly):`. A line belongs to the panel above it. A line with no panel, or a second line in the same panel, gets its own panel framed on the speaker (one balloon per panel for now).
- **CAPTION** is lettered in a box in the panel's top-left corner; **SFX** in big bold tilted letters, kept off the faces.
- **NAME (thinking): line** is a thought: a soft box with no tail. Balloon tails stop at the edge of the face.
- **CROWD** lines describe extras (`CROWD: Inmate - a man in an orange jumpsuit`). They are built once and copied into a crowd wherever a panel mentions them ("10 guards", "packed inmates"), with a little variety (height, clothes shade, some bald). `INMATES (chanting): JAKE!` letters burst balloons across the panel. Extras are treated as part of the set: no masks, no faces prompted.
- **Poses** for one panel come from its words: "hands raised", "claps" / "hands clapped together", "hands closing in" / "reaches for", "arms crossed", "fists up". Crowds chanting or cheering mix raised arms and raised fists.
- **Camera words:** "overhead" / "top-down" (straight down), "worm's-eye" / "extremely low" (from the floor), "Jake's POV" (through Jake's eyes, onto whoever else the panel names), "speed lines" / "blur" (focus lines on the panel). "Where Jake should be" / "Jake absent" leaves Jake out of that panel only.
- A wide panel that names nobody (a building, an empty corridor, a crowd) uses the location's own establishing camera.
- Every panel is taken as written: no establishing shot is added, and there is no panel limit.
- Built-in prison locations: `prison exterior` (walls, towers, fence), `cell block` (tiers, catwalks), `prison yard`, `cell`.
- Heights can be written in feet and inches (`6 ft 7 in`, `6'2"`). Very tall builds (over MPFB's height slider) are scaled up to the height asked for.

A worked example, The Crew chapter 1 panels 1-10, is in `examples/the-crew-ch1-panels-01-10.txt`.

Then, in the Job queue, **Approve all and run**: the job runs to the end without stopping (destructive steps still ask), which suits an overnight episode. The log ends with the working time per step.

## 3f. Characters shaped onto a downloaded body (base models)

When MPFB's sliders can't reach a design (a hulking giant, a very lean fighter), download a body that looks close
(Sketchfab, CGTrader, BlenderKit, TurboSquid, your own sculpt: .blend, .glb, .gltf, .fbx, .obj, .usd, .dae, a .zip of
one, or a folder) and name it in the character's description:

```
CAST: The Giant - 7 ft 6 in, hulking, dark skin, bald, shirtless, grey pants, base model: brute-bodybuilder
CAST: Jake - 6 ft 7 in, lean, black t-shirt, base body: C:\Models\lean-fighter.fbx
CAST: Mara - body from https://sketchfab.com/3d-models/<name>-<id>
```

A plain name is looked up in `<data>/characters/bases/` (drop downloads there; the name matches the file or folder
name, ignoring case, spaces and dashes). A Sketchfab link uses your Sketchfab API token, as for backgrounds.

What Blender does with it (`blender/base_fit.py`): stands the model up, turns it to face the camera, scales it to the
character's height, picks MPFB's muscle and weight that best match its torso and limb sections (the muscle stays near what the description says: sections alone can't tell muscle from fat), then moves our body's
surface onto the download's (torso, shoulders, arms and legs; within a limit and only where the surfaces face the
same way, smoothed so no lumps or tears appear). The face, hands and feet stay MPFB's, so expressions, fingers, eyes,
clothes fitting, poses and the comic masks all keep working. The build report's `base_fit` stage says how much of the
body was fitted and how close it got.
Best results: a bare or tightly dressed body (clothes on the download count as body), standing in an A- or T-pose
(arms held out are skipped, the torso and legs still fit). The download is used only as a shape; check its licence
allows that for your comic.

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
