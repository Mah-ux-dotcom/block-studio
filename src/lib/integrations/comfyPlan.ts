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
import acting from "../characters/acting.json";
import artDirections from "../characters/artDirections.json";

export type ComicMode = "manga" | "manhwa";

const COLOURS = "black|brown|blonde|blond|red|white|silver|grey|gray|blue|green|amber|hazel|golden|purple|pink|violet";

/** What a garment word leaves open, settled the way Blender's guide cuts it: otherwise every panel gets its own version. */
const GARMENT_CUT: [RegExp, string[]][] = [
 [/\bt-?shirt$/, ["crew neck", "short sleeves"]], [/\btank top$/, ["sleeveless", "shoulder straps"]],
 [/(^|\s)shirt$/, ["collared dress shirt", "long sleeves"]], [/\bjacket$/, ["zipped jacket", "high collar"]],
];

/** Danbooru-style tags for a character, as anime/comic checkpoints expect them. Hair and eye colour are
 * weighted: they are what a reader recognises a character by, and what drifts first between panels. */
export function characterTags(spec: Pick<CharacterSpec, "gender" | "age" | "hair" | "clothing" | "skinTone" | "facialHair"> & { description?: string; muscle?: number }): string {
 const tags: string[] = [];
 const adult = spec.age >= 20;
 if (spec.gender === "female") tags.push("1girl", ...(adult ? [spec.age >= 40 ? "mature female" : "adult woman"] : []));
 else if (spec.gender === "male") tags.push("1boy", ...(adult ? [spec.age >= 40 ? "mature male" : "young adult man"] : []));
 if (spec.gender === "male" && (!spec.facialHair || spec.facialHair === "none")) tags.push("clean-shaven");
 const hair = spec.hair || { length: "short", style: "straight", color: "black" };
 if (hair.length === "bald") tags.push("bald");
 else {
  tags.push(`(${hair.color || "black"} hair:1.25)`, `${hair.length} hair`);
  if (hair.style && hair.style !== "straight") tags.push(`${hair.style} hair`);
 }
 const eyes = new RegExp(`\\b(${COLOURS})[- ]eye[sd]`, "i").exec(spec.description || "")?.[1]?.toLowerCase();
 tags.push(eyes ? `(${eyes} eyes:1.2)` : "(dark brown eyes:1.3)");
 if (spec.facialHair && spec.facialHair !== "none") tags.push(spec.facialHair);
 if (spec.skinTone && !["medium", "unspecified"].includes(spec.skinTone)) tags.push(`${spec.skinTone} skin`);
 if (adult && (spec.muscle ?? 0) >= 0.7) tags.push("muscular");
 for (const c of (spec.clothing || []).slice(0, 4).map(c => c.toLowerCase()))
  for (const t of [c, ...(GARMENT_CUT.find(([re]) => re.test(c))?.[1] || [])]) tags.push(`(${t}:1.15)`);
 return tags.join(", ");
}

const NEVER = "nsfw, nude, cleavage, sexualized, bad anatomy, bad hands, extra fingers, deformed face, multiple people, blurry, 3d render, cgi, doll, plastic skin, photo, realistic, chibi, watermark, signature, text, speech bubble";
interface ArtDirection { label: string; mode: string; positive: string; negative: string; ink: Record<string, number>; light: Record<string, number> }
export const ART_DIRECTIONS = artDirections.directions as Record<string, ArtDirection>;

/** The wanted art direction when it fits the mode (colour or black and white), else the mode's default. */
export function artDirection(mode: ComicMode, wanted?: string): string {
 return wanted && ART_DIRECTIONS[wanted]?.mode === mode ? wanted : artDirections.defaults[mode];
}
const styleOf = (mode: ComicMode, art?: string) => {
 const d = ART_DIRECTIONS[artDirection(mode, art)];
 return { positive: "masterpiece, best quality, " + d.positive, negative: "lowres, worst quality, " + d.negative + ", " + NEVER };
};

const SHOT: Record<string, string> = {
 close: "close-up, portrait, face focus, looking at viewer",
 medium: "upper body, cowboy shot",
 wide: "full body, wide shot, scenery",
};

const TIME: Record<string, string> = { day: "daytime, sunlight", dusk: "sunset, golden hour", night: "night, city lights" };

