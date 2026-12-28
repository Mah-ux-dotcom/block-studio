import { registerIntegrationDriver } from "../jobs/driverRegistry";
import type { DriverContext } from "../jobs/worker";
import path from "node:path";
import fs from "node:fs/promises";
import { ensureDir, exists, writeJson } from "../jobs/workspace";
import { readIntegrationSettings } from "./settings";
import { ObsClient, obsUrl } from "./obsClient";

const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));

async function withObs<T>(context: DriverContext, fn: (c: ObsClient) => Promise<T>) {
 const s = (await readIntegrationSettings()).obs;
 const c = new ObsClient(obsUrl(s?.executablePath || ""), s?.options?.password || "");
 await c.connect();
 const v = await c.request<{ obsVersion?: string }>("GetVersion");
 await context.log("Connected to OBS " + (v.obsVersion || "") + " at " + obsUrl(s?.executablePath || "") + ".");
 try { return await fn(c); } finally { c.close(); }
}

/** Where the finished video of this job is, if any (newest first). */
export async function jobVideo(workspace: string) {
 for (const f of ["video/final.mp4", "final/blender/animation.mp4", "video/slideshow.mp4"]) if (await exists(path.join(workspace, f))) return path.join(workspace, f);
 return "";
}

/** Finished pages of this job: Krita's when present, else Blender's. */
export async function jobPages(workspace: string) {
 for (const d of ["final/krita", "final/blender"]) {
  const dir = path.join(workspace, d);
  if (!await exists(dir)) continue;
  const pages = (await fs.readdir(dir)).filter(f => /^page-\d+\.png$/.test(f)).sort().map(f => path.join(dir, f));
  if (pages.length) return pages;
 }
 return [];
}

/**
 * Record with OBS: starts OBS's recording, waits, stops it and copies the file into the job.
 * With roblox = true it also presses Play in Roblox Studio (through its MCP server, when that offers a
 * play tool), so the cutscene built by roblox.buildCutscene is recorded as it plays.
 */
async function record(context: DriverContext) {
 const p = context.step.params || {};
 const seconds = Math.min(3600, Math.max(2, Number(p.seconds) || 30));
 const countdown = Math.min(60, Math.max(0, Number(p.countdown ?? 3)));
 const label = String(p.label || "recording").replace(/[^\w-]/g, "").slice(0, 40) || "recording";
 const out = await withObs(context, async c => {
  if (p.scene) { await c.request("SetCurrentProgramScene", { sceneName: String(p.scene) }); await context.log("OBS scene: " + p.scene + "."); }
  const st = await c.request<{ outputActive?: boolean }>("GetRecordStatus");
  if (st.outputActive) throw new Error("OBS is already recording; stop that recording first.");
  if (p.roblox === true) await pressPlay(context, true);
  else if (countdown) { await context.log("Recording starts in " + countdown + " s" + (p.prompt ? ": " + p.prompt : "") + "."); await sleep(countdown * 1000); }
  await c.request("StartRecord");
  await context.log("OBS is recording for " + seconds + " s.");
  const until = Date.now() + seconds * 1000;
  while (Date.now() < until) { if (await context.isCancelled()) break; await sleep(Math.min(1000, until - Date.now())); }
  const stopped = c.waitFor("RecordStateChanged", d => d.outputState === "OBS_WEBSOCKET_OUTPUT_STOPPED", 120000).catch(() => ({}));
  const r = await c.request<{ outputPath?: string }>("StopRecord", {}, 120000);
  const ev = await stopped as { outputPath?: string };
  if (p.roblox === true) await pressPlay(context, false).catch(() => {});
  return r.outputPath || ev.outputPath || "";
 });
 if (!out) throw new Error("OBS stopped recording but did not say where it saved the file.");
 await context.log("OBS saved " + out + ".");
 const dir = await ensureDir(path.join(context.workspace, "recordings"));
 const target = path.join(dir, label + path.extname(out));
 if (await exists(out)) {
  for (let i = 0; i < 20; i++) { try { await fs.copyFile(out, target); break; } catch (e) { if (i === 19) throw e; await sleep(500); } } // OBS may still be closing the file
  await writeJson(path.join(dir, "latest.json"), { file: target, original: out, seconds, at: new Date().toISOString() });
  await context.addOutputs("video", [target]);
  await context.log("Recording copied into the job: " + target + (p.roblox === true ? " (video.assemble adds the voices and subtitles to it)." : "."));
 } else await context.log("The recording is on the computer running OBS (" + out + "); BlockTales cannot read it from here.", "warn");
 if (await context.isCancelled()) throw new Error("Cancelled.");
}

