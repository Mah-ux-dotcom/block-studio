"""A storyteller's voice for a paper-puppet film (Kokoro, free, runs on the PC; see tools/lively_voice.py --download).

python paper_voice.py VOICE_FOLDER script.txt OUT_FOLDER [--voice am_fenrir] [--speed 0.88]

script.txt has one line for each scene. Every sentence is spoken on its own, so the pauses can breathe:
"..." waits longer, "|" waits without any mark, and "+1.5" at the end of a line holds the scene that much longer. Write names the way they sound.
OUT_FOLDER gets voice.wav and times.json: how long each scene lasts and when each of its sentences starts and ends.
Then: python my_film.py OUT.mp4 --voice OUT_FOLDER
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf

HEAD, TAIL = 0.45, 0.85  # quiet at the start and end of a scene


def parts(line):
    """[(words, seconds to wait after them)]"""
    out = []
    for m in re.finditer(r"(.+?)(\.\.\.|[.!?]+[\"\u201d]?|\||$)(?:\s+|$)", line.strip()):
        words, end = m.group(1).strip(), m.group(2)
        if words:
            wait = 0.95 if end == "..." else 0.45 if end == "|" else 0.62
            out.append((words + ("," if end == "|" else end), wait))
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("voices", type=Path)
    a.add_argument("script", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--voice", default="am_fenrir")
    a.add_argument("--speed", type=float, default=0.88)
    o = a.parse_args()
    from kokoro_onnx import Kokoro
    o.out.mkdir(parents=True, exist_ok=True)
    np.savez(o.out / "voice.npz", **{o.voice: np.fromfile(o.voices / f"{o.voice}.bin", np.float32).reshape(-1, 1, 256)})
    engine = Kokoro(str(o.voices / "model.onnx"), str(o.out / "voice.npz"))
    track, scenes, rate = [], [], 24000
    for line in o.script.read_text("utf8").splitlines():
        if not line.strip():
            continue
        at, sound, cues = HEAD, [np.zeros(int(HEAD * rate), np.float32)], []
        hold = re.search(r"\s\+([\d.]+)\s*$", line)
        bits = parts(line[:hold.start()] if hold else line)
        for i, (words, wait) in enumerate(bits):
            say = re.sub(r'["\u201c\u201d]', "", words).replace("\u2019", "'")
            audio, rate = engine.create(say, voice=o.voice, speed=o.speed, lang="en-gb" if o.voice[0] == "b" else "en-us")
            loud = np.where(np.abs(audio) > 0.012)[0]
            audio = audio[max(0, loud[0] - 500):loud[-1] + 1800].astype(np.float32)
            audio[-900:] *= np.linspace(1, 0, 900, dtype=np.float32)
            wait = TAIL + (float(hold.group(1)) if hold else 0) if i == len(bits) - 1 else wait
            cues.append({"text": words, "start": round(at, 3), "end": round(at + len(audio) / rate, 3)})
            sound += [audio, np.zeros(int(wait * rate), np.float32)]
            at += len(audio) / rate + wait
        frames = int(np.ceil(at * 30))  # whole video frames, so voice and picture never drift apart
        sound = np.concatenate(sound)
        track.append(np.pad(sound, (0, max(0, frames * rate // 30 - len(sound))))[:frames * rate // 30])
        scenes.append({"seconds": frames / 30, "cues": cues})
    sf.write(o.out / "voice.wav", np.concatenate(track), rate, subtype="PCM_16")
    (o.out / "times.json").write_text(json.dumps(scenes, indent=1), "utf8")
    print(o.script.stem, round(sum(s["seconds"] for s in scenes), 1), "seconds")


if __name__ == "__main__":
    main()