/** The expression a line asks for, from its words and punctuation (names from acting.json). */
export function expressionNameFor(text: string | undefined): string {
 const t = (text || "").trim().toLowerCase();
 if (!t) return "calm";
 if (/\b(ha ?ha|hahah|lol)/.test(t)) return "laugh";
 if (/\b(sorry|miss(ed)? you|goodbye|died|dead|gone|alone|cry)\b/.test(t)) return "sadness";
 if (/\b(tired|exhausted|can't go on|need (some )?sleep)\b/.test(t)) return "exhaustion";
 if (/\b(damn|useless|again\?!|not again|come on)\b/.test(t)) return "frustration";
 if (/\b(kill|regret|warn(ing|ed)?|dare|last chance|on your knees)\b/.test(t)) return "intimidating";
 if (/\?!|!\?|\b(what|no way|impossible)[!?]/.test(t)) return "shock";
 if (/!/.test(t)) return "anger";
 if (/\?$/.test(t)) return "questioning";
 if (/\.\.\.|…/.test(t)) return "holding_back";
 return "speaking";
}
type Acts = Record<string, { tags: string }>;
const expressionTags = (name: string | null | undefined) => (acting.expressions as unknown as Acts)[name || ""]?.tags || "";
const poseTags = (name: string | null | undefined) => (acting.poses as unknown as Acts)[name || ""]?.tags || "";

/** Eye colours to rule out: a strong jacket or background colour otherwise ends up in the eyes. */
export function wrongEyes(tags: string): string {
 const own = /(\w+) eyes/.exec(tags)?.[1];
 return own ? ["red", "blue", "green", "purple", "yellow"].filter(c => c !== own).map(c => `(${c} eyes:1.4)`).join(", ") : "";
}

const VIEW: Record<string, string> = { front: "facing viewer", three_quarter: "three-quarter view", profile: "(profile, from side:1.3)", back: "(from behind:1.35), back view, face not visible" };
const ANGLE: Record<string, string> = { low: "from below", high: "from above" };
const CAST_SHOT: Record<string, string> = { extreme: "extreme close-up of the face", close: "close-up, portrait", medium: "upper body", over: "upper body", full: "full body", wide: "full body" };

/** Prompt for one character of a panel, drawn alone: nobody else's hair or clothes can leak in.
 * `part`: "head" is the second, zoomed-in look at the face, where only face words count. */
export function characterPrompt(mode: ComicMode, panel: RedrawPanel, name: string, tags: string, extra = "", art?: string, part: "body" | "head" = "body", face = "") {
 const style = styleOf(mode, art);
 const view = panel.heads?.find(h => h.name === name)?.view;
 const away = view === "back";
 const staged = panel.acting?.[name];
 const expression = away ? "" : expressionTags(staged?.expression || expressionNameFor(panel.line?.speaker === name ? panel.line?.text : undefined));
 const who = part === "head" ? tags.split(", ").filter(t => !/:1\.15\)$|muscular/.test(t)).join(", ") : tags;
 const parts = [style.positive, who, "solo", away ? "" : face, expression, view ? VIEW[view] || "" : "", panel.angle ? ANGLE[panel.angle] || "" : "",
  ...(part === "head" ? ["close-up, portrait, detailed eyes, detailed hair strands"]
   : [CAST_SHOT[panel.shot || "medium"] || "upper body", poseTags(staged?.pose), panel.location ? panel.location.replace(/_/g, " ") : "", panel.timeOfDay ? TIME[panel.timeOfDay] || "" : ""]), extra];
 return { positive: parts.filter(Boolean).join(", "), negative: [away ? "face, looking at viewer" : wrongEyes(tags), /clean-shaven/.test(tags) ? "(stubble, beard, facial hair:1.2)" : "", /young adult|adult woman/.test(tags) ? "old, aged, forehead wrinkles, child, teenager" : "", style.negative].filter(Boolean).join(", ") };
}

export interface RedrawPanel {
 shot?: string; angle?: string; heads?: { name: string; visible?: boolean; view?: string }[]; acting?: Record<string, { expression?: string | null; pose?: string | null }>; line?: { speaker: string; text: string };
 location?: string; timeOfDay?: string;
}

/** Positive and negative prompt for one panel. `cast` maps character names to their tags. */
export function panelPrompt(mode: ComicMode, panel: RedrawPanel, cast: Record<string, string>, extra = "", art?: string) {
 const style = styleOf(mode, art);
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

/** Pixel crop around a character: their box with some room (hair and collars get drawn past the 3D
 * outline), not thinner than half its height, inside the frame. */
export function castCrop(box: readonly number[], width: number, height: number, margin = 0.12) {
 const [x0, y0, x1, y1] = [box[0] * width, box[1] * height, box[2] * width, box[3] * height];
 const pad = margin * Math.max(x1 - x0, y1 - y0);
 const fit = (lo: number, hi: number, min: number, max: number) => {
  const size = Math.min(max, Math.max(hi - lo + 2 * pad, min));
  const start = Math.min(Math.max((lo + hi - size) / 2, 0), max - size);
  return [Math.round(start), Math.round(size)];
 };
 const h0 = Math.min(height, y1 - y0 + 2 * pad), w0 = Math.min(width, x1 - x0 + 2 * pad);
 const [x, w] = fit(x0, x1, h0 * 0.55, width), [y, h] = fit(y0, y1, w0 * 0.55, height);
 return { x, y, width: Math.min(w, width - x), height: Math.min(h, height - y) };
}

/** Square-ish pixel crop around a head (x, y = its middle, size = its height, as shares of the frame). */
export function headCrop(head: { x: number; y: number; size?: number }, width: number, height: number) {
 const h = (head.size || 0) * height;
 if (h < 36) return null;                                       // too small to hold a drawn face
 const side = Math.round(Math.min(width, height, h * 1.75));
 const at = (centre: number, max: number) => Math.round(Math.min(Math.max(centre - side / 2, 0), max - side));
 return { x: at(head.x * width, width), y: at(head.y * height, height), width: side, height: side };
}

export interface HeadPass { crop: { x: number; y: number; width: number; height: number }; size: number; positive: string; denoise: number }
/** tight: whole figures. A wide margin would join arm and body, and loose lines let a limb wander off
 * and leave a stray shape where it should be, so the mask hugs the body and the lines hold longer. */
export const LINE_HOLD = { loose: { strength: 0.55, end: 0.5 }, tight: { strength: 0.85, end: 0.8 } };
export interface CastPass { tight?: boolean; head?: HeadPass | null; mask: string; crop: { x: number; y: number; width: number; height: number }; width: number; height: number; positive: string; negative: string; seed: number }
export interface CastRedrawOptions {
 checkpoint: string; controlnet: string | null; lora: string | null; colourImage: string; linesImage: string | null;
 outWidth: number; outHeight: number; steps: number; cfg: number; denoise: number; lineStrength: number; prefix: string; passes: CastPass[];
 /** Draw the cast on blank paper instead of in the room: for panels whose room is left out anyway. */
 blank?: boolean;
}
type Nodes = Record<string, { class_type: string; inputs: Record<string, unknown> }>;

/** Redraw each character alone, zoomed in on their crop and only inside their (grown, soft) mask, then
 * lay them back into Blender's picture. The room stays exactly as Blender rendered it. */
export function castRedrawWorkflow(o: CastRedrawOptions): Nodes {
 const w: Nodes = {
  "1": { class_type: "CheckpointLoaderSimple", inputs: { ckpt_name: o.checkpoint } },
  "4": { class_type: "LoadImage", inputs: { image: o.colourImage } },
 };
 let model: unknown[] = ["1", 0];
 if (o.lora) { w["2"] = { class_type: "LoraLoaderModelOnly", inputs: { model, lora_name: o.lora, strength_model: 1 } }; model = ["2", 0]; }
 const lines = !!(o.controlnet && o.linesImage);
 if (lines) {
  // the lines' alpha: LoadImage's mask is 1 where transparent, inverted = white lines on black
  w["5"] = { class_type: "LoadImage", inputs: { image: o.linesImage } };
  w["6"] = { class_type: "InvertMask", inputs: { mask: ["5", 1] } };
  w["7"] = { class_type: "MaskToImage", inputs: { mask: ["6", 0] } };
  w["8"] = { class_type: "ControlNetLoader", inputs: { control_net_name: o.controlnet } };
 }
 let picture: unknown[] = ["4", 0];
 if (o.blank) {
  w["paper"] = { class_type: "EmptyImage", inputs: { width: o.outWidth, height: o.outHeight, batch_size: 1, color: 0xf2f2f2 } };
  picture = ["paper", 0];
  o.passes.forEach((p, k) => {
   w[`p${k + 1}_file`] = { class_type: "LoadImage", inputs: { image: p.mask } };
   w[`p${k + 1}_mask`] = { class_type: "ImageToMask", inputs: { image: [`p${k + 1}_file`, 0], channel: "red" } };
   w[`p${k + 1}_put`] = { class_type: "ImageCompositeMasked", inputs: { destination: picture, source: ["4", 0], x: 0, y: 0, resize_source: false, mask: [`p${k + 1}_mask`, 0] } };
   picture = [`p${k + 1}_put`, 0];
  });
 }
 o.passes.forEach((p, k) => {
  const id = (n: string) => `c${k + 1}_${n}`;
  const scale = (image: unknown[], width: number, height: number) => ({ class_type: "ImageScale", inputs: { image, upscale_method: "lanczos", width, height, crop: "disabled" } });
  const crop = (image: unknown[]) => ({ class_type: "ImageCrop", inputs: { image, ...p.crop } });
  w[id("maskfile")] = { class_type: "LoadImage", inputs: { image: p.mask } };
  w[id("maskcrop")] = crop([id("maskfile"), 0]);
  w[id("masksmall")] = scale([id("maskcrop"), 0], p.width, p.height);
  w[id("mask")] = { class_type: "ImageToMask", inputs: { image: [id("masksmall"), 0], channel: "red" } };
  w[id("grown")] = { class_type: "GrowMask", inputs: { mask: [id("mask"), 0], expand: Math.round(Math.max(p.width, p.height) * (p.tight ? 0.01 : 0.022)), tapered_corners: true } };
  w[id("grownimage")] = { class_type: "MaskToImage", inputs: { mask: [id("grown"), 0] } };
  w[id("softimage")] = { class_type: "ImageBlur", inputs: { image: [id("grownimage"), 0], blur_radius: 6, sigma: 3 } };
  w[id("crop")] = crop(picture);
  w[id("small")] = scale([id("crop"), 0], p.width, p.height);
  w[id("latent")] = { class_type: "VAEEncode", inputs: { pixels: [id("small"), 0], vae: ["1", 2] } };
  w[id("masked")] = { class_type: "SetLatentNoiseMask", inputs: { samples: [id("latent"), 0], mask: [id("grown"), 0] } };
  w[id("pos")] = { class_type: "CLIPTextEncode", inputs: { text: p.positive, clip: ["1", 1] } };
  w[id("neg")] = { class_type: "CLIPTextEncode", inputs: { text: p.negative, clip: ["1", 1] } };
  let positive: unknown[] = [id("pos"), 0], negative: unknown[] = [id("neg"), 0];
  if (lines) {
   w[id("linecrop")] = crop(["7", 0]);
   w[id("lines")] = scale([id("linecrop"), 0], p.width, p.height);
   // released halfway: the line art sets pose and place, then the model draws its own face, hair and folds
   w[id("control")] = { class_type: "ControlNetApplyAdvanced", inputs: { positive, negative, control_net: ["8", 0], image: [id("lines"), 0], strength: p.tight ? Math.max(o.lineStrength, LINE_HOLD.tight.strength) : o.lineStrength, start_percent: 0, end_percent: (p.tight ? LINE_HOLD.tight : LINE_HOLD.loose).end } };
   positive = [id("control"), 0]; negative = [id("control"), 1];
  }
  w[id("sample")] = { class_type: "KSampler", inputs: { model, positive, negative, latent_image: [id("masked"), 0], seed: p.seed, steps: o.steps, cfg: o.cfg,
   sampler_name: o.lora ? "euler" : "dpmpp_2m", scheduler: o.lora ? "sgm_uniform" : "karras", denoise: o.denoise } };
  w[id("decode")] = { class_type: "VAEDecode", inputs: { samples: [id("sample"), 0], vae: ["1", 2] } };
  w[id("full")] = scale([id("decode"), 0], p.crop.width, p.crop.height);
  w[id("softfull")] = scale([id("softimage"), 0], p.crop.width, p.crop.height);
  w[id("softmask")] = { class_type: "ImageToMask", inputs: { image: [id("softfull"), 0], channel: "red" } };
  w[id("paste")] = { class_type: "ImageCompositeMasked", inputs: { destination: picture, source: [id("full"), 0], x: p.crop.x, y: p.crop.y, resize_source: false, mask: [id("softmask"), 0] } };
  picture = [id("paste"), 0];
  if (p.head) {
   // second look at the face alone, at full working size: eyes, brows and hair strands need the pixels
   const h = p.head;
   const hcrop = (image: unknown[]) => ({ class_type: "ImageCrop", inputs: { image, ...h.crop } });
   w[id("h_crop")] = hcrop(picture);
   w[id("h_small")] = scale([id("h_crop"), 0], h.size, h.size);
   w[id("h_maskcrop")] = hcrop([id("maskfile"), 0]);
   w[id("h_masksmall")] = scale([id("h_maskcrop"), 0], h.size, h.size);
   w[id("h_mask")] = { class_type: "ImageToMask", inputs: { image: [id("h_masksmall"), 0], channel: "red" } };
   w[id("h_grown")] = { class_type: "GrowMask", inputs: { mask: [id("h_mask"), 0], expand: Math.round(h.size * 0.05), tapered_corners: true } };
   // fade out towards the crop's edge, so the redrawn head runs into the neck and shoulders
   // whole figures: keep to the head itself, or a raised fist beside it is painted over
   const side = p.tight ? Math.round(h.size * 0.27) : 48;
   w[id("h_feather")] = { class_type: "FeatherMask", inputs: { mask: [id("h_grown"), 0], left: side, top: 24, right: side, bottom: p.tight ? side : 72 } };
   w[id("h_latent")] = { class_type: "VAEEncode", inputs: { pixels: [id("h_small"), 0], vae: ["1", 2] } };
   w[id("h_masked")] = { class_type: "SetLatentNoiseMask", inputs: { samples: [id("h_latent"), 0], mask: [id("h_grown"), 0] } };
   w[id("h_pos")] = { class_type: "CLIPTextEncode", inputs: { text: h.positive, clip: ["1", 1] } };
   w[id("h_sample")] = { class_type: "KSampler", inputs: { model, positive: [id("h_pos"), 0], negative: [id("neg"), 0], latent_image: [id("h_masked"), 0], seed: p.seed + 1, steps: o.steps, cfg: o.cfg,
    sampler_name: o.lora ? "euler" : "dpmpp_2m", scheduler: o.lora ? "sgm_uniform" : "karras", denoise: h.denoise } };
   w[id("h_decode")] = { class_type: "VAEDecode", inputs: { samples: [id("h_sample"), 0], vae: ["1", 2] } };
   w[id("h_full")] = scale([id("h_decode"), 0], h.crop.width, h.crop.height);
   w[id("h_featherimage")] = { class_type: "MaskToImage", inputs: { mask: [id("h_feather"), 0] } };
   w[id("h_featherfull")] = scale([id("h_featherimage"), 0], h.crop.width, h.crop.height);
   w[id("h_softmask")] = { class_type: "ImageToMask", inputs: { image: [id("h_featherfull"), 0], channel: "red" } };
   w[id("h_paste")] = { class_type: "ImageCompositeMasked", inputs: { destination: picture, source: [id("h_full"), 0], x: h.crop.x, y: h.crop.y, resize_source: false, mask: [id("h_softmask"), 0] } };
   picture = [id("h_paste"), 0];
  }
 });
 w["16"] = { class_type: "SaveImage", inputs: { images: picture, filename_prefix: o.prefix } };
 return w;
}

/** Sampling settings per job quality (CPU / integrated graphics are slow: keep draft light). With a
 * Hyper-SD 8-step LoRA installed every quality needs only 8 steps, so the time goes into size instead. */
export function redrawQuality(quality: string, fast = false) {
 const q = ({ draft: { longSide: 640, steps: 14 }, standard: { longSide: 768, steps: 22 }, high: { longSide: 896, steps: 28 }, maximum: { longSide: 1024, steps: 32 } } as Record<string, { longSide: number; steps: number }>)[quality]
  || { longSide: 768, steps: 22 };
 return fast ? { longSide: Math.max(q.longSide, 768), steps: 8 } : q;
}

/** The 8-step Hyper-SD LoRA that matches the checkpoint family (the CFG version keeps negative prompts). */
export function pickFastLora(loras: string[], checkpoint: string): string | null {
 if (/xl|illustrious|pony/i.test(checkpoint)) return null;
 return loras.find(l => /hyper-?sd15-8steps?-cfg/i.test(l)) || null;
}
