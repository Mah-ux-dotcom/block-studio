/**
 * Drawing comic characters (IO-free; tested).
 *
 * Manga and manhwa characters are drawn, never modelled. The drawing engine is the local ComfyUI
 * server that the Krita AI Diffusion plugin (github.com/Acly/krita-ai-diffusion) installs and uses,
 * so the same engine is in Krita for touch-ups. For every character in every panel:
 *   - the prompt says who it is, how the shot is framed and how the line is acted;
 *   - an OpenPose ControlNet puts the figure exactly where Blender's camera sees the character's mark;
 *   - IP-Adapter shows the engine the character's own reference sheet, so they stay the same person.
 */
import type { CharacterSpec } from "../characters/characterSpec";

export type ComicMode = "manga" | "manhwa";
export type Pose = "relaxed" | "talk" | "point" | "crossed" | "pockets";
export type Point = [number, number] | null;
export interface CastMember { name: string; pose: string; depth: number; points: Point[] }
export interface Rect { x: number; y: number; w: number; h: number }
type Node = { class_type: string; inputs: Record<string, unknown> };
export type Workflow = Record<string, Node>;

/** Danbooru-style tags for a character, as anime/comic checkpoints expect them. */
export function characterTags(spec: Pick<CharacterSpec, "gender" | "age" | "hair" | "clothing" | "skinTone" | "facialHair"> & { details?: string[] }): string {
 const tags: string[] = [];
 // these models only know the words 1girl/1boy for "one woman/man"; the age is said separately
 if (spec.gender === "female") tags.push("1girl");
 else if (spec.gender === "male") tags.push("1boy", "male focus");
 tags.push(spec.age >= 60 ? "old" : spec.age >= 35 ? "mature adult" : spec.age >= 18 ? "adult" : spec.age >= 13 ? "teenage" : "child");
 const hair = spec.hair || { length: "short", style: "straight", color: "black" };
 const length = hair.length === "bald" ? "bald" : `${hair.length} hair`;
 tags.push(hair.length === "bald" ? "bald" : [hair.color, length].filter(Boolean).join(" "));
 if (hair.style && hair.style !== "straight" && hair.length !== "bald") tags.push(`${hair.style} hair`);
 if (spec.facialHair && spec.facialHair !== "none") tags.push(spec.facialHair);
 if (spec.skinTone && !["medium", "unspecified"].includes(spec.skinTone)) tags.push(`${spec.skinTone} skin`);
 for (const c of (spec.clothing || []).slice(0, 4)) tags.push(`(${c.toLowerCase()}:1.15)`);
 for (const d of (spec.details || []).slice(0, 3)) tags.push(d.toLowerCase());
 return tags.join(", ");
}

/** How a character acts in a panel: read from the line they say, or listening to someone else's. */
export function acting(line: { speaker: string; text: string } | undefined, name: string): { pose: Pose; tags: string } {
 const text = line?.text || "";
 const s = text.toLowerCase();
 if (!line) return { pose: "relaxed", tags: "calm expression, closed mouth" };
 if (line.speaker !== name) {
  const narrated = /^(narrator|narration|voice ?over)$/i.test(line.speaker);
  return { pose: narrated ? "pockets" : "relaxed", tags: narrated ? "serious expression, closed mouth" : "listening, serious expression, closed mouth" };
 }
 if (/\b(sorry|sad|cry|crying|miss you|goodbye|lost|alone)\b/.test(s)) return { pose: "relaxed", tags: "sad expression, frown, open mouth" };
 if (/\b(move|get out|out of my way|stop|leave|go away|you there)\b/.test(s)) return { pose: "point", tags: "arrogant, glaring, v-shaped eyebrows, open mouth, pointing at viewer" };
 if (/!/.test(text)) return { pose: "talk", tags: "shouting, angry, v-shaped eyebrows, open mouth" };
 if (/\b(ha|haha|love|great|thanks|thank|happy|nice)\b/.test(s)) return { pose: "talk", tags: "smile, happy, open mouth" };
 if (/\?/.test(text)) return { pose: "crossed", tags: "crossed arms, raised eyebrow, annoyed, open mouth" };
 return { pose: "pockets", tags: "determined, serious expression, slightly open mouth, hands in pockets" };
}

