/**
 * AI redraw of comic panels (bpy-free, IO-free; tested).
 *
 * The redraw runs on the local ComfyUI server that the Krita AI Diffusion plugin
 * (github.com/Acly/krita-ai-diffusion) installs and uses, so the same engine is in Krita for
 * touch-ups. For each panel: Blender's render is the starting picture (img2img: composition,
 * colours and lighting), Blender's Line Art guides the drawing through a line-art ControlNet,
 * and the prompt describes the style, the shot and the characters in it.
 */
import type { CharacterSpec } from "../characters/characterSpec";

export type ComicMode = "manga" | "manhwa";

/** Danbooru-style tags for a character, as anime/comic checkpoints expect them. */
export function characterTags(spec: Pick<CharacterSpec, "gender" | "age" | "hair" | "clothing" | "skinTone" | "facialHair">): string {
 const tags: string[] = [];
 const adult = spec.age >= 20;
 if (spec.gender === "female") tags.push(adult ? "1woman" : "1girl");
 else if (spec.gender === "male") tags.push(adult ? "1man" : "1boy");
 const hair = spec.hair || { length: "short", style: "straight", color: "black" };
 const length = hair.length === "bald" ? "bald" : `${hair.length} hair`;
 tags.push(hair.length === "bald" ? "bald" : [hair.color, length].filter(Boolean).join(" "));
 if (hair.style && hair.style !== "straight" && hair.length !== "bald") tags.push(`${hair.style} hair`);
 if (spec.facialHair && spec.facialHair !== "none") tags.push(spec.facialHair);
 if (spec.skinTone && !["medium", "unspecified"].includes(spec.skinTone)) tags.push(`${spec.skinTone} skin`);
 for (const c of (spec.clothing || []).slice(0, 4)) tags.push(c.toLowerCase());
 return tags.join(", ");
}

const STYLE: Record<ComicMode, { positive: string; negative: string }> = {
 manhwa: {
  positive: "masterpiece, best quality, manhwa, webtoon, korean comic art, clean lineart, cel shading, soft gradient lighting, beautiful detailed face, detailed eyes, glossy detailed hair strands, sharp jawline, vivid colours",
  negative: "lowres, worst quality, bad anatomy, bad hands, extra fingers, deformed face, blurry, 3d render, cgi, doll, plastic skin, photo, watermark, signature, text, speech bubble",
 },
 manga: {
  positive: "masterpiece, best quality, manga, monochrome, greyscale, black and white comic page art, bold ink lineart, screentone, hatching, beautiful detailed face, detailed eyes, detailed hair strands, sharp jawline",
  negative: "lowres, worst quality, colour, color, bad anatomy, bad hands, extra fingers, deformed face, blurry, 3d render, cgi, doll, photo, watermark, signature, text, speech bubble",
 },
};

const SHOT: Record<string, string> = {
 close: "close-up, portrait, face focus, looking at viewer",
 medium: "upper body, cowboy shot",
 wide: "full body, wide shot, scenery",
};

const TIME: Record<string, string> = { day: "daytime, sunlight", dusk: "sunset, golden hour", night: "night, city lights" };

export interface RedrawPanel {
 shot?: string; heads?: { name: string; visible?: boolean }[]; line?: { speaker: string; text: string };
 location?: string; timeOfDay?: string;
}

/** Positive and negative prompt for one panel. `cast` maps character names to their tags. */
export function panelPrompt(mode: ComicMode, panel: RedrawPanel, cast: Record<string, string>, extra = "") {
 const style = STYLE[mode];
 const visible = (panel.heads || []).filter(h => h.visible !== false).map(h => h.name);
 const names = visible.length ? visible : panel.line ? [panel.line.speaker] : [];
 const people = names.map(n => cast[n]).filter(Boolean);
 const count = people.length > 1 ? `${people.length}people` : "";
 const parts = [style.positive, SHOT[panel.shot || "medium"] || SHOT.medium, count, ...people.map(p => `(${p})`),
  panel.location ? panel.location.replace(/_/g, " ") : "", panel.timeOfDay ? TIME[panel.timeOfDay] || "" : "", extra];
 return { positive: parts.filter(Boolean).join(", "), negative: style.negative };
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
 if (!available.length) return null;
 if (wanted) {
  const exact = available.find(a => a === wanted) || available.find(a => a.toLowerCase().includes(wanted.toLowerCase()));
  if (exact) return exact;
 }
 for (const k of keywords) { const hit = available.find(a => a.toLowerCase().includes(k)); if (hit) return hit; }
 return available[0];
}

