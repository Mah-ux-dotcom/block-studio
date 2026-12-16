/**
 * Pure timing helpers for Roblox-style animations (no file or process access; unit-tested).
 *
 * A job's dialogue lives in one timeline (audio/timeline.json, written by audio.assemble).
 * Each animation.render step animates one scene: it takes a slice of that timeline, rebased
 * to zero. The Blender clip then starts with an intro (walk-in) and ends with an outro,
 * so the clip's audio is the slice of dialogue.wav, delayed by the intro.
 */
export interface Cue { index: number; speaker: string; text: string; start: number; end: number; }
export interface ClipInfo {
 /** First image of the clip: frames/frame_%04d.png in this folder. */
 framesDir: string; fps: number; frames: number;
 /** Seconds of picture before the first line (the clip's audio is delayed by this). */
 audioOffset: number;
 /** Timeline slice this clip voices, in dialogue.wav seconds; null when the clip has no dialogue. */
 audio: { from: number; to: number } | null;
 /** Cue indices (timeline.json "index") spoken in this clip. */
 cues: number[];
}

/** Rough speaking time when no voices were synthesised: about 14 characters a second, at least 1.2 s. */
export function estimateTimeline(lines: { speaker: string; text: string }[], gap = 0.4): Cue[] {
 let t = 0;
 return lines.map((l, i) => {
  const d = Math.max(1.2, l.text.length / 14);
  const cue = { index: i + 1, speaker: l.speaker, text: l.text, start: t, end: t + d };
  t += d + gap;
  return cue;
 });
}

/** Cues for one scene, rebased so the scene's first line starts at 0. */
export function sliceTimeline(cues: Cue[], indices: number[] | undefined): { cues: Cue[]; from: number; to: number } | null {
 const picked = indices && indices.length ? cues.filter(c => indices.includes(c.index)) : cues;
 if (!picked.length) return null;
 const from = Math.min(...picked.map(c => c.start));
 const to = Math.max(...picked.map(c => c.end));
 return { cues: picked.map(c => ({ ...c, start: +(c.start - from).toFixed(3), end: +(c.end - from).toFixed(3) })), from, to };
}

/** Where every clip starts in the finished video, and the subtitles moved onto that time line. */
export function editDecision(clips: ClipInfo[], cues: Cue[]) {
 let t = 0;
 const placed = clips.map(c => {
  const length = c.frames / c.fps;
  const at = t;
  t += length;
  return { ...c, at, length };
 });
 const subtitles: Cue[] = [];
 for (const c of placed) {
  if (!c.audio) continue;
  for (const cue of cues.filter(q => c.cues.includes(q.index))) {
   const start = c.at + c.audioOffset + (cue.start - c.audio.from);
   const end = Math.min(c.at + c.length, c.at + c.audioOffset + (cue.end - c.audio.from));
   if (end > start) subtitles.push({ ...cue, index: subtitles.length + 1, start: +start.toFixed(3), end: +end.toFixed(3) });
  }
 }
 return { clips: placed, subtitles, duration: t };
}

/**
 * FFmpeg filter graph for the finished video: clip k is input k (an image sequence) and the
 * dialogue track is input `audioInput`. Each clip's audio is its slice of the dialogue,
 * delayed by the clip's intro and padded or cut to the clip's length; clips play back to back.
 */
export function muxGraph(clips: { length: number; audioOffset: number; audio: { from: number; to: number } | null }[], audioInput: number | null, subtitles: string | null) {
 const parts: string[] = [];
 clips.forEach((c, k) => {
  parts.push(`[${k}:v]setpts=PTS-STARTPTS,format=yuv420p[v${k}]`);
  const len = c.length.toFixed(3);
  if (audioInput !== null && c.audio) {
   const delay = Math.round(c.audioOffset * 1000);
   parts.push(`[${audioInput}:a]atrim=start=${c.audio.from.toFixed(3)}:end=${c.audio.to.toFixed(3)},asetpts=PTS-STARTPTS,aresample=44100,aformat=channel_layouts=stereo,adelay=${delay}|${delay},apad,atrim=end=${len}[a${k}]`);
  } else {
   parts.push(`anullsrc=r=44100:cl=stereo,atrim=end=${len}[a${k}]`);
  }
 });
 const inputs = clips.map((_, k) => `[v${k}][a${k}]`).join("");
 parts.push(`${inputs}concat=n=${clips.length}:v=1:a=1[vc][ac]`);
 parts.push(subtitles ? `[vc]subtitles=${subtitles}:force_style='Fontsize=22,Outline=2,MarginV=28'[vout]` : `[vc]null[vout]`);
 return parts.join(";");
}