/** Press Play / Stop in Roblox Studio through its MCP server, if it offers a play tool. */
async function pressPlay(context: DriverContext, start: boolean) {
 const { withStudioTools } = await import("./robloxDriver");
 await withStudioTools(context, async (client, tools) => {
  const tool = tools.find(t => /start_stop_play|play/i.test(t.name) && !/script/i.test(t.name));
  if (!tool) { if (start) await context.log("Roblox Studio's MCP server has no play tool: press Play (F5) in Roblox Studio now.", "warn"); return; }
  const args: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(tool.inputSchema?.properties || {})) {
   const options = (v.enum || []).map(String);
   const pick = start ? options.find(o => /^start_play$|^play$/i.test(o)) || options.find(o => /play/i.test(o) && !/stop|server/i.test(o)) : options.find(o => /stop/i.test(o));
   if (pick) args[k] = pick;
  }
  await context.log((start ? "Pressing Play" : "Stopping play") + " in Roblox Studio: " + (await client.callTool(tool.name, args, 60000)).slice(0, 200));
  if (start) await sleep(1500);
 });
}

/**
 * A scene in OBS that shows this job's result: the finished video (media source), or the finished pages
 * as a slideshow. For presenting lessons or streaming; OBS keeps it until you delete the scene.
 */
async function showcase(context: DriverContext) {
 const p = context.step.params || {};
 const sceneName = String(p.scene || "BlockTales showcase").slice(0, 80);
 const video = String(p.video || "") || await jobVideo(context.workspace);
 const pages = video ? [] : await jobPages(context.workspace);
 if (!video && !pages.length) throw new Error("Nothing to show: this job has no finished video or pages yet (obs.showcase runs after them).");
 await withObs(context, async c => {
  const scenes = (await c.request<{ scenes: { sceneName: string }[] }>("GetSceneList")).scenes.map(s => s.sceneName);
  if (!scenes.includes(sceneName)) await c.request("CreateScene", { sceneName });
  const kinds = (await c.request<{ inputKinds: string[] }>("GetInputKindList")).inputKinds;
  const inputName = sceneName + (video ? " – video" : " – pages");
  const inputs = (await c.request<{ inputs: { inputName: string }[] }>("GetInputList")).inputs.map(i => i.inputName);
  let kind: string; let settings: Record<string, unknown>;
  if (video) { kind = "ffmpeg_source"; settings = { local_file: video, looping: p.loop !== false, restart_on_activate: true }; }
  else {
   kind = kinds.find(k => /^slideshow/.test(k)) || "image_source";
   settings = kind === "image_source" ? { file: pages[0] }
    : { files: pages.map(f => ({ value: f, selected: false, hidden: false })), slide_time: Math.round((Number(p.seconds) || 6) * 1000), transition: "fade", loop: true, use_custom_size: false };
  }
  if (inputs.includes(inputName)) await c.request("SetInputSettings", { inputName, inputSettings: settings, overlay: true });
  else await c.request("CreateInput", { sceneName, inputName, inputKind: kind, inputSettings: settings, sceneItemEnabled: true });
  const item = await c.request<{ sceneItemId: number }>("GetSceneItemId", { sceneName, sourceName: inputName });
  const vid = await c.request<{ baseWidth: number; baseHeight: number }>("GetVideoSettings");
  await c.request("SetSceneItemTransform", { sceneName, sceneItemId: item.sceneItemId, sceneItemTransform: { boundsType: "OBS_BOUNDS_SCALE_INNER", boundsWidth: vid.baseWidth, boundsHeight: vid.baseHeight, boundsAlignment: 0, alignment: 5, positionX: 0, positionY: 0 } });
  if (p.switchTo !== false) await c.request("SetCurrentProgramScene", { sceneName });
  await context.log("OBS scene \"" + sceneName + "\" shows " + (video ? "the finished video " + video : pages.length + " finished page(s) as a slideshow (" + kind + ")") + ".");
 });
}

registerIntegrationDriver("obs", { async execute(context) {
 const a = context.step.action;
 if (a === "obs.record") return record(context);
 if (a === "obs.showcase") return showcase(context);
 if (a === "obs.status") return withObs(context, async c => {
  const r = await c.request<{ outputActive?: boolean }>("GetRecordStatus");
  const s = await c.request<{ currentProgramSceneName?: string }>("GetCurrentProgramScene");
  await context.log("OBS: scene " + s.currentProgramSceneName + ", " + (r.outputActive ? "recording" : "not recording") + ".");
 });
 throw new Error("OBS step has no supported action. Supported: obs.record, obs.showcase, obs.status.");
} });
