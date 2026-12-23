/**
 * Plays generated Roblox cutscenes against the mock API with the plain `luau` command line.
 *   LUAU=/path/to/luau npx tsx scripts/roblox-mock/run.ts <out.txt|-> <t1,t2,...|step> <scene1.luau> [scene2.luau ...]
 * With an output file it also writes every visible part per moment (see view.py, which draws them in Blender).
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { luauString } from "../../src/lib/integrations/luau";
const [out, when, ...files] = process.argv.slice(2);
if (!files.length) { console.error("usage: run.ts <out|-> <times|step seconds> <scene.luau> ..."); process.exit(2); }
const chunks = files.map(f => fs.readFileSync(f, "utf8"));
const total = chunks.reduce((s, c) => s + Number(c.match(/"Seconds", ([\d.]+)/)?.[1] ?? 0), 0);
const times = when.includes(",") ? when.split(",").map(Number) : Array.from({ length: Math.ceil((total + 0.5) / Number(when)) }, (_, i) => i * Number(when));
const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "cutscene-")), "play.luau");
const mock = fs.readFileSync(path.join(path.dirname(process.argv[1]), "mock.luau"), "utf8");
fs.writeFileSync(file, `local CHUNKS = {${chunks.map(luauString).join(", ")}}\nlocal TIMES = {${times.join(", ")}}\nlocal DUMP = ${out !== "-"}\n${mock}`);
const r = spawnSync(process.env.LUAU || "luau", [file], { encoding: "utf8", maxBuffer: 1 << 30 });
if (out !== "-") fs.writeFileSync(out, r.stdout);
console.log(r.stdout.split("\n").filter(l => /^(BUILD|PLAYED|SOUND|BlockTales)/.test(l)).join("\n") + r.stderr.slice(0, 3000) + (r.status ? r.stdout.slice(-1500) : ""));
process.exit(r.status ?? 1);
