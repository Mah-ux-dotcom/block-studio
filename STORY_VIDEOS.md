# Story videos

Write a story, press a button, get a narrated toy-town video with music and captions.
Open BlockTales and click **★ Story video**.

## One-time setup (free)
1. Install [Node.js](https://nodejs.org) 20 or newer, [Blender](https://www.blender.org/download/) and a full [FFmpeg](https://ffmpeg.org/download.html) build.
2. In the BlockTales folder run `npm install`, then `npm run dev`, and open http://127.0.0.1:3000.
3. **Studios & integrations**: set the paths to `blender.exe` and `ffmpeg.exe`, press *Test connection* on both, and save.
4. **Lively narrator (recommended).** Install [Python](https://www.python.org/downloads/), then run
   `pip install kokoro-onnx soundfile` and `python tools/lively_voice.py --download C:\voices\lively` (about 330 MB, once).
   Under **Studios & integrations → Piper**, turn Piper on and set *Lively narrator folder* to `C:\voices\lively`.
5. For the calm narrator instead, install Piper and download a voice (`.onnx` **and** `.onnx.json`) from the `rhasspy/piper-voices` page on
   Hugging Face. `en_US-ryan-high` is the voice in *The Light on Maple Street*. Turn Piper on and set the voice model path.
   Without either you still get captions and sound effects.

## Making a video
1. **Your story.** Every sentence becomes a scene. 10 to 30 sentences is a good length.
2. **Characters.** Found from the names and words like *my brother* or *his mom*. Change hair, clothes, age and colours.
3. **Scenes.** Place, time and weather, action, face, what they hold, who is there. These are guessed from your words: check them.
   *Magic glow* adds a golden light, *Memory* fades the colours.
4. **Preview the pictures first** (a minute or two), fix what looks wrong, then **Make my video**.

The finished file is `data/workspace/<job>/final/story-video.mp4`, always 1080p, vertical or wide.

Background music is off unless you tick it, so you can add a TikTok sound yourself. Bells, groans, rain and thunder are always in.

**Storyboard files.** *Open a storyboard file* loads a finished `.json` storyboard (cast, scenes and camera), ready to render.

**Zombies.** Tick *Zombies* on a scene, or write *zombie*, *groaned* or *horde* in the sentence.

## Writing stories it understands
- Name people, and say the place: *in the woods*, *in the kitchen*, *at school*, *in the park*.
- Chases work: *The dog ran out the door, and Sam ran after him* becomes two pictures, the dog bolting first and Sam behind. *Zoe chased Leo* puts Leo in front.
- One action per sentence: ran, walked, cried, laughed, hugged, waved, jumped, slept, shouted, pointed.
- Say the weather and time once; they stay until you change them: *That night there was a storm.*

It matches words, it does not understand the story. Things it has no model for (a dragon, a bike, a cat) are not shown;
pets always look like a puppy. Mouths do not move. One voice reads everything. Zombies exist; vampires, dragons and other creatures do not yet.

## Under the hood
`src/lib/story/storyPlan.ts` (story to storyboard) → `story.render` → `blender/story_video.py` (shots from `story_logic.py`,
places from `story_sets.py`, people from `story_kit.py`, music from `story_sound.py`) → `story.assemble` (FFmpeg).
A hand-made film with its own shots is in `blender/stories/maple_street`.
