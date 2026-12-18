/**
 * Imported backgrounds ("sets"): downloaded scenes installed under data/sets/<id>/ by the Blender
 * step set.import (blender/set_import.py), each with a set.json that says how to scale and stage it.
 */
import fs from "node:fs/promises";
import path from "node:path";

export interface SetInfo {
 id: string; name: string; aliases: string[]; interior: boolean; preview: string | null; dir: string; setJson: string;
 triangles?: number; size?: number[]; source?: string;
}

export function setsDir() { return path.resolve(process.env.BLOCKTALES_DATA_DIR || path.join(process.cwd(), "data"), "sets"); }

export function setSlug(text: string) { return text.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 48) || "set"; }

export async function listSets(): Promise<SetInfo[]> {
 let names: string[] = [];
 try { names = await fs.readdir(setsDir()); } catch { return []; }
 const out: SetInfo[] = [];
 for (const id of names.sort()) {
  const dir = path.join(setsDir(), id), setJson = path.join(dir, "set.json");
  try {
   const s = JSON.parse(await fs.readFile(setJson, "utf8"));
   out.push({ id, name: String(s.name || id), aliases: Array.isArray(s.aliases) ? s.aliases.map(String) : [], interior: !!s.interior,
    preview: s.preview ? path.join(dir, s.preview) : null, dir, setJson, triangles: s.triangles, size: s.size, source: s.source });
  } catch { /* not installed (yet) */ }
 }
 return out;
}

/** Words that name a set in a prompt: its name, its id and its aliases (longest first). */
export function setWords(set: Pick<SetInfo, "id" | "name" | "aliases">): string[] {
 return Array.from(new Set([set.name, set.id.replace(/_/g, " "), ...set.aliases].map(w => w.trim().toLowerCase()).filter(w => w.length >= 3)))
  .sort((a, b) => b.length - a.length);
}

/** The installed set a sentence names, if any ("in the palace courtyard", "at Mara's apartment"). */
export function setIn(sentence: string, sets: Pick<SetInfo, "id" | "name" | "aliases">[]): string | null {
 return setMatch(sentence, sets)?.id ?? null;
}

/** The imported set a sentence names, with the length of the matched words (the longest, most specific match wins). */
export function setMatch(sentence: string, sets: Pick<SetInfo, "id" | "name" | "aliases">[]): { id: string; len: number } | null {
 const s = sentence.toLowerCase();
 let best: { id: string; len: number } | null = null;
 for (const set of sets) for (const w of setWords(set)) {
  const re = new RegExp("(^|[^a-z0-9])" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "($|[^a-z0-9])");
  if (re.test(s) && (!best || w.length > best.len)) best = { id: set.id, len: w.length };
 }
 return best;
}
