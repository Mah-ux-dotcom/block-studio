"""A more human, darker storyteller for paper-puppet films (Chatterbox, MIT licence, free, runs on the PC; slow without a graphics card).

python natural_voice.py REFERENCE.wav script.txt OUT_FOLDER [--deeper 0.93]

It works like paper_voice.py (same script.txt, same voice.wav and times.json) but reads several lines in one breath, so the
voice stays one person from start to end. A listening program (faster-whisper) then checks the words, throws away bad takes
and finds where each sentence begins. REFERENCE.wav is 10 to 15 seconds of the narrator to sound like: use a made-up voice
(from paper_voice.py) or somebody who said yes.  Needs: pip install chatterbox-tts faster-whisper
"""
import argparse
import difflib
import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf

from paper_voice import HEAD, TAIL, parts

RATE = 24000


def words(text):
    return re.findall(r"[a-z0-9']+", text.lower().replace("\u2019", "'").replace("-", " "))


def pitch(a):
    out = []
    for k in range(0, len(a) - 1536, 1200):
        x = a[k:k + 1536] * np.hanning(1536)
        if x.std() < 0.015:
            continue
        c = np.fft.irfft(np.abs(np.fft.rfft(x, 4096)) ** 2)
        lag = 68 + int(np.argmax(c[68:400]))
        if c[lag] > 0.45 * c[0]:
            out.append(RATE / lag)
    return float(np.median(out)) if out else 0.0


def hear(ear, audio):
    import librosa
    found, _ = ear.transcribe(librosa.resample(audio, orig_sr=RATE, target_sr=16000), beam_size=1, word_timestamps=True)
    return [(w, x.start, x.end) for s in found for x in s.words for w in words(x.word)]


