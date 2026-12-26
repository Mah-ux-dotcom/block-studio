"""A more human, darker storyteller for paper-puppet films (Chatterbox, MIT licence, free, runs on the PC; slow without a graphics card).

python natural_voice.py REFERENCE.wav script.txt OUT_FOLDER [--deeper 0.93]

It works like paper_voice.py (same script.txt, same voice.wav and times.json) but reads several lines in one breath, so the
voice stays one person from start to end. A listening program (faster-whisper) then checks the words, throws away bad takes
and finds where each sentence begins. REFERENCE.wav is 10 to 15 seconds of the narrator to sound like: use a made-up voice
(from paper_voice.py) or somebody who said yes.  A small letter-finder (wav2vec2) places the pauses exactly between sentences. Good takes are kept in OUT_FOLDER/takes.
Needs: pip install chatterbox-tts faster-whisper
"""
import argparse
import difflib
import json
import re
import zlib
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
    """What a listener would write down."""
    import librosa
    found, _ = ear.transcribe(librosa.resample(audio, orig_sr=RATE, target_sr=16000), beam_size=1)
    return " ".join(x.text for x in found)


def alike(said, heard):
    """How alike two texts are, letter by letter, so that a rare name spelled another way still counts."""
    return difflib.SequenceMatcher(None, "".join(words(said)), "".join(words(heard)), autojunk=False).ratio()


def places(aligner, sentences, audio):
    """Start and end of every sentence: each letter of the text is laid on the sound where it is spoken."""
    import librosa
    import torch
    import torchaudio
    model, letters = aligner
    z = librosa.resample(audio, orig_sr=RATE, target_sr=16000)
    with torch.inference_mode():
        chance = torch.log_softmax(model(torch.from_numpy((z - z.mean()) / (z.std() + 1e-6))[None]).logits, -1)
    row, owner = [], []
    for i, s in enumerate(sentences):
        for w in s.replace("-", "").split():
            for ch in w.upper():
                if ch in letters and ch.isalpha():
                    row.append(letters[ch])
                    owner.append(i)
            row.append(letters["|"])
            owner.append(None)
    path, score = torchaudio.functional.forced_align(chance, torch.tensor([row[:-1]]), blank=0)
    spans = torchaudio.functional.merge_tokens(path[0], score[0].exp(), blank=0)
    tick = len(audio) / RATE / chance.shape[1]
    out = []
    for i in range(len(sentences)):
        mine = [p for p, k in zip(spans, owner) if k == i]
        out.append((mine[0].start * tick, mine[-1].end * tick))
    return out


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
    a.add_argument("--pitch", type=float, default=112, help="how high the voice should lie before it is made deeper")
    a.add_argument("--letters", default="facebook/wav2vec2-base-960h", help="the letter-finder, or a folder that holds it")
    a.add_argument("--takes", type=int, default=3)
    a.add_argument("--threads", type=int, default=2)
    o = a.parse_args()
    import torch
    from chatterbox.tts import ChatterboxTTS
    from faster_whisper import WhisperModel
    from transformers import Wav2Vec2ForCTC, Wav2Vec2CTCTokenizer
    torch.set_num_threads(o.threads)
    plain = torch.load
    torch.load = lambda *x, **k: plain(*x, **{**k, "map_location": "cpu"})
    ear = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=o.threads)
    voice = ChatterboxTTS.from_pretrained("cpu")
    voice.prepare_conditionals(o.reference, exaggeration=o.feeling)
    name = o.letters
    aligner = Wav2Vec2ForCTC.from_pretrained(name).eval(), Wav2Vec2CTCTokenizer.from_pretrained(name).get_vocab()
    (o.out / "takes").mkdir(parents=True, exist_ok=True)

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

    spoken = {}
    for n, breath in enumerate(breaths):
        sentences = [s for i in breath for s in lines[i][0]]
        best = None
        for take in range(o.takes):
            text = " ".join(sentences)
            keep = o.out / "takes" / f"{zlib.crc32(text.encode())}-{take}.npy"
            if keep.exists():
                audio = np.load(keep)
            else:
                torch.manual_seed(100 * n + take + 7)
                audio = voice.generate(text, exaggeration=o.feeling, cfg_weight=0.35, temperature=0.7).squeeze().numpy()
                np.save(keep, audio)
            match, p = alike(text, hear(ear, audio)), pitch(audio)
            bad = (1 - match) * 4 + max(0, abs(p / o.pitch - 1) - 0.07) * 4
            print(f"{o.script.stem} {n + 1}/{len(breaths)} take {take + 1}: words {match:.2f}, pitch {p:.0f}, fault {bad:.2f}", flush=True)
            if best is None or bad < best[0]:
                best = (bad, audio)
            if bad < 0.35:
                break
        audio = best[1]
        where = places(aligner, sentences, audio)
        audio = audio * (0.09 / max(1e-6, float(np.sqrt((audio[np.abs(audio) > 0.02] ** 2).mean()))))
        cuts = [0] + [quiet(audio, x[1] - 0.02, y[0] + 0.02) for x, y in zip(where, where[1:])] + [len(audio)]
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
            p = pitch(z)  # a sentence that sits too high or low is brought most of the way back
            level = o.deeper * (float(np.clip((o.pitch / p) ** 0.6, 0.92, 1.08)) if p else 1)
            z = librosa.resample(z.astype(np.float32), orig_sr=round(RATE * level), target_sr=RATE)
            z *= float(np.clip(0.075 / max(1e-6, np.sqrt((z[np.abs(z) > 0.02] ** 2).mean())), 0.75, 1.35)) if (np.abs(z) > 0.02).any() else 1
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
