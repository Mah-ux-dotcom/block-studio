/**
 * Art benchmark: the same cast, scene and shots through the real drivers, so two versions of the
 * pipeline can be compared picture by picture. Cases 9 and 10 are the manga and manhwa runs.
 *   BLOCKTALES_DATA_DIR=<dir> npx tsx scripts/artbench.ts <run name> <manhwa|manga> [build] [scene] [redraw] [compose]
 * Needs Blender + MPFB2, and ComfyUI for "redraw" (same settings as the app). Results:
 * <data dir>/workspace/<run name>-<mode>/panels/redraw/panel-NN-inked.png
 */
import fs from "node:fs";
import path from "node:path";
import "../src/lib/integrations/drivers";
import { getIntegrationDriver } from "../src/lib/jobs/driverRegistry";
import { parseCharacterSpec } from "../src/lib/characters/characterSpec";
import { characterTags } from "../src/lib/integrations/comfyPlan";
import { faceTags } from "../src/lib/characters/faceProfile";

const [run, mode, ...wanted] = process.argv.slice(2);
const root = process.env.BLOCKTALES_DATA_DIR;
if (!run || !["manga", "manhwa"].includes(mode) || !root) throw new Error("usage: BLOCKTALES_DATA_DIR=<dir> artbench.ts <run> <manga|manhwa> [build] [scene] [redraw] [compose]");
const bench = JSON.parse(fs.readFileSync(path.join(__dirname, process.env.ARTBENCH || "artbench.json"), "utf8"));
const only = (n: string) => !wanted.length || wanted.includes(n);
const quality = process.env.QUALITY || "draft";
const workspace = path.join(root, "workspace", run + "-" + mode);
fs.mkdirSync(workspace, { recursive: true });
fs.mkdirSync(path.join(root, "characters"), { recursive: true });

const cast = bench.cast.map((c: { id: string; name: string; description: string }) => {
 const spec = { ...parseCharacterSpec(c.description), ...c };
 fs.writeFileSync(path.join(root, "characters", c.id + ".json"), JSON.stringify(spec, null, 1));
 return { characterId: c.id, name: c.name, tags: characterTags(spec), face: faceTags(spec) };
});
const byName = (n: string) => cast.find((c: { name: string }) => c.name === n);
const extra = process.env.PARAMS ? JSON.parse(process.env.PARAMS) : {};
type Step = { action: string; integration: "blender" | "krita"; group: string; params: Record<string, unknown> };
const steps: Step[] = [
 ...cast.map((c: { characterId: string }) => ({ action: "character.build", integration: "blender" as const, group: "build", params: { characterId: c.characterId, exports: ["blend"], renders: ["portrait"] } })),
 ...bench.scenes.map((s: { characters: { name: string }[]; shots: unknown[] }) => ({ action: "scene.render", integration: "blender" as const, group: "scene", params: {
  preset: bench.preset, timeOfDay: bench.timeOfDay, angles: [], shots: s.shots, characters: s.characters.map(c => ({ ...c, characterId: byName(c.name).characterId })) } })),
 { action: "krita.redraw", integration: "krita", group: "redraw", params: { layout: mode, characters: cast.map((c: { name: string; tags: string; face: string }) => ({ name: c.name, tags: c.tags, face: c.face })), ...extra } },
 { action: "pages.compose", integration: "blender", group: "compose", params: { layout: mode, ...extra } },
];

async function main() {
 if (wanted.includes("scene") || !wanted.length) fs.rmSync(path.join(workspace, "panels", "panels.json"), { force: true });
 const t0 = Date.now();
 for (const [i, step] of steps.entries()) {
  if (!only(step.group)) continue;
  await getIntegrationDriver(step.integration)!.execute({ workspace, stepIndex: i, step, job: { id: "bench" + mode.slice(3), plan: { mode, quality, steps } },
   isCancelled: async () => false, addOutputs: async () => {}, log: async (m: string, level = "info") => console.log(Math.round((Date.now() - t0) / 1000) + "s", level, m.slice(0, 260)) } as never);
 }
}
main().catch(e => { console.error("FAILED", String(e?.message || e).slice(0, 2000)); process.exit(1); });