const STYLE: Record<ComicMode, { positive: string; negative: string }> = {
 manhwa: { positive: "masterpiece, best quality, manhwa, webtoon, clean lineart, cel shading, detailed eyes, detailed face, glossy hair, vivid colours", negative: "" },
 manga: { positive: "masterpiece, best quality, (monochrome, greyscale:1.3), manga, black and white, bold ink lineart, screentone, high contrast, detailed eyes, detailed face", negative: "colour, color, " },
};
const NEGATIVE = "lowres, worst quality, low quality, bad anatomy, bad hands, extra fingers, missing fingers, extra arms, deformed, blurry, 3d, cgi, photo, watermark, signature, text, speech bubble, multiple views, 2girls, 2boys, multiple people, nsfw, cleavage, bare shoulders, midriff";
const SHOT: Record<string, string> = {
 close: "close-up, portrait, face focus",
 medium: "upper body, cowboy shot",
 wide: "full body, standing",
};

export function drawPrompt(mode: ComicMode, tags: string, shot: string, act: string, extra = "") {
 const st = STYLE[mode];
 const child = /\bchild\b/.test(tags);
 return {
  positive: [st.positive, "solo", tags, SHOT[shot] || SHOT.medium, act, extra, "simple background, white background"].filter(Boolean).join(", "),
  negative: st.negative + NEGATIVE + (child ? "" : ", child"),
 };
}

/** ComfyUI lists a combo input either as [options] or, in newer versions, as ["COMBO", {options}]. */
export function comboOptions(spec: unknown): string[] {
 if (!Array.isArray(spec)) return [];
 if (Array.isArray(spec[0])) return spec[0].map(String);
 if (spec[0] === "COMBO" && spec[1] && typeof spec[1] === "object" && Array.isArray((spec[1] as { options?: unknown[] }).options))
  return ((spec[1] as { options: unknown[] }).options).map(String);
 return [];
}

/** The wanted model if installed; else the first whose name has one of the keywords; else the first. */
export function pickModel(available: string[], wanted: string | undefined, keywords: string[]): string | null {
 return pickByName(available, wanted, keywords) || available[0] || null;
}
/** Like pickModel, but never falls back to an unrelated file. */
export function pickByName(available: string[], wanted: string | undefined, keywords: string[]): string | null {
 if (wanted) {
  const exact = available.find(a => a === wanted) || available.find(a => a.toLowerCase().includes(wanted.toLowerCase()));
  if (exact) return exact;
 }
 for (const k of keywords) { const hit = available.find(a => a.toLowerCase().includes(k)); if (hit) return hit; }
 return null;
}
export const isXL = (checkpoint: string) => /xl|illustrious|pony|noob/i.test(checkpoint);
/** Add-on models (ControlNet, IP-Adapter, LoRA) that belong to the checkpoint's family. */
export function sameFamily(files: string[], checkpoint: string) {
 return files.filter(f => isXL(checkpoint) ? /xl|union|illustrious|noob/i.test(f) : !/xl|flux|sd3|qwen|vit-?g/i.test(f));
}

/** Drawing size and steps. `few`: a few-step LoRA (Hyper-SD) is installed, about 3x faster. */
export function drawQuality(quality: string, checkpoint: string, few: boolean) {
 const k = isXL(checkpoint) ? 1.5 : 1;
 const area = ({ draft: 512 * 640, standard: 512 * 768, high: 640 * 832, maximum: 640 * 960 } as Record<string, number>)[quality] || 512 * 768;
 const steps = few ? 8 : ({ draft: 18, standard: 24, high: 28, maximum: 32 } as Record<string, number>)[quality] || 24;
 return { area: area * k * k, steps, cfg: few ? 5 : 6.5, sampler: few ? "ddim" : "dpmpp_2m", scheduler: few ? "sgm_uniform" : "karras" };
}

const NECK = 1, HEAD = [0, 14, 15, 16, 17];
/** How big the head is in the frame (pixels), from the neck-to-face distance. */
function headSize(px: ([number, number] | null)[]) {
 const neck = px[NECK]; const face = HEAD.map(i => px[i]).filter((p): p is [number, number] => !!p);
 if (!neck || !face.length) return 0;
 const cx = face.reduce((s, p) => s + p[0], 0) / face.length, cy = face.reduce((s, p) => s + p[1], 0) / face.length;
 return Math.hypot(cx - neck[0], cy - neck[1]) * 1.35;
}

/** True when enough of the character's face is in the frame to be worth drawing. */
export function inFrame(m: CastMember) {
 const neck = m.points[NECK]; if (!neck) return false;
 const face = HEAD.map(i => m.points[i]).filter((p): p is [number, number] => !!p);
 const x = face.length ? face.reduce((s, p) => s + p[0], 0) / face.length : neck[0];
 const y = face.length ? face.reduce((s, p) => s + p[1], 0) / face.length : neck[1];
 return x > 0.03 && x < 0.97 && y > -0.02 && y < 1;
}

