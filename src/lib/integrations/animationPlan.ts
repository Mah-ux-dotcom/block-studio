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

/** One caption per word, short-video style: each cue's words share its time in proportion to their length. */
export function wordCaptions(cues: Cue[]): { start: number; end: number; text: string }[] {
 const out: { start: number; end: number; text: string }[] = [];
 for (const c of cues) {
  const words = c.text.split(/\s+/).filter(Boolean);
  if (!words.length) continue;
  const weights = words.map(w => w.replace(/[^\p{L}\p{N}]/gu, "").length + 1.5);
  const total = weights.reduce((a, b) => a + b, 0);
  let t = c.start;
  words.forEach((w, i) => {
   const d = (c.end - c.start) * weights[i] / total;
   out.push({ start: +t.toFixed(3), end: +(t + d).toFixed(3), text: w.replace(/[.,;:]+$/, "") });
   t += d;
  });
 }
 return out;
}

function assTime(t: number) {
 const cs = Math.max(0, Math.round(t * 100));
 const h = Math.floor(cs / 360000), m = Math.floor(cs / 6000) % 60, s = Math.floor(cs / 100) % 60, c = cs % 100;
 return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}.${String(c).padStart(2, "0")}`;
}

/** ASS subtitles: bold white words with a thick black outline, a little under the middle of the frame. */
export function toAss(words: { start: number; end: number; text: string }[], width: number, height: number) {
 const size = Math.round(Math.min(width, height) * 0.105);
 const esc = (t: string) => t.replace(/[{}]/g, "").replace(/\\/g, "");
 return [
  "[Script Info]", "ScriptType: v4.00+", `PlayResX: ${width}`, `PlayResY: ${height}`, "WrapStyle: 2", "",
  "[V4+ Styles]",
  "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
  `Style: Word,Segoe UI Black,${size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,${Math.max(2, Math.round(size * 0.09))},${Math.max(1, Math.round(size * 0.05))},2,20,20,${Math.round(height * 0.385)},1`,
  "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
  ...words.map(w => `Dialogue: 0,${assTime(w.start)},${assTime(w.end)},Word,,0,0,0,,{\\fad(40,0)}${esc(w.text)}`),
  "",
 ].join("\n");
}

/**
 * FFmpeg filter graph for the finished video: clip k is input k (an image sequence) and the
 * dialogue track is input `audioInput`. Each clip's audio is its slice of the dialogue,
 * delayed by the clip's intro and padded or cut to the clip's length; clips play back to back.
 */
export function muxGraph(clips: { length: number; audioOffset: number; audio: { from: number; to: number } | null }[], audioInput: number | null, subtitles: string | null,
 look: { glow?: boolean; height?: number; music?: number; musicVolume?: number } = {}) {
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
 let v = "vc";
 if (look.glow) {
  // warm, saturated grade with a soft bloom on the bright parts (screen-blended blur), as in
  // short-form Roblox story videos
  const sigma = Math.max(4, Math.round((look.height || 720) * 0.012));
  parts.push(`[vc]format=gbrp,split[gb][gs];[gs]curves=all='0/0 0.62/0 1/1',gblur=sigma=${sigma}[gg];[gb][gg]blend=all_mode=screen:all_opacity=0.55,eq=saturation=1.16:contrast=1.07:brightness=0.015,colorbalance=rs=0.03:gs=0.01:bs=-0.04,vignette=angle=PI/5.4,format=yuv420p[vl]`);
  v = "vl";
 }
 if (look.music !== undefined) {
  parts.push(`[ac]asplit[voice][key]`, `[${look.music}:a]aresample=44100,aformat=channel_layouts=stereo,volume=${look.musicVolume ?? 0.22}[bed]`,
   "[bed][key]sidechaincompress=threshold=0.02:ratio=5:attack=30:release=450[ducked]", "[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[mix]");
 }
 if (!subtitles) parts.push(`[${v}]null[vout]`);
 else if (subtitles.endsWith(".ass")) parts.push(`[${v}]subtitles=${subtitles}[vout]`);
 else parts.push(`[${v}]subtitles=${subtitles}:force_style='Fontsize=22,Outline=2,MarginV=28'[vout]`);
 return parts.join(";");
}
