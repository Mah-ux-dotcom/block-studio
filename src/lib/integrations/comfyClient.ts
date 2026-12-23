/**
 * Minimal client for a local ComfyUI server (the one the Krita AI Diffusion plugin runs).
 * HTTP API: /system_stats, /object_info/<node>, /upload/image, /prompt, /history/<id>, /view.
 * Run against a real ComfyUI 0.50 with SD 1.5 models. New servers serve the routes under /api and will
 * drop the bare ones; old servers only have the bare ones, so ping() finds out which to use.
 */
import fs from "node:fs/promises";
import path from "node:path";
import { comboOptions } from "./comfyPlan";

export interface ComfyImage { filename: string; subfolder: string; type: string }

export class ComfyClient {
 readonly base: string;
 private prefix = "";
 constructor(base: string, private readonly timeoutMs = 30000) { this.base = base.replace(/\/+$/, ""); }

 private async call(p: string, init?: RequestInit) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), this.timeoutMs);
  try {
   const r = await fetch(this.base + this.prefix + p, { ...init, signal: ctl.signal });
   if (!r.ok) throw new Error(`ComfyUI ${init?.method || "GET"} ${p} answered ${r.status}: ${(await r.text()).slice(0, 400)}`);
   return r;
  } catch (e) {
   if (e instanceof Error && /answered/.test(e.message)) throw e;
   throw new Error(`Cannot reach ComfyUI at ${this.base} (${e instanceof Error ? e.message : String(e)}). Start Krita with the AI Diffusion plugin's local server, or ComfyUI itself, and check the server URL in Studios & integrations → Krita.`);
  } finally { clearTimeout(t); }
 }

 async ping() {
  this.prefix = "/api";
  const answer = await this.call("/system_stats").catch((e: Error) => { if (!/answered 40[45]/.test(e.message)) throw e; this.prefix = ""; return this.call("/system_stats"); });
  return answer.json() as Promise<Record<string, unknown>>;
 }

 /** Options of a node's combo input, e.g. ("CheckpointLoaderSimple", "ckpt_name"). */
 async options(node: string, input: string): Promise<string[]> {
  const info = await (await this.call("/object_info/" + encodeURIComponent(node))).json() as Record<string, { input?: { required?: Record<string, unknown> } }>;
  return comboOptions(info[node]?.input?.required?.[input]);
 }

 /** Upload an image into ComfyUI's input folder; returns the name to use in LoadImage. */
 async upload(file: string, name: string): Promise<string> {
  const form = new FormData();
  form.append("image", new Blob([new Uint8Array(await fs.readFile(file))], { type: "image/png" }), name);
  form.append("overwrite", "true");
  const res = await (await this.call("/upload/image", { method: "POST", body: form })).json() as { name: string; subfolder?: string };
  return res.subfolder ? `${res.subfolder}/${res.name}` : res.name;
 }

 async queue(workflow: unknown, clientId = "blocktales"): Promise<string> {
  const res = await (await this.call("/prompt", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ prompt: workflow, client_id: clientId }) })).json() as { prompt_id?: string; error?: unknown; node_errors?: unknown };
  if (!res.prompt_id) throw new Error("ComfyUI refused the workflow: " + JSON.stringify(res.error || res.node_errors || res).slice(0, 600));
  return res.prompt_id;
 }

 /** Wait for a queued prompt; returns its output images. */
 async wait(promptId: string, opts: { timeoutMs: number; pollMs?: number; isCancelled?: () => Promise<boolean> }): Promise<ComfyImage[]> {
  const started = Date.now();
  for (;;) {
   if (opts.isCancelled && await opts.isCancelled()) { await this.call("/interrupt", { method: "POST" }).catch(() => undefined); throw new Error("Cancelled."); }
   const hist = await (await this.call("/history/" + encodeURIComponent(promptId))).json() as Record<string, { status?: { status_str?: string; completed?: boolean; messages?: unknown[] }; outputs?: Record<string, { images?: ComfyImage[] }> }>;
   const h = hist[promptId];
   if (h?.status?.status_str === "error") throw new Error("ComfyUI failed: " + JSON.stringify(h.status.messages || []).slice(0, 800));
   if (h?.outputs && (h.status?.completed ?? true)) {
    const images = Object.values(h.outputs).flatMap(o => o.images || []).filter(i => i.type === "output");
    if (images.length) return images;
   }
   if (Date.now() - started > opts.timeoutMs) throw new Error(`ComfyUI did not finish within ${Math.round(opts.timeoutMs / 60000)} minutes.`);
   await new Promise(r => setTimeout(r, opts.pollMs ?? 2000));
  }
 }

 async download(img: ComfyImage, dest: string) {
  const q = new URLSearchParams({ filename: img.filename, subfolder: img.subfolder || "", type: img.type || "output" });
  const buf = Buffer.from(await (await this.call("/view?" + q.toString())).arrayBuffer());
  await fs.mkdir(path.dirname(dest), { recursive: true });
  await fs.writeFile(dest, buf);
  return dest;
 }
}

/** Width and height from a PNG header. */
export async function pngSize(file: string): Promise<{ width: number; height: number }> {
 const fh = await fs.open(file, "r");
 try {
  const b = Buffer.alloc(24); await fh.read(b, 0, 24, 0);
  if (b.toString("ascii", 1, 4) !== "PNG") throw new Error("Not a PNG: " + file);
  return { width: b.readUInt32BE(16), height: b.readUInt32BE(20) };
 } finally { await fh.close(); }
}
