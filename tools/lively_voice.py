"""Lively story narrator (Kokoro 82M, Apache-2.0, runs on the PC without a graphics card).

One-time setup:   pip install kokoro-onnx soundfile
                  python tools/lively_voice.py --download C:\\voices\\lively
BlockTales calls: python tools/lively_voice.py --folder <that folder> < request.json
request: {"voice": "am_fenrir", "speed": 1.16, "lines": [{"text": "...", "file": "out.wav"}]}
"""
import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

SOURCE = "https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/main/"
VOICES = ("am_fenrir", "am_puck", "am_liam", "am_michael", "bm_fable", "af_heart", "af_bella")


def download(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for remote, name in [("onnx/model.onnx", "model.onnx"), *((f"voices/{v}.bin", f"{v}.bin") for v in VOICES)]:
        target = folder / name
        if target.exists():
            continue
        print("Downloading", name, flush=True)
        part = target.with_suffix(".part")
        urllib.request.urlretrieve(SOURCE + remote, part)
        part.replace(target)
    print("Ready:", folder)


def spoken(text):
    """Quotation marks make the voice stumble; curly apostrophes break words like isn't."""
    return re.sub(r'["\u201c\u201d]', "", text).replace("\u2019", "'").strip()


def speak(folder, request):
    import numpy as np
    import soundfile as sf
    from kokoro_onnx import Kokoro
    voices = folder / "voices.npz"
    found = {p.stem: np.fromfile(p, np.float32).reshape(-1, 1, 256) for p in sorted(folder.glob("*.bin"))}
    if request["voice"] not in found:
        raise SystemExit(f"Voice {request['voice']} is not in {folder}. Run: python tools/lively_voice.py --download \"{folder}\"")
    np.savez(voices, **found)
    engine = Kokoro(str(folder / "model.onnx"), str(voices))
    for i, line in enumerate(request["lines"], 1):
        audio, rate = engine.create(spoken(line["text"]), voice=request["voice"], speed=float(request.get("speed", 1.16)), lang="en-gb" if request["voice"][0] == "b" else "en-us")
        loud = np.where(np.abs(audio) > 0.012)[0]
        if len(loud):  # no dead air: the pauses between lines are added later
            audio = audio[max(0, loud[0] - 400):loud[-1] + 1200]
        sf.write(line["file"], audio * min(1.0, 0.9 / max(1e-6, float(np.abs(audio).max()))), rate, subtype="PCM_16")
        print(f"line {i} of {len(request['lines'])}", flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--folder", type=Path)
    a.add_argument("--download", type=Path)
    o = a.parse_args()
    if o.download:
        download(o.download)
    elif o.folder:
        speak(o.folder, json.loads(sys.stdin.buffer.read().decode("utf8")))
    else:
        a.error("use --download or --folder")
