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

/** Expression tags for a panel's mood (from the prompt: "Kai says angrily", "close-up of Mara smiling"). */
export const MOOD_TAGS: Record<string, string> = {
 smiling: "smile, happy", laughing: "laughing, open mouth, smile, closed eyes", angry: "angry, frown, furrowed brow, glaring",
 sad: "sad, frown, downcast eyes", crying: "crying, tears, sad", blushing: "blush, embarrassed, shy",
 surprised: "surprised, wide eyes, open mouth", nervous: "nervous, sweatdrop, awkward smile", serious: "serious, closed mouth, sharp eyes",
 scared: "scared, wide eyes, trembling",
};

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
 return shot === "wide" ? Math.max(0.2, Math.round((base - 0.13) * 100) / 100) : base;
}

export interface RedrawPanel {
 shot?: string; heads?: { name: string; visible?: boolean }[]; line?: { speaker: string; text: string };
 location?: string; timeOfDay?: string; interior?: boolean; mood?: string;
}

/** Positive and negative prompt for one panel. `cast` maps character names to their tags. */
export function panelPrompt(mode: ComicMode, panel: RedrawPanel, cast: Record<string, string>, extra = "") {
 const style = STYLE[mode];
 const indoor = panel.interior ?? isIndoor(panel.location);
 const visible = (panel.heads || []).filter(h => h.visible !== false).map(h => h.name);
 const names = visible.length ? visible : panel.line ? [panel.line.speaker] : [];
 const wide = panel.shot === "wide";
 const people = names.map(n => cast[n]).filter(Boolean).map(t => wide ? wideShotTags(t) : t);
 const count = people.length > 1 ? `${people.length}people` : "";
 const parts = [style.positive, SHOT[panel.shot || "medium"] || SHOT.medium, count, ...people.map(p => `(${p})`), panel.mood && MOOD_TAGS[panel.mood] ? `(${MOOD_TAGS[panel.mood]}:1.2)` : "",
  panel.location ? panel.location.replace(/_/g, " ") : "", panel.timeOfDay ? (indoor ? TIME_INDOOR : TIME)[panel.timeOfDay] || "" : indoor ? "indoors" : "", extra];
 const negative = [style.negative, indoor ? INDOOR_NEGATIVE : "", indoor && panel.timeOfDay === "night" ? NIGHT_INDOOR_NEGATIVE : ""].filter(Boolean).join(", ");
 return { positive: parts.filter(Boolean).join(", "), negative };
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