/**
 * The part of the panel (in panel pixels; it may reach past the edges) that the drawing covers:
 * the whole figure with room for hair and sleeves, cut at the panel's bottom edge. It has exactly the
 * aspect of the working size returned with it, so the drawing maps straight back onto the panel.
 */
export function drawFrame(points: Point[], width: number, height: number, area: number): { rect: Rect; w: number; h: number } {
 const px = points.map(p => p ? [p[0] * width, p[1] * height] as [number, number] : null);
 const seen = px.filter((p): p is [number, number] => !!p);
 const head = headSize(px) || height * 0.1;
 const cut = height * 1.0;
 const xs = seen.filter(p => p[1] <= cut + head).map(p => p[0]);
 const all = xs.length ? xs : seen.map(p => p[0]);
 let x0 = Math.min(...all) - head * 0.95, x1 = Math.max(...all) + head * 0.95;
 let y0 = Math.min(...seen.map(p => p[1])) - head * 0.95, y1 = Math.min(Math.max(...seen.map(p => p[1])) + head * 0.45, cut);
 // aspect the models draw well: between 1:2 and 1.25:1; grow the short side, upward or sideways
 let w = x1 - x0, h = y1 - y0;
 if (w / h < 0.5) { const g = h * 0.5 - w; x0 -= g / 2; x1 += g / 2; }
 else if (w / h > 1.25) y0 -= w / 1.25 - h;
 w = x1 - x0; h = y1 - y0;
 const r64 = (v: number) => Math.max(256, Math.round(v / 64) * 64);
 const W = r64(Math.sqrt(area * w / h)), H = r64(Math.sqrt(area * h / w));
 if (W / H > w / h) { const g = h * W / H - w; x0 -= g / 2; x1 += g / 2; } else y0 -= w * H / W - h;
 y1 = Math.max(y1, y0 + 1);
 return { rect: { x: x0, y: y0, w: x1 - x0, h: y1 - y0 }, w: W, h: H };
}

// ---- OpenPose picture: the colours and limb order the ControlNet was trained on
const LIMBS = [[1, 2], [1, 5], [2, 3], [3, 4], [5, 6], [6, 7], [1, 8], [8, 9], [9, 10], [1, 11], [11, 12], [12, 13], [1, 0], [0, 14], [14, 16], [0, 15], [15, 17]];
const COLOURS = [[255, 0, 0], [255, 85, 0], [255, 170, 0], [255, 255, 0], [170, 255, 0], [85, 255, 0], [0, 255, 0], [0, 255, 85], [0, 255, 170], [0, 255, 255], [0, 170, 255], [0, 85, 255], [0, 0, 255], [85, 0, 255], [170, 0, 255], [255, 0, 255], [255, 0, 170], [255, 0, 85]];

/** RGB pixels of the pose picture: a character's points inside `rect`, drawn at w x h. */
export function poseMap(points: Point[], width: number, height: number, rect: Rect, w: number, h: number): Uint8Array {
 const out = new Uint8Array(w * h * 3);
 const at = points.map(p => p ? [(p[0] * width - rect.x) / rect.w * w, (p[1] * height - rect.y) / rect.h * h] as [number, number] : null);
 const paint = (x0: number, y0: number, x1: number, y1: number, inside: (x: number, y: number) => boolean, c: number[], k: number) => {
  for (let y = Math.max(0, Math.floor(y0)); y <= Math.min(h - 1, Math.ceil(y1)); y++)
   for (let x = Math.max(0, Math.floor(x0)); x <= Math.min(w - 1, Math.ceil(x1)); x++)
    if (inside(x, y)) for (let i = 0; i < 3; i++) out[(y * w + x) * 3 + i] = Math.round(c[i] * k);
 };
 LIMBS.forEach(([a, b], n) => {
  const p = at[a], q = at[b]; if (!p || !q) return;
  const mx = (p[0] + q[0]) / 2, my = (p[1] + q[1]) / 2, len = Math.hypot(q[0] - p[0], q[1] - p[1]) / 2 || 1;
  const ux = (q[0] - p[0]) / 2 / len, uy = (q[1] - p[1]) / 2 / len, t = 4;
  paint(mx - len - t, my - len - t, mx + len + t, my + len + t,
   (x, y) => { const dx = x - mx, dy = y - my, l = dx * ux + dy * uy, s = -dx * uy + dy * ux; return (l / len) ** 2 + (s / t) ** 2 <= 1; }, COLOURS[n], 0.6);
 });
 at.forEach((p, n) => { if (p) paint(p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4, (x, y) => (x - p[0]) ** 2 + (y - p[1]) ** 2 <= 16, COLOURS[n], 1); });
 return out;
}

