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
import type { CharacterLook } from "../characters/characterLook";

export type ComicMode = "manga" | "manhwa";

/** Danbooru-style tags for a character, as anime/comic checkpoints expect them. */
export function characterTags(spec: Pick<CharacterSpec, "gender" | "age" | "hair" | "clothing" | "skinTone" | "facialHair"> & Partial<Pick<CharacterSpec, "look" | "muscle">>): string {
 const tags: string[] = [];
 const adult = spec.age >= 20;
 if (spec.gender === "female") tags.push(adult ? "1woman" : "1girl");
 else if (spec.gender === "male") tags.push(adult ? "1man" : "1boy");
 const hair = spec.hair || { length: "short", style: "straight", color: "black" };
 const length = hair.length === "bald" ? "bald" : `${hair.length} hair`;
 tags.push(hair.length === "bald" ? "bald" : [hair.color, length].filter(Boolean).join(" "));
 if (hair.style && hair.style !== "straight" && hair.length !== "bald") tags.push(`${hair.style} hair`);
 if (spec.facialHair && spec.facialHair !== "none") tags.push(spec.facialHair);
 if (spec.skinTone && !["medium", "unspecified"].includes(spec.skinTone)) tags.push(["dark", "deep"].includes(spec.skinTone) ? "(dark skin:1.4), dark-skinned " + (spec.gender === "female" ? "female" : "male") : `${spec.skinTone} skin`);
 if ((spec.muscle ?? 0) >= 0.7) tags.push("muscular");
 tags.push(...lookTags(spec.look));
 for (const c of (spec.clothing || []).slice(0, 4)) tags.push(c.toLowerCase());
 return tags.join(", ");
}

/** The described face as tags, so the drawing keeps what was moulded. */
export function lookTags(look: CharacterLook | undefined): string[] {
 const l = look || {}, tags: string[] = [];
 if (l.eyeColor) tags.push(`${l.eyeColor} eyes`);
 const say = (v: number | undefined, high: string, low: string) => { if (v !== undefined && Math.abs(v) >= 0.5) tags.push(v > 0 ? high : low); };
 say(l.jaw, "sharp jawline", "soft jawline"); say(l.chinPoint, "pointed chin", "round chin"); say(l.cheekbones, "high cheekbones", "soft cheeks");
 if ((l.eyeOpen ?? 0) <= -0.5) tags.push((l.eyeTilt ?? 0) < 0 ? "sleepy eyes" : "narrow eyes"); else if ((l.eyeSize ?? 0) >= 0.5) tags.push("large eyes");
 say(l.eyeTilt, "tsurime", "tareme"); say(l.browThickness, "thick eyebrows", "thin eyebrows"); say(l.noseLength, "long nose", "small nose"); say(l.noseWidth, "wide nose", "narrow nose");
 say(l.lipFullness, "full lips", "thin lips");
 if (l.shirtless) tags.push("topless male"); if ((l.abs ?? 0) >= 0.8) tags.push("abs");
 if (l.bangs && l.bangs !== "none") tags.push("bangs");
 return tags;
}

const STYLE: Record<ComicMode, { positive: string; negative: string }> = {
 manhwa: {
  positive: "masterpiece, best quality, manhwa, webtoon, korean comic art, clean lineart, cel shading, soft gradient lighting, beautiful detailed face, detailed eyes, glossy detailed hair strands, vivid colours",
  negative: "lowres, worst quality, bad anatomy, bad hands, extra fingers, deformed face, blurry, 3d render, cgi, doll, plastic skin, photo, watermark, signature, text, speech bubble",
 },
 manga: {
  positive: "masterpiece, best quality, manga, monochrome, greyscale, black and white comic page art, bold ink lineart, screentone, hatching, beautiful detailed face, detailed eyes, detailed hair strands",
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
 return { positive: parts.filter(Boolean).join(", "), negative: style.negative + (/dark skin/.test(parts.join()) && !/(?:fair|light|olive) skin/.test(parts.join()) ? ", (pale skin:1.3), light skin" : "") };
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

/** The same starting noise every time for the same character. */
export function characterSeed(name: string) {
 let h = 7; for (const c of name.toLowerCase()) h = (h * 31 + c.charCodeAt(0)) % 1000003;
 return 1000 + h;
}