/** Working size for the model: the panel's aspect, longest side `longSide`, multiples of 8. */
export function workingSize(width: number, height: number, longSide: number) {
 const k = longSide / Math.max(width, height);
 const r8 = (v: number) => Math.max(64, Math.round(v * k / 8) * 8);
 return { width: r8(width), height: r8(height) };
}

export interface RedrawOptions {
 checkpoint: string; controlnet: string | null; colourImage: string; linesImage: string | null;
 positive: string; negative: string; width: number; height: number; outWidth: number; outHeight: number;
 seed: number; steps: number; cfg: number; denoise: number; lineStrength: number; prefix: string;
}

/** ComfyUI API-format workflow: img2img from the Blender render, guided by the Line Art. */
export function redrawWorkflow(o: RedrawOptions): Record<string, { class_type: string; inputs: Record<string, unknown> }> {
 const w: Record<string, { class_type: string; inputs: Record<string, unknown> }> = {
  "1": { class_type: "CheckpointLoaderSimple", inputs: { ckpt_name: o.checkpoint } },
  "2": { class_type: "CLIPTextEncode", inputs: { text: o.positive, clip: ["1", 1] } },
  "3": { class_type: "CLIPTextEncode", inputs: { text: o.negative, clip: ["1", 1] } },
  "4": { class_type: "LoadImage", inputs: { image: o.colourImage } },
  "5": { class_type: "ImageScale", inputs: { image: ["4", 0], upscale_method: "lanczos", width: o.width, height: o.height, crop: "disabled" } },
  "6": { class_type: "VAEEncode", inputs: { pixels: ["5", 0], vae: ["1", 2] } },
 };
 let positive: unknown[] = ["2", 0], negative: unknown[] = ["3", 0];
 if (o.controlnet && o.linesImage) {
  // Line Art is black ink on transparent; LoadImage's mask is 1 where transparent, so
  // MaskToImage gives black lines on white, and ImageInvert the white-on-black a line-art ControlNet expects.
  w["7"] = { class_type: "LoadImage", inputs: { image: o.linesImage } };
  w["8"] = { class_type: "MaskToImage", inputs: { mask: ["7", 1] } };
  w["9"] = { class_type: "ImageInvert", inputs: { image: ["8", 0] } };
  w["10"] = { class_type: "ImageScale", inputs: { image: ["9", 0], upscale_method: "lanczos", width: o.width, height: o.height, crop: "disabled" } };
  w["11"] = { class_type: "ControlNetLoader", inputs: { control_net_name: o.controlnet } };
  w["12"] = { class_type: "ControlNetApplyAdvanced", inputs: { positive: ["2", 0], negative: ["3", 0], control_net: ["11", 0], image: ["10", 0],
   strength: o.lineStrength, start_percent: 0, end_percent: 0.85 } };
  positive = ["12", 0]; negative = ["12", 1];
 }
 w["13"] = { class_type: "KSampler", inputs: { model: ["1", 0], positive, negative, latent_image: ["6", 0], seed: o.seed, steps: o.steps, cfg: o.cfg,
  sampler_name: "dpmpp_2m", scheduler: "karras", denoise: o.denoise } };
 w["14"] = { class_type: "VAEDecode", inputs: { samples: ["13", 0], vae: ["1", 2] } };
 w["15"] = { class_type: "ImageScale", inputs: { image: ["14", 0], upscale_method: "lanczos", width: o.outWidth, height: o.outHeight, crop: "disabled" } };
 w["16"] = { class_type: "SaveImage", inputs: { images: ["15", 0], filename_prefix: o.prefix } };
 return w;
}

/** Sampling settings per job quality (CPU / integrated graphics are slow: keep draft light). */
export function redrawQuality(quality: string) {
 return ({ draft: { longSide: 640, steps: 14 }, standard: { longSide: 768, steps: 22 }, high: { longSide: 896, steps: 28 }, maximum: { longSide: 1024, steps: 32 } } as Record<string, { longSide: number; steps: number }>)[quality]
  || { longSide: 768, steps: 22 };
}

