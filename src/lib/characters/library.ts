/**
 * The character library: ready-made characters used as they are (blender/character_import.py).
 * Sources: the bases folder (<data>/characters/bases: downloads and files you drop there) and any
 * Blender asset library folders set in the Blender integration (e.g. the Human Base Meshes bundle or
 * a studio's own cast). A .blend entry may name one asset inside it as "file.blend#Asset".
 */
import fs from "node:fs/promises";
import path from "node:path";

export const MODEL_EXT = /\.(blend|glb|gltf|fbx|obj|dae|usd|usda|usdc|usdz)$/i;

export interface LibraryCharacter { name: string; file: string; library: string; kind: string; size: number }

/** Folders listed in a setting ("C:\\Assets\\Humans; D:\\Cast"). */
export function libraryFolders(setting: string | undefined | null): string[] {
 return String(setting || "").split(/[;\n]/).map(s => s.trim()).filter(Boolean);
}

export async function listLibrary(folders: { dir: string; label: string }[], maxDepth = 4): Promise<LibraryCharacter[]> {
 const out: LibraryCharacter[] = [];
 async function walk(dir: string, label: string, depth: number) {
  let entries: import("node:fs").Dirent[];
  try { entries = await fs.readdir(dir, { withFileTypes: true }); } catch { return; }
  for (const e of entries) {
   const full = path.join(dir, e.name);
   if (e.isDirectory()) { if (depth < maxDepth && !e.name.startsWith(".")) await walk(full, label, depth + 1); continue; }
   if (!MODEL_EXT.test(e.name) || /\.blend\d+$/i.test(e.name)) continue;
   let size = 0; try { size = (await fs.stat(full)).size; } catch { /* gone */ }
   out.push({ name: e.name.replace(MODEL_EXT, ""), file: full, library: label, kind: path.extname(e.name).slice(1).toLowerCase(), size });
  }
 }
 for (const f of folders) await walk(f.dir, f.label, 0);
 return out.sort((a, b) => a.library.localeCompare(b.library) || a.name.localeCompare(b.name));
}