/** Stable seed from text, so the same character and panel draw the same way again. */
export function seedOf(text: string) {
 let h = 2166136261;
 for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); }
 return (h >>> 0) % 2147483647;
}

export interface DrawOptions {
 checkpoint: string; positive: string; negative: string; width: number; height: number; seed: number;
 steps: number; cfg: number; sampler: string; scheduler: string; prefix: string;
 fewStepLora?: string | null;
 pose?: { controlnet: string; image: string } | null;
 reference?: { adapter: string; vision: string; image: string; weight: number } | null;
 upscaler?: string | null;
}

/** ComfyUI API-format workflow: one character on white, posed and kept on model. */
export function drawWorkflow(o: DrawOptions): Workflow {
 const w: Workflow = {
  "1": { class_type: "CheckpointLoaderSimple", inputs: { ckpt_name: o.checkpoint } },
  "2": { class_type: "CLIPSetLastLayer", inputs: { clip: ["1", 1], stop_at_clip_layer: -2 } },
  "3": { class_type: "CLIPTextEncode", inputs: { text: o.positive, clip: ["2", 0] } },
  "4": { class_type: "CLIPTextEncode", inputs: { text: o.negative, clip: ["2", 0] } },
  "5": { class_type: "EmptyLatentImage", inputs: { width: o.width, height: o.height, batch_size: 1 } },
 };
 let model: unknown[] = ["1", 0], positive: unknown[] = ["3", 0], negative: unknown[] = ["4", 0];
 if (o.fewStepLora) {
  w["6"] = { class_type: "LoraLoaderModelOnly", inputs: { model, lora_name: o.fewStepLora, strength_model: 1 } };
  model = ["6", 0];
 }
 if (o.reference) {
  w["7"] = { class_type: "LoadImage", inputs: { image: o.reference.image } };
  w["8"] = { class_type: "IPAdapterModelLoader", inputs: { ipadapter_file: o.reference.adapter } };
  w["9"] = { class_type: "CLIPVisionLoader", inputs: { clip_name: o.reference.vision } };
  w["10"] = { class_type: "IPAdapterAdvanced", inputs: { model, ipadapter: ["8", 0], clip_vision: ["9", 0], image: ["7", 0], weight: o.reference.weight,
   weight_type: "linear", combine_embeds: "concat", start_at: 0, end_at: 0.8, embeds_scaling: "V only" } };
  model = ["10", 0];
 }
 if (o.pose) {
  w["11"] = { class_type: "LoadImage", inputs: { image: o.pose.image } };
  w["12"] = { class_type: "ControlNetLoader", inputs: { control_net_name: o.pose.controlnet } };
  w["13"] = { class_type: "ControlNetApplyAdvanced", inputs: { positive, negative, control_net: ["12", 0], image: ["11", 0], strength: 0.9, start_percent: 0, end_percent: 0.75 } };
  positive = ["13", 0]; negative = ["13", 1];
 }
 w["14"] = { class_type: "KSampler", inputs: { model, positive, negative, latent_image: ["5", 0], seed: o.seed, steps: o.steps, cfg: o.cfg, sampler_name: o.sampler, scheduler: o.scheduler, denoise: 1 } };
 w["15"] = { class_type: "VAEDecode", inputs: { samples: ["14", 0], vae: ["1", 2] } };
 let image: unknown[] = ["15", 0];
 if (o.upscaler) { // sharp comic lines at page size; brought back to 2x so the files stay small
  w["16"] = { class_type: "UpscaleModelLoader", inputs: { model_name: o.upscaler } };
  w["17"] = { class_type: "ImageUpscaleWithModel", inputs: { upscale_model: ["16", 0], image } };
  w["18"] = { class_type: "ImageScale", inputs: { image: ["17", 0], upscale_method: "area", width: o.width * 2, height: o.height * 2, crop: "disabled" } };
  image = ["18", 0];
 }
 w["19"] = { class_type: "SaveImage", inputs: { images: image, filename_prefix: o.prefix } };
 return w;
}
