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
/** Body tags from the spec, so the redraw draws the build the 3D model has (any character). */
export function bodyTags(spec: { gender?: string; muscle?: number; height?: number }): string {
 const t: string[] = [];
 const m = typeof spec.muscle === "number" ? spec.muscle : 0.5;
 const male = spec.gender === "male";
 if (m >= 0.8) t.push(male ? "very muscular, broad shoulders, defined muscles, veiny forearms" : "muscular, toned arms, defined muscles");
 else if (m >= 0.6) t.push(male ? "muscular, broad shoulders" : "athletic, toned");
 else if (male) t.push("broad shoulders");
 if (typeof spec.height === "number" && spec.height >= 1.82) t.push("very tall");
 return t.join(", ");
}

const FACE_TAGS: Record<string, Record<string, string>> = {
 jaw: { square: "square jaw", sharp: "sharp jawline, narrow chin", long: "long face", round: "round face" },
 eyes: { hooded: "half-closed eyes, heavy eyelids", droopy: "tareme, droopy eyes", sharp: "tsurime, sharp eyes", narrow: "narrow eyes", round: "large eyes", deep: "deep-set eyes" },
 browWeight: { thick: "thick eyebrows", thin: "thin eyebrows" },
 brows: { angled: "v-shaped eyebrows", arched: "arched eyebrows", straight: "straight eyebrows" },
 nose: { hooked: "aquiline nose", wide: "wide nose", sharp: "sharp nose" },
 lips: { full: "full lips", thin: "thin lips" },
 cheekbones: { high: "high cheekbones" },
 neck: { long: "long neck", thick: "thick neck" },
};

export function characterTags(spec: Pick<CharacterSpec, "gender" | "age" | "hair" | "clothing" | "skinTone" | "facialHair"> & { muscle?: number; height?: number; face?: CharacterSpec["face"] }): string {
 const tags: string[] = [];
 const adult = spec.age >= 20;
 if (spec.gender === "female") tags.push(adult ? "1woman" : "1girl");
 else if (spec.gender === "male") tags.push(adult ? "1man" : "1boy");
 const hair = spec.hair || { length: "short", style: "straight", color: "black" };
 const length = hair.length === "bald" ? "bald" : `${hair.length} hair`;
 tags.push(hair.length === "bald" ? "bald" : [hair.color, length].filter(Boolean).join(" "));
 if (hair.style && hair.style !== "straight" && hair.length !== "bald") tags.push(`${hair.style} hair`);
 if (spec.facialHair && spec.facialHair !== "none") tags.push(spec.facialHair);
 const skinTag: Record<string, string> = { fair: "pale skin", light: "light skin", medium: "tan skin", tan: "tan skin", olive: "olive skin", dark: "dark skin", deep: "dark skin, very dark skin" };
 if (spec.skinTone && skinTag[spec.skinTone]) tags.push(skinTag[spec.skinTone]);
 const body = bodyTags(spec);
 if (body) tags.push(body);
 for (const [feature, trait] of Object.entries(spec.face || {})) { const t = FACE_TAGS[feature]?.[String(trait)]; if (t) tags.push(t); }
 for (const c of (spec.clothing || []).slice(0, 4)) tags.push(c.toLowerCase());
 return tags.join(", ");
}