// ---------------------------------------------------------------- characters drawn over mannequins

/**
 * Where the AI draws one character: around its mannequin (box: x0, y0, x1, y1 in pixels), grown by `grow`
 * for hair and clothes, with some of the set for context, at least `minAspect` wide for its height and
 * inside the picture. Multiples of 8, as the model needs.
 */
export function figureCrop(box: [number, number, number, number], width: number, height: number, grow: number, minAspect = 0.62) {
 let [x0, y0, x1, y1] = box;
 x0 -= grow; y0 -= grow; x1 += grow; y1 += grow;
 const pad = 0.18 * Math.max(x1 - x0, y1 - y0);
 x0 -= pad; x1 += pad; y0 -= pad; y1 += pad;
 let w = x1 - x0, h = y1 - y0;
 if (w < h * minAspect) { const d = h * minAspect - w; x0 -= d / 2; w = h * minAspect; }
 if (h < w * minAspect) { const d = w * minAspect - h; y0 -= d / 2; h = w * minAspect; }
 w = Math.min(width, Math.max(64, Math.ceil(w / 8) * 8)); h = Math.min(height, Math.max(64, Math.ceil(h / 8) * 8));
 w -= w % 8; h -= h % 8;
 const x = Math.round(Math.min(Math.max(0, x0), width - w)), y = Math.round(Math.min(Math.max(0, y0), height - h));
 return { x, y, width: w, height: h };
}

const FIGURE_SHOT: Record<string, string> = {
 close: "portrait, face focus, upper body",
 medium: "upper body, cowboy shot",
 wide: "full body, standing",
};

/** Tags for one character drawn on its own: hair colour and each garment weighted, so that one colour
 * does not bleed into another ("blue jeans" turned red hair blue in the first real run). */
export function figureTags(spec: Pick<CharacterSpec, "gender" | "age" | "hair" | "clothing" | "skinTone" | "facialHair">): string {
 const tags: string[] = [];
 const adult = spec.age >= 20;
 if (spec.gender === "female") tags.push(adult ? "1woman" : "1girl");
 else if (spec.gender === "male") tags.push(adult ? "1man" : "1boy");
 const hair = spec.hair || { length: "short", style: "straight", color: "black" };
 if (hair.length === "bald") tags.push("bald");
 else {
  if (hair.color) tags.push(`(${hair.color} hair:1.3)`);
  tags.push(`${hair.length} hair`);
  if (hair.style && hair.style !== "straight") tags.push(`${hair.style} hair`);
 }
 if (spec.facialHair && spec.facialHair !== "none") tags.push(spec.facialHair);
 if (spec.skinTone && !["medium", "unspecified"].includes(spec.skinTone)) tags.push(`${spec.skinTone} skin`);
 for (const c of (spec.clothing || []).slice(0, 4)) tags.push(`(${c.toLowerCase()}:1.1)`);
 return tags.join(", ");
}

/** Prompt for one character drawn where its mannequin stands: one person, its looks, the style. */
export function figurePrompt(mode: ComicMode, shot: string | undefined, tags: string, extra = "") {
 const style = STYLE[mode];
 if (shot === "close" || shot === "medium")  // out of frame, and their colour bleeds into what is seen
  tags = tags.split(/,\s*(?![^()]*\))/).filter(t => !/jeans|trousers|pants|shorts|skirt|shoes|boots|sneakers|socks|leggings/i.test(t)).join(", ");
 const parts = [style.positive, "solo", FIGURE_SHOT[shot || "medium"] || FIGURE_SHOT.medium, tags, extra];
 return { positive: parts.filter(Boolean).join(", "), negative: style.negative + ", multiple people, 2girls, 2boys, mannequin, doll joints, bald mannequin" };
}

export interface FigurePass {
 maskImage: string; poseImage: string; positive: string; negative: string;
 crop: { x: number; y: number; width: number; height: number };
 work: { width: number; height: number }; grow: number; feather: number; seed: number;
}

export interface CharacterOptions {
 checkpoint: string; pose: string | null; background: string; width: number; height: number;
 steps: number; cfg: number; denoise: number; poseStrength: number; figures: FigurePass[]; prefix: string;
 /** how different (sum of R, G, B, 0..3) a pixel must be from the set to count as drawn; default 0.3 */
 changed?: number;
}

