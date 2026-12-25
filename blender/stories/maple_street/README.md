# The Light on Maple Street

An original 85-second narrated toy-town short. Sets, characters and props come from `blender/story_kit.py`;
the music and sound effects are synthesised, so there is nothing to license.

Edit `script.json` for the words and `film.py` for the shots (one function per shot). Then:

```
python voice.py work <piper> en_US-ryan-high.onnx     # narration + timeline.json
python film.py work/timeline.json work/stills --still 0.5            # one still per shot, to check
python film.py work/timeline.json work/frames --size 480x854 --samples 6 --part 0/4 --threads 1
                                                     # repeat for 1/4, 2/4, 3/4 at the same time
python sound.py work                                  # music + effects + voice -> mix.wav
python assemble.py work film.mp4                      # grade, captions, final MP4
```

`film.py` needs Python with `bpy`; rendering resumes where it stopped (existing frames are kept).
If the narration changes, delete the frames, because shot lengths follow the voice.