const STYLE: Record<ComicMode, { positive: string; negative: string }> = {
 manhwa: {
  positive: "masterpiece, best quality, manhwa, webtoon, korean comic art, bold clean lineart, thick outlines, defined anatomy lines, cel shading, hard-edged shadows, sharp shadow shapes, dramatic lighting, tall, long legs, slender proportions, sharp jawline, detailed hair strands",
  negative: "lowres, worst quality, bad anatomy, bad hands, extra fingers, deformed face, blurry, 3d render, cgi, doll, plastic skin, photo, watermark, signature, text, speech bubble, chibi, big head, short legs, stubby, soft shading, airbrushed, painterly, sketchy lines, messy lines, thin faint lines",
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

/** Expression tags for a panel's mood (from the prompt: "Kai says angrily", "close-up of Mara smiling"). */
export const MOOD_TAGS: Record<string, string> = {
 smiling: "smile, happy", laughing: "laughing, open mouth, smile, closed eyes", angry: "angry, frown, furrowed brow, glaring",
 sad: "sad, frown, downcast eyes", crying: "crying, tears, sad", blushing: "blush, embarrassed, shy",
 surprised: "surprised, wide eyes, open mouth", nervous: "nervous, sweatdrop, awkward smile", serious: "serious, closed mouth, sharp eyes",
 scared: "scared, wide eyes, trembling",
};

/** Faces at a distance: anime models smile by default, so unless the mood asks for a smile, wide and
 * medium shots get a calm face and smiling goes in the negative prompt. */
const SMILES = new Set(["smiling", "laughing"]);
export function expressionTags(shot: string | undefined, mood: string | undefined) {
 if (mood && MOOD_TAGS[mood]) return { positive: `(${MOOD_TAGS[mood]}:1.2)`, negative: SMILES.has(mood) ? "" : mood === "nervous" ? "big smile, grin, laughing" : "smile, grin, laughing, teeth" };
 if (shot === "close") return { positive: "", negative: "" };
 return { positive: "(closed mouth, calm expression:1.15)", negative: "smile, grin, laughing, open mouth, teeth" };
}

const TIME: Record<string, string> = { day: "daytime, sunlight", dusk: "sunset, golden hour", night: "night, city lights" };
/** Indoors the light words must not open the room up to a sky or a city. */
const TIME_INDOOR: Record<string, string> = { day: "indoors, daylight", dusk: "indoors, warm evening light", night: "indoors, night, dark room, dim warm lamp light, dark windows" };
const INDOOR_NEGATIVE = "outdoors, cityscape, skyline, sky, street";
const NIGHT_INDOOR_NEGATIVE = "sunlight, daytime, bright sky, sunset";

/** Location presets that are rooms (the rest are outside). */
export function isIndoor(location?: string): boolean {
 return !!location && /^(hallway|classroom|cafe|shop|office|kitchen|living_room|bedroom)$/.test(location);
}

/** Wide shots: figures are small, so hair-length words make stray locks; keep colour and style only. */
export function wideShotTags(tags: string): string {
 return tags.replace(/\b(?:long|medium|short)\s+hair\b/g, "hair");
}

/** Redraw strength per panel: wide shots are redrawn less, so small figures keep Blender's shapes. */
export function panelDenoise(base: number, shot?: string): number {
 // wide shots stay close to the set; close-ups a little closer to the sculpted face (jaw, cheekbones).
 // Only a little: the face's shape is held by Blender's own lines, inked whole in the finishing pass,
 // and the body's detail by the drawn muscle lines, so the drawing keeps enough freedom for expression
 if (shot === "wide") return Math.max(0.2, Math.round((base - 0.06) * 100) / 100);
 if (shot === "close") return Math.max(0.3, Math.round((base - 0.05) * 100) / 100);
 return base;
}

export interface RedrawPanel {
 shot?: string; heads?: { name: string; visible?: boolean; x?: number; y?: number; mouthY?: number }[]; line?: { speaker: string; text: string };
 location?: string; timeOfDay?: string; interior?: boolean; mood?: string;
 /** one mask per character (Blender ID render), for regional prompting */
 masks?: { name: string; file: string; skin?: string; coverage?: number }[];
}

/** Base skin colour (sRGB 0..1) per skin tone; the same values as blender/build_logic.py. "medium", the
 * default, is the creator's own base #CBA693 (the finishing pass derives the light #EBCBB2-at-78% and
 * the shadow #AA6C5D-at-70% tiers from it). */
export const SKIN_SRGB: Record<string, [number, number, number]> = {
 fair: [0.93, 0.80, 0.72], light: [0.88, 0.72, 0.62], medium: [0.796, 0.651, 0.576], tan: [0.85, 0.65, 0.55],
 olive: [0.69, 0.53, 0.38], dark: [0.45, 0.30, 0.21], deep: [0.28, 0.18, 0.13],
};
export function skinColour(tone?: string): [number, number, number] { return SKIN_SRGB[tone || "medium"] || SKIN_SRGB.medium; }

/** Positive and negative prompt for one panel. `cast` maps character names to their tags. With
 * `people: false` the character tags are left out (the base prompt of a regional redraw). */
export function panelPrompt(mode: ComicMode, panel: RedrawPanel, cast: Record<string, string>, extra = "", people = true) {
 const style = STYLE[mode];
 const indoor = panel.interior ?? isIndoor(panel.location);
 const names = panelNames(panel);
 const tags = names.map(n => cast[n]).filter(Boolean).map(t => panel.shot === "wide" ? wideShotTags(t) : t);
 const count = tags.length > 1 ? `${tags.length}people` : "";
 const face = expressionTags(panel.shot, panel.mood);
 const parts = [style.positive, SHOT[panel.shot || "medium"] || SHOT.medium, count, ...(people ? tags.map(p => `(${p})`) : []), face.positive,
  panel.location ? panel.location.replace(/_/g, " ") : "", panel.timeOfDay ? (indoor ? TIME_INDOOR : TIME)[panel.timeOfDay] || "" : indoor ? "indoors" : "", extra];
 const negative = [style.negative, face.negative, indoor ? INDOOR_NEGATIVE : "", indoor && panel.timeOfDay === "night" ? NIGHT_INDOOR_NEGATIVE : ""].filter(Boolean).join(", ");
 return { positive: parts.filter(Boolean).join(", "), negative };
}

function panelNames(panel: RedrawPanel) {
 const visible = (panel.heads || []).filter(h => h.visible !== false).map(h => h.name);
 return visible.length ? visible : panel.line ? [panel.line.speaker] : [];
}

/** Regional prompts for a panel with two or more visible characters that each have a mask: the base
 * prompt (style, shot, place, light; no character tags) covers the whole panel, and each character's
 * tags apply only inside their own mask, so one character's hair colour cannot land on the other.
 * Null when the panel needs no regions. */
export function regionalPrompts(mode: ComicMode, panel: RedrawPanel, cast: Record<string, string>, extra = "") {
 const masks = (panel.masks || []).filter(m => (m.coverage ?? 1) > 0.002);
 const names = panelNames(panel).filter(n => cast[n] && masks.some(m => m.name === n));
 if (names.length < 2) return null;
 const style = STYLE[mode];
 const mood = expressionTags(panel.shot, panel.mood).positive;
 const regions = names.map(n => {
  const t = panel.shot === "wide" ? wideShotTags(cast[n]) : cast[n];
  return { name: n, mask: masks.find(m => m.name === n)!.file, positive: [style.positive.split(", ").slice(0, 3).join(", "), `(${t}:1.15)`, mood].filter(Boolean).join(", ") };
 });
 return { base: panelPrompt(mode, panel, cast, extra, false), regions };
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
 /** regional prompting: each character's prompt inside their mask (an uploaded white-on-black image) */
 regions?: { mask: string; positive: string }[];
 /** a separate VAE (models/vae); null: the checkpoint's own */
 vae?: string | null;
}

/** ComfyUI API-format workflow: img2img from the Blender render, guided by the Line Art. */
export function redrawWorkflow(o: RedrawOptions): Record<string, { class_type: string; inputs: Record<string, unknown> }> {
 const w: Record<string, { class_type: string; inputs: Record<string, unknown> }> = {
  "1": { class_type: "CheckpointLoaderSimple", inputs: { ckpt_name: o.checkpoint } },
  "2": { class_type: "CLIPTextEncode", inputs: { text: o.positive, clip: ["1", 1] } },
  "3": { class_type: "CLIPTextEncode", inputs: { text: o.negative, clip: ["1", 1] } },
  "4": { class_type: "LoadImage", inputs: { image: o.colourImage } },
  "5": { class_type: "ImageScale", inputs: { image: ["4", 0], upscale_method: "lanczos", width: o.width, height: o.height, crop: "disabled" } },
  // clipped whites (a white shirt in full light) come back yellow-green from img2img: multiply the
  // start picture by a warm off-white first, so nothing is at 255
  "17": { class_type: "EmptyImage", inputs: { width: o.width, height: o.height, batch_size: 1, color: 0xede9e3 } },
  "18": { class_type: "ImageBlend", inputs: { image1: ["5", 0], image2: ["17", 0], blend_factor: 1, blend_mode: "multiply" } },
  "6": { class_type: "VAEEncode", inputs: { pixels: ["18", 0], vae: ["1", 2] } },
 };
 const vae: unknown[] = o.vae ? ["19", 0] : ["1", 2];
 if (o.vae) { w["19"] = { class_type: "VAELoader", inputs: { vae_name: o.vae } }; w["6"].inputs.vae = vae; }
 let positive: unknown[] = ["2", 0], negative: unknown[] = ["3", 0];
 for (const [k, r] of (o.regions || []).entries()) {
  const id = (n: number) => String(30 + k * 4 + n);
  w[id(0)] = { class_type: "LoadImage", inputs: { image: r.mask } };
  w[id(1)] = { class_type: "ImageToMask", inputs: { image: [id(0), 0], channel: "red" } };
  w[id(2)] = { class_type: "CLIPTextEncode", inputs: { text: r.positive, clip: ["1", 1] } };
  w[id(3)] = { class_type: "ConditioningSetMask", inputs: { conditioning: [id(2), 0], mask: [id(1), 0], strength: 1, set_cond_area: "default" } };
  const c = String(29 - k);
  w[c] = { class_type: "ConditioningCombine", inputs: { conditioning_1: positive, conditioning_2: [id(3), 0] } };
  positive = [c, 0];
 }
 if (o.controlnet && o.linesImage) {
  // Line Art is black ink on transparent; LoadImage's mask is 1 where transparent, so
  // MaskToImage gives black lines on white, and ImageInvert the white-on-black a line-art ControlNet expects.
  w["7"] = { class_type: "LoadImage", inputs: { image: o.linesImage } };
  w["8"] = { class_type: "MaskToImage", inputs: { mask: ["7", 1] } };
  w["9"] = { class_type: "ImageInvert", inputs: { image: ["8", 0] } };
  w["10"] = { class_type: "ImageScale", inputs: { image: ["9", 0], upscale_method: "lanczos", width: o.width, height: o.height, crop: "disabled" } };
  w["11"] = { class_type: "ControlNetLoader", inputs: { control_net_name: o.controlnet } };
  w["12"] = { class_type: "ControlNetApplyAdvanced", inputs: { positive, negative, control_net: ["11", 0], image: ["10", 0],
   strength: o.lineStrength, start_percent: 0, end_percent: 0.9 } };
  positive = ["12", 0]; negative = ["12", 1];
 }
 w["13"] = { class_type: "KSampler", inputs: { model: ["1", 0], positive, negative, latent_image: ["6", 0], seed: o.seed, steps: o.steps, cfg: o.cfg,
  sampler_name: "dpmpp_2m", scheduler: "karras", denoise: o.denoise } };
 w["14"] = { class_type: "VAEDecode", inputs: { samples: ["13", 0], vae } };
 w["15"] = { class_type: "ImageScale", inputs: { image: ["14", 0], upscale_method: "lanczos", width: o.outWidth, height: o.outHeight, crop: "disabled" } };
 w["16"] = { class_type: "SaveImage", inputs: { images: ["15", 0], filename_prefix: o.prefix } };
 return w;
}

export interface FaceBox { name: string; x: number; y: number; size: number }

/** Faces too small for the model to draw (wide and medium shots): a square around each visible head,
 * in pixels of the panel, to redraw close up and paste back (as an artist draws faces at full detail).
 * The head's centre-to-mouth distance gives its size; heads over ~maxHead px tall are left alone. */
export function faceBoxes(panel: RedrawPanel, width: number, height: number, maxHead = 260): FaceBox[] {
 const out: FaceBox[] = [];
 for (const h of panel.heads || []) {
  if (h.visible === false || h.x == null || h.y == null || h.mouthY == null) continue;
  if (h.x < 0.02 || h.x > 0.98 || h.y < 0.02 || h.y > 0.98) continue;
  const d = (h.mouthY - h.y) * height;
  if (d < 6 || d * 3.2 > maxHead) continue;
  const size = Math.round(Math.min(Math.max(d * 9, 96), width, height));
  const cx = h.x * width, cy = h.y * height + 0.4 * d;
  const x = Math.round(Math.min(Math.max(cx - size / 2, 0), width - size));
  const y = Math.round(Math.min(Math.max(cy - size / 2, 0), height - size));
  out.push({ name: h.name, x, y, size });
 }
 return out;
}

export interface FaceOptions {
 checkpoint: string; controlnet: string | null; image: string; linesImage: string | null;
 faces: (FaceBox & { positive: string; mask: string | null })[]; negative: string;
 seed: number; steps: number; cfg: number; denoise: number; prefix: string; work?: number; vae?: string | null;
}

/** Face-detail pass (ComfyUI API format): each face box is cropped from the redrawn panel, redrawn at
 * `work` px with its character's prompt (and the line art), scaled back and pasted with a feathered
 * mask that stays inside the character's outline. */
export function faceWorkflow(o: FaceOptions): Record<string, { class_type: string; inputs: Record<string, unknown> }> {
 const w: Record<string, { class_type: string; inputs: Record<string, unknown> }> = {
  "1": { class_type: "CheckpointLoaderSimple", inputs: { ckpt_name: o.checkpoint } },
  "2": { class_type: "LoadImage", inputs: { image: o.image } },
  "3": { class_type: "CLIPTextEncode", inputs: { text: o.negative, clip: ["1", 1] } },
 };
 const work = o.work || 512;
 const vae: unknown[] = o.vae ? ["8", 0] : ["1", 2];
 if (o.vae) w["8"] = { class_type: "VAELoader", inputs: { vae_name: o.vae } };
 if (o.controlnet && o.linesImage) {
  w["4"] = { class_type: "LoadImage", inputs: { image: o.linesImage } };
  w["5"] = { class_type: "MaskToImage", inputs: { mask: ["4", 1] } };
  w["6"] = { class_type: "ImageInvert", inputs: { image: ["5", 0] } };
  w["7"] = { class_type: "ControlNetLoader", inputs: { control_net_name: o.controlnet } };
 }
 let dest: unknown[] = ["2", 0];
 for (const [k, f] of o.faces.entries()) {
  const id = (n: number) => String(100 + k * 20 + n);
  w[id(0)] = { class_type: "ImageCrop", inputs: { image: ["2", 0], width: f.size, height: f.size, x: f.x, y: f.y } };
  w[id(1)] = { class_type: "ImageScale", inputs: { image: [id(0), 0], upscale_method: "lanczos", width: work, height: work, crop: "disabled" } };
  w[id(2)] = { class_type: "VAEEncode", inputs: { pixels: [id(1), 0], vae } };
  w[id(3)] = { class_type: "CLIPTextEncode", inputs: { text: f.positive, clip: ["1", 1] } };
  let pos: unknown[] = [id(3), 0], neg: unknown[] = ["3", 0];
  if (w["7"]) {
   w[id(4)] = { class_type: "ImageCrop", inputs: { image: ["6", 0], width: f.size, height: f.size, x: f.x, y: f.y } };
   w[id(5)] = { class_type: "ImageScale", inputs: { image: [id(4), 0], upscale_method: "lanczos", width: work, height: work, crop: "disabled" } };
   w[id(6)] = { class_type: "ControlNetApplyAdvanced", inputs: { positive: pos, negative: neg, control_net: ["7", 0], image: [id(5), 0],
    strength: 0.55, start_percent: 0, end_percent: 0.7 } };
   pos = [id(6), 0]; neg = [id(6), 1];
  }
  w[id(7)] = { class_type: "KSampler", inputs: { model: ["1", 0], positive: pos, negative: neg, latent_image: [id(2), 0], seed: o.seed + k,
   steps: o.steps, cfg: o.cfg, sampler_name: "dpmpp_2m", scheduler: "karras", denoise: o.denoise } };
  w[id(8)] = { class_type: "VAEDecode", inputs: { samples: [id(7), 0], vae } };
  w[id(9)] = { class_type: "ImageScale", inputs: { image: [id(8), 0], upscale_method: "lanczos", width: f.size, height: f.size, crop: "disabled" } };
  // feathered square, cut to the character's own outline (grown a little) so the background stays
  const feather = Math.max(4, Math.round(f.size / 5));
  w[id(10)] = { class_type: "SolidMask", inputs: { value: 1, width: f.size, height: f.size } };
  w[id(11)] = { class_type: "FeatherMask", inputs: { mask: [id(10), 0], left: feather, top: feather, right: feather, bottom: feather } };
  let mask: unknown[] = [id(11), 0];
  if (f.mask) {
   w[id(12)] = { class_type: "LoadImage", inputs: { image: f.mask } };
   w[id(13)] = { class_type: "ImageToMask", inputs: { image: [id(12), 0], channel: "red" } };
   w[id(14)] = { class_type: "CropMask", inputs: { mask: [id(13), 0], x: f.x, y: f.y, width: f.size, height: f.size } };
   w[id(15)] = { class_type: "GrowMask", inputs: { mask: [id(14), 0], expand: Math.max(2, Math.round(f.size / 24)), tapered_corners: true } };
   w[id(16)] = { class_type: "MaskComposite", inputs: { destination: [id(11), 0], source: [id(15), 0], x: 0, y: 0, operation: "multiply" } };
   mask = [id(16), 0];
  }
  w[id(17)] = { class_type: "ImageCompositeMasked", inputs: { destination: dest, source: [id(9), 0], x: f.x, y: f.y, resize_source: false, mask } };
  dest = [id(17), 0];
 }
 w["99"] = { class_type: "SaveImage", inputs: { images: dest, filename_prefix: o.prefix } };
 return w;
}

/** The prompt for one face of the face-detail pass. */
export function facePrompt(mode: ComicMode, tags: string, mood?: string, shot = "wide") {
 const mo = expressionTags(shot, mood).positive;
 return [STYLE[mode].positive, "portrait, face focus, upper body", tags ? `(${tags})` : "", mo].filter(Boolean).join(", ");
}

/** Sampling settings per job quality (CPU / integrated graphics are slow: keep draft light). */
export function redrawQuality(quality: string) {
 return ({ draft: { longSide: 640, steps: 14 }, standard: { longSide: 768, steps: 22 }, high: { longSide: 896, steps: 28 }, maximum: { longSide: 1024, steps: 32 } } as Record<string, { longSide: number; steps: number }>)[quality]
  || { longSide: 768, steps: 22 };
}
