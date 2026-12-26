"""Turns a list of paper-puppet scenes into a silent video.

A film is a file with FILM = [(scene, seconds), ...] and BLACK = {scene number: (fade in, fade out)}; a scene is
scene(canvas, t, T). At the bottom: run(FILM, BLACK, __file__). Then:

python my_film.py OUT.mp4                       the whole film
python my_film.py OUT.jpg --stills [0.3 0.85]   pictures of every scene
Add --voice FOLDER (made by paper_voice.py) and the narrator is in the video, with each scene as long as its words.
"""
import importlib.util
import json
import multiprocessing
import subprocess
import sys
from pathlib import Path

from paper_kit import *

FPS = 30
# a warm, even voice with a little room around it, at the loudness phones expect
VOICE_SOUND = "highpass=f=70,equalizer=f=160:t=q:w=1:g=2.5,equalizer=f=3200:t=q:w=1.2:g=1.5,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,aecho=0.9:0.85:38|61:0.10|0.06,loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000"
_film = {}
_say = {"times": None, "scene": 0}


def cue(k, otherwise, end=False):
    """When the narrator starts (or ends) sentence k of this scene; without a voice, the time given."""
    if not _say["times"]:
        return otherwise
    return _say["times"][_say["scene"]]["cues"][k]["end" if end else "start"]


def listen(film, voice):
    """The same film, with every scene as long as the words spoken over it."""
    if not voice:
        return film
    _say["times"] = json.loads((Path(voice) / "times.json").read_text("utf8"))
    if len(_say["times"]) != len(film):
        raise SystemExit(f"The film has {len(film)} scenes but the script has {len(_say['times'])} lines")
    return [(shot, s["seconds"]) for (shot, _), s in zip(film, _say["times"])]


def load(file):
    if file not in _film:
        spec = importlib.util.spec_from_file_location("the_film", file)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _film[file] = (m.FILM, m.BLACK)
    return _film[file]


def frame(c, film, black, i, t, n):
    shot, T = film[i]
    _say["scene"] = i
    c.save()
    c.clear(0xFF000000)
    shot(c, t, T)
    c.restore()
    finish(c, n)
    a, b = black.get(i, (0, 0))
    k = max(1 - t / a if a else 0, (t - (T - b)) / b if b else 0, 0)
    if k > 0:
        c.drawRect(skia.Rect(0, 0, W, H), ink("#000000", ease(k)))


def spans(film):
    out, n = [], 0
    for i, (_, T) in enumerate(film):
        k = round(T * FPS)
        out.append((i, n, k))
        n += k
    return out


def render(job):
    file, voice, path, i, start, a, b = job
    film, black = load(file)
    film = listen(film, voice)
    surface = skia.Surface(W, H)
    c = surface.getCanvas()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-threads", "1", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for k in range(a, b):
        frame(c, film, black, i, k / FPS, start + k)
        p.stdin.write(surface.makeImageSnapshot().toarray(colorType=skia.kBGRA_8888_ColorType).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"ffmpeg failed on {path}")
    return path


def run(film, black, file):
    file, out = str(Path(file).resolve()), Path(sys.argv[1]).resolve()
    voice = str(Path(sys.argv.pop(sys.argv.index("--voice") + 1)).resolve()) if "--voice" in sys.argv else None
    if voice:
        sys.argv.remove("--voice")
    film = listen(film, voice)
    if "--stills" in sys.argv:
        when = [float(v) for v in sys.argv[sys.argv.index("--stills") + 1:]] or [0.3, 0.85]
        s, cols = skia.Surface(W, H), 5
        rows = -(-len(film) * len(when) // cols)
        big = skia.Surface(480 * cols, 853 * rows)
        for i, n, _ in spans(film):
            for j, u in enumerate(when):
                frame(s.getCanvas(), film, black, i, film[i][1] * u, n)
                k = i * len(when) + j
                x, y = k % cols * 480, k // cols * 853
                big.getCanvas().drawImageRect(s.makeImageSnapshot(), skia.Rect(x, y, x + 480, y + 853), skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
        big.makeImageSnapshot().save(str(out), skia.kJPEG)
        return
    tmp = out.parent / (out.stem + "_parts")
    tmp.mkdir(parents=True, exist_ok=True)
    jobs = [(file, voice, str(tmp / f"{i:02d}_{a:04d}.mp4"), i, n, a, min(k, a + 60)) for i, n, k in spans(film) for a in range(0, k, 60)]
    with multiprocessing.get_context("spawn").Pool(multiprocessing.cpu_count()) as pool:
        for done, _ in enumerate(pool.imap_unordered(render, jobs), 1):
            print(f"{done}/{len(jobs)}", flush=True)
    (tmp / "list.txt").write_text("".join(f"file '{j[2]}'\n" for j in jobs))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), *(["-i", str(Path(voice) / "voice.wav"), "-c:a", "aac", "-b:a", "160k", "-af", VOICE_SOUND] if voice else []), "-c:v", "copy", "-movflags", "+faststart", str(out)], check=True)
