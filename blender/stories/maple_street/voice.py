"""script.json -> narration (Piper) -> voice.npy + timeline.json.

python voice.py <work dir> <piper executable> <voice.onnx>
"""
import json
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

work, piper, model = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
script = json.loads((Path(__file__).parent / "script.json").read_text())
LONG_PAUSES = {17, 18, 25}  # lines that need a breath after them (0-based)


def say(i):
    f = work / f"l{i:02d}.wav"
    subprocess.run([piper, "-m", model, "-f", str(f), "--length-scale", "0.95", "--sentence-silence", "0.25"], input=script["lines"][i].encode(), check=True, capture_output=True)
    return f


work.mkdir(parents=True, exist_ok=True)
with ThreadPoolExecutor(3) as pool:
    files = list(pool.map(say, range(len(script["lines"]))))
t, timeline, tracks, SR = 0.0, [], [], 22050
for i, f in enumerate(files):
    with wave.open(str(f)) as w:
        assert w.getframerate() == SR, "use a 22,050 Hz Piper voice"
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768.0
    loud = np.where(np.abs(a) > 0.012)[0]
    a = a[max(0, loud[0] - 400):loud[-1] + 1200]
    d = len(a) / SR
    end = t + d + (script["gap"] + 0.35 * (i in LONG_PAUSES) if i < len(files) - 1 else script["tail"])
    timeline.append({"text": script["lines"][i], "start": t + 0.06, "end": t + d, "shotStart": t, "shotEnd": end})
    tracks.append((t + 0.06, a))
    t = end
out = np.zeros(int(t * SR) + SR)
for s, a in tracks:
    out[int(s * SR):int(s * SR) + len(a)] += a
np.save(work / "voice.npy", out[:int(t * SR)])
(work / "timeline.json").write_text(json.dumps(timeline))
print("total", round(t, 1), "s")
