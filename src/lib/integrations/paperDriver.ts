/**
 * Driver for the 2D paper-puppet legend films (the "paper" renderer).
 *
 * Both steps run the renderer's own Python (configured executablePath, default "python3"),
 * which lives in paper/ at the repo root:
 *   legend.voice  -> paper/natural_voice.py : script.txt -> voice.wav + times.json
 *   legend.render -> paper/<id>.py          : scenes + voice -> finished vertical MP4
 *
 * No Blender, no 3D. The narration text is read from a script file the user supplies
 * (data/legend/scripts/<id>.txt by default); it is never shipped in the repo.
 */
import fs from "node:fs/promises";
import path from "node:path";
import { registerIntegrationDriver } from "../jobs/driverRegistry";
import { readIntegrationSettings } from "./settings";
import { runProcess, tail } from "./proc";
import { ensureDir, exists } from "../jobs/workspace";
import type { DriverContext } from "../jobs/worker";
import { legendById } from "./legendFilm";

/** Where paper/ lives: the project root the server runs from. */
const repoRoot = () => process.cwd();
const underRoot = (p: string) => (path.isAbsolute(p) ? p : path.join(repoRoot(), p));

async function paperConfig() {
 const settings = await readIntegrationSettings();
 const cfg = settings.paper;
 const python = cfg.executablePath || "python3";
 const options = cfg.options || {};
 return { python, options };
}

/** Resolve the legend id a step names, and fail clearly if it is not one of the built films. */
function legendOf(context: DriverContext) {
 const id = String((context.step.params || {}).legend || "");
 const legend = legendById(id);
 if (!legend) throw new Error("Unknown legend \"" + id + "\". One of: mercy_brown, gevaudan, nang_nak, kuchisake, wagadu, pied_piper.");
 return legend;
}

/** legend.voice: narrate the script into voice.wav + times.json. */
async function narrate(context: DriverContext) {
 const legend = legendOf(context);
 const p = context.step.params || {};
 const { python, options } = await paperConfig();

 const script = underRoot(String(p.script || ("data/legend/scripts/" + legend.id + ".txt")));
 if (!(await exists(script)))
  throw new Error("No script for " + legend.title + " at " + script + ". Put the narration (one line per scene) there, or set the Film scripts folder in the 2D Paper-Puppet Studio settings.");

 const reference = String(p.reference || options.referenceVoice || "").trim();
 if (reference && !(await exists(underRoot(reference))))
  throw new Error("Narrator reference voice not found: " + reference);

 const voiceTool = underRoot("paper/natural_voice.py");
 if (!(await exists(voiceTool))) throw new Error("The paper renderer is missing: " + voiceTool);

 const out = await ensureDir(path.join(context.workspace, String(p.out || ("legend/" + legend.id))));
 await context.log("Narrating " + legend.title + " (" + legend.scenes + " scenes) in one steady storyteller voice. This is a heavy step.");

 // natural_voice.py REFERENCE script.txt OUT_FOLDER  (REFERENCE "" uses the built-in deep narrator)
 const args = [voiceTool, reference ? underRoot(reference) : "", script, out];
 const r = await runProcess(context, python, args, { cwd: repoRoot(), label: "narrate " + legend.id, timeoutMs: 2 * 60 * 60 * 1000 });
 if (r.code !== 0) throw new Error("Narration failed: " + tail(r.stderr || r.stdout));

 for (const need of ["voice.wav", "times.json"])
  if (!(await exists(path.join(out, need)))) throw new Error("Narration did not produce " + need + " in " + out);
 await context.addOutputs("voice", [path.join(out, "voice.wav"), path.join(out, "times.json")]);
 await context.log("Narration ready: voice.wav + times.json for " + legend.title + ".");
}

/** legend.render: draw every scene and encode the finished MP4. */
async function render(context: DriverContext) {
 const legend = legendOf(context);
 const p = context.step.params || {};
 const { python } = await paperConfig();

 const module = underRoot(String(p.module || ("paper/" + legend.id + ".py")));
 if (!(await exists(module))) throw new Error("The legend film module is missing: " + module);

 const voiceDir = path.isAbsolute(String(p.voice)) ? String(p.voice) : path.join(context.workspace, String(p.voice || ("legend/" + legend.id)));
 for (const need of ["voice.wav", "times.json"])
  if (!(await exists(path.join(voiceDir, need))))
   throw new Error("No " + need + " in " + voiceDir + ". Run the narration step (legend.voice) first.");

 const outDir = await ensureDir(path.join(context.workspace, "legend"));
 const outFile = path.join(outDir, legend.id + ".mp4");
 await context.log("Rendering " + legend.title + " — drawing " + legend.scenes + " scenes with Skia and encoding the MP4. This is the long step.");

 // paper/<id>.py OUT.mp4 --voice VOICE_FOLDER
 const r = await runProcess(context, python, [module, outFile, "--voice", voiceDir], { cwd: repoRoot(), label: "render " + legend.id, timeoutMs: 2 * 60 * 60 * 1000 });
 if (r.code !== 0) throw new Error("Rendering failed: " + tail(r.stderr || r.stdout));
 if (!(await exists(outFile))) throw new Error("The renderer did not write " + outFile);

 const bytes = (await fs.stat(outFile)).size;
 await context.addOutputs("film", [outFile]);
 await context.log("Finished " + legend.title + ": " + outFile + " (" + Math.round(bytes / 1e5) / 10 + " MB).");
}

registerIntegrationDriver("paper", {
 async execute(context) {
  switch (context.step.action) {
   case "legend.voice": return narrate(context);
   case "legend.render": return render(context);
   default: throw new Error("2D Paper-Puppet step has no supported action. Supported: legend.voice, legend.render.");
  }
 },
});
