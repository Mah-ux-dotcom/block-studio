import fs from "node:fs/promises";
import path from "node:path";
import { ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import type { DriverContext } from "../jobs/worker";
import type { QualityLevel } from "../types";
import { cleanStory } from "../story/storyPlan";
import { estimateTimeline, toAss, type Cue } from "./animationPlan";

/** Frame size (short side), frames per second and Cycles samples; the finished file is always 1080p. */
export const STORY_QUALITY: Record<QualityLevel, { side: number; fps: number; samples: number }> = {
 draft: { side: 360, fps: 12, samples: 5 }, standard: { side: 540, fps: 24, samples: 6 }, high: { side: 720, fps: 24, samples: 8 }, maximum: { side: 1080, fps: 30, samples: 12 },
};
interface Rendered { framesDir: string; fps: number; frames: number; duration: number; music: string; cues: Cue[]; memories: [number, number][]; wide: boolean; voiced: boolean }
const resultFile = (workspace: string) => path.join(workspace, "story", "story.json");

/** Storyboard -> frames and music (or one still per line). */
export async function renderStory(context: DriverContext, blender: (config: string, out: string) => Promise<unknown>) {
 const p = context.step.params || {};
 const story = cleanStory(p.story);
 const stills = p.stills === true, wide = p.aspect === "wide";
 const timeline = path.join(context.workspace, "audio", "timeline.json");
 const voiced = !stills && await exists(timeline);
 const cues = voiced ? await readJson<Cue[]>(timeline) : estimateTimeline(story.lines.map(l => ({ speaker: "Narrator", text: l.text })), 0.35);
 if (cues.length !== story.lines.length) throw new Error("The voice has " + cues.length + " lines but the storyboard has " + story.lines.length + ". Make the voice from the same storyboard.");
 const q = STORY_QUALITY[stills ? "draft" : context.job.plan.quality];
 const long = Math.round(q.side * 16 / 9 / 2) * 2;
 const config = { ...story, cues, fps: q.fps, samples: q.samples, width: wide ? long : q.side, height: wide ? q.side : long, engine: String(p.engine || "auto"), seed: Number(p.seed) || 11, stills, music: p.music === true };
 const out = await ensureDir(path.join(context.workspace, "story"));
 const cfgPath = path.join(out, "storyboard.json"); await writeJson(cfgPath, config);
 await context.log(stills ? "Rendering one picture for each of the " + story.lines.length + " lines." : "Rendering " + story.lines.length + " lines, about " + Math.round(cues.at(-1)!.end + 2.6) + " s of video (" + config.width + "x" + config.height + ", " + q.fps + " fps). This is the long step.");
 // Blender writes progress.json after every frame; report it about every tenth
 const progress = path.join(out, "progress.json"); let told = 0; const started = Date.now();
 await fs.rm(progress, { force: true });
 const watch = setInterval(async () => {
  try {
   const { done, total } = await readJson<{ done: number; total: number }>(progress); const tenth = Math.floor(done / total * 10);
   if (tenth > told && done < total) { told = tenth; const left = (Date.now() - started) / done * (total - done) / 60000; await context.log("Rendered " + done + " of " + total + " pictures, about " + Math.max(1, Math.round(left)) + " min left."); }
  } catch { /* not written yet, or being replaced */ }
 }, 5000);
 try {
  try { await blender(cfgPath, out); }
  catch (e) {
   // no working GPU driver: EEVEE takes the whole Blender process down, so start again with Cycles
   const crashed = e instanceof Error && e.message.startsWith("Blender exited with code");
   if (!crashed || config.engine === "cycles" || await context.isCancelled()) throw e;
   await context.log("Blender stopped while rendering with EEVEE (usually a missing or old GPU driver). Trying again with Cycles, which is slower.", "warn");
   config.engine = "cycles"; await writeJson(cfgPath, config);
   await blender(cfgPath, out);
  }
 } finally { clearInterval(watch); }
 const reportPath = path.join(out, "story-report.json");
 const report = await readJson<{ status: string; errors: string[]; warnings: string[]; engine: string; fps: number; frames: number; duration: number; files: string[]; memories: [number, number][] }>(reportPath);
 if (report.status !== "succeeded") throw new Error("Story render failed: " + report.errors.join("; "));
 for (const w of report.warnings) await context.log(w, "warn");
 if (stills) { await context.addOutputs("storyboard", report.files); await context.log("Storyboard ready: " + report.files.length + " pictures."); return; }
 const result: Rendered = { framesDir: path.join(out, "frames"), fps: report.fps, frames: report.frames, duration: report.duration, music: path.join(out, "music.wav"), cues, memories: report.memories, wide, voiced };
 await writeJson(resultFile(context.workspace), result);
 await context.addOutputs("reports", [reportPath]);
 await context.log("Rendered " + report.frames + " frames (" + report.duration.toFixed(1) + " s) with " + report.engine + ".");
}

/** One caption per word. A word before a comma or full stop inside a line also gets the pause after it. */
export function storyCaptions(cues: Cue[]): { start: number; end: number; text: string }[] {
 const out: { start: number; end: number; text: string }[] = [];
 cues.forEach((c, k) => {
  const words = c.text.split(/\s+/).filter(w => /[\p{L}\p{N}]/u.test(w));
  const weights = words.map((w, i) => w.replace(/[^\p{L}\p{N}]/gu, "").length + 1.6 + (i < words.length - 1 && /[,.;:!?…-]["')]*$/.test(w) ? 3 : 0));
  const total = weights.reduce((a, b) => a + b, 0); let t = c.start;
  words.forEach((w, i) => {
   let end = t + (c.end - c.start) * weights[i] / total;
   const next = cues[k + 1]; const start = t; t = end;
   if (i === words.length - 1 && next && next.start - end < 0.6) end = next.start; // hold through the short pause between lines
   out.push({ start: +start.toFixed(3), end: +end.toFixed(3), text: w.replace(/^[^\p{L}\p{N}$#]+|[^\p{L}\p{N}%]+$/gu, "") });
  });
 });
 return out;
}

/** The cover picture: a sharp frame, brighter, with an optional title near the top. */
export function coverGraph(wide: boolean, title: boolean) {
 const [w, h] = wide ? [1920, 1080] : [1080, 1920];
 return `scale=${w}:${h}:flags=lanczos,unsharp=5:5:0.6,eq=contrast=1.09:saturation=1.3:gamma=1.07` + (title ? ",subtitles=cover.ass" : "");
}
/** Break a title into short rows, so it can be big. */
export function titleRows(title: string, width = 13): string[] {
 const rows: string[] = [];
 for (const w of title.replace(/\s+/g, " ").trim().split(" ").filter(Boolean)) { const last = rows.length - 1; if (last >= 0 && (rows[last] + " " + w).length <= width) rows[last] += " " + w; else rows.push(w); }
 return rows.slice(0, 5);
}

/** Picture: upscale, desaturate memories, glow, vignette, captions, fades. Sound: music ducked under the voice. */
export function storyGraph(r: { duration: number; memories: [number, number][]; wide: boolean; voiced: boolean }, captions: string | null) {
 const [w, h] = r.wide ? [1920, 1080] : [1080, 1920]; const d = r.duration;
 const memory = r.memories.length ? ",eq=saturation=0.3:enable='" + r.memories.map(([a, b]) => `between(t,${a.toFixed(3)},${b.toFixed(3)})`).join("+") + "'" : "";
 const lift = (["r", "g", "b"] as const).map(c => `${c}='max(0,val-165)*1.7'`).join(":");
 const picture = `[0:v]scale=${w}:${h}:flags=lanczos,unsharp=5:5:0.5,eq=contrast=1.07:saturation=1.22:gamma=1.05${memory},format=gbrp,split[a][b];`
  + `[b]scale=${w / 4}:${h / 4},lutrgb=${lift},gblur=sigma=8,scale=${w}:${h}:flags=bicubic,format=gbrp[g];[a][g]blend=all_mode=screen,format=yuv420p,vignette=PI/9`
  + (captions ? `,subtitles=${captions}` : "") + `,fade=t=in:d=0.3,fade=t=out:st=${Math.max(0, d - 1.3).toFixed(2)}:d=1.2[v]`;
 const end = `atrim=end=${d.toFixed(3)}`;
 const sound = r.voiced
  ? `[2:a]aresample=44100,aformat=channel_layouts=stereo,apad,${end},asplit[say][key];[1:a]aformat=channel_layouts=stereo,${end}[m];[m][key]sidechaincompress=threshold=0.03:ratio=4:attack=40:release=450[bed];[say][bed]amix=inputs=2:normalize=0,alimiter=limit=0.93:level=0[s]`
  : `[1:a]aformat=channel_layouts=stereo,${end}[s]`;
 return picture + ";" + sound;
}

export async function assembleStory(context: DriverContext, ffmpeg: (args: string[], cwd: string) => Promise<unknown>) {
 const p = context.step.params || {};
 if (!await exists(resultFile(context.workspace))) throw new Error("story.assemble needs a rendered story: run a story.render step first.");
 const r = await readJson<Rendered>(resultFile(context.workspace));
 const dir = path.join(context.workspace, "story"); const wav = path.join(context.workspace, "audio", "dialogue.wav");
 const voiced = r.voiced && await exists(wav);
 const captions = p.captions !== false;
 // the folder is ffmpeg's working directory, so the subtitles filter gets a plain name (Windows drive letters break its parser)
 if (captions) await fs.writeFile(path.join(dir, "captions.ass"), toAss(storyCaptions(r.cues), r.wide ? 1920 : 1080, r.wide ? 1080 : 1920, { size: 0.088, margin: r.wide ? 0.1 : 0.3 }), "utf8");
 const out = path.join(await ensureDir(path.join(context.workspace, "final")), "story-video.mp4");
 await ffmpeg(["-framerate", String(r.fps), "-start_number", "0", "-i", path.join(r.framesDir, "f%05d.jpg"), "-i", r.music, ...(voiced ? ["-i", wav] : []),
  "-filter_complex", storyGraph({ ...r, voiced }, captions ? "captions.ass" : null) + (p.silent === true ? ";[s]anullsink" : ""), "-map", "[v]", ...(p.silent === true ? [] : ["-map", "[s]"]), "-t", r.duration.toFixed(3), "-r", String(r.fps),
  ...(p.silent === true ? ["-an"] : []), "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], dir);
 await context.addOutputs("video", [out]);
 const cover = p.cover && typeof p.cover === "object" ? p.cover as { line?: unknown; title?: unknown } : null;
 if (cover) {
  const cue = r.cues[Math.max(0, Math.min(r.cues.length - 1, Math.round(Number(cover.line)) || 0))];
  const frame = Math.max(0, Math.min(r.frames - 1, Math.floor((cue.start + (cue.end - cue.start) * 0.6) * r.fps)));
  const rows = titleRows(String(cover.title ?? "").slice(0, 60).toUpperCase());
  const [w, h] = r.wide ? [1920, 1080] : [1080, 1920];
  if (rows.length) await fs.writeFile(path.join(dir, "cover.ass"), toAss([{ start: 0, end: 60, text: rows.join("\n") }], w, h, { size: r.wide ? 0.13 : 0.125, margin: 0.06 }).replace(/\\fad\(40,0\)/, "\\an8").replace(rows.join("\n"), rows.map(x => x.replace(/[{}\\]/g, "")).join("\\N")), "utf8");
  const picture = path.join(path.dirname(out), "cover.jpg");
  await ffmpeg(["-i", path.join(r.framesDir, "f" + String(frame).padStart(5, "0") + ".jpg"), "-vf", coverGraph(r.wide, rows.length > 0), "-frames:v", "1", "-q:v", "2", picture], dir);
  await context.addOutputs("cover", [picture]);
 }
 await context.log("Finished video: " + r.duration.toFixed(1) + " s" + (p.silent === true ? ", no sound" : voiced ? " with narration" : ", no narration (music and captions only)") + ".");
}
