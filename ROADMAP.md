# Roadmap: weekly releases with Blockstudio

**The goal, in the owner's words:** Blockstudio takes 70–90% of the work off the creator's hands, so that AJA Studio can release
1. a **weekly manhwa episode** (The Crew first; The Overlap's ten pages as the first sample), and
2. regular **Roblox animation stories** for a social media channel (vertical shorts).

The creator stays the director and the finishing artist. Blockstudio drafts; the creator approves, fixes and polishes. See PROJECT_BRIEF.md, "Studio context".

## The production flow (set by the owner; applies from now on)

1. **Blender builds and shoots the scene:** backgrounds of every kind (buildings, towns, cities, schools, interiors,
   imported or built), the camera, the light, and the characters posed in place as the guide for the drawing.
2. **Blender renders and draws the line art:** tone, light and masks, and Line Art for the set and the figures, with
   correct perspective and occlusion. The lines also leave Blender as **editable vectors**.
3. **Characters are drawn in Krita and Clip Studio, not rendered:** the 3D figure only gives pose, proportions and
   placement. Krita draws the character over it (lines, face, hair, colour, shading, solid blacks), and Clip Studio is
   where the artist finishes. The pages come with layers the artist works on with the apps' own tools: vector lines
   (`Line art (vector)` in the Krita page, `page-NN-lines.svg` beside the Clip Studio PSD), balloons, lettering.
4. **The goal for faces and bodies is the manhwa look**, not the 3D look: long faces, sharp jaws, narrow
   heavy-lidded eyes, strong brows, a nose drawn as a line and a shadow, long necks; every character different.
   Reference faces are visual targets only: nothing is trained on other artists' work without permission.
5. **Little AI:** AI is one tool inside Krita for the drawing pass; geometry, lines, light, colour rules and layout
   come from Blender and from code the artist can read and change.

## What "70–90% of the work" means, in numbers

| | Manhwa episode | Roblox short |
|---|---|---|
| Size | 50–80 panels | 30–90 s, 9:16, 4–12 lines of dialogue |
| Creator's input | the episode script (scenes, panels, dialogue) | the story script |
| Machine time | overnight, unattended (target: ≤ 8 h for 60 panels on the creator's PC) | ≤ 1 h per short |
| Creator's finishing | ≤ 15 min per panel → 10–15 h per episode | ≤ 30 min per short (check, trim, post) |
| Buffer before launch | 5–10 episodes finished | 6–10 shorts finished |

A milestone is done only when it has been tested on a real script (not the Kai/Mara test scene), and when it measurably saves time.

## Milestones

Status: ✅ done · 🟡 partly · ⬜ not started

### Shared foundations
| # | Milestone | Status |
|---|---|---|
| F1 | **Episode scripts:** a structured script (scenes, panels, dialogue, captions) becomes a whole episode plan, with no cap on panels per scene. One format is used for manhwa and Roblox. | ✅ round 12 (tested: 2 scenes, 5 panels) |
| F2 | **Unattended runs:** approve a job once and it runs to the end overnight. A failed panel doesn't stop the rest, and you get a morning report of what to check. | 🟡 round 12: approve once, waits for the AI server; one failed panel still stops the step |
| F3 | **Step timings** in the job log, measured on the creator's own PC. | ✅ round 11 |
| F4 | **Redo one panel or shot** without redoing the episode (per-panel rerun). | ⬜ not started (the redraw cache went with the AI redraw) |
| F5 | **First run on the creator's Windows PC** (Blender, MPFB, Krita AI server, Piper, FFmpeg), with timings recorded. | ⬜ needs the creator |

### Manhwa
| # | Milestone | Status |
|---|---|---|
| M1 | **The Crew's cast** built once from the story bible: Jake, Park Min Jay, James Park, Peter, Baek Ho, Renji Park, Taryu Kim, the Drug Lord and others, with their outfits (suits, coats, street clothes). | 🟡 round 15: any downloaded body can be the base a character is shaped onto |
| M2 | **Same face every panel:** each main character keeps the same face from panel to panel and week to week, through a per-character reference for the AI pass and fixed 3D designs. | ⬜ hardest |
| M3 | **Pose library:** walking, sitting, leaning, threatening, fight stances, punch, kick, hit reaction, grapple, fallen; chosen from the script's words. | 🟡 round 13: arms raised, fist raised, clap, reach, arms crossed, guard; crowds of extras |
| M4 | **Facial expressions** in Blender (MPFB face targets): anger, smirk, cold stare, shock, pain, laughing. They drive the drawing pass, so the AI doesn't guess them. | ⬜ |
| M5 | **Recurring sets:** prison, pharmaceutical office, party HQ, night streets in Tokyo and Seoul, Italian villa, car interior. Imported once, reused every week. | 🟡 import works; built-in prison (exterior, cell block, yard, cell) |
| M6 | **Captions, SFX lettering and speed lines** in the composed strip. | ✅ round 13: caption boxes, thought boxes, chant bursts, SFX, focus lines; tails stop at the face |
| M7 | **Webtoon export:** strip slices at platform sizes, plus a thumbnail. | ⬜ |
| M8 | **Finishing quality:** selective ink, skin and hair cel shading, clean backgrounds. Fix the remaining weak spots (large greyish face shadows), and night and rain lighting. | 🟡 round 11; round 14: panel critic; round 16: spotted blacks, form shading, set depth, drawn hair |

### Roblox stories for social media
| # | Milestone | Status |
|---|---|---|
| R1 | Voices, a Blender-rendered Roblox-style animation and a finished MP4 with subtitles. | ✅ |
| R2 | **Vertical shorts by default:** 9:16, large burned-in captions, a hook in the first 2 s, a 30–90 s pacing target. | 🟡 vertical framing exists |
| R3 | **More acting:** emotes, walking between marks, sitting, reactions, simple fights. | ⬜ |
| R4 | **Music and sound effects** under the dialogue (a local library, ducked under the voices). | ⬜ |
| R5 | **Series continuity:** recurring characters, intro and outro, and episode numbering. | ⬜ |
| R6 | **Posting kit:** a title, description, hashtags and thumbnail per short. Posting itself stays manual (no paid APIs or account automation). | 🟡 cover exists |
| R7 | **Better voices:** pick from Piper's local voices per character; check the pacing. | 🟡 |

## Later: Blockstudio as an animation engine

When Blockstudio has grown (more contributors, a stable weekly comic), the same parts become an animation engine.
Nothing is redone: one character, one set and one line-art style serve the weekly comic, the Roblox shorts and the
animation.

What already carries over:
- **Rigged 3D characters** (MPFB): every pose the comic uses is one frame of a motion.
- **Blender scenes, cameras and light**, and Blender already renders animation (`video.assemble` with FFmpeg).
- **Line art and flat cel shading from Blender**: a moving manhwa look, frame by frame, the same as the panels.
- **Voices** (Piper), subtitles and the Roblox cutscene path.

What the engine adds:
| # | Piece | Notes |
|---|---|---|
| A1 | **Motion over time**: walk and run cycles, gestures, fights, timing and easing | built on the pose library; motion clips per action, blended per shot |
| A2 | **Lip sync** to the voice lines | phonemes from the Piper text, mouth shapes on the face rig |
| A3 | **Expressions that change within a shot** | the same face controls as the comic (M3) |
| A4 | **Moving cameras**: pans, push-ins, shake on impacts | the comic's camera words, keyed over time |
| A5 | **Frame-to-frame consistency** | lines and colour come from Blender and from Krita's own tools; AI is kept out of per-frame drawing (it flickers) |
| A6 | **A timeline editor** in the app | the director sets timing; Blockstudio drafts, the person decides |
| A7 | **Open to contributors**: every stage stays a separate, documented module (characters, scenes, line art, drawing, pages, voices, video) with tests | so other programmers can build motion, rigs and tools on top |

## Order of work
1. F1 + F2: a whole episode from one script, overnight. Everything else builds on this.
2. M1 + M3 + M4: The Crew's cast, poses and expressions.
3. R2 + R4 + R6: the Roblox shorts format for the channel (small steps, so it can launch early).
4. M2: consistent faces.
5. M5–M7: sets, lettering, export.
6. F5 runs as soon as the creator can run Blockstudio on their PC. Its timings decide whether weekly manhwa is realistic now or after more speed work.