type Graph = Record<string, { class_type: string; inputs: Record<string, unknown> }>;

/**
 * ComfyUI workflow: draw each character into the panel where its mannequin stands. Per figure, the panel
 * around it is cropped and enlarged to the model's size, the area of the mannequin (grown for hair and
 * clothes) is painted anew following its OpenPose skeleton, and the result is scaled back and blended in
 * through a soft-edged mask. Figures are drawn one after another, each over the previous result, so each
 * gets its own looks. Outputs: the finished panel, and the characters alone with transparency (the
 * "Characters (AI)" layer in Krita and Clip Studio). Only ComfyUI's built-in nodes are used.
 */
export function characterWorkflow(o: CharacterOptions): Graph {
 const w: Graph = {};
 let n = 0;
 const add = (class_type: string, inputs: Record<string, unknown>) => { const id = String(++n); w[id] = { class_type, inputs }; return id; };
 const ckpt = add("CheckpointLoaderSimple", { ckpt_name: o.checkpoint });
 const bg = add("LoadImage", { image: o.background });
 let panel: unknown[] = [bg, 0];
 let chars: unknown[] = [add("EmptyImage", { width: o.width, height: o.height, batch_size: 1, color: 0 }), 0];
 let alpha: unknown[] = [add("SolidMask", { value: 0, width: o.width, height: o.height }), 0];
 const cn = o.pose ? add("ControlNetLoader", { control_net_name: o.pose }) : null;
 const scaleMask = (mask: unknown[], width: number, height: number) => {
  const img = add("MaskToImage", { mask });
  const s = add("ImageScale", { image: [img, 0], upscale_method: "bilinear", width, height, crop: "disabled" });
  return [add("ImageToMask", { image: [s, 0], channel: "red" }), 0];
 };
 for (const f of o.figures) {
  const c = f.crop;
  const m = add("LoadImage", { image: f.maskImage });
  const mask = add("ImageToMask", { image: [m, 0], channel: "red" });
  const grown = add("GrowMask", { mask: [mask, 0], expand: f.grow, tapered_corners: true });
  // soft edge so the drawing melts into the set
  const gi = add("MaskToImage", { mask: [grown, 0] });
  const blurred = add("ImageBlur", { image: [gi, 0], blur_radius: Math.max(1, Math.min(31, Math.round(f.feather))), sigma: Math.min(10, Math.max(0.5, f.feather / 2)) });
  const blur = add("ImageToMask", { image: [blurred, 0], channel: "red" });
  // fade inward only: outside the painted area nothing of the model's picture may show
  const soft = add("MaskComposite", { destination: [blur, 0], source: [grown, 0], x: 0, y: 0, operation: "multiply" });
  const cropMask = add("CropMask", { mask: [grown, 0], x: c.x, y: c.y, width: c.width, height: c.height });
  const cropSoft = add("CropMask", { mask: [soft, 0], x: c.x, y: c.y, width: c.width, height: c.height });
  const cropImg = add("ImageCrop", { image: panel, x: c.x, y: c.y, width: c.width, height: c.height });
  const workImg = add("ImageScale", { image: [cropImg, 0], upscale_method: "lanczos", width: f.work.width, height: f.work.height, crop: "disabled" });
  const workMask = scaleMask([cropMask, 0], f.work.width, f.work.height);
  const pos = add("CLIPTextEncode", { text: f.positive, clip: [ckpt, 1] });
  const neg = add("CLIPTextEncode", { text: f.negative, clip: [ckpt, 1] });
  let positive: unknown[] = [pos, 0], negative: unknown[] = [neg, 0];
  if (cn) {
   const p = add("LoadImage", { image: f.poseImage });
   const pc = add("ImageCrop", { image: [p, 0], x: c.x, y: c.y, width: c.width, height: c.height });
   const ps = add("ImageScale", { image: [pc, 0], upscale_method: "nearest-exact", width: f.work.width, height: f.work.height, crop: "disabled" });
   const applied = add("ControlNetApplyAdvanced", { positive, negative, control_net: [cn, 0], image: [ps, 0], strength: o.poseStrength, start_percent: 0, end_percent: 1 });
   positive = [applied, 0]; negative = [applied, 1];
  }
  const latent = add("VAEEncode", { pixels: [workImg, 0], vae: [ckpt, 2] });
  const noisy = add("SetLatentNoiseMask", { samples: [latent, 0], mask: workMask });
  const sampled = add("KSampler", { model: [ckpt, 0], positive, negative, latent_image: [noisy, 0], seed: f.seed, steps: o.steps, cfg: o.cfg,
   sampler_name: "dpmpp_2m", scheduler: "karras", denoise: o.denoise });
  const decoded = add("VAEDecode", { samples: [sampled, 0], vae: [ckpt, 2] });
  const back = add("ImageScale", { image: [decoded, 0], upscale_method: "lanczos", width: c.width, height: c.height, crop: "disabled" });
  // keep only what the model drew anew: where its picture differs from the set (cleaned of specks), and
  // always the mannequin's own outline. The wall it repainted around the figure stays Blender's.
  const diff = add("ImageBlend", { image1: [back, 0], image2: [cropImg, 0], blend_factor: 1, blend_mode: "difference" });
  const ch = (channel: string) => [add("ImageToMask", { image: [diff, 0], channel }), 0];
  const rg = add("MaskComposite", { destination: ch("red"), source: ch("green"), x: 0, y: 0, operation: "add" });
  const rgb = add("MaskComposite", { destination: [rg, 0], source: ch("blue"), x: 0, y: 0, operation: "add" });
  const changed = add("ThresholdMask", { mask: [rgb, 0], value: o.changed ?? 0.3 });
  const opened = add("GrowMask", { mask: [add("GrowMask", { mask: [changed, 0], expand: -3, tapered_corners: true }), 0], expand: 6, tapered_corners: true });
  const core = add("CropMask", { mask: [mask, 0], x: c.x, y: c.y, width: c.width, height: c.height });
  // hair and clothes reach a little past the mannequin; specks further out are repainted wall
  const near = add("GrowMask", { mask: [core, 0], expand: Math.max(2, Math.round(f.grow * 0.75)), tapered_corners: true });
  const nearOpened = add("MaskComposite", { destination: [opened, 0], source: [near, 0], x: 0, y: 0, operation: "and" });
  const kept = add("MaskComposite", { destination: [nearOpened, 0], source: [core, 0], x: 0, y: 0, operation: "or" });
  const ki = add("MaskToImage", { mask: [kept, 0] });
  const kb = add("ImageBlur", { image: [ki, 0], blur_radius: 3, sigma: 1.5 });
  const keptSoft = add("ImageToMask", { image: [kb, 0], channel: "red" });
  const blend = add("MaskComposite", { destination: [keptSoft, 0], source: [cropSoft, 0], x: 0, y: 0, operation: "multiply" });
  panel = [add("ImageCompositeMasked", { destination: panel, source: [back, 0], x: c.x, y: c.y, resize_source: false, mask: [blend, 0] }), 0];
  // the layer keeps the drawing's full colour wherever it may show; its transparency does the blending
  chars = [add("ImageCompositeMasked", { destination: chars, source: [back, 0], x: c.x, y: c.y, resize_source: false, mask: [cropMask, 0] }), 0];
  alpha = [add("MaskComposite", { destination: alpha, source: [blend, 0], x: c.x, y: c.y, operation: "add" }), 0];
 }
 add("SaveImage", { images: panel, filename_prefix: o.prefix + "-panel" });
 const inv = add("InvertMask", { mask: alpha }); // JoinImageWithAlpha takes a mask as ComfyUI keeps them (1 = transparent)
 const rgba = add("JoinImageWithAlpha", { image: chars, alpha: [inv, 0] });
 add("SaveImage", { images: [rgba, 0], filename_prefix: o.prefix + "-characters" });
 return w;
}

/**
 * Line-art redraw prompt: the panel's own contents (shot, who is in it, where, when) with inking words, so the
 * model redraws what is in this panel and nothing else, with clean linework to ink from.
 */
export function lineartPrompt(mode: ComicMode, panel: RedrawPanel, cast: Record<string, string>, extra = "") {
 const p = panelPrompt(mode, panel, cast, extra);
 return { positive: "crisp clean lineart, bold ink outlines, detailed linework, sharp contours, " + p.positive,
  negative: p.negative + ", sketch, messy lines, blurry lines, watercolor, painterly, soft edges, extra people, extra limbs" };
}
