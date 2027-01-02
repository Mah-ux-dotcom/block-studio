# Implementation status

Updated: 2026-12-28. "Run" means the code was executed; anything else is labelled.

## How it was tested

In a Linux container: **Blender 5.3.1** (the official `bpy` Python module) with **MPFB2 installed as
a real Blender extension** from the MPFB2 source (Dec 2026), **FFmpeg 6.1**, Node 22. The app was
started and every workflow below was driven through its HTTP API and job queue, approving each
checkpoint. Not available in the container: Windows, the MakeHuman system asset pack, a Piper voice
model, Roblox Studio, Clip Studio Paint and Ollama (their download hosts are blocked here). Krita 5.2.2
(Linux) was installed for the Krita steps and run headless with `kritarunner`.

## OBS Studio and PhotoStage, 2026-12-28

**OBS Studio** (Studios & integrations → OBS Studio; address and password of OBS's built-in WebSocket server, OBS 28+):
- `obs.record`: starts OBS's recording, waits, stops it and copies the file into the job (`recordings/`). In Roblox jobs
  the director adds one per scene after `roblox.buildCutscene` (Record the Roblox cutscene = yes, the default), long
  enough for its lines; it presses Play in Roblox Studio through Studio's MCP server when that offers a play tool
  (otherwise the log asks you to press F5), and with one scene `video.assemble` adds the voices and subtitles to the
  recording (`params.recording`).
- `obs.showcase`: a scene "BlockTales showcase" playing the job's finished video, or its pages as a slideshow, fitted to
  the canvas (Showcase scene after each job = yes adds it at the end of every job).
- `obs.status`; the settings page's Test connection logs in and reports OBS's version and recording folder.
- **Run for real** against OBS Studio 30.0.2 (WebSocket 5.3.4) on this Linux container (virtual display): password login
  (a wrong password is reported as such), showcase scene with a job's video, a 12 s recording copied into the job, through
  the app's job queue. **Not run:** pressing Play in Roblox Studio (no Roblox Studio on Linux), OBS on Windows.

**PhotoStage** (NCH; it has no scripting interface, so BlockTales prepares the project):
- `photostage.prepare` after the pages: the finished pages cut into slides in reading order (each page, then its panels;
  or one per page), timed from the lettering (2.5 s + about 3.5 words a second), numbered so PhotoStage keeps the order,
  `slides.txt` with the times and lettering, `dialogue.wav` when there is one, a guide, and with FFmpeg the same sequence as
  a 1920×1080 preview video (slow push-in, fades through white, `slideshow.mp4`). Optionally opens PhotoStage with the slides.
- **Run** through the app on a manga job: 7 slides, a 23 s preview made in 20 s. **Not run:** PhotoStage itself (Windows);
  opening it with the slides as arguments is untested.

## AI draws the characters over the mannequins, 2026-12-28

New: with Krita → AI drawing = on and the default mannequins, `krita.redraw` draws each character where its mannequin
stands. Per shot, Blender now writes for every figure a mask (where it shows, cut by the set) and its pose as an
OpenPose picture (`blender/pose_logic.py`: joints from the mannequin's bones, eyes, nose and ears from its head, the
far side of the face left out). Per figure, the panel around it is enlarged to the model's size, the mannequin's area
(grown for hair and clothes) is painted anew from the character's looks (hair colour and garments weighted; clothes
out of frame left out of close-ups) following the pose (OpenPose ControlNet), and blended back. Only what the model
actually drew is kept (where its picture differs from the set, plus the mannequin's outline), so Blender's set stays
as it was. Characters are drawn one after another, each with its own looks and a seed of its own. ComfyUI's built-in
nodes only, so it runs on the server the Krita AI Diffusion plugin installs. The characters come out on a transparent
layer: **Characters (AI)** with an empty **Touch-ups** above it in the composed pages, Krita's pages and the Clip Studio
PSD; per panel a `.kra` (Blender background, lines, Mannequins hidden, Characters (AI), Touch-ups) and
`3-characters.png` in the handoff folder.

**Run for real** (first time with a real AI engine): ComfyUI on this container's CPU (4 cores, no GPU) with
AnyLoRA (`AnyLoRA_bakedVae_blessed_fp16.safetensors`, an anime SD 1.5 model) and `control_v11p_sd15_openpose_fp16`, both
from Hugging Face. Through the app, one prompt each, draft:
- Manhwa (job 5858ef51, 38 min): 7 figures in 5 panels, 4.5–6 min per panel; strip, Krita page and PSD with the
  Characters (AI) layer. That run showed pale cut-out halos around every figure (the repainted wall, and edge colours
  darkened twice); fixed and checked again on two panels.
- Manga (job e2886b0b, 31 min after the fix): the same, in grey on the screentone pages, 3.8–4.5 min per panel.

Seen: Mara has long red hair and a white t-shirt, Kai short black hair and a black hoodie, in every panel; they stand
where the mannequins stood, in their poses. **Limits:** faces and outfits vary from panel to panel (same tags and seed,
no reference image); figures in wide shots are small, so faces there are rough; a figure can come out turned away
(OpenPose cannot tell front from back well); a few soft or see-through spots at the edges of legs and at the bottom of
close-ups; on manga pages the characters are smooth grey, not inked with dot tone like the set. Not tested: Windows,
a graphics card, the Krita AI Diffusion plugin's own server (the same ComfyUI, installed by hand here), Clip Studio.

## Manga + manhwa rerun, 2026-12-28

Run through the app (production desk, built-in director, quality draft, the Mara and Kai example prompt, whole plan approved)
on Blender 5.3.1 (`bpy`) with MPFB2 installed as an extension from source, FFmpeg 6.1 and **Krita 5.2.2 headless
(`kritarunner`)**, with the default mannequin figures.

- Manga (job 8b37cdfc, 4 min 35 s): hallway (3 shots) and cafe at night (2 shots), two right-to-left pages, two Krita `.kra`
  pages (Ink crisp, Sharpen, editable balloons and lettering), two layered PSDs and the Clip Studio handoff folder.
- Manhwa (job cc9fcc29, 6 min 45 s): the same shots as one 800 × 4060 px colour strip, its Krita page (Glow, Light,
  Colour grade, Warm balance, Sharpen) and a layered PSD.
- **The mannequin layers now ran in Krita:** both `.kra` files and both PSDs have *Mannequins (hide when done)* above the lines
  and an empty *Draw characters here*; the handoff folders have `4-mannequin.png` per panel.
- Seen on the pages: balloons point at the speaker and follow the reading order. The manhwa strip has no panel borders
  (by design: `border = 0` for manhwa).
- **Fixed after the run, then rerun through the app (manga job a718ab5e, manhwa job 6eb9a621, both succeeded):**
  - Close-ups showed the speaker's head turned well away from the camera: the camera leaned only 60 % toward the face and
    the shot's ±15° swing then pushed it to the side of the head. Close-ups now sit in front of the face, turned at most 25°
    toward the location's open side (`blender/shot_logic.py`, unit-tested): a three-quarter view.
  - A round patch of dot tone on the hallway lockers (and a round pool of white on the café brick): the set's ink plan was a
    cut on brightness, and the smooth falloff of the lamps crossed it. The set's level now follows each surface's own colour,
    and only surfaces in real shadow that also read dark go one level darker (`npr_logic.background_levels`, unit-tested).
    Walls, lockers and brick are now one even tone; the café at night carries more tone than before.
- Not tested: Windows, Clip Studio Paint itself, the Krita bridge plugin, the AI redraw, a lettering font (Blender's built-in
  font was used).

## Video maker, 2026-12-26

The `/story` page now goes from an idea to a post: AI story writer, choice of first line, ready-made stories, saved characters,
halos/capes/wings and effects, a silent option, a cover picture, and a caption with hashtags. Run in a browser on Linux: writing
a story, picking a ready-made one, saving a character, starting a preview. All six ready-made stories were rendered as pictures
and looked at; one was made into a complete silent draft video with its cover. The writer was run with a real Llama 3.2 3B model
behind a stand-in for Ollama's web address; **Ollama itself, Windows and a real graphics card were not tested**. Stories from such
a small model are first drafts and often need editing.

"In this town…" stories: a new place (the whole town from above, with moving traffic and people), strangers for the opening, a
story shape for the AI writer and faster cuts. Checked with unit tests and rendered pictures of every scene of one story. The
shape was tried once with a real Llama 3.2 3B: it kept the order (rule, strangers, storyteller, clues, twist), but the twist made
little sense, so expect to rewrite the ending or use a bigger model.

## Story videos, 2026-12-25

New page `/story` (see STORY_VIDEOS.md) with the actions `story.render` and `story.assemble`. Run from the page in a
browser on Linux: preview pictures, cancel, and a complete nine-line video with a real Piper voice. All 12 places were
rendered. Every place was also checked without rendering for furniture or trees blocking the camera (standing, walking,
running and hugging, all camera angles); left over: a table or door edge can cover part of the pet when it is alone in the
living room or kitchen.

Not tested: Windows, and EEVEE on a real graphics card (only a few stills on a software driver).

Limits: the storyboard comes from matching words, pets are always a puppy, mouths do not move, one narrator voice.

## Roblox + Blender rerun, 2026-12-25

Run through the app on Blender 5.3.1, FFmpeg 6.1 and **real Piper voices** (lessac, ryan). Roblox Studio was
replaced by `src/lib/integrations/testdata/lune-studio.luau`: it runs the generated Luau in Lune 0.11.2 against
Roblox's class and property database and saves a `.rbxl`. **It is not Roblox Studio**: nothing here has been
played, rendered or simulated by Roblox yet.

New: `animation.export` and `roblox.importAnimations` turn Blender actions into Roblox KeyframeSequences
(see GAME_ANIMATIONS.md). Checked by rebuilding all 15 body parts from the saved place and from the `.rbxmx`
at every frame of the nine starter clips: at most 0.03 studs from Blender (5,220 positions).

Found and fixed:
- Blender animations never reached Roblox: the cutscene only used Roblox's stock walk and idle.
- `Mara: Hello` lines without quotation marks were dropped, which gave a silent video.
- Without a working GPU driver EEVEE crashes Blender, so the Cycles fallback never ran. The app now restarts it.
- Knees bent backwards in the video's walk-in.
- `execute_luau` was called without `datamodel_type`. It is now sent when the server's schema has it.

## The three finished productions (one prompt each)

| Mode | What one prompt produces | Where it lands in the job folder |
|---|---|---|
| **Roblox** | Voices (Piper) → dialogue track → per scene a **Roblox-style animation rendered by Blender** (blocky R15-style avatars dressed from each character, walk-ins, idle, talking mouths, head turns, gestures, blinking, camera cuts per line) → **finished MP4** with the voices and burned-in subtitles → per scene a **Roblox Studio cutscene** (set, coloured R15 rigs, actor and camera scripts with the same shot list) | `final/blender/animation.mp4`, `final/roblox/*.luau` |
| **Manga** | MPFB characters → shots per scene with line art and an **ink plan** (solid blacks, hatched shadows, dot tone, focus lines behind close-ups) → **Blender page composer**: right-to-left pages inked at print resolution, frames, balloons with tails on the speaker, lettering → **Krita** pages with editable balloons and lettering → **Clip Studio** layered PSD pages | `final/blender/page-NN.png`, `final/krita/page-NN.kra` + Krita's PNG, `final/clip-studio/page-NN.psd` |
| **Manhwa** | Same, as a full-colour vertical webtoon strip (800 px wide, full-bleed wides, inset close-ups, scroll spacing) with **cel-shaded** characters (flat colour, one hard warm red-brown shadow tone, highlights, bold outlines) over a soft-focus background | same folders |

**End-to-end runs through the app** (one prompt each, quality draft, the Mara and Kai prompt from the
prompt box; every step approved through the job queue):
- Roblox mode: 7 steps succeeded: voices (stand-in Piper), dialogue track, hallway (202 frames) and café at night
  (164 frames) animated in Blender (Cycles, no GPU here), a 15.25 s MP4 with the voices and subtitles in sync, and two
  cutscene `.luau` files sent to a *fake* Roblox MCP server.
- Manga mode: 7 steps succeeded: two MPFB character builds, two location shoots with line art, two composed pages,
  two Krita `.kra` pages built headless by Krita 5.2.2, two layered PSDs in the Clip Studio handoff.
- Manhwa mode: 7 steps succeeded: the same, as one 800 × 4060 px colour strip, its Krita `.kra` and a layered PSD.
- Audit run (job 3a6d42a7, manga, draft, AI redraw on with a stand-in ComfyUI): scene → redraw (5 panels, 5 layered panel .kra) → pages → Krita finishing → Clip Studio handoff with `3-redraw.png` per panel, all succeeded. Found and fixed: medium shots on 16:9 renders put the head at the top edge, so the page crop cut the face off.
- Manhwa mode, new characters (job 20a900ca, draft, about 10 min): Jin and Hana built with the manhwa sculpt, a street at night, the strip, Krita's finishing pass (log lists each finishing layer), the Clip Studio PSD.

Each layer of every page is also kept separately in `comic/page-NN/` (colour or screentone, lines,
frames, balloons, lettering), with `comic/layout.json` describing panels, crops, balloons and text.

## What works, and how far it was verified

| Area | Status |
|---|---|
| Production desk, modes, quality, queue, approvals, cancel, retry, logs, one-heavy-job lock | Run. Cancel kills the running Blender process and frees the lock. |
| Integrations page: enable, path, Test connection, setup steps, extra fields (Piper voice, Krita bridge, Clip handoff folder) | Run. Roblox's Test connection now starts the MCP server and lists its tools (tested with a fake server). |
| **One-prompt director** (default planner, no AI model) | Run through the app (see the job log in section *How it was tested*). From one paragraph it finds named characters and their looks (reusing saved ones by name), locations and time of day per scene, dialogue and speakers; it plans character builds, a location shoot per scene with wide/close shots on whoever speaks, voices and dialogue track, and in manga/manhwa mode pages and the Clip Studio handoff. Unit-tested parsing. The rules are simple pattern matching, not language understanding: unusual phrasing can be missed, and the plan lists what it decided so you can check it before approving. |
| Ollama planner | Code updated to choose only from the action catalogue; validation is unit-tested. **Not run with a real Ollama model.** |
| Explicit plans without Ollama (`/api/jobs/direct`, used by all workflow pages) | Run. |
| CharacterSpec parser + revisions | Run (unit tests). |
| **MPFB2 character build** (`character.build`) | **Run on real Blender + MPFB2:** body, macros (gender/age/muscle/weight/race), height fitted to metres (1.85 m → 1.848 m; 1.65 m → 1.650 m), proportion targets, built-in rig before assets, procedural skin, relaxed/walking pose, subdivision, lighting, five renders (full body, ¾, portrait, clay, wireframe), .blend/.glb/.fbx/.obj exports, per-stage report. Hair/eyes/clothes/MPFB skins were exercised only with **stand-in assets from MPFB2's own test data**; the real MakeHuman pack is untested. **Fallback clothes and hair (run, rendered):** when no installed asset matches a garment or hairstyle, the build shapes one from MPFB's own basemesh geometry (helper-tights split into top/trousers/shoes, helper-skirt for dresses and skirts, scalp cap plus helper-hair shell for medium/long hair), rigged to the body and coloured from the spec. These are simple stand-ins and are labelled as fallbacks in the build report. They are not a replacement for MakeHuman clothes and hair. Tested: jacket+trousers, t-shirt+shorts, dress; short, medium and long hair. |
| **Strand hair, eyes, brows, lashes, fallback clothes** | Run on real Blender + MPFB2. When no MakeHuman hair asset matches, hair is grown as Blender hair curves rooted on the scalp: about 30,000–34,000 strands at standard quality (18,000–20,000 at draft), gathered into 140–160 locks so they read as drawn clumps, tapered from root to tip, with a fringe that falls to the brows for comic characters. Short / medium / long, straight / wavy / curly, parented to the head bone, Cycles hair shader with natural melanin colours. Eyebrows (strands on the brow, arched; angled down for stern characters) and upper lashes (from MPFB's lash helper ring) are grown the same way. When no eye asset is installed, eyeballs with iris and pupil are placed in MPFB's eye positions. Clothes fall back to garments shaped from MPFB's helper geometry. Hair curves render in Cycles but are not in .glb/.fbx/.obj exports (the mesh hair cap is). |
| **Comic sculpt** (`character.build` with `sculpt`) | Run on real Blender + MPFB2 (Kai, draft, ~20 s). In manga/manhwa jobs the body is shaped toward comic proportions with MPFB's own morph targets: a narrow V jaw and pointed chin, high cheekbones, an inverted-triangle head, a longer neck and a narrower nose and mouth; men get lower, angled brows, broader shoulders and a V torso; women larger eyes. Muscle, weight and height are pushed toward the lean, tall look of the references. `sculptStrength` (0–1.5) scales it; `"sculpt":"none"` turns it off. This shapes the mesh like sculpting a head from a sphere, but with targets rather than brush strokes; free sculpting is still done by hand in Blender. |
| MPFB2 probe + asset catalogue | Probe runs on real MPFB2. Catalogue matching tested with a fixture. |
| Manga/Manhwa panels (`panels.render`) | Run: Freestyle line layer (transparent), tone layer, preview per panel; wide/medium/close; eye/low/high angles. |
| **Page composer** (`pages.compose`) | Run on Blender 5.3 with real shots (café, Mara and Kai, three lines): a manga page and a manhwa strip. Pages are built as a flat Blender scene and rendered layer by layer. Screentone is made in the shader from the tone render (paper white, 20 %, 40 %, solid black, 45° dot screen). Crops keep the speakers' heads in frame. Balloons sit above the speaker with a tail toward the mouth (head positions come from the shot camera). Lettering uses Blender's font unless a font file is set. Layered PSD written per page and read back with psd-tools (names, Multiply blend, bounds, pixels). Run as a job through the app in manga and manhwa mode (see below). |
| **Comic styles** (`scene.render` in manga/manhwa mode) | Run on Blender 5.3 (Cycles) with the café, Mara and Kai, and as part of the app runs below. Each shot gets two extra quick renders, *albedo* (every material's own colour, unlit) and a *character mask*, so the lighting can be divided out (`blender/npr_logic.py`, numpy, unit-tested). A side key light and a cool rim light are placed per shot and the room's lights dimmed so faces split into light and shadow. **Manhwa:** flat colour, one hard shadow tinted warm red-brown, a darker contact shadow, glossy highlights, outlines on the characters only, the room blurred more for close-ups, and a soft glow on bright lamps. **Manga:** dark colours (black hair, dark clothes) solid black with a white sheen where light hits, shadows hatched, mid colours in dot tone, light surfaces paper white, a lighter background, and focus lines behind close-ups; the composer turns this plan into ink at page resolution. **Line art** comes from Blender's **Line Art** (Grease Pencil) system (`blender/lineart.py`): three Line Art objects find the edges with correct occlusion for each shot camera: the characters' outer contour (bold), the characters' creases, material boundaries and intersections (fine), and the location's edges (medium). The strokes are drawn as ink by `npr_logic.draw_strokes`, tapered at both ends, heavier near the camera and with a slight pen wobble, plus a bold silhouette from the character mask that also outlines strand hair. This drawing does not need a GPU, so it ran here headless. Grease Pencil's own drawing needs one, so in this container it was not used. The Line Art objects are saved in `scene.blend` for editing or baking in Blender. Manhwa keeps lines on the characters only, over the soft background; manga inks the set as well, except behind close-ups with focus lines. Plain line art (`"style":"none"`) still uses Freestyle. Shot cameras check for poles, trees and walls between them and the faces and swing around until the view is clear (run: a street wide shot that had a lamp post in front of the pair). The plain render is kept as `shot-NN-render.png`. `"style":"none"` in a scene.render step keeps the plain 3D look. **Limits:** it restyles 3D renders; it does not redraw anatomy, faces or gestures the way an artist does (see Known limits). |
| **Mannequins to draw over** (`scene.render` with `figures:"mannequin"`) | The default for manga/manhwa jobs (Studios & integrations → Blender → *People on manga/manhwa pages*; `character` brings the 3D characters back). No character build is needed: each figure takes height, build and age from the saved character, and its pose from the line being said. The figures are **anatomical drawing mannequins**: MPFB's MakeHuman base body (collarbones, ribcage, knees, calves, real hands) in matte grey clay, shaped per build with MPFB's muscle/weight/proportion sliders and torso, arm, hip and leg targets, and posed on MPFB's game-engine rig (`blender/mannequin_mpfb.py`; each bone gets a rest correction so the shared poses fit). Without MPFB the older metaball clay figure (`blender/mannequin.py`) is used. Builds `average`, `athletic`, `muscular` (V shape), `curvy`, `slim`; every man measures **2:1 upper to lower body** (deltoids against hips and thighs; `blender -b --python blender/tests/measure_mpfb_mannequin.py` checks it: 1.93–2.00 : 1); women keep an hourglass. Heads are scaled to about 8 heads tall (manhwa proportions); a `sharp` jaw (default for muscular men) pushes chin, jaw bones and a V face. Raised or reaching arms lift the collarbone with them, so shoulders don't fold. Joints bend like flesh: a corrective smooth bound in the rest pose rounds elbows, knees, hips and shoulders (no pinches or kinks), and the standing poses are mirror-exact so left and right joints match. Hands close the rest pose's finger fan and tuck the thumb: relaxed, half-curled in pockets, or a tight fist with the thumb across; toes are softened into a simple rounded foot. After posing, the feet are planted: the lower foot flat on the floor, a raised foot tipped onto its toes with the toes flat (no floating, ballet-pointed feet). Body builds are part of the app: skinny, slim, lean, average, athletic, muscular, bulky, heavy and curvy, picked in Character Studio or read from the description ("a wiry fighter", "a stocky man", "make him bulkier"); they shape both the mannequins and full character builds, and every male build measures 2:1 (shoulders to hips, checked by `blender/tests/measure_mpfb_mannequin.py`). Hands bend each finger joint to an absolute angle: a tight fist with the thumb folded across, a relaxed cascade, a loose pocket curl, and a pointing hand (index straight) for `point`. Muscle definition is carved into the body (`blender/anatomy_logic.py`), on a body subdivided once for real first so the edges stay crisp: about 40 grooves an artist draws between muscle groups (six-pack rows and the line down the abs, under the pectorals, the V lines at the hips, serratus, neck, spine channel, shoulder blades, teres, lats, deltoid edge, biceps and triceps, forearm, the vastus teardrop, sartorius, IT band, the kneecap, the tendons behind the knee, the Achilles, the crease under the glutes and the hollow at their side, calves) are placed from the skeleton so they fit every height and build, deepest on lean and muscular men, faint on heavy and soft bodies, half depth and fewer lines on women; muscle bellies rise between the grooves (pectorals, each ab block, obliques, traps, infraspinatus, teres, lats, spinal erectors, deltoids, biceps, triceps, brachioradialis, quads and the vastus teardrop, hamstrings, both calf heads) plus serratus fingers, upper obliques, neck cords, trapezius slope, rhomboids, glutes, forearm flexors and extensors, adductors, shin and soleus, as soft overlapping swellings, so the forms bunch the way manhwa anatomy is drawn; the chest is a flat, angular plate per side (`pectoral_plate`), nearly even in thickness from the collarbone down to a crisp lower edge that runs level to a corner and then straight up to the armpit, meeting its pair over the breastbone, with flattened nipples and no MakeHuman pectoral target under it, and pushed straight back where its broad shape stands forward of its own plane (`chest_push`) so it sits flat in profile; the top of the trapezius is pressed down beside the neck (`trap_lower`) so the neck stands longer and the shoulder line reads; the abs are one strap down each side with the blocks raised gently on it and crossing lines shallower than the centre line. Grooves and bellies are carved into the mesh before the joint smoothing is bound (so they hold in every pose) and then relaxed over the surface, so every form blends into the body instead of sitting on it; the clay lightens ridges and darkens valleys by surface curvature (`BT_ANATOMY` scales the depth for tuning, 0 turns it off). The clay shows the anatomy: local ambient occlusion in the figure material darkens the creases between muscle groups (pectoral line, deltoid and biceps, abs, spine), and lean to bulky men have abdominal definition. More reference poses: `fists_down`, `stagger`, `chin_up`, `laugh`, `brood`, `brood_turn`, `hold_umbrella`, `hang`, `sit_slump`, `look_down`, `sit_reach`, `eat`, `hands_behind_head`, `hand_on_chest`, `hand_in_hair`, `cuff`, `loose_stand`, `lotus` (legs crossed, using a per-bone twist as an optional 4th pose value), `smash_down`, `slammed`, `knee_up`, `flipped`. Per figure: `props` (`umbrella` in the hand, `armchair`/`chair` under a seated figure), `grip` (lift a hanging figure until the hand reaches a bar at that height), `tilt` [pitch, roll] for falling or upside-down bodies, `lift` and `floor`. New sets: `studio_white`, `studio_dark` (seamless backdrops), `sky` (open sky with a low horizon), `plaza` (covered rooftop plaza), `cell` (prison cell with bunk and barred door), `dojo` (tatami room with a crest). Men get a longer, strong neck clear of the trapezius, and lean, athletic, muscular and bulky men get the sharp manhwa jaw by default. The figure layer is lit by one key light from the side and above with self-shadow, the set hidden from its shadow and bounce rays, tone-mapped so highlights don't clip, and inked with its own contours as well as its outline. Poses include `punch`, `hook`, `guard` (with fists), `hands_in_pockets`, `power_stance`, `confident`, `stroll`. Per figure: `view` (front, back, profile, three_quarter…), `faceTo` another figure, or an exact floor point `at`. Per shot: `camera {yaw, pitch, distance, lens, aim, roll, offset}` to copy a reference panel's angle exactly. Every shot gives the finished background, its ink lines without any figure, and the figures alone (cut where the set hides them). The page PSD and the Krita page get the layers *Mannequins (hide when done)* and an empty *Draw characters here*. The Krita part was run with Krita 5.2.2 headless on 2026-12-28 (both layers present in the `.kra`). |
| Pages (`pages.assemble`, older grid) | Run: manga grid pages and a 1080 px manhwa strip. Kept as the fallback when Blender is off. |
| **Roblox animation** (`animation.render` + `video.assemble`) | Run in Blender 5.3 (Cycles): two avatars dressed from their specs walk in, talk to each other with moving mouths, head turns and gestures, and blink; the camera cuts per line (establishing, close-ups, two-shot, closing wide). Frames were cut with the voiced dialogue and subtitles through the app's own FFmpeg graph; sync checked (subtitles at 3.0 s, 4.7 s, 6.43 s after a 3 s walk-in). EEVEE is used first (needs a GPU; your iGPU) and falls back to Cycles. Heads stay level on the shoulders: the head only turns (at most 12°) and nods a little; the body turns toward the partner. Voices: the earlier sample had a steady high tone instead of speech because this container's stand-in for Piper played a tone; the stand-in now speaks with espeak-ng in Piper's format (22.05 kHz mono) and the speech comes through the mix cleanly. Real Piper voices are still to be checked on your PC. **Short-video look (from your reference video):** vertical 9:16 by default (1080×1920; draft 432×768), shots no longer than about 2.6 s (a long line is cut into speaker close-up, listener reaction and two-shot while the voice carries on), wider lenses for the narrow frame, warm low golden sun (warm room lamps indoors), AgX punchy colour, depth of field, smiles, frowns and raised brows chosen from the words of each line, and big word-by-word captions (white, black outline, centre-low) plus a bloom and saturation grade in the final cut. The camera checks for poles, trees and walls between it and the faces and swings around until the view is clear. Run through the app (job 9d626ee9, draft): hallway and cafe scenes, 16.9 s vertical MP4 with espeak stand-in voices, word captions and the glow grade. |
| **Roblox Studio cutscene** (`roblox.buildCutscene`) | Luau generated, unit-tested and **compiled with luau-compile 0.7** (setup chunk plus both embedded scripts); luau-analyze reports only Roblox globals it doesn't know. Builds a blockout set, R15 rigs from HumanoidDescription with body colours and blocky hair, a server Script (walk-ins with Roblox's default R15 walk/idle animations, speech bubbles, wave/point gestures) and a camera LocalScript. **Not run in Roblox Studio.** The rig creation, animation ids and Script.Source writing are the parts to check first. |
| **Locations** (`scene.render`) | Run, all ten rendered: street (shopfronts with glass, doors, awnings and signs; brick or plaster facades; windows with sills; sidewalks, crossing, parked cars, trees, lamps, benches, bins, hydrants), park, bedroom, living room, kitchen, classroom, office, cafe, shop, school hallway. Interiors have furniture and props (beds, sofas, bookshelves with books, desks with monitors, school desks, lockers, counters, fridge, stove, espresso machine, shelves of products). Procedural textures: brick, floorboards, tiles, wood grain, fabric, plaster, concrete, glass. Built characters are placed into the location on clear floor, facing the camera (one character) or each other (two or more), and shot wide/medium/close. In manga/manhwa mode each shot also gets separate line and tone layers that feed pages, Krita and Clip Studio. Made from simple shapes, not detailed models: they read as a styled 3D set, not photoreal. |
| Clip Studio Paint handoff (`handoff.prepare`) | File preparation run (new folder per job, layers, canvas.json, IMPORT_GUIDE.md). With composed pages it also copies one **layered PSD per page** (Screentone/Colour, Lines in Multiply, Frames, Balloons, Lettering). The PSD files were verified with psd-tools, **not opened in Clip Studio**. Lettering in the PSD is a raster layer; the Krita file has editable text. CSP has no scripting API. **Automation (UNTESTED, Windows only):** with *Open pages = yes* the finished PSD pages are opened in Clip Studio after the job, and with an *Auto Action shortcut* BlockTales presses it once per page (PowerShell, WScript.Shell SendKeys) so an Auto Action you recorded once runs on every page. The shortcut conversion and script text are unit-tested; neither was run against Clip Studio here. |
| Piper (`tts.lines`) | Driver run with a **stand-in** Piper. Arguments match piper-tts 1.9 and piper.exe. **Real speech not tested.** |
| Dialogue track + subtitles (`audio.assemble`) | Run with real FFmpeg; SRT timing checked. |
| Video assembly (`video.assemble`) | Run with real FFmpeg: recording + dialogue + burned-in subtitles; and rendered animation clips + dialogue (each clip's lines delayed by its intro) + subtitles. |
| Roblox Studio (`roblox.listStudios`, `roblox.stageScene`, `roblox.runLuau`) | MCP client run against a **fake** MCP server; Luau generation unit-tested. **Never run in Roblox Studio.** |
| **AI drawing of characters / panels** (`krita.redraw`, opt-in: Krita → AI drawing = on) | **Characters over mannequins: run with a real ComfyUI and models** (see the section of 2026-12-28 above). **Whole-panel redraw** (People = character): img2img from Blender's render guided by Blender's Line Art (line-art ControlNet), each panel also as a layered `final/krita/panels/panel-NN.kra`; plumbing run with a **fake ComfyUI** only. Clip Studio has no AI or scripting hook of its own, so the drawing happens in Krita's engine and Clip Studio receives the layers. |
| Krita (`krita.compose`) | **Run with real Krita 5.2.2 (Linux, headless `kritarunner`)**: one `.kra` per composed page with paint layers (Screentone/Colour, Lines in Multiply, Frames), a vector layer of editable balloons and a vector layer of editable lettering, plus Krita's own PNG render. **Finishing pass (run, Krita filters):** manhwa: line art tinted dark brown (levels + colour balance), a Glow layer (brights blurred, Screen), a Light vector layer per panel (warm key from the top-left, cool shade toward the bottom, Overlay), and adjustable filter layers Colour grade (saturation), Warm balance and Sharpen; manga: an Ink crisp levels filter layer and Sharpen. Every finishing layer is separate, so it can be tuned or deleted in Krita. **Roblox cover (`krita.cover`, run):** a 1080×1920 cover from the middle of the first close-up, with Glow, Vignette, Colour grade, Warm balance, Sharpen and an editable outlined title (the first line); `final/krita/cover.png` and `cover.kra`. Krita blocks on saving vector layers unless its event loop runs first; the script now lets it run. The bridge-plugin path (inside an open Krita window) and kritarunner on Windows are **not tested**. Without composed pages it still builds one `.kra` per panel through the bridge. |

## Known limits (not implemented)

- Facial expressions; poses beyond relaxed / walking / A-pose.
- Facial-hair assets: MakeHuman's system pack has none, so a beard is reported as missing.
- Roblox R6/R15 conversion of MPFB characters (export .fbx and use Roblox's avatar importer).
- Recording the Roblox Studio cutscene is manual (press Play, record with OBS / Xbox Game Bar), then `video.assemble` with the recording. The Blender-rendered animation needs no recording.
- Roblox avatars use body colours and blocky hair, not catalogue clothing or accessories (those need asset ids from your account).
- Voices in the Roblox Studio cutscene: Piper audio must be uploaded to Roblox as audio assets by you; the cutscene shows speech bubbles.
- Lettering font: Blender's built-in font unless you set a font file (Blender integration → Lettering font); Krita uses the font family setting.
- Tattoos, jewellery, armour.
- Location layouts are fixed per location type (with random variation in buildings and props); there is no free-form layout from text such as "a sofa by the window".
- Characters stand; sitting, holding props and interacting with furniture are not implemented.
- Comic looks are made from 3D renders: proportions, faces and poses are the MPFB models', not stylised hand-drawn anatomy (exaggerated muscles, big expressive eyes, dynamic poses as in the reference pages). The comic sculpt moves jaws, cheekbones, necks and builds toward the references, and hair now clumps into locks, but faces and hair are still 3D renders, not drawn. This is the main gap to the references; finishing passes in Clip Studio / Krita (the layered PSD and .kra) are where an artist adds it. The AI redraw stage (`krita.redraw`, Krita AI Diffusion's engine) is built to close this gap but has not been run with real models yet; it will be slow on an iGPU.
- Speed lines for action, sparkles and sound effects (SFX lettering) are not generated; focus lines are, behind manga close-ups.
- Balloon placement is rule-based (above the speaker, beside the head when there is no room); it does not avoid other characters, so check busy panels.
- Clothing colour is applied as a multiply tint; patterned textures stay patterned.

## Verification commands

```
npm run typecheck
npm run test:unit      # 62 tests
npm run test:python    # 44 tests (bpy-free; the PSD test needs numpy, psd-tools optional)
npm run build
```
