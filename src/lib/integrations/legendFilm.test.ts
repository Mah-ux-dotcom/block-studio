import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { LEGENDS, legendById, findLegend, planLegend } from "./legendFilm";
import { enabledForMode } from "./catalog";
import { validateSteps } from "../orchestrator/planner";

test("every legend maps to a real paper film module", () => {
 for (const l of LEGENDS) {
  const mod = path.join(process.cwd(), "paper", l.id + ".py");
  assert.ok(fs.existsSync(mod), "missing film module for " + l.id + ": " + mod);
 }
});

test("each legend's scene count matches its FILM list in the module", () => {
 for (const l of LEGENDS) {
  const src = fs.readFileSync(path.join(process.cwd(), "paper", l.id + ".py"), "utf8");
  const m = src.match(/^FILM\s*=\s*\[([\s\S]*?)\]/m);
  assert.ok(m, "no FILM list in " + l.id + ".py");
  const scenes = (m![1].match(/\(s_/g) || []).length;
  assert.equal(scenes, l.scenes, l.id + ": planner says " + l.scenes + " scenes, module has " + scenes);
 }
});

test("findLegend recognises a legend by title or keyword, and rejects unrelated prompts", () => {
 assert.equal(findLegend("make the slit mouthed woman film")?.id, "kuchisake");
 assert.equal(findLegend("the pied piper of hamelin")?.id, "pied_piper");
 assert.equal(findLegend("Nang Nak please")?.id, "nang_nak");
 assert.equal(findLegend("the beast of gevaudan")?.id, "gevaudan");
 assert.equal(findLegend("a snake named Bida and the girl Sia")?.id, "wagadu");
 assert.equal(findLegend("mercy brown the vampire")?.id, "mercy_brown");
 assert.equal(findLegend("a cheerful birthday party"), null);
});

test("planLegend with the paper renderer plans narrate then render, and the steps validate", () => {
 const plan = planLegend({ prompt: "render the kuchisake legend", allowed: ["paper", "ffmpeg"] });
 assert.equal(plan.legend?.id, "kuchisake");
 assert.deepEqual(plan.steps.map(s => s.action), ["legend.voice", "legend.render"]);
 const voice = plan.steps[0].params as Record<string, unknown>;
 const render = plan.steps[1].params as Record<string, unknown>;
 assert.equal(voice.legend, "kuchisake");
 assert.equal(render.module, "paper/kuchisake.py");
 assert.equal(render.voice, voice.out); // render reads the folder the voice step wrote
 // both steps resolve to the paper studio and survive validation
 const steps = validateSteps(plan.steps, ["paper", "ffmpeg"]);
 assert.equal(steps.length, 2);
 assert.ok(steps.every(s => s.studio === "paper"));
 assert.ok(steps.every(s => s.requiresApproval)); // heavy work always pauses
});

test("planLegend without the paper renderer plans nothing and says why", () => {
 const plan = planLegend({ prompt: "render the kuchisake legend", allowed: ["ffmpeg"] });
 assert.equal(plan.steps.length, 0);
 assert.ok(plan.notes.join(" ").includes("2D Paper-Puppet Studio"));
});

test("an unrecognised legend yields no steps and lists the choices", () => {
 const plan = planLegend({ prompt: "a happy day at the beach", allowed: ["paper"] });
 assert.equal(plan.legend, null);
 assert.equal(plan.steps.length, 0);
 assert.ok(plan.notes.join(" ").includes("Mercy Brown"));
});

test("legend mode gates the right studios", () => {
 assert.equal(enabledForMode("paper", "legend"), true);
 assert.equal(enabledForMode("piper", "legend"), true);
 assert.equal(enabledForMode("ffmpeg", "legend"), true);
 assert.equal(enabledForMode("blender", "legend"), false);
 assert.equal(enabledForMode("paper", "manga"), false);
 assert.equal(enabledForMode("paper", "custom"), true);
});

test("legendById finds a film and ignores an unknown id", () => {
 assert.equal(legendById("wagadu")?.title, "Wagadu and the Serpent Bida");
 assert.equal(legendById("nope"), undefined);
});
