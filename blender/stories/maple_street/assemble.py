"""Frames + mix.wav + timeline.json -> finished vertical video with one-word captions.

python assemble.py <work dir> <out.mp4> [--partial]     needs ffmpeg and numpy
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

work, target, partial = Path(sys.argv[1]), sys.argv[2], "--partial" in sys.argv
FPS, SR, W, H = 24, 22050, 1080, 1920
lines = json.loads((work / "timeline.json").read_text())
voice = np.abs(np.load(work / "voice.npy"))


def silences(a, b):
    """Quiet stretches (start, end) of at least 0.08 s between a and b seconds."""
    hop = int(0.01 * SR)
    seg = voice[int(a * SR):int(b * SR)]
    loud = np.array([seg[i:i + hop].max() if len(seg[i:i + hop]) else 0 for i in range(0, len(seg), hop)]) > 0.02
    out, start = [], None
    for i, x in enumerate([*loud, True]):
        if not x and start is None:
            start = i
        if x and start is not None:
            if i - start >= 8 and start > 0 and i < len(loud):
                out.append((a + start * 0.01, a + i * 0.01))
            start = None
    return out


def words(line):
    """Word times: phrases are pinned to the pauses in the voice, words share a phrase by length."""
    phrases = [p.split() for p in re.split(r"(?<=[,.!?])\s+", line["text"]) if p]
    gaps = sorted(sorted(silences(line["start"], line["end"]), key=lambda g: g[0] - g[1])[:len(phrases) - 1])
    if len(gaps) < len(phrases) - 1:
        phrases, gaps = [line["text"].split()], []
    edges = [line["start"], *(x for g in gaps for x in g), line["end"]]
    for k, ph in enumerate(phrases):
        a, b = edges[2 * k], edges[2 * k + 1]
        weight = [len(re.sub(r"\W", "", w)) + 1.6 for w in ph]
        t = a
        for w, x in zip(ph, weight):
            d = (b - a) * x / sum(weight)
            yield t, t + d, re.sub(r"[^\w']", "", w)
            t += d


def stamp(t):
    c = max(0, round(t * 100))
    return f"{c // 360000}:{c // 6000 % 60:02d}:{c // 100 % 60:02d}.{c % 100:02d}"


caps = [w for line in lines for w in words(line)]
events = []
for i, (a, b, w) in enumerate(caps):
    if i + 1 < len(caps) and caps[i + 1][0] - b < 0.45:
        b = caps[i + 1][0]  # hold through short pauses
    events.append(f"Dialogue: 0,{stamp(a)},{stamp(b)},Word,,0,0,0,,{{\\fscx88\\fscy88\\t(0,70,\\fscx100\\fscy100)}}{w}")
(work / "captions.ass").write_text("\n".join([
    "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
    f"Style: Word,DejaVu Sans,92,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,8,4,2,20,20,{int(H * 0.30)},1",
    "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text", *events, ""]), encoding="utf8")
total = lines[-1]["shotEnd"]
have = len(list((work / "frames").glob("f*.jpg")))
if not partial and have < round(total * FPS):
    sys.exit(f"Only {have} of {round(total * FPS)} frames are rendered.")
# The woods are lit for a big screen; lift them so they read on a phone.
edit = json.loads((work / "frames" / "edit.json").read_text())
DARK = {"max_woods": 1.35, "found_him": 1.6, "please": 1.4, "far_light": 1.6, "through_trees": 1.6, "walk_out": 1.5, "asleep": 1.15}
lift = "".join(f"eq=gamma={DARK[e['shot']]}:enable='between(n,{e['from']},{e['to'] - 1})'," for e in edit if e["shot"] in DARK)
graph = (f"[0:v]{lift}scale={W}:{H}:flags=lanczos,unsharp=5:5:0.5,eq=contrast=1.10:saturation=1.28:gamma=1.10,format=gbrp,split[a][b];"
         "[b]scale=270:480," + "lutrgb=" + ":".join(f"{c}='max(0,val-150)*1.8'" for c in "rgb") + ",gblur=sigma=8,scale=1080:1920:flags=bicubic,format=gbrp[g];"
         "[a][g]blend=all_mode=screen,format=yuv420p,vignette=PI/9,"
         f"subtitles=captions.ass,fade=t=in:d=0.4,fade=t=out:st={total - 1.4:.2f}:d=1.3[v]")
cut = ["-t", str(have / FPS)] if partial else ["-t", f"{total:.3f}"]
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-start_number", "0", "-i", "frames/f%05d.jpg", "-i", "mix.wav",
                "-filter_complex", graph, "-map", "[v]", "-map", "1:a", *cut, "-r", str(FPS), "-c:v", "libx264", "-crf", "21", "-preset", "medium",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(Path(target).resolve())], check=True, cwd=work)
print("wrote", target)
