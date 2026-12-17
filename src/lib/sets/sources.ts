/**
 * Where an imported background comes from, and downloading it.
 *  - a file or folder on this computer (anything saved from any site, e.g. BlenderKit's .blend, a CGTrader .fbx zip)
 *  - a Sketchfab model page (needs your Sketchfab API token: sketchfab.com → Settings → Password & API)
 *  - a Poly Haven model page (free, CC0, no account)
 *  - a direct link to a .zip / .glb / .gltf / .blend / .fbx / .obj file
 */
import fs from "node:fs/promises";
import path from "node:path";

export type SetSource =
 | { kind: "path"; path: string }
 | { kind: "sketchfab"; uid: string }
 | { kind: "polyhaven"; id: string }
 | { kind: "url"; url: string };

export function parseSource(raw: string): SetSource {
 const s = raw.trim();
 if (!/^https?:\/\//i.test(s)) return { kind: "path", path: s };
 const u = new URL(s);
 if (/(^|\.)sketchfab\.com$/i.test(u.hostname)) {
  const m = /([0-9a-f]{32})(?:[/?#]|$)/i.exec(u.pathname + "/");
  if (!m) throw new Error("This Sketchfab link has no model id; open the model page and copy its address.");
  return { kind: "sketchfab", uid: m[1].toLowerCase() };
 }
 if (/(^|\.)polyhaven\.com$/i.test(u.hostname)) {
  const m = /\/a\/([a-z0-9_]+)/i.exec(u.pathname);
  if (!m) throw new Error("Use a Poly Haven asset page link, like https://polyhaven.com/a/<name>.");
  return { kind: "polyhaven", id: m[1] };
 }
 return { kind: "url", url: s };
}

/** From Poly Haven's /files answer: the main file and its textures, for the best format at a resolution. */
export function polyhavenFiles(files: Record<string, unknown>, res = "2k"): { url: string; name: string; include: Record<string, string> } {
 for (const fmt of ["blend", "gltf", "fbx"]) {
  const byRes = files[fmt] as Record<string, Record<string, { url: string; include?: Record<string, { url: string }> }>> | undefined;
  if (!byRes) continue;
  const pick = byRes[res] || byRes["1k"] || Object.values(byRes)[0];
  const main = pick?.[fmt];
  if (!main?.url) continue;
  const include: Record<string, string> = {};
  for (const [rel, f] of Object.entries(main.include || {})) include[rel] = f.url;
  return { url: main.url, name: decodeURIComponent(main.url.split("/").pop() || "model." + fmt), include };
 }
 throw new Error("This Poly Haven asset has no model download (HDRIs and textures cannot be used as a set).");
}

/** The best download in Sketchfab's /download answer: a single .glb, else the glTF zip, else the original. */
export function sketchfabPick(dl: Record<string, { url?: string } | undefined>): { url: string; name: string } {
 if (dl.glb?.url) return { url: dl.glb.url, name: "model.glb" };
 if (dl.gltf?.url) return { url: dl.gltf.url, name: "model.zip" };
 if (dl.source?.url) return { url: dl.source.url, name: "source.zip" };
 throw new Error("Sketchfab offered no download for this model (only downloadable models can be imported).");
}

function safeName(name: string) { return name.replace(/[^A-Za-z0-9._-]+/g, "_").slice(0, 120) || "download"; }

async function download(url: string, dest: string, headers: Record<string, string> = {}) {
 const r = await fetch(url, { headers, redirect: "follow" });
 if (!r.ok) throw new Error("Download failed (" + r.status + ") for " + url.split("?")[0]);
 await fs.mkdir(path.dirname(dest), { recursive: true });
 await fs.writeFile(dest, Buffer.from(await r.arrayBuffer()));
 return dest;
}

/** Download a source into `dir`; returns the local file or folder to install from, and a label. */
export async function fetchSource(src: SetSource, dir: string, opts: { sketchfabToken?: string; log?: (m: string) => Promise<void> } = {}) {
 const log = opts.log || (async () => undefined);
 await fs.mkdir(dir, { recursive: true });
 if (src.kind === "path") {
  await fs.stat(src.path).catch(() => { throw new Error("File or folder not found: " + src.path); });
  return { local: src.path, label: src.path };
 }
 if (src.kind === "url") {
  const name = safeName(decodeURIComponent(new URL(src.url).pathname.split("/").pop() || "download"));
  await log("Downloading " + src.url);
  return { local: await download(src.url, path.join(dir, name)), label: src.url };
 }
 if (src.kind === "polyhaven") {
  const r = await fetch("https://api.polyhaven.com/files/" + encodeURIComponent(src.id));
  if (!r.ok) throw new Error("Poly Haven has no asset '" + src.id + "' (" + r.status + ").");
  const pick = polyhavenFiles(await r.json() as Record<string, unknown>);
  const folder = path.join(dir, safeName(src.id));
  await log("Downloading Poly Haven '" + src.id + "' (" + pick.name + " and " + Object.keys(pick.include).length + " texture(s)).");
  await download(pick.url, path.join(folder, safeName(pick.name)));
  for (const [rel, url] of Object.entries(pick.include)) {
   const target = path.resolve(folder, rel);
   if (!target.startsWith(path.resolve(folder))) continue;
   await download(url, target);
  }
  return { local: folder, label: "https://polyhaven.com/a/" + src.id + " (CC0)" };
 }
 const token = (opts.sketchfabToken || "").trim();
 if (!token) throw new Error("Sketchfab needs your API token: Studios & integrations → Blender → Sketchfab API token (sketchfab.com → Settings → Password & API).");
 const r = await fetch("https://api.sketchfab.com/v3/models/" + src.uid + "/download", { headers: { Authorization: "Token " + token } });
 if (r.status === 401) throw new Error("Sketchfab refused the API token.");
 if (!r.ok) throw new Error("Sketchfab download not available (" + r.status + "); the model must be downloadable.");
 const pick = sketchfabPick(await r.json() as Record<string, { url?: string }>);
 await log("Downloading Sketchfab model " + src.uid + " (" + pick.name + ").");
 return { local: await download(pick.url, path.join(dir, pick.name)), label: "https://sketchfab.com/models/" + src.uid };
}
