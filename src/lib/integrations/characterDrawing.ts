/**
 * krita.characters: draw every comic character, on its own layers, in Krita.
 *
 *   ComfyUI (the engine of the Krita AI Diffusion plugin)  draws the figure on white
 *   rembg with the isnet-anime model                       cuts it out
 *   Krita (kritarunner_characters)                         places it on the background, one layer each
 *
 * Blender has only made the place: scene.render left the marks (cast) that say where each figure stands.
 */
import fs from "node:fs/promises";
import path from "node:path";
import zlib from "node:zlib";
import { createHash } from "node:crypto";
import { readIntegrationSettings } from "./settings";
import { dataRoot, ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import { runProcess, tail } from "./proc";
import type { DriverContext } from "../jobs/worker";
import { ComfyClient, pngSize } from "./comfyClient";
import type { CharacterSpec } from "../characters/characterSpec";
import { acting, characterTags, drawFrame, drawPrompt, drawQuality, drawWorkflow, inFrame, pickByName, pickModel, poseMap, sameFamily, seedOf,
 type ComicMode, type DrawOptions, type Rect } from "./comfyPlan";
import type { PanelEntry } from "./blenderDriver";

type RunKrita = (context: DriverContext, script: string, request: string, label: string) => Promise<{ code: number | null; stdout: string; stderr: string }>;

/** Minimal PNG writer (8-bit RGB). */
export function encodePng(rgb: Uint8Array, w: number, h: number): Buffer {
 const chunk = (type: string, data: Buffer) => {
  const body = Buffer.concat([Buffer.from(type, "latin1"), data]);
  const out = Buffer.alloc(body.length + 8); out.writeUInt32BE(data.length, 0); body.copy(out, 4); out.writeUInt32BE(zlib.crc32(body) >>> 0, body.length + 4);
  return out;
 };
 const head = Buffer.alloc(13); head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head[8] = 8; head[9] = 2;
 const raw = Buffer.alloc((w * 3 + 1) * h);
 for (let y = 0; y < h; y++) raw.set(rgb.subarray(y * w * 3, (y + 1) * w * 3), y * (w * 3 + 1) + 1);
 return Buffer.concat([Buffer.from("\x89PNG\r\n\x1a\n", "latin1"), chunk("IHDR", head), chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

const digest = (o: unknown) => createHash("sha256").update(JSON.stringify(o)).digest("hex").slice(0, 16);
const ANIME = ["anime", "manhwa", "manga", "webtoon", "anything", "counterfeit", "meina", "illustrious", "noob"];

interface Engine {
 client: ComfyClient; checkpoint: string; few: string | null; controlnet: string; upscaler: string | null;
 adapter: { adapter: string; vision: string } | null;
}

async function findEngine(context: DriverContext, url: string, o: Record<string, string>): Promise<Engine> {
 const client = new ComfyClient(url);
 await client.ping();
 const checkpoint = pickModel(await client.options("CheckpointLoaderSimple", "ckpt_name"), o.artCheckpoint || undefined, ANIME);
 if (!checkpoint) throw new Error("The drawing engine has no model installed. Put an anime .safetensors model in ComfyUI/models/checkpoints (see NEXT_STEPS.md, Drawn characters).");
 const controlnet = pickByName(sameFamily(await client.options("ControlNetLoader", "control_net_name"), checkpoint), o.poseControlNet || undefined, ["openpose", "pose", "union"]);
 if (!controlnet) throw new Error("The drawing engine has no OpenPose ControlNet for " + checkpoint + ", so characters cannot be placed in the panels. Install it from Krita's AI Image Generation docker (Control: Pose), or put control_v11p_sd15_openpose in ComfyUI/models/controlnet.");
 const few = pickByName(sameFamily(await client.options("LoraLoaderModelOnly", "lora_name"), checkpoint).filter(l => /8.?steps?.?cfg/i.test(l)), undefined, ["hyper"]);
 const upscaler = pickByName(await client.options("UpscaleModelLoader", "model_name"), undefined, ["anime"]);
 const adapterFile = pickByName(sameFamily(await client.options("IPAdapterModelLoader", "ipadapter_file"), checkpoint), undefined, ["plus_sd15", "ip-adapter-plus_sdxl", "ip-adapter"]);
 const vision = pickByName(await client.options("CLIPVisionLoader", "clip_name"), undefined, ["vit-h", "clip-vision_vit-h", "image_encoder"]);
 const adapter = adapterFile && vision ? { adapter: adapterFile, vision } : null;
 if (!adapter) await context.log("IP-Adapter is not installed in the drawing engine: characters follow their description only and may change a little from panel to panel.", "warn");
 return { client, checkpoint, few, controlnet, upscaler, adapter };
}

/** Draw once; a finished drawing with the same settings is reused, so a stopped job can continue. */
async function draw(context: DriverContext, e: Engine, dest: string, o: DrawOptions, uploads: { pose?: Buffer; reference?: string }): Promise<boolean> {
 const key = digest({ o, pose: uploads.pose ? createHash("sha256").update(uploads.pose).digest("hex") : null,
  reference: uploads.reference ? createHash("sha256").update(await fs.readFile(uploads.reference)).digest("hex") : null });
 const note = dest + ".json";
 if (await exists(dest) && await exists(note) && (await readJson<{ key: string }>(note)).key === key) return false;
 if (o.pose && uploads.pose) {
  const file = dest.replace(/\.png$/, "-pose.png"); await fs.writeFile(file, uploads.pose);
  o = { ...o, pose: { ...o.pose, image: await e.client.upload(file, o.prefix + "-pose.png") } };
 }
 if (o.reference && uploads.reference) o = { ...o, reference: { ...o.reference, image: await e.client.upload(uploads.reference, o.prefix + "-ref.png") } };
 const id = await e.client.queue(drawWorkflow(o));
 const images = await e.client.wait(id, { timeoutMs: 45 * 60 * 1000, isCancelled: () => context.isCancelled() });
 await e.client.download(images[images.length - 1], dest);
 await writeJson(note, { key, prompt: o.positive, seed: o.seed });
 return true;
}

export async function drawCharacters(context: DriverContext, runKrita: RunKrita) {
 const o = (await readIntegrationSettings()).krita.options || {};
 const p = context.step.params || {};
 const manifest = path.join(context.workspace, "panels", "panels.json");
 if (!await exists(manifest)) throw new Error("krita.characters needs the backgrounds first: run scene.render in manga or manhwa mode.");
 const doc = await readJson<{ panels: PanelEntry[] }>(manifest);
 const mode: ComicMode = p.layout === "manhwa" || (!p.layout && context.job.plan.mode === "manhwa") ? "manhwa" : "manga";

 const cast = new Map<string, { id: string; tags: string }>();
 for (const c of (Array.isArray(p.characters) ? p.characters : []) as { characterId?: string; name?: string }[]) {
  const file = path.join(dataRoot(), "characters", String(c.characterId) + ".json");
  if (!/^[0-9a-f-]{36}$/i.test(String(c.characterId)) || !await exists(file)) throw new Error("krita.characters: character " + String(c.name || c.characterId) + " has no saved description.");
  const spec = await readJson<CharacterSpec>(file);
  cast.set(String(c.name || spec.name), { id: spec.id, tags: characterTags(spec) });
 }
 const jobs = doc.panels.flatMap(panel => (panel.cast || []).filter(m => cast.has(m.name) && inFrame(m)).map(m => ({ panel, m })));
 if (!jobs.length) throw new Error("krita.characters: no character stands in any panel of this job.");

 const e = await findEngine(context, String(o.comfyUrl || "http://127.0.0.1:8188"), o);
 const q = drawQuality(context.job.plan.quality, e.checkpoint, !!e.few);
 await context.log("Drawing " + jobs.length + " figure(s) for " + doc.panels.length + " panel(s) with " + e.checkpoint + " (" + q.steps + " steps" + (e.few ? ", " + e.few : "") + "), posed with " + e.controlnet + (e.adapter ? ", kept on model with " + e.adapter.adapter : "") + (e.upscaler ? ", sharpened with " + e.upscaler : "") + ".");
 const settings = { checkpoint: e.checkpoint, steps: q.steps, cfg: q.cfg, sampler: q.sampler, scheduler: q.scheduler, fewStepLora: e.few, upscaler: e.upscaler };
 const extra = String(o.artPrompt || "");

 // 1. a reference sheet per character, kept with the character so every job draws the same person
 const sheets = new Map<string, string>();
 for (const [name, c] of cast) {
  if (!jobs.some(j => j.m.name === name)) continue;
  const file = path.join(await ensureDir(path.join(dataRoot(), "characters", "sheets", c.id)), mode + ".png");
  const prompt = drawPrompt(mode, c.tags, "medium", "calm expression, closed mouth, looking at viewer, facing viewer", extra);
  const fresh = await draw(context, e, file, { ...settings, ...prompt, width: 512, height: 640, seed: seedOf(c.id), prefix: "bt-sheet-" + c.id.slice(0, 8) + "-" + mode }, {});
  await context.log(name + ": " + (fresh ? "reference sheet drawn" : "using the saved reference sheet") + ".");
  sheets.set(name, file);
 }
 await context.addOutputs("characters", [...sheets.values()]);

 // 2. every figure in every panel
 const dir = await ensureDir(path.join(context.workspace, "panels", "characters"));
 const raw = await ensureDir(path.join(dir, "drawn")), cut = await ensureDir(path.join(dir, "cut"));
 const figures: { index: number; name: string; file: string; rect: Rect; depth: number }[] = [];
 for (const [k, { panel, m }] of jobs.entries()) {
  if (await context.isCancelled()) throw new Error("Cancelled.");
  const size = await pngSize(panel.tone);
  const shot = panel.shot || "medium";
  const f = drawFrame(m.points, size.width, size.height, q.area);
  const file = String(panel.index).padStart(2, "0") + "-" + m.name.toLowerCase().replace(/[^a-z0-9]+/g, "_") + ".png";
  const prompt = drawPrompt(mode, cast.get(m.name)!.tags, shot, acting(panel.line, m.name).tags, extra);
  const started = Date.now();
  const fresh = await draw(context, e, path.join(raw, file), { ...settings, ...prompt, width: f.w, height: f.h, seed: seedOf(cast.get(m.name)!.id + "#" + panel.index),
   prefix: "bt-" + context.job.id.slice(0, 8) + "-" + file.replace(".png", ""), pose: { controlnet: e.controlnet, image: "" },
   reference: e.adapter ? { ...e.adapter, image: "", weight: 0.6 } : null },
   { pose: encodePng(poseMap(m.points, size.width, size.height, f.rect, f.w, f.h), f.w, f.h), reference: sheets.get(m.name) });
  await context.log("Figure " + (k + 1) + "/" + jobs.length + ": " + m.name + " in panel " + panel.index + (fresh ? " drawn in " + Math.round((Date.now() - started) / 1000) + " s." : " already drawn."));
  figures.push({ index: panel.index, name: m.name, file, rect: f.rect, depth: m.depth });
 }

 // 3. cut them out of the white paper (one run for the whole folder: the model loads once)
 const rembg = o.cutoutPath || "rembg";
 const todo = await ensureDir(path.join(dir, "to-cut"));
 for (const f of await fs.readdir(todo)) await fs.rm(path.join(todo, f));
 for (const f of figures) await fs.copyFile(path.join(raw, f.file), path.join(todo, f.file));
 let r: { code: number | null; stdout: string; stderr: string };
 try { r = await runProcess(context, rembg, ["p", "-m", "isnet-anime", todo, cut], { label: "rembg", timeoutMs: 60 * 60 * 1000 }); }
 catch (err) { throw new Error("The cutout tool rembg did not start (" + (err instanceof Error ? err.message : String(err)) + "). Install it with: pip install \"rembg[cpu,cli]\" and set its path in Studios & integrations → Krita. The drawings are kept: start the job again and it continues from here."); }
 for (const f of figures) if (!await exists(path.join(cut, f.file))) throw new Error("rembg did not cut out " + f.file + " (exit " + r.code + "). " + tail(r.stdout + r.stderr));

 // 4. Krita places them: background below, one layer per character, farthest first
 const kraDir = await ensureDir(path.join(context.workspace, "final", "krita", "panels"));
 const request = path.join(kraDir, "krita-characters-request.json");
 const drawn = [];
 for (const panel of doc.panels) {
  const here = figures.filter(f => f.index === panel.index).sort((a, b) => b.depth - a.depth);
  if (!here.length) continue;
  const size = await pngSize(panel.tone); const nn = String(panel.index).padStart(2, "0");
  drawn.push({ index: panel.index, width: size.width, height: size.height, background: panel.tone, lines: panel.lines, mode,
   characters: here.map(f => ({ name: f.name, image: path.join(cut, f.file), rect: f.rect })),
   layer: path.join(dir, "panel-" + nn + ".png"), flat: path.join(dir, "panel-" + nn + "-flat.png"), kra: path.join(kraDir, "panel-" + nn + ".kra") });
 }
 await writeJson(request, { panels: drawn });
 const resultPath = path.join(kraDir, "krita-characters-result.json"); await fs.rm(resultPath, { force: true });
 const k = await runKrita(context, "kritarunner_characters", request, "Placing the characters in Krita");
 if (!await exists(resultPath)) throw new Error("kritarunner exited (" + k.code + ") without a result. Output: " + tail(k.stdout + k.stderr));
 const res = await readJson<{ ok: boolean; error?: string }>(resultPath);
 if (!res.ok) throw new Error("Krita reported an error: " + res.error);
 for (const d of drawn) { const panel = doc.panels.find(x => x.index === d.index)!; panel.characters = d.layer; panel.flat = d.flat; }
 await writeJson(manifest, doc);
 await context.addOutputs("characters", drawn.map(d => d.layer));
 await context.addOutputs("krita", drawn.map(d => d.kra));
 await context.log("Drew " + figures.length + " figure(s); each is its own layer in " + drawn.length + " Krita panel file(s).");
}
