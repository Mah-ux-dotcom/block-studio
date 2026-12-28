/**
 * 2D paper-puppet legend films for BlockTales.
 *
 * These are flat, hand-drawn-looking films (Skia, no Blender, no 3D): each legend is a
 * Python module under paper/<id>.py whose FILM is a list of scenes, timed to a storyteller
 * voice. BlockTales plans them in two heavy steps — make the narrator voice, then render —
 * the same shape as a story video, but through the "paper" renderer instead of Blender.
 *
 * The narration text is NOT shipped in the repo: each film reads its script from the paper
 * renderer's films folder (data/legend/scripts/<id>.txt by default), one line per scene, so
 * a user can supply or edit their own words. This module only knows which films exist and how
 * to plan them; the drawing lives in paper/, the voice in natural_voice.py.
 */
import type { StepInput } from "../orchestrator/planner";
import type { IntegrationId } from "../types";

export interface Legend {
 id: string;        // paper/<id>.py
 title: string;
 origin: string;    // where/when the legend is from
 blurb: string;
 scenes: number;    // number of scenes in the film's FILM list
 keywords: string[];
}

/** The built-in legend films. `scenes` matches the FILM list length in paper/<id>.py. */
export const LEGENDS: Legend[] = [
 { id:"mercy_brown", title:"Mercy Brown", origin:"Rhode Island, USA, 1892", scenes:9,
   blurb:"A dying family, a dug-up grave and the New England 'vampire' that was really tuberculosis.",
   keywords:["mercy","brown","vampire","new england","exeter","rhode island","tuberculosis","consumption"] },
 { id:"gevaudan", title:"The Beast of Gévaudan", origin:"France, 1764", scenes:9,
   blurb:"A real killer stalked the hills of Gévaudan; a hundred dead, soldiers sent, a farmer's single shot.",
   keywords:["beast","gevaudan","wolf","france","chastel","monster"] },
 { id:"nang_nak", title:"Nang Nak", origin:"Thailand", scenes:9,
   blurb:"A soldier comes home to a wife and child who are not what they seem — the most beloved Thai ghost.",
   keywords:["nang nak","nak","mak","thai","thailand","ghost","shrine","bangkok"] },
 { id:"kuchisake", title:"The Slit-Mouthed Woman", origin:"Japan, 1979", scenes:9,
   blurb:"A masked woman asks if she is pretty. Kuchisake-onna, the panic that sent schoolchildren home in groups.",
   keywords:["kuchisake","slit","mouth","mouthed","woman","mask","japan","scissors","pretty"] },
 { id:"wagadu", title:"Wagadu and the Serpent Bida", origin:"West Africa (Soninke)", scenes:9,
   blurb:"A kingdom trades a girl a year to a giant snake for rain and gold, until one young man refuses.",
   keywords:["wagadu","bida","snake","serpent","soninke","sia","africa","ghana","sahel"] },
 { id:"pied_piper", title:"The Pied Piper of Hamelin", origin:"Germany, 1284", scenes:19,
   blurb:"A piper clears the rats, is cheated of his pay, and leads a hundred and thirty children into the hill.",
   keywords:["pied","piper","hamelin","rats","germany","children","flute","pipe"] },
];

export const legendById = (id: string): Legend | undefined => LEGENDS.find(l => l.id === id);

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();

/**
 * Pick the legend a prompt is asking for. Scores each film by how many of its keywords
 * (and its title words) appear in the prompt; returns the best match, or null if nothing matches.
 */
export function findLegend(prompt: string): Legend | null {
 const text = " " + norm(prompt) + " ";
 let best: { legend: Legend; score: number } | null = null;
 for (const legend of LEGENDS) {
  let score = 0;
  for (const kw of legend.keywords) if (text.includes(" " + norm(kw) + " ") || text.includes(norm(kw))) score += norm(kw).includes(" ") ? 3 : 2;
  for (const word of norm(legend.title).split(" ")) if (word.length > 3 && text.includes(" " + word + " ")) score += 1;
  if (score > 0 && (!best || score > best.score)) best = { legend, score };
 }
 return best ? best.legend : null;
}

export interface LegendPlanInput {
 prompt: string;
 allowed: IntegrationId[];
 /** Narrator reference voice (.wav) to match; empty uses the renderer's built-in deep narrator. */
 referenceVoice?: string;
 /** Folder the narration scripts live in; one <id>.txt per film. */
 filmsDir?: string;
 /** Finished frame width; height follows 9:16. */
 width?: number;
}

export interface LegendPlan { summary: string; steps: StepInput[]; notes: string[]; legend: Legend | null; }

/**
 * Plan a legend film: make the storyteller voice (Piper/paper), then render the film (paper).
 * Pure: returns the steps and any notes; it runs nothing.
 */
export function planLegend(input: LegendPlanInput): LegendPlan {
 const has = (id: IntegrationId) => input.allowed.includes(id);
 const notes: string[] = [];
 const legend = findLegend(input.prompt);
 if (!legend) {
  notes.push("No legend recognised. Name one of: " + LEGENDS.map(l => l.title).join(", ") + ".");
  return { summary: "No legend recognised", steps: [], notes, legend: null };
 }
 const voiceFolder = "legend/" + legend.id;      // under the job workspace
 const script = (input.filmsDir || "data/legend/scripts") + "/" + legend.id + ".txt";
 const steps: StepInput[] = [];

 if (has("paper")) {
  steps.push({
   action: "legend.voice",
   title: "Narrate " + legend.title + " (storyteller voice)",
   params: { legend: legend.id, script, reference: input.referenceVoice || "", out: voiceFolder },
   description: "Read the " + legend.scenes + "-scene script of " + legend.title + " in one deep, steady narrator and write voice.wav + times.json, so the scenes can be timed to the spoken sentences.",
  });
 } else notes.push("Enable the 2D Paper-Puppet Studio to make the narrator voice.");

 if (has("paper")) {
  steps.push({
   action: "legend.render",
   title: "Render " + legend.title + " (2D paper-puppet film)",
   params: { legend: legend.id, module: "paper/" + legend.id + ".py", voice: voiceFolder, width: input.width || 1080 },
   description: "Draw all " + legend.scenes + " scenes of " + legend.title + " with Skia, timed to the narration, and encode the finished vertical MP4.",
  });
 } else notes.push("Enable the 2D Paper-Puppet Studio (the \"paper\" renderer) to draw and render the film.");

 if (!has("paper") && !has("piper")) notes.push("This mode needs the 2D Paper-Puppet Studio enabled.");
 const summary = legend.title + " — " + legend.origin + " · " + legend.scenes + " scenes" + (steps.length ? "" : " (nothing enabled to make it)");
 return { summary, steps, notes, legend };
}