def places(sentences, heard, length):
    """Start and end of every sentence, matched by its words; a name heard wrong takes its place from its neighbours."""
    want = [(w, i) for i, s in enumerate(sentences) for w in words(s)]
    m = difflib.SequenceMatcher(None, [w for w, _ in want], [h[0] for h in heard], autojunk=False)
    spot = [None] * len(want)
    for tag, a0, a1, b0, b1 in m.get_opcodes():
        if tag in ("equal", "replace"):
            for a in range(a0, a1):
                h = heard[min(b1 - 1, b0 + (a - a0) * (b1 - b0) // (a1 - a0))]
                spot[a] = (h[1], h[2])
    out = []
    for i in range(len(sentences)):
        mine = [p for p, (_, k) in zip(spot, want) if k == i and p]
        out.append((mine[0][0], mine[-1][1]) if mine else None)
    return out, m.ratio()


def quiet(audio, a, b):
    """The quietest moment between two sentences."""
    lo, hi = int(max(0, a) * RATE), int(b * RATE)
    n = 960
    if hi - lo < 2 * n:
        return (lo + hi) // 2
    e = np.convolve(audio[lo:hi] ** 2, np.ones(n) / n, "same")
    return lo + int(np.argmin(e[n // 2:-n // 2])) + n // 2


def main():
    a = argparse.ArgumentParser()
    a.add_argument("reference")
    a.add_argument("script", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--deeper", type=float, default=0.93, help="below 1 is deeper and slower")
    a.add_argument("--feeling", type=float, default=0.55)
    a.add_argument("--takes", type=int, default=3)
    a.add_argument("--threads", type=int, default=2)
    o = a.parse_args()
    import torch
    from chatterbox.tts import ChatterboxTTS
    from faster_whisper import WhisperModel
    torch.set_num_threads(o.threads)
    plain = torch.load
    torch.load = lambda *x, **k: plain(*x, **{**k, "map_location": "cpu"})
    ear = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=o.threads)
    voice = ChatterboxTTS.from_pretrained("cpu")
    voice.prepare_conditionals(o.reference, exaggeration=o.feeling)
    o.out.mkdir(parents=True, exist_ok=True)

    lines = []  # per scene: sentences, waits
    for line in o.script.read_text("utf8").splitlines():
        if line.strip():
            hold = re.search(r"\s\+([\d.]+)\s*$", line)
            bits = parts(line[:hold.start()] if hold else line)
            waits = [w for _, w in bits]
            waits[-1] = TAIL + (float(hold.group(1)) if hold else 0)
            lines.append(([re.sub(r'["\u201c\u201d]', "", w) for w, _ in bits], waits))
    breaths, now = [], []
    for i, (s, _) in enumerate(lines):  # a few scenes in one breath
        if now and sum(len(" ".join(lines[k][0])) for k in now) + len(" ".join(s)) > 230:
            breaths.append(now)
            now = []
        now.append(i)
    breaths.append(now)

    target, spoken = 0.0, {}
    for n, breath in enumerate(breaths):
        sentences = [s for i in breath for s in lines[i][0]]
        best = None
        for take in range(o.takes):
            torch.manual_seed(100 * n + take + 7)
            audio = voice.generate(" ".join(sentences), exaggeration=o.feeling, cfg_weight=0.35, temperature=0.7).squeeze().numpy()
            heard = hear(ear, audio)
            where, match = places(sentences, heard, len(audio) / RATE)
            p = pitch(audio)
            drift = abs(p / target - 1) if target else 0
            bad = (1 - match) * 3 + max(0, drift - 0.05) * 4 + 5 * sum(w is None for w in where)
            print(f"{o.script.stem} {n + 1}/{len(breaths)} take {take + 1}: words {match:.2f}, pitch {p:.0f}, fault {bad:.2f}", flush=True)
            if best is None or bad < best[0]:
                best = (bad, audio, where, p)
            if bad < 0.35:
                break
        _, audio, where, p = best
        target = target or p
        audio = audio * (0.09 / max(1e-6, float(np.sqrt((audio[np.abs(audio) > 0.02] ** 2).mean()))))
        last = 0.0
        for k, w in enumerate(where):  # nothing may be missing, even after a bad take
            where[k] = w or (last, last + 0.4)
            last = where[k][1]
        cuts = [0] + [quiet(audio, x[1] - 0.12, y[0] + 0.12) for x, y in zip(where, where[1:])] + [len(audio)]
        k = 0
        for i in breath:
            spoken[i] = []
            for _ in lines[i][0]:
                z = audio[cuts[k]:cuts[k + 1]]
                loud = np.where(np.abs(z) > 0.02)[0]
                if len(loud):
                    z = z[max(0, loud[0] - 900):loud[-1] + 2600].copy()
                    z[:240] *= np.linspace(0, 1, 240)
                    z[-1600:] *= np.linspace(1, 0, len(z[-1600:]))
                spoken[i].append(z)
                k += 1

    import librosa
    track, scenes = [], []
    for i, (sentences, waits) in enumerate(lines):
        at, sound, cues = HEAD, [np.zeros(int(HEAD * RATE))], []
        for text, z, wait in zip(sentences, spoken[i], waits):
            z = librosa.resample(z.astype(np.float32), orig_sr=RATE * o.deeper, target_sr=RATE)
            cues.append({"text": text, "start": round(at, 3), "end": round(at + len(z) / RATE - 0.08, 3)})
            sound += [z, np.zeros(int(wait * RATE))]
            at += len(z) / RATE + wait
        frames = int(np.ceil(at * 30))
        sound = np.concatenate(sound)
        track.append(np.pad(sound, (0, max(0, frames * RATE // 30 - len(sound))))[:frames * RATE // 30])
        scenes.append({"seconds": frames / 30, "cues": cues})
    sf.write(o.out / "voice.wav", np.clip(np.concatenate(track), -0.98, 0.98), RATE, subtype="PCM_16")
    (o.out / "times.json").write_text(json.dumps(scenes, indent=1), "utf8")
    print(o.script.stem, round(sum(s["seconds"] for s in scenes), 1), "seconds")


if __name__ == "__main__":
    main()
