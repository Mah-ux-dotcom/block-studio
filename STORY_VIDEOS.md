# Video maker (story videos)

Type an idea, get a story, press a button, get a finished vertical video with a cover and a caption for posting.
Open BlockTales and click **★ Video maker**.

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

6. **AI story writer (optional).** Install [Ollama](https://ollama.com/download) and run `ollama pull llama3.2` once. It runs on your
   computer and is free. Without it, use one of the ready-made stories or write your own.

## The "In this town…" pattern
Stories that open with *In this town,* and a strange rule get this treatment by themselves:
the whole town from above with traffic and people, then a different stranger in each picture until the storyteller says "I'm …".
**How it is told** asks the AI writer for that shape: rule, two examples, the storyteller, three small clues, trouble, the twist,
the clues again with their real meaning, one last line. *The Bell That Hears Lies* is a ready-made example.
**How fast the pictures change** is set to fast cuts: about one new picture every 1.6 seconds in that story.

## Making a video
1. **Your idea.** One sentence, the kind of story and the length. The AI writes a first draft: read it and change what you do not like.
   Or pick a ready-made story, which comes with its scenes already set.
2. **Your story.** Choose the first line, change the words. Every sentence becomes a scene. 10 to 30 sentences is a good length.
3. **Characters.** Found from the names and words like *my brother* or *his mom*. Change hair, clothes, age and colours.
   Give them a halo, a cape, or wings of rank 1 to 6 (each rank has its own kind). **Save** keeps a character for every later video:
   use the name in a story and the look comes with it.
4. **Scenes.** Place, time and weather, action, face, what they hold, who is there. These are guessed from your words: check them.
   **People around** says who else is there. By itself BlockStudio adds people with their own lives wherever there would be some: neighbours and
   traffic in the street, pupils in class and in the hallway, customers in the shop and the café. They never stare without a reason. Choose "People
   stop and look", "A crowd gathers around" or "Nobody else around" when the story needs it; words such as "alone" or "the whole town came" do it for you.
   *Magic glow* adds a golden light, *Memory* fades the colours. *+ effect* adds embers, fire, floating lights, halos and more.
5. **Preview the pictures first** (a minute or two), fix what looks wrong, then **Make my video**.
   Words on the video are off unless you tick them. *No sound at all* makes a silent file for your own voice and music.
6. **Post it.** The cover picture, title, caption and hashtags. The caption never gives away the ending.

The finished file is `data/workspace/<job>/final/story-video.mp4` (cover: `cover.jpg` next to it), always 1080p, vertical or wide.

Background music is off unless you tick it, so you can add a TikTok sound yourself. Bells, groans, rain and thunder are always in.

**Storyboard files.** *Open a storyboard file* loads a finished `.json` storyboard (cast, scenes and camera), ready to render.

**Zombies.** Tick *Zombies* on a scene, or write *zombie*, *groaned* or *horde* in the sentence.

## Writing stories it understands
- Name people, and say the place: *in the woods*, *in the kitchen*, *at school*, *in the park*.
- Chases work: *The dog ran out the door, and Sam ran after him* becomes two pictures, the dog bolting first and Sam behind. *Zoe chased Leo* puts Leo in front.
- One action per sentence: ran, walked, cried, laughed, hugged, waved, jumped, slept, shouted, pointed.
- Say the weather and time once; they stay until you change them: *That night there was a storm.*

It matches words, it does not understand the story. Things it has no model for (a dragon, a bike, a cat) are not shown;
pets always look like a puppy. The storyteller's mouth moves with the voice. One voice reads everything. Zombies exist; vampires, dragons and other creatures do not yet.

## Under the hood
`src/lib/story/storyWriter.ts` (idea to story, with Ollama) → `src/lib/story/storyPlan.ts` (story to storyboard) → `story.render` → `blender/story_video.py` (shots from `story_logic.py`,
places from `story_sets.py`, people from `story_kit.py`, crowds and clothes from `story_crowd.py`, body shapes from `story_body.py`, passers-by and traffic from `story_life.py`, hats from `story_hats.py`,
tools from `story_props.py`, music from `story_sound.py`) → `story.assemble` (FFmpeg).
A hand-made film with its own shots is in `blender/stories/maple_street`.
