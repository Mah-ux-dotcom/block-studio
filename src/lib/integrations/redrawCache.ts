import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import path from "node:path";

/**
 * Cache for AI redraws. A panel whose inputs are byte-for-byte the same as an earlier redraw (render, line
 * guide, masks, prompts, model and sampler settings) gets that redraw back at once instead of being
 * redrawn: reruns, resumes after a crash and retries skip every panel that was already done. Any change
 * to an input gives a new key, so a changed panel is always redrawn.
 */
export const CACHE_VERSION = 1;

export async function fileHash(file: string | null | undefined): Promise<string | null> {
 if (!file) return null;
 try { return createHash("sha256").update(await fs.readFile(file)).digest("hex"); } catch { return null; }
}

/** A stable key for any JSON-able description of a redraw (object keys sorted). */
export function cacheKey(parts: unknown): string {
 const stable = (v: unknown): unknown => Array.isArray(v) ? v.map(stable)
  : v && typeof v === "object" ? Object.fromEntries(Object.keys(v as object).sort().map(k => [k, stable((v as Record<string, unknown>)[k])])) : v;
 return createHash("sha256").update(JSON.stringify(stable({ v: CACHE_VERSION, parts }))).digest("hex");
}

export class RedrawCache {
 constructor(readonly dir: string, readonly maxAgeDays = 21) {}
 private file(key: string) { return path.join(this.dir, key.slice(0, 2), key + ".png"); }

 /** Copy a cached redraw to dest; false when there is none. */
 async get(key: string, dest: string): Promise<boolean> {
  try { await fs.copyFile(this.file(key), dest); return true; } catch { return false; }
 }

 async put(key: string, src: string): Promise<void> {
  const f = this.file(key);
  await fs.mkdir(path.dirname(f), { recursive: true });
  await fs.copyFile(src, f);
  await this.prune().catch(() => undefined);
 }

 /** Drop entries not written for maxAgeDays, so the cache does not grow without end. */
 async prune(): Promise<void> {
  const cutoff = Date.now() - this.maxAgeDays * 864e5;
  for (const sub of await fs.readdir(this.dir).catch(() => [] as string[])) {
   const d = path.join(this.dir, sub);
   for (const f of await fs.readdir(d).catch(() => [] as string[])) {
    const st = await fs.stat(path.join(d, f)).catch(() => null);
    if (st && st.mtimeMs < cutoff) await fs.rm(path.join(d, f), { force: true });
   }
  }
 }
}
