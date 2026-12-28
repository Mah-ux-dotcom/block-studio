import { registerIntegrationDriver } from "../jobs/driverRegistry";
import type { DriverContext } from "../jobs/worker";
import path from "node:path";
import fs from "node:fs/promises";
import { spawn } from "node:child_process";
import { dataRoot, ensureDir, exists, readJson } from "../jobs/workspace";
import { readIntegrationSettings } from "./settings";
import { ffmpeg } from "./mediaDrivers";
import { planSlides, slideList, type LayoutPage } from "./photoStagePlan";

/**
 * PhotoStage (NCH) has no scripting interface, so BlockTales prepares everything it needs: the comic cut
 * into slides in reading order (each page, then its panels), numbered so PhotoStage keeps the order, with
 * timings from the lettering, the dialogue audio when there is one, a guide, and with FFmpeg a ready
 * preview video (slideshow.mp4) made the same way. Then it can open PhotoStage with the slides.
 */
async function prepare(context: DriverContext) {
 const p = context.step.params || {};
 const layoutFile = path.join(context.workspace, "comic", "layout.json");
 if (!await exists(layoutFile)) throw new Error("photostage.prepare needs finished comic pages (a pages.compose step before it).");
 const layout = await readJson<{ pages: (LayoutPage & { files?: { page?: string } })[] }>(layoutFile);
 const by = p.by === "page" ? "page" : "panel";
 const slides = planSlides(layout.pages, by, Number(p.pageSeconds) || 3);
 const target = await ensureDir(path.join(dataRoot(), "handoff", "photostage", "blocktales-" + context.job.id.slice(0, 8)));
 const slideDir = await ensureDir(path.join(target, "slides"));
 const pageFile = async (pg: LayoutPage & { files?: { page?: string } }) => {
  const krita = path.join(context.workspace, "final", "krita", "page-" + String(pg.index).padStart(2, "0") + ".png");
  return await exists(krita) ? krita : pg.files?.page || path.join(context.workspace, "comic", "page-" + String(pg.index).padStart(2, "0") + ".png");
 };
 const files: string[] = [];
 for (const [i, s] of slides.entries()) {
  const pg = layout.pages.find(x => x.index === s.page)!;
  const src = await pageFile(pg);
  const out = path.join(slideDir, String(i + 1).padStart(3, "0") + (s.panel === null ? "-page-" + s.page : "-p" + s.page + "-panel-" + (s.panel + 1)) + ".png");
  if (s.crop) {
   // the finished page may be saved at another size than the layout: scale the crop with it
   const [x, y, w, h] = s.crop;
   await ffmpeg(context, ["-i", src, "-vf", `crop=iw*${w / pg.width}:ih*${h / pg.height}:iw*${x / pg.width}:ih*${y / pg.height}`, "-frames:v", "1", "-update", "1", out], { label: "slide " + (i + 1) });
  } else await fs.copyFile(src, out);
  files.push(out);
 }
 await fs.writeFile(path.join(target, "slides.txt"), "#\tfile\ttime\twhat\tlettering\n" + slideList(slides, files.map(f => path.basename(f))) + "\n");
 const wav = path.join(context.workspace, "audio", "dialogue.wav");
 if (await exists(wav)) await fs.copyFile(wav, path.join(target, "dialogue.wav"));
 const total = slides.reduce((a, s) => a + s.seconds, 0);
 await fs.writeFile(path.join(target, "README-PhotoStage.md"), [
  "# BlockTales → PhotoStage", "",
  slides.length + " slides, " + total.toFixed(0) + " s in all: each page, then its panels in reading order" + (layout.pages[0]?.readingOrder === "rtl" ? " (right to left, manga)" : "") + ".", "",
  "1. Open PhotoStage → New project. Drag the whole `slides` folder into the sequence (the numbers keep the order).",
  "2. Set each slide's duration from `slides.txt` (or select all → Duration = 4 s).",
  "3. Effects → Pan and Zoom on the panel slides; Transitions → Crossfade between them.",
  (await exists(wav)) ? "4. Drag `dialogue.wav` onto the sound track." : "4. Add music or record a narration on the sound track (Record Narration).",
  "5. Export Video → MP4, 1920×1080.", "",
  "`slideshow.mp4` (when FFmpeg is set up) is the same sequence made automatically, to compare with or to use as it is.", ""].join("\n"));
 await context.log("PhotoStage project prepared: " + target + " (" + slides.length + " slides, about " + total.toFixed(0) + " s).");
 const outputs = [path.join(target, "README-PhotoStage.md"), path.join(target, "slides.txt")];
 if (p.preview !== false) {
  const settings = await readIntegrationSettings();
  if (settings.ffmpeg?.enabled) { const mp4 = await preview(context, files, slides.map(s => s.seconds), target); outputs.push(mp4); }
  else await context.log("FFmpeg is off: no preview video (slideshow.mp4).", "warn");
 }
 await context.addOutputs("handoff", outputs);
 const s = (await readIntegrationSettings()).photoStage;
 if (p.launch === true || s?.options?.openProject === "yes") {
  const exe = s?.executablePath || "";
  if (!exe || !await exists(exe)) await context.log("PhotoStage launch skipped: executable path not set or not found.", "warn");
  else { const child = spawn(exe, files, { detached: true, stdio: "ignore", windowsHide: false }); child.unref(); await context.log("Opened PhotoStage with the " + files.length + " slides."); }
 }
}

/** The slides as a 1920×1080 video: a slow push-in on every slide and a short fade through white between them. */
async function preview(context: DriverContext, files: string[], seconds: number[], target: string) {
 const fps = 30, W = 1920, H = 1080, fade = 0.4;
 const inputs: string[] = []; const parts: string[] = [];
 files.forEach((f, i) => {
  const d = seconds[i]; const n = Math.round(d * fps);
  inputs.push("-i", f);  // one picture: zoompan makes the n frames of the slide from it
  parts.push(`[${i}:v]scale=${W * 2}:${H * 2}:force_original_aspect_ratio=decrease,pad=${W * 2}:${H * 2}:(ow-iw)/2:(oh-ih)/2:white,format=yuv420p,` +
   `zoompan=z='min(1+0.06*on/${n},1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=${n}:s=${W}x${H}:fps=${fps},` +
   `fade=t=in:st=0:d=${fade}:color=white,fade=t=out:st=${Math.max(0, d - fade).toFixed(2)}:d=${fade}:color=white,setsar=1[v${i}]`);
 });
 const graph = parts.join(";") + ";" + files.map((_, i) => `[v${i}]`).join("") + `concat=n=${files.length}:v=1:a=0[vout]`;
 const out = path.join(target, "slideshow.mp4");
 const wav = path.join(target, "dialogue.wav"); const audio = await exists(wav);
 await ffmpeg(context, [...inputs, ...(audio ? ["-i", wav] : []), "-filter_complex", graph, "-map", "[vout]", ...(audio ? ["-map", files.length + ":a", "-shortest"] : []),
  "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", ...(audio ? ["-c:a", "aac"] : []), "-movflags", "+faststart", out], { label: "slideshow preview", timeoutMs: 60 * 60 * 1000 });
 const copy = path.join(await ensureDir(path.join(context.workspace, "video")), "slideshow.mp4"); await fs.copyFile(out, copy);
 await context.log("Preview video: " + out + ".");
 return out;
}

registerIntegrationDriver("photoStage", { async execute(context) {
 if (context.step.action === "photostage.prepare") return prepare(context);
 throw new Error("PhotoStage step has no supported action. Supported: photostage.prepare.");
} });
